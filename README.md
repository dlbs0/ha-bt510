# Laird BT510 for Home Assistant

<img src="images/bt510.jpg" alt="A Laird Sentrius BT510 sensor" width="300">

*Photo of the author's own BT510.*

A Home Assistant custom integration for the [Laird/Ezurio Sentrius BT510](https://www.ezurio.com/) BLE multi-sensor. It passively parses the BT510's Bluetooth Low Energy advertisements (protocol `0x0001`): no pairing, no connection and no dedicated adapter. Any Bluetooth proxy or adapter known to Home Assistant's `bluetooth` integration is enough.

This project is a fork of [hongell/ha-bt610](https://github.com/hongell/ha-bt610), the original Home Assistant integration for the Laird BT610. The structure, advertisement handling (raw AD-structure walk, dedup, dynamic entities) and much of the code come from that project and its author, and it is released under the same MIT licence. The BT510 uses the same advertisement header but carries a **16-bit** event datum where the BT610 carries a float32, so the two are not interchangeable.

> **AI-assisted development.** The adaptation from the BT610 to the BT510 was developed with the help of an AI coding assistant (Claude Code). The packet layout was checked against frames captured from a real BT510, but the code has limited testing, so please report (or fix) problems.

This is an unofficial, community project. It is not affiliated with, endorsed by or supported by Laird Connectivity or Ezurio. "Laird", "Ezurio", "Sentrius" and "BT510" are trademarks of their respective owners and are used here only to identify the supported device.

## Features

- **Temperature** (°C): signed, hundredths of a degree.
- **Battery voltage** (V): from the battery good/bad records, reported in mV by the device.
- **Magnet and movement (raw, disabled by default)**: unitless state values; enable them in the entity settings.
- **RSSI diagnostic sensor (disabled by default).**
- **Bluetooth discovery** and manual add by address.
- **Diagnostics download** with MAC addresses redacted.

Sensors appear once the integration has seen a record of that type, so only what the device actually broadcasts is created.

## Installation

HACS → Custom repositories → add this repository as an **Integration** → install "Laird BT510" → restart Home Assistant. Or copy `custom_components/bt510` into your Home Assistant `custom_components` directory.

If you previously added the BT510 through the BT610 integration, remove that entry first: it is the same device and would otherwise be duplicated.

## Device configuration

Configure the BT510 (sensor interval, alarms, advertising) with the official Sentrius mobile app. The BT510 does not advertise while the app is connected, so updates pause until it disconnects.

## Limitations

- Only advertisement protocol `0x0001` is parsed. Protocol `0x0003` (the SCAN_RSP filler) and coded PHY advertisements are ignored.
- Temperature alarm, button, reset and other event records are received but not exposed as entities.
- The 16-bit data layout is verified against frames captured from a real BT510 (temperature, battery and movement). Other firmware versions have not been tested; if values look wrong, download the diagnostics (`last_frames`) and open an issue.
- Initial discovery matches on `manufacturer_data` starting with `01 00`. If discovery does not fire, add the integration manually by address.

## Credits and sources

- [hongell/ha-bt610](https://github.com/hongell/ha-bt610): the original BT610 integration this project is forked from
- [LairdCP/zephyr_lib](https://github.com/LairdCP/zephyr_lib): `lcz_sensor_event.h` (event type enum)
- The Laird/Ezurio Sentrius BT510 user guide

## License

[MIT](LICENSE)
