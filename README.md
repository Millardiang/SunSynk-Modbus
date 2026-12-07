# sunsynk-modbus

Read a **Sunsynk / Deye single-phase hybrid inverter** directly over its
**RS485 Modbus** port. Then:

* **write a JSON file**, either in the same layout as
  [Solar Assistant](https://solar-assistant.io) (so pages and skins built for
  Solar Assistant data work unchanged) or a simple flat layout, and/or
* **publish to MQTT** with **Home Assistant auto-discovery**: the inverter
  appears in Home Assistant as a device with 43 entities, ready for the Energy
  dashboard, with no YAML. Node-RED, openHAB, InfluxDB and similar tools can
  read the same feed.

It needs no cloud account, WiFi dongle or Solar Assistant: a USB-RS485
adapter and a small Linux box such as a Raspberry Pi are enough.

```
 Inverter ──RS485──▶ USB adapter ──▶ sunsynk-modbus ──▶ solar_data.json ──▶ web page / skin
                                                  └──▶ MQTT broker ──▶ Home Assistant, Node-RED, ...
```

> Running [WeeWX](https://weewx.com)? Use the [**weewx-sunsynk**](https://github.com/Millardiang/weewx-sunsynk) extension
> instead. It does the same inside WeeWX and also adds the readings to WeeWX
> observations.

## Features

* Direct Modbus RTU over RS485: read-only, never writes to the inverter
* 40+ readings: PV strings, grid (with separate import/export), load
  (essential/non-essential), battery, temperatures, daily **and lifetime**
  energy totals, grid-connected and problem flags, running state, work mode
* JSON output in Solar Assistant–compatible or flat format, written
  atomically so readers never see a half-written file
* Optional MQTT output with JSON state, optional per-reading topics, and a
  retained online/offline status with last-will
* Home Assistant MQTT discovery: one device, 41 sensors and 2 binary sensors,
  which go *unavailable* when the inverter stops answering
* Health tracking: `connected: false` when the inverter stops answering,
  with automatic recovery and reconnection
* Simple TOML config, command-line overrides and a ready-made systemd unit
* Unit tests that run without hardware

## Requirements

* Linux, Python 3.9+
* USB-RS485 adapter and a cable wired for Sunsynk/Deye. See
  **[docs/hardware.md](docs/hardware.md)**.
* A single-phase Sunsynk / Deye hybrid inverter (three-phase is not supported)

## Quick start

```bash
git clone https://github.com/Millardiang/sunsynk-modbus.git
cd sunsynk-modbus
python3 -m venv ~/sunsynk-venv
~/sunsynk-venv/bin/pip install ".[mqtt]"        # leave out [mqtt] if you don't need MQTT

sudo usermod -aG dialout $USER                  # serial port access; log out and back in

~/sunsynk-venv/bin/sunsynk-modbus read --port /dev/ttyUSB0
```

`read` prints the inverter's serial number and every reading:

```
Inverter serial: 2207123456  (port /dev/ttyUSB0, id 1)

  pv_power                   2300 W
  grid_power                 -350 W
  battery_soc                76 %
  battery_power              -1300 W
  ...
```

Then run it continuously:

```bash
~/sunsynk-venv/bin/sunsynk-modbus run --port /dev/ttyUSB0 --json-path /var/www/html/jsondata/solar_data.json
```

To run it as a service, see [docs/service.md](docs/service.md).

## Commands

```
sunsynk-modbus read [--port P] [--id N] [--json] [--raw] [-c config.toml]
sunsynk-modbus run  [-c config.toml] [--port P] [--id N] [--interval S]
                    [--json-path FILE] [--format solar_assistant|flat] [--no-json]
                    [--mqtt-host HOST] [--mqtt-port N] [--mqtt-user U] [--mqtt-prefix P]
                    [--no-ha-discovery]
                    [--log-level LEVEL]
sunsynk-modbus --version
```

Command-line options override the config file. `python3 -m sunsynk_modbus`
works too.

## Configuration

Copy [examples/config.toml](examples/config.toml), edit it, and run
`sunsynk-modbus run -c /etc/sunsynk-modbus.toml`. Every option is described in
[docs/configuration.md](docs/configuration.md).

```toml
[inverter]
port = "/dev/serial/by-id/usb-FTDI_FT232R_USB_UART_XXXXXXXX-if00-port0"
modbus_id = 1

[json]
path = "/var/www/html/jsondata/solar_data.json"
format = "solar_assistant"

[mqtt]
enabled = true
host = "192.168.1.10"      # e.g. Home Assistant with the Mosquitto broker app
```

## Documentation

| Document | Contents |
|---|---|
| [docs/hardware.md](docs/hardware.md) | Adapter, cable pinout, inverter port and settings, permissions |
| [docs/configuration.md](docs/configuration.md) | Every config option and command-line flag |
| [docs/json-format.md](docs/json-format.md) | Both JSON layouts, with PHP/JS/Python examples |
| [docs/home-assistant.md](docs/home-assistant.md) | Home Assistant auto-discovery, entities, Energy dashboard, automations |
| [docs/mqtt.md](docs/mqtt.md) | MQTT topics and payloads |
| [docs/service.md](docs/service.md) | Running under systemd |
| [docs/registers.md](docs/registers.md) | Modbus register map, scaling and sign conventions |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Common problems and fixes |

## Development

```bash
pip install -e ".[mqtt,test]"
pytest
```

The tests use a fake inverter and need no hardware. Readings are decoded in
`src/sunsynk_modbus/registers.py`, which is the place to start when
adapting to another model.

## Credits

* Register map: community work in [kellerza/sunsynk](https://github.com/kellerza/sunsynk)
  and [powerforum.co.za](https://powerforum.co.za/)
* Wiring and inverter settings: [Solar Assistant help pages](https://solar-assistant.io/help)
* The `solar_assistant` JSON layout follows Solar Assistant's MQTT topic names
  for compatibility. This project is not affiliated with Solar Assistant,
  Sunsynk or Deye.

## Author

Ian G Millard ([@Millardiang](https://github.com/Millardiang)), ianmillard@icloud.com

Bug reports and suggestions: https://github.com/Millardiang/sunsynk-modbus/issues

## Licence

Copyright © 2026 Ian G Millard. GNU General Public License v3.0 or later. See [LICENSE](LICENSE).
