# Changelog

## 1.0.0 - 2026-12-06

First release.

* Direct Modbus RTU (RS485) polling of single-phase Sunsynk/Deye hybrid inverters
* `sunsynk-modbus read` for one-off readings (table, JSON or raw registers)
* `sunsynk-modbus run` for continuous polling
* JSON file output in `solar_assistant` (Solar Assistant–compatible) or `flat` layout, written atomically
* Optional MQTT output: JSON state, per-field topics, retained online/offline status with last-will
* `connected` flag, stale-data detection, automatic reconnection
* TOML configuration with command-line overrides; `SUNSYNK_MQTT_PASSWORD` environment variable
* systemd unit file
* Hardware-free unit tests
