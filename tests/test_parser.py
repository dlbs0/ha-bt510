"""Parser tests for the BT510 layout (16-bit event datum at offset 19).

REAL_MOVEMENT, REAL_TEMPERATURE and REAL_BATTERY are captured from a real BT510
(HA diagnostics, MAC replaced by a dummy). The remaining frames are synthesised
from the same layout.
"""
import struct

import pytest

from custom_components.bt510.parser import (
    Bt510Event,
    ParseFailure,
    find_sensor_payload,
    parse,
)


def build_frame(record_type=1, record_number=1, epoch=1784787321,
                value=2350, proto=0x0001, signed=None,
                mac=bytes.fromhex("1fb12468b7d5")):
    """`value` is the raw 16-bit datum (signed for temperature by default)."""
    if signed is None:
        signed = record_type == 1
    return (proto.to_bytes(2, "little") + b"\x00\x00" + b"\x03\xc0" + mac
            + bytes([record_type]) + record_number.to_bytes(2, "little")
            + epoch.to_bytes(4, "little")
            + struct.pack("<h" if signed else "<H", value) + b"\x00\x00")


# 23.50 C temperature, record 42676
GOLDEN = build_frame(record_type=1, record_number=42676, epoch=1784788013,
                     value=2350)


# Captured: movement record 695, datum 1, frame length 24 (embedded MAC dummy).
REAL_MOVEMENT = bytes.fromhex("0100000007c0" "112233445566" "03b702eb0d0c6b0100000000")


def test_parses_real_captured_movement_frame():
    ev = parse(REAL_MOVEMENT)
    assert isinstance(ev, Bt510Event)
    assert ev.flags == 0xC007
    assert ev.record_type == 3
    assert ev.record_number == 695
    assert ev.epoch == 1795952107
    assert ev.value == 1.0
    assert ev.embedded_mac == "66:55:44:33:22:11"


# Captured: temperature record 750, datum 0x0860 = 2144 -> 21.44 C.
REAL_TEMPERATURE = bytes.fromhex("010000000780" "112233445566" "01ee02ac1e0c6b6008000000")
# Captured: battery-good record 749, datum 0x0b1d = 2845 mV.
REAL_BATTERY = bytes.fromhex("010000000780" "112233445566" "0ced029b1e0c6b1d0b000000")


def test_parses_real_captured_temperature_frame():
    ev = parse(REAL_TEMPERATURE)
    assert isinstance(ev, Bt510Event)
    assert ev.record_type == 1
    assert ev.record_number == 750
    assert ev.value == pytest.approx(21.44)


def test_parses_real_captured_battery_frame():
    ev = parse(REAL_BATTERY)
    assert isinstance(ev, Bt510Event)
    assert ev.record_type == 12
    assert ev.record_number == 749
    assert ev.value == 2845.0


def test_parses_golden_frame():
    ev = parse(GOLDEN)
    assert isinstance(ev, Bt510Event)
    assert ev.embedded_mac == "D5:B7:68:24:B1:1F"
    assert ev.record_type == 1
    assert ev.record_number == 42676
    assert ev.epoch == 1784788013
    assert ev.value == pytest.approx(23.5)
    assert ev.flags == 0xC003


def test_negative_temperature_is_signed():
    ev = parse(build_frame(record_type=1, value=-1250))
    assert ev.value == pytest.approx(-12.5)


def test_parses_battery_frame_as_unsigned_millivolts():
    ev = parse(build_frame(record_type=12, value=3600))
    assert ev.record_type == 12
    assert ev.value == 3600.0
    assert parse(build_frame(record_type=12, value=40000)).value == 40000.0


def test_accepts_trailing_bytes():
    assert isinstance(parse(build_frame() + b"\xaa\xbb"), Bt510Event)


@pytest.mark.parametrize("length", range(0, 23))
def test_rejects_short_frames(length):
    r = parse(build_frame()[:length])
    assert isinstance(r, ParseFailure) and r.reason == "too_short"


def test_rejects_unknown_protocol():
    r = parse(build_frame(proto=0x0003))
    assert isinstance(r, ParseFailure) and r.reason == "unsupported_protocol"


def test_embedded_mac_is_reversed_bytes():
    ev = parse(build_frame(mac=bytes.fromhex("665544332211")))
    assert ev.embedded_mac == "11:22:33:44:55:66"


# --- raw advertisement AD structures -----------------------------------------
# Synthesised: ADV_IND = flags + manufacturer block (proto 0x0001 event),
# SCAN_RSP = manufacturer block (proto 0x0003 filler) + local name "BT510".
SCAN_RSP_MANUFACTURER_PAYLOAD = bytes.fromhex("03000100020003000400000000")
_EVENT = build_frame(record_type=1, record_number=9377, value=2350)
ADV_IND = (b"\x02\x01\x06" + bytes([len(_EVENT) + 3, 0xFF]) + b"\x77\x00"
           + _EVENT)
SCAN_RSP = (bytes([len(SCAN_RSP_MANUFACTURER_PAYLOAD) + 3, 0xFF]) + b"\x77\x00"
            + SCAN_RSP_MANUFACTURER_PAYLOAD + b"\x06\x09BT510")
COMBINED_AD = ADV_IND + SCAN_RSP


def test_finds_event_block_in_merged_advertisement():
    """Yhdistetystä ADV+SCAN_RSP:stä pitää löytyä sensorieventti, ei täyte."""
    payload = find_sensor_payload(COMBINED_AD)
    ev = parse(payload)
    assert isinstance(ev, Bt510Event)
    assert ev.record_type == 1
    assert ev.record_number == 9377
    assert ev.value == pytest.approx(23.5)


def test_finds_event_block_in_adv_ind_alone():
    ev = parse(find_sensor_payload(ADV_IND))
    assert isinstance(ev, Bt510Event) and ev.record_number == 9377


def test_no_event_block_in_scan_response_alone():
    assert find_sensor_payload(SCAN_RSP) is None


def test_no_event_block_for_none_or_empty():
    assert find_sensor_payload(None) is None
    assert find_sensor_payload(b"") is None


@pytest.mark.parametrize("cut", range(1, len(ADV_IND)))
def test_truncation_before_event_completes_returns_none(cut):
    """Katkaistu rakenne: ei arvausta eikä poikkeusta, vain None."""
    assert find_sensor_payload(COMBINED_AD[:cut]) is None


@pytest.mark.parametrize("cut", range(len(ADV_IND), len(COMBINED_AD) + 1))
def test_truncation_after_event_still_returns_event(cut):
    """Kokonainen eventti kelpaa vaikka perässä oleva SCAN_RSP olisi katkaistu."""
    ev = parse(find_sensor_payload(COMBINED_AD[:cut]))
    assert isinstance(ev, Bt510Event) and ev.record_number == 9377


def test_zero_length_field_ends_the_walk():
    """AD-tayte (length=0) paattaa kavelyn; sen jalkeista ei lueta."""
    assert find_sensor_payload(b"\x00" + ADV_IND) is None
    assert find_sensor_payload(ADV_IND + b"\x00" * 8) is not None


def test_length_field_overflowing_buffer_returns_none():
    """Ylipitka length-kentta ei saa lukea puskurin ohi."""
    assert find_sensor_payload(bytes([200, 0xFF]) + b"\x77\x00" + GOLDEN) is None


def test_ignores_other_company_ids():
    """Toisen valmistajan lohko ei kelpaa vaikka näyttäisi proto 0x0001:ltä."""
    frame = build_frame()
    apple = bytes([len(frame) + 3, 0xFF]) + b"\x4c\x00" + frame
    assert find_sensor_payload(b"\x02\x01\x06" + apple) is None


def test_scan_response_filler_is_unsupported_protocol_not_malformed():
    """13 B täyte on tunnettu proto 0x0003, ei rikkinäinen freimi."""
    r = parse(SCAN_RSP_MANUFACTURER_PAYLOAD)
    assert isinstance(r, ParseFailure) and r.reason == "unsupported_protocol"
