# Changelog

## Unreleased

- Forked to the Laird BT510: domain `bt510`. The event datum is now a 16-bit
  value (temperature signed, hundredths of a degree C; other records unsigned)
  instead of the BT610 float32.
- Entities: temperature, battery voltage, raw magnet and movement. BT610-only
  channels (current, voltage, ultrasonic, pressure) removed.
- Layout verified on a real BT510: temperature (s16, 0.01 C), battery (u16, mV)
  and movement records; captured frames are used as test fixtures.

## 0.2.1 (2026-07-28)

Follow-up to the 0.2.0 review. No behaviour changes; accuracy and coverage.

- Corrected the `find_sensor_payload()` docstring: a truncated structure ends the
  walk, but an event found *before* the truncation is still returned. The old
  wording claimed truncated raw data yields None, which the code never did.
- Documented `raw_recovered` precisely: it counts "the raw advertisement gave us
  the event and `manufacturer_data` did not", which covers both a different block
  and no Laird block at all.
- Regression tests for cases the implementation handled but nothing pinned:
  `length == 0` padding, a length field overflowing the buffer, every truncation
  of the raw bytes *after* the event completes, a raw event with no Laird block in
  `manufacturer_data`, and a passive-scanner advertisement where both sources
  agree (asserting `raw_recovered == 0`).
- README: documented that initial discovery still matches on `manufacturer_data`
  via the manifest's `manufacturer_data_start`, and why widening that matcher was
  rejected.

## 0.2.0 (2026-07-28)

### Fixed
- **Do not depend on `manufacturer_data` alone for the sensor event.** The BT610
  splits its advertisement across two PDUs that both use company ID 0x0077:
  `ADV_IND` (exactly 31 bytes, the BLE legacy maximum) carries the proto 0x0001
  sensor event, while `SCAN_RSP` carries a constant 13-byte proto 0x0003 frame
  plus the local name. `manufacturer_data` is a dict keyed by company ID, so a
  view merged from both PDUs keeps only one block — and under active scanning
  which one survives depends on arrival order. Verified against
  `bluetooth_data_tools.parse_advertisement_data` with real captured bytes: the
  merged view returns the 0x0003 filler, not the event.

  The integration now reads the event out of the raw advertisement
  (`BluetoothServiceInfoBleak.raw`) by walking the AD structures and selecting
  the proto 0x0001 block, falling back to `manufacturer_data` when raw data is
  unavailable (local HCI adapters do not forward it). `SCAN_RSP` is now purely
  optional extra information, so reception no longer depends on the two PDUs
  arriving as a pair or on the scanner being passive.
- **`malformed` no longer counts normal device behaviour.** `parse()` now checks
  the protocol before the frame length, so the 13-byte proto 0x0003 frame is
  reported as `unsupported_protocol` (a known frame type this version ignores)
  instead of `too_short`/`malformed`. The old classification made a routine
  scan response look like data corruption.

### Added
- `raw_recovered` counter in diagnostics: how often the raw advertisement
  carried the sensor event while `manufacturer_data` held a different block.
  A non-zero value means an active scanner is in the path.
- `find_sensor_payload()` in `parser.py`, with golden tests built from a real
  nRF Connect capture (ADV_IND alone, ADV_IND + SCAN_RSP merged, SCAN_RSP alone,
  every truncation of the raw bytes, and a foreign company ID).

## 0.1.0 (2026-07-23)
- Initial release: passive advertisement parsing (protocol 0x0001),
  dynamic sensors (current, temperature, battery voltage, raw channels),
  bluetooth discovery config flow, diagnostics.
