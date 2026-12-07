# Configuration

`sunsynk-modbus` reads a TOML file given with `-c`. Anything left out uses
the defaults below, and command-line options override the file. An annotated
example is in [examples/config.toml](../examples/config.toml).

## `[inverter]`

| Option | Default | Flag | Description |
|---|---|---|---|
| `port` | `"/dev/ttyUSB0"` | `--port` | Serial device. A `/dev/serial/by-id/...` path is recommended. |
| `modbus_id` | `1` | `--id` | Inverter Modbus ID (*Advanced → Parallel → Modbus SN*). |
| `baudrate` | `9600` | `--baud` | Fixed at 9600 on Sunsynk/Deye. |
| `timeout` | `3.0` | `--timeout` | Seconds to wait for each Modbus reply. |

## `[polling]`

| Option | Default | Flag | Description |
|---|---|---|---|
| `interval` | `10` | `--interval` | Seconds between reads. 5–10 s is sensible. A read takes about 0.5 s. |
| `stale_after` | `60` | `--stale-after` | Seconds without a good read before data counts as stale. |

When data goes stale, the JSON file keeps the last good values with
`"connected": false`, and MQTT publishes `offline` and stops sending state.

## `[json]`

| Option | Default | Flag | Description |
|---|---|---|---|
| `enabled` | `true` | `--no-json` | Write the JSON file. |
| `path` | `"solar_data.json"` | `--json-path` | File to write. Parent folders are created. |
| `format` | `"solar_assistant"` | `--format` | `solar_assistant` or `flat`. See [json-format.md](json-format.md). |

The file is rewritten after every poll. Each write is atomic: a temporary
file is renamed over the old one.

## `[mqtt]`

Needs `pip install "sunsynk-modbus[mqtt]"`. See [mqtt.md](mqtt.md).

| Option | Default | Flag | Description |
|---|---|---|---|
| `enabled` | `false` | `--mqtt-host` enables | Publish to MQTT. |
| `host` | `"localhost"` | `--mqtt-host` | Broker address. |
| `port` | `1883` | `--mqtt-port` | Broker port (usually 8883 with TLS). |
| `username` | `""` | `--mqtt-user` | Broker username. |
| `password` | `""` | env `SUNSYNK_MQTT_PASSWORD` | Broker password. The environment variable overrides the file. |
| `prefix` | `"sunsynk"` | `--mqtt-prefix` | Topic prefix. |
| `client_id` | `"sunsynk-modbus"` | | Must be unique on the broker. |
| `tls` | `false` | | Use TLS with the system CA certificates. |
| `retain` | `false` | | Retain state messages. |
| `per_field` | `false` | | Also publish each reading to its own topic. |
| `qos` | `0` | | QoS for state messages. |
| `ha_discovery` | `true` | `--no-ha-discovery` disables | Publish Home Assistant discovery. See [home-assistant.md](home-assistant.md). |
| `discovery_prefix` | `"homeassistant"` | | Home Assistant's discovery prefix. |
| `device_name` | `"Sunsynk Inverter"` | | Device name in Home Assistant. |
| `entity_prefix` | same as `prefix` | | Entity IDs become `sensor.<entity_prefix>_<field>`. |

## `[logging]`

| Option | Default | Flag | Description |
|---|---|---|---|
| `level` | `"INFO"` | `--log-level` | `DEBUG`, `INFO`, `WARNING` or `ERROR`. |

Logs go to standard error, which systemd sends to the journal.

## Examples

JSON file only, no config file:

```bash
sunsynk-modbus run --port /dev/ttyUSB0 --json-path /var/www/html/jsondata/solar_data.json
```

MQTT only:

```bash
SUNSYNK_MQTT_PASSWORD=secret sunsynk-modbus run --port /dev/ttyUSB0 --no-json \
    --mqtt-host 192.168.1.10 --mqtt-user sunsynk
```

Both, from a config file, with a different port for testing:

```bash
sunsynk-modbus run -c /etc/sunsynk-modbus.toml --port /dev/ttyUSB1 --log-level DEBUG
```
