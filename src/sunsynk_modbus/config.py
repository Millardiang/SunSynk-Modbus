"""Configuration: TOML file + defaults + environment for secrets."""
import copy
import os

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    import tomli as tomllib

DEFAULTS = {
    "inverter": {
        "port": "/dev/ttyUSB0",
        "modbus_id": 1,
        "baudrate": 9600,
        "timeout": 3.0,
    },
    "polling": {
        "interval": 10.0,
        "stale_after": 60.0,
    },
    "json": {
        "enabled": True,
        "path": "solar_data.json",
        "format": "solar_assistant",   # or "flat"
    },
    "mqtt": {
        "enabled": False,
        "host": "localhost",
        "port": 1883,
        "username": "",
        "password": "",                # or set SUNSYNK_MQTT_PASSWORD
        "prefix": "sunsynk",
        "client_id": "sunsynk-modbus",
        "tls": False,
        "retain": False,
        "per_field": False,
        "qos": 0,
        "ha_discovery": True,          # Home Assistant MQTT discovery
        "discovery_prefix": "homeassistant",
        "device_name": "Sunsynk Inverter",
        "entity_prefix": "",           # default: same as prefix -> sensor.sunsynk_pv_power
    },
    "logging": {
        "level": "INFO",
    },
}


def merge(base, override):
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = v
    return out


def load(path=None):
    """Load a TOML config file over the defaults. path=None -> defaults only."""
    cfg = copy.deepcopy(DEFAULTS)
    if path:
        with open(path, "rb") as f:
            user = tomllib.load(f)
        unknown = set(user) - set(DEFAULTS)
        if unknown:
            raise ValueError("unknown config section(s): %s" % ", ".join(sorted(unknown)))
        cfg = merge(cfg, user)
    env_pw = os.environ.get("SUNSYNK_MQTT_PASSWORD")
    if env_pw:
        cfg["mqtt"]["password"] = env_pw
    return cfg
