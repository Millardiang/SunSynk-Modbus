# MQTT output

Enable it in the `[mqtt]` section of the config (see
[configuration.md](configuration.md)) or with `--mqtt-host`. Requires
`pip install "sunsynk-modbus[mqtt]"`.

## Topics

With the default prefix `sunsynk`:

| Topic | Payload | Retained | When |
|---|---|---|---|
| `sunsynk/status` | `online` / `offline` | yes | On change. The broker also sets `offline` (last-will) if the program dies. |
| `sunsynk/state` | JSON object of all readings | if `retain = true` | Every successful poll |
| `sunsynk/<field>` | single value, e.g. `2300` | if `retain = true` | Every poll, only with `per_field = true` |

While data is stale, `status` is `offline` and no `state` messages are sent,
so subscribers never get old values presented as new.

Example `sunsynk/state` payload:

```json
{
  "dateTime": 1796554710,
  "serial": "2207123456",
  "pv_power": 2300,
  "grid_power": -350,
  "battery_soc": 76,
  "battery_power": -1300,
  "load_power": 1760,
  "pv_energy_today": 12.3,
  "device_mode": "Normal",
  "work_mode": "Zero export to CT",
  "...": "..."
}
```

Field names, units and sign conventions are listed in
[registers.md](registers.md).

## Check it's working

```bash
mosquitto_sub -h <broker> -u <user> -P <password> -t 'sunsynk/#' -v
```

## Home Assistant

Add MQTT sensors in `configuration.yaml` (the MQTT integration must be set up):

```yaml
mqtt:
  sensor:
    - name: "Solar PV power"
      state_topic: "sunsynk/state"
      value_template: "{{ value_json.pv_power }}"
      unit_of_measurement: "W"
      device_class: power
      state_class: measurement
      availability_topic: "sunsynk/status"

    - name: "Battery SOC"
      state_topic: "sunsynk/state"
      value_template: "{{ value_json.battery_soc }}"
      unit_of_measurement: "%"
      device_class: battery
      state_class: measurement
      availability_topic: "sunsynk/status"

    - name: "Grid power"
      state_topic: "sunsynk/state"
      value_template: "{{ value_json.grid_power }}"
      unit_of_measurement: "W"
      device_class: power
      state_class: measurement
      availability_topic: "sunsynk/status"

    - name: "PV energy today"
      state_topic: "sunsynk/state"
      value_template: "{{ value_json.pv_energy_today }}"
      unit_of_measurement: "kWh"
      device_class: energy
      state_class: total_increasing
      availability_topic: "sunsynk/status"
```

`total_increasing` suits the `*_today` counters: Home Assistant treats the
midnight reset as a new cycle, so they work in the Energy dashboard.

## Security

* Prefer `SUNSYNK_MQTT_PASSWORD` (e.g. in a systemd `EnvironmentFile`) over
  putting the password in the config file.
* Use `tls = true` and port 8883 if the broker is not on a trusted network.
