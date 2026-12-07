"""Home Assistant MQTT discovery (device-based).

Builds the retained config message that makes Home Assistant create one
device, with every reading as an entity, automatically. No YAML needed.

    <discovery_prefix>/device/sunsynk_<serial>/config

All entities read the JSON published on <prefix>/state and use
<prefix>/status (online/offline) for availability, so they show as
"unavailable" in Home Assistant whenever the inverter isn't answering.
"""
import re

from . import __version__

PROJECT_URL = "https://github.com/Millardiang/sunsynk-modbus"

# field: (friendly name, device_class, state_class, unit, precision, category)
#   category: None = main entity, "diagnostic" = shown under Diagnostics
P, E, M, TI = "power", "energy", "measurement", "total_increasing"
SENSORS = {
    # PV
    "pv_power":                 ("PV power", P, M, "W", 0, None),
    "pv1_power":                ("PV1 power", P, M, "W", 0, None),
    "pv2_power":                ("PV2 power", P, M, "W", 0, None),
    "pv1_voltage":              ("PV1 voltage", "voltage", M, "V", 1, "diagnostic"),
    "pv1_current":              ("PV1 current", "current", M, "A", 1, "diagnostic"),
    "pv2_voltage":              ("PV2 voltage", "voltage", M, "V", 1, "diagnostic"),
    "pv2_current":              ("PV2 current", "current", M, "A", 1, "diagnostic"),
    # Grid
    "grid_power":               ("Grid power", P, M, "W", 0, None),
    "grid_import_power":        ("Grid import power", P, M, "W", 0, None),
    "grid_export_power":        ("Grid export power", P, M, "W", 0, None),
    "grid_ct_power":            ("Grid CT power", P, M, "W", 0, "diagnostic"),
    "grid_ld_power":            ("Grid inverter-port power", P, M, "W", 0, "diagnostic"),
    "grid_voltage":             ("Grid voltage", "voltage", M, "V", 1, None),
    "grid_frequency":           ("Grid frequency", "frequency", M, "Hz", 2, None),
    # Load / inverter
    "load_power":               ("Load power", P, M, "W", 0, None),
    "load_power_essential":     ("Essential load power", P, M, "W", 0, None),
    "load_power_non_essential": ("Non-essential load power", P, M, "W", 0, None),
    "inverter_power":           ("Inverter power", P, M, "W", 0, None),
    # Battery
    "battery_soc":              ("Battery SOC", "battery", M, "%", 0, None),
    "battery_power":            ("Battery power", P, M, "W", 0, None),
    "battery_voltage":          ("Battery voltage", "voltage", M, "V", 2, None),
    "battery_current":          ("Battery current", "current", M, "A", 1, None),
    "battery_temperature":      ("Battery temperature", "temperature", M, "°C", 1, None),
    # Inverter temperatures
    "dc_temperature":           ("Inverter DC temperature", "temperature", M, "°C", 1, "diagnostic"),
    "ac_temperature":           ("Inverter AC temperature", "temperature", M, "°C", 1, "diagnostic"),
    # Energy today (reset at midnight)
    "pv_energy_today":          ("PV energy today", E, TI, "kWh", 1, None),
    "grid_import_today":        ("Grid import today", E, TI, "kWh", 1, None),
    "grid_export_today":        ("Grid export today", E, TI, "kWh", 1, None),
    "battery_charge_today":     ("Battery charge today", E, TI, "kWh", 1, None),
    "battery_discharge_today":  ("Battery discharge today", E, TI, "kWh", 1, None),
    "load_energy_today":        ("Load energy today", E, TI, "kWh", 1, None),
    # Lifetime totals (best for the Energy dashboard)
    "pv_energy_total":          ("PV energy total", E, TI, "kWh", 1, None),
    "grid_import_total":        ("Grid import total", E, TI, "kWh", 1, None),
    "grid_export_total":        ("Grid export total", E, TI, "kWh", 1, None),
    "battery_charge_total":     ("Battery charge total", E, TI, "kWh", 1, None),
    "battery_discharge_total":  ("Battery discharge total", E, TI, "kWh", 1, None),
    "load_energy_total":        ("Load energy total", E, TI, "kWh", 1, None),
    # Status
    "device_mode":              ("Device mode", None, None, None, None, None),
    "work_mode":                ("Work mode", None, None, None, None, None),
    "running_state":            ("Running state code", None, None, None, None, "diagnostic"),
    "work_mode_code":           ("Work mode code", None, None, None, None, "diagnostic"),
}

# field: (friendly name, device_class)
BINARY_SENSORS = {
    "grid_connected":           ("Grid connected", "connectivity"),
    "problem":                  ("Problem", "problem"),
}

ICONS = {
    "pv_power": "mdi:solar-power", "pv1_power": "mdi:solar-panel", "pv2_power": "mdi:solar-panel",
    "pv_energy_today": "mdi:solar-power-variant", "pv_energy_total": "mdi:solar-power-variant",
    "grid_power": "mdi:transmission-tower", "grid_import_power": "mdi:transmission-tower-import",
    "grid_export_power": "mdi:transmission-tower-export", "load_power": "mdi:home-lightning-bolt",
    "load_power_essential": "mdi:home-lightning-bolt", "load_power_non_essential": "mdi:home-export-outline",
    "inverter_power": "mdi:sine-wave", "device_mode": "mdi:state-machine", "work_mode": "mdi:cog",
}


def slug(text):
    return re.sub(r"[^a-z0-9_]+", "_", str(text).lower()).strip("_") or "sunsynk"


def node_id_for(serial):
    return "sunsynk_" + slug(serial or "unknown")


def components(serial, entity_prefix="sunsynk", fields=None):
    """{component_id: config} for every entity, for the device's "cmps" block."""
    node_id = node_id_for(serial)
    prefix = slug(entity_prefix)
    wanted = set(fields) if fields is not None else None
    cmps = {}

    for field, (name, dclass, sclass, unit, precision, category) in SENSORS.items():
        if wanted is not None and field not in wanted:
            continue
        cfg = {
            "p": "sensor",
            "name": name,
            "unique_id": "%s_%s" % (node_id, field),
            "default_entity_id": "sensor.%s_%s" % (prefix, field),
            "value_template": "{{ value_json.%s }}" % field,
        }
        if dclass:
            cfg["device_class"] = dclass
        if sclass:
            cfg["state_class"] = sclass
        if unit:
            cfg["unit_of_measurement"] = unit
        if precision is not None:
            cfg["suggested_display_precision"] = precision
        if category:
            cfg["entity_category"] = category
        if field in ICONS:
            cfg["icon"] = ICONS[field]
        cmps[field] = cfg

    for field, (name, dclass) in BINARY_SENSORS.items():
        if wanted is not None and field not in wanted:
            continue
        cmps[field] = {
            "p": "binary_sensor",
            "name": name,
            "unique_id": "%s_%s" % (node_id, field),
            "default_entity_id": "binary_sensor.%s_%s" % (prefix, field),
            "value_template": "{{ 'ON' if value_json.%s else 'OFF' }}" % field,
            "device_class": dclass,
        }
    return cmps


def device_discovery(serial, state_topic, status_topic, discovery_prefix="homeassistant",
                     device_name="Sunsynk Inverter", entity_prefix="sunsynk",
                     software="sunsynk-modbus", version=__version__, url=PROJECT_URL,
                     fields=None):
    """Return (topic, payload) for Home Assistant device-based discovery.

    One retained message describes the whole device:
        <discovery_prefix>/device/sunsynk_<serial>/config
    State topic and availability are shared by every component.
    """
    node_id = node_id_for(serial)
    payload = {
        "dev": {
            "identifiers": [node_id],
            "name": device_name,
            "manufacturer": "Sunsynk / Deye",
            "model": "Single-phase hybrid inverter",
            "serial_number": serial,
            "sw_version": "%s %s" % (software, version),
        },
        "o": {"name": software, "sw_version": version, "support_url": url},
        "state_topic": state_topic,
        "availability": [{"topic": status_topic,
                          "payload_available": "online",
                          "payload_not_available": "offline"}],
        "cmps": components(serial, entity_prefix, fields),
    }
    return "%s/device/%s/config" % (discovery_prefix, node_id), payload


# --- migration from 1.1.0, which used one discovery topic per entity ---------

MIGRATE_PAYLOAD = '{"migrate_discovery": true}'


def legacy_topic_filter(serial, discovery_prefix="homeassistant"):
    """MQTT filter matching the old single-component topics for this inverter."""
    return "%s/+/%s/+/config" % (discovery_prefix, node_id_for(serial))


def is_legacy_topic(topic, serial, discovery_prefix="homeassistant"):
    parts = topic.split("/")
    return (len(parts) == 5 and parts[0] == discovery_prefix
            and parts[1] in ("sensor", "binary_sensor")
            and parts[2] == node_id_for(serial) and parts[4] == "config")
