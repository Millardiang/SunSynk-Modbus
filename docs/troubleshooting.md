# Troubleshooting

Start with a one-off read, which reports problems directly:

```bash
sunsynk-modbus read --port /dev/ttyUSB0
```

When running as a service, check the log:

```bash
journalctl -u sunsynk-modbus -f
```

A healthy start looks like:

```
INFO sunsynk_modbus.poller: polling /dev/ttyUSB0 every 10.0s -> json
INFO sunsynk_modbus.poller: inverter serial 2207123456 on /dev/ttyUSB0 id 1
INFO sunsynk_modbus.poller: inverter data online
```

## Connection problems

**`cannot open /dev/ttyUSB0` / `Permission denied`**
* Check the device exists: `ls /dev/ttyUSB* /dev/serial/by-id/`
* Add the user that runs `sunsynk-modbus` to the port's group (usually
  `dialout`): `sudo usermod -aG dialout <user>`. Then log out and back in,
  or restart the service.
* The systemd unit already adds `dialout` with `SupplementaryGroups=dialout`.

**`No response received after 3 retries`**
* Wrong Modbus ID: check *Advanced → Parallel → Modbus SN* on the inverter
  and set `modbus_id` to match. Try `0` and `1`.
* A and B swapped: swap the two data wires.
* Wrong port on the inverter, or another device (Solar Assistant, ESPHome)
  is still connected to the same RS485 bus.
* On a shared 2-in-1 BMS port, make sure the battery cable carries only
  the CAN pins.

**Lots of CRC errors**
* Set the inverter Modbus ID to `1` instead of `0`.
* Use twisted pair for A/B and connect GND (pin 3).
* On long cables, enable the adapter's 120 Ω termination.

## Data problems

**Values look absurd (65 000 W, 400 % SOC)**
Your model may use a different register map. Run

```bash
sunsynk-modbus read --port /dev/ttyUSB0 --raw
```

(with the service stopped), compare with the inverter display, and open an
issue with the output. Three-phase inverters are not supported.

**`load_power_non_essential` is always 0**
This field is derived from the external CT. Without a CT, or with the CT
reversed, it reads 0.

**`work_mode` text doesn't match the inverter screen**
Register 244's meaning varies between firmware versions. The raw value is in
`work_mode_code`. Please report your inverter model, firmware and both values.

## JSON file problems

**File not created**
* Check the log for `failed writing`.
* The folder must be writable by the service user:
  `sudo chown <user> /var/www/html/jsondata`
* Under systemd, `ProtectSystem=full` makes `/etc` and `/usr` read-only, and
  `ProtectHome=read-only` does the same for home folders. Write the file under
  `/var/...` instead.

**`connected` is always false**
The inverter hasn't answered successfully within `stale_after` seconds. See
*Connection problems* above.

**Web page shows old data**
Browsers and proxies cache JSON. Fetch it with `cache: 'no-store'` (JS) or
add a query string such as `solar_data.json?t=...`.

## MQTT problems

**`MQTT output needs paho-mqtt`**
Install the extra: `pip install "sunsynk-modbus[mqtt]"`.

**No messages arrive**
* Check with `mosquitto_sub -h <broker> -t 'sunsynk/#' -v`.
* Check host, port, username and password. The log shows `MQTT connected`
  on success.
* `sunsynk/status` stays `offline` and `state` messages stop while the
  inverter isn't answering. That's by design.

**Two instances keep disconnecting each other**
Every client on a broker needs a unique `client_id`.

## Other problems

**`unknown config section(s)`**
A section name in the TOML file is misspelt. Valid sections are
`[inverter]`, `[polling]`, `[json]`, `[mqtt]` and `[logging]`.

**Port busy / garbled data**
Another program (Solar Assistant, ESPHome, a second copy of
`sunsynk-modbus`) is using the same serial port. Only one reader at a time.
