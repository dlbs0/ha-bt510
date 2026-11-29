"""Pure parser for Laird BT510 BLE advertisement frames (protocol 0x0001).

Frame layout after the 0x0077 company ID (which HA strips):
proto u16 LE | networkId u16 | flags u16 | BLE MAC 6B reversed |
recordType u8 | recordNumber u16 LE | epoch u32 LE | data 16 bit LE | reserved

The BT510 carries a 16-bit event datum where the BT610 carries a float32 at the
same offset (19). Temperature records are signed hundredths of a degree C; all
other records are unsigned (battery in mV, magnet/movement state).

Source: LairdCP/zephyr_lib ble_common headers (lcz_sensor_event.h) and the
Sentrius BT510 user guide. Minimum accepted length is 23 bytes (data plus the
reserved bytes); extra trailing bytes are tolerated for forward compatibility.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Literal

from .const import LAIRD_MANUFACTURER_ID, TEMPERATURE_EVENT_TYPES

MIN_FRAME_LEN = 23
PROTOCOL_ID = 0x0001
AD_TYPE_MANUFACTURER_DATA = 0xFF

FailureReason = Literal["too_short", "unsupported_protocol"]


@dataclass(frozen=True, slots=True)
class Bt510Event:
    embedded_mac: str
    flags: int
    record_type: int
    record_number: int
    epoch: int
    value: float


@dataclass(frozen=True, slots=True)
class ParseFailure:
    reason: FailureReason


def find_sensor_payload(raw: bytes | None) -> bytes | None:
    """Return the Laird sensor-event payload found in a raw advertisement.

    The device splits its data across two PDUs, both using company ID 0x0077:
    ADV_IND (exactly 31 bytes, the legacy maximum) carries the proto 0x0001
    sensor event, while SCAN_RSP carries a constant proto 0x0003 filler plus the
    local name. `manufacturer_data` is a dict keyed by company ID, so a view
    merged from both PDUs keeps only one of them - and which one depends on
    arrival order. Walking the AD structures ourselves makes the event the only
    thing we depend on: SCAN_RSP becomes optional extra information.

    Returns the first complete proto 0x0001 block, or None when the raw data is
    unavailable or contains no such block; callers then fall back to
    `manufacturer_data`. A truncated structure ends the walk rather than being
    guessed at, so an event already found before the truncation is still
    returned - the SCAN_RSP tail being cut short must not cost us the event.
    """
    if not raw:
        return None
    i, end = 0, len(raw)
    while i < end:
        length = raw[i]
        if length == 0:  # end-of-data padding
            break
        field_end = i + 1 + length
        if field_end > end:  # truncated structure: stop rather than guess
            break
        if raw[i + 1] == AD_TYPE_MANUFACTURER_DATA:
            data = raw[i + 2:field_end]
            if (len(data) >= 2
                    and int.from_bytes(data[0:2], "little")
                    == LAIRD_MANUFACTURER_ID):
                payload = data[2:]
                if (len(payload) >= MIN_FRAME_LEN
                        and int.from_bytes(payload[0:2], "little") == PROTOCOL_ID):
                    return payload
        i = field_end
    return None


def parse(payload: bytes) -> Bt510Event | ParseFailure:
    # Protocol before length: the 13-byte proto 0x0003 SCAN_RSP frame is a known
    # frame type we deliberately ignore, not a malformed one. Classifying it as
    # too_short made a normal device behaviour look like corruption.
    if (len(payload) >= 2
            and int.from_bytes(payload[0:2], "little") != PROTOCOL_ID):
        return ParseFailure("unsupported_protocol")
    if len(payload) < MIN_FRAME_LEN:
        return ParseFailure("too_short")
    record_type = payload[12]
    if record_type in TEMPERATURE_EVENT_TYPES:
        (raw_value,) = struct.unpack_from("<h", payload, 19)
        value = raw_value / 100
    else:
        (raw_value,) = struct.unpack_from("<H", payload, 19)
        value = float(raw_value)
    return Bt510Event(
        embedded_mac=":".join(f"{b:02X}" for b in payload[11:5:-1]),
        flags=int.from_bytes(payload[4:6], "little"),
        record_type=record_type,
        record_number=int.from_bytes(payload[13:15], "little"),
        epoch=int.from_bytes(payload[15:19], "little"),
        value=value,
    )
