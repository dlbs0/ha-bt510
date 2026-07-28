"""Parser tests. Golden frames captured from a real BT610 on 2026-07-23."""
import math
import struct

import pytest

from custom_components.bt610.parser import (
    Bt610Event,
    ParseFailure,
    find_sensor_payload,
    parse,
)

# Real captured frame: CURRENT_3, rec 42676, epoch 1784788013, ~0.0569 A
GOLDEN = bytes.fromhex("0100000003c01fb12468b7d51cb4a62db4616aee0e693d00")


def build_frame(record_type=26, record_number=1, epoch=1784787321,
                value=0.0142, proto=0x0001,
                mac=bytes.fromhex("1fb12468b7d5")):
    return (proto.to_bytes(2, "little") + b"\x00\x00" + b"\x03\xc0" + mac
            + bytes([record_type]) + record_number.to_bytes(2, "little")
            + epoch.to_bytes(4, "little") + struct.pack("<f", value) + b"\x00")


def test_parses_golden_frame():
    ev = parse(GOLDEN)
    assert isinstance(ev, Bt610Event)
    assert ev.embedded_mac == "D5:B7:68:24:B1:1F"
    assert ev.record_type == 28
    assert ev.record_number == 42676
    assert ev.epoch == 1784788013
    assert ev.value == pytest.approx(0.0569, abs=1e-4)
    assert ev.flags == 0xC003


def test_parses_battery_frame():
    ev = parse(build_frame(record_type=12, value=3600.0))
    assert ev.record_type == 12
    assert ev.value == pytest.approx(3600.0)


def test_accepts_23_bytes_ignores_reserved():
    assert isinstance(parse(build_frame()[:23]), Bt610Event)


def test_accepts_trailing_bytes():
    assert isinstance(parse(build_frame() + b"\xaa\xbb"), Bt610Event)


@pytest.mark.parametrize("length", range(0, 23))
def test_rejects_short_frames(length):
    r = parse(build_frame()[:length])
    assert isinstance(r, ParseFailure) and r.reason == "too_short"


def test_rejects_unknown_protocol():
    r = parse(build_frame(proto=0x0003))
    assert isinstance(r, ParseFailure) and r.reason == "unsupported_protocol"


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_rejects_non_finite(bad):
    r = parse(build_frame(value=bad))
    assert isinstance(r, ParseFailure) and r.reason == "not_finite"


def test_embedded_mac_is_reversed_bytes():
    ev = parse(build_frame(mac=bytes.fromhex("665544332211")))
    assert ev.embedded_mac == "11:22:33:44:55:66"


# --- raakamainoksen AD-rakenteet -------------------------------------------
# Oikea kaappaus (nRF Connect, 2026-07-28 22:17): laite lähettää KAKSI PDU:ta,
# molemmissa manufacturer data Company ID 0x0077:
#   ADV_IND  (31 B = BLE legacy -maksimi): flags + 24 B sensorieventti proto 0x0001
#   SCAN_RSP (24 B):                        13 B täyte proto 0x0003 + nimi "BT610"
# manufacturer_data on dict {company_id: bytes} -> myöhempi voittaa, joten
# yhdistetystä näkymästä HA palauttaa TÄYTTEEN eikä eventtiä.
COMBINED_AD = bytes.fromhex(
    "0201061BFF77000100000003C01FB12468B7D51AA1243300696A33CB2E3D00"
    "10FF770003000100020003000400000000"
    "06094254363130"
)
ADV_IND = COMBINED_AD[:31]
SCAN_RSP = COMBINED_AD[31:]
SCAN_RSP_MANUFACTURER_PAYLOAD = bytes.fromhex("03000100020003000400000000")


def test_scan_response_and_adv_ind_split_at_31_bytes():
    """Suojaa golden-datan rakenne: ADV_IND on tasan legacy-maksimi."""
    assert len(ADV_IND) == 31
    assert len(SCAN_RSP) == 24


def test_finds_event_block_in_merged_advertisement():
    """Yhdistetystä ADV+SCAN_RSP:stä pitää löytyä sensorieventti, ei täyte."""
    payload = find_sensor_payload(COMBINED_AD)
    ev = parse(payload)
    assert isinstance(ev, Bt610Event)
    assert ev.record_type == 26
    assert ev.record_number == 9377
    assert ev.value == pytest.approx(0.04267, abs=1e-5)


def test_finds_event_block_in_adv_ind_alone():
    ev = parse(find_sensor_payload(ADV_IND))
    assert isinstance(ev, Bt610Event) and ev.record_number == 9377


def test_no_event_block_in_scan_response_alone():
    assert find_sensor_payload(SCAN_RSP) is None


def test_no_event_block_for_none_or_empty():
    assert find_sensor_payload(None) is None
    assert find_sensor_payload(b"") is None


@pytest.mark.parametrize("cut", range(1, 31))
def test_truncation_before_event_completes_returns_none(cut):
    """Katkaistu rakenne: ei arvausta eikä poikkeusta, vain None."""
    assert find_sensor_payload(COMBINED_AD[:cut]) is None


@pytest.mark.parametrize("cut", range(31, len(COMBINED_AD) + 1))
def test_truncation_after_event_still_returns_event(cut):
    """Kokonainen eventti kelpaa vaikka perässä oleva SCAN_RSP olisi katkaistu."""
    ev = parse(find_sensor_payload(COMBINED_AD[:cut]))
    assert isinstance(ev, Bt610Event) and ev.record_number == 9377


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
