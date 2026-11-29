"""Constants for the BT510 integration. No Home Assistant imports here."""
DOMAIN = "bt510"
LAIRD_MANUFACTURER_ID = 119

EVENT_TEMPERATURE = 1
EVENT_MAGNET = 2
EVENT_MOVEMENT = 3
EVENT_BATTERY_GOOD = 12
EVENT_ADV_ON_BUTTON = 13
EVENT_BATTERY_BAD = 16
EVENT_RESET = 17

RESET_EVENT_TYPES = {EVENT_RESET}

# Records whose 16-bit datum is signed hundredths of a degree C.
TEMPERATURE_EVENT_TYPES = {EVENT_TEMPERATURE}

# Record types that map to sensor entities. Everything else (resets, button,
# temperature alarms) is counted as unknown_type.
SENSOR_EVENT_TYPES = {
    EVENT_TEMPERATURE, EVENT_MAGNET, EVENT_MOVEMENT,
    EVENT_BATTERY_GOOD, EVENT_BATTERY_BAD,
}
CONF_SEEN_EVENT_TYPES = "seen_event_types"
