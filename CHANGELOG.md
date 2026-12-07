# Changelog

## 1.3.0 - 2026-12-07

* **Solar Assistant layout now matches what Solar Assistant actually publishes** on
  Sunsynk/Deye, which DivumWX's cards rely on: `load_power_non-essential` carries the
  **total** load, `load_power` the grid-side circuit, and battery power and current are
  **+ charging / − discharging**. Before, the DivumWX Inverter box showed 0 W, the
  Non-Essential box showed the total, and a discharging battery showed as "Charging".
  Checked against a real SUN-5K-SG01LP1 and the DivumWX card code.

## 1.2.1 - 2026-12-07

* Fix: non-essential load (and so total `load_power`) is now CT (172) minus the
  inverter's grid port (169). Register 167 gave a phantom ~290 W on a real
  SUN-5K-SG01LP1 with the EV charger idle. Checked against the inverter's own display.

## 1.2.0 - 2026-12-06

* Home Assistant discovery now uses **device-based discovery**: one retained message
  (`homeassistant/device/sunsynk_<serial>/config`) instead of one per entity, as current
  Home Assistant releases recommend
* Automatic migration from 1.1.0's per-entity topics using Home Assistant's
  `migrate_discovery` procedure. Entity IDs, history and settings are kept.
* Home Assistant guide rewritten for current releases: Apps (formerly add-ons), the
  discovered MQTT integration, broker logins, Container/Core installs, troubleshooting

## 1.1.0 - 2026-12-06

* **Home Assistant MQTT discovery**: the inverter appears as one device with 41 sensors
  and 2 binary sensors, with no YAML. Discovery is re-sent when Home Assistant restarts.
  Entities go unavailable when the inverter stops answering.
* New readings: lifetime energy totals (`pv_energy_total`, `grid_import_total`,
  `grid_export_total`, `battery_charge_total`, `battery_discharge_total`,
  `load_energy_total`), `grid_import_power`, `grid_export_power`,
  `grid_connected`, `problem`
* New `[mqtt]` options: `ha_discovery`, `discovery_prefix`, `device_name`, `entity_prefix`;
  new `--no-ha-discovery` flag
* Per-field MQTT topics publish booleans as `true`/`false`
* New docs/home-assistant.md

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
