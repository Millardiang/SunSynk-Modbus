# Running as a systemd service

These steps install `sunsynk-modbus` in its own virtual environment under
`/opt`, running as a dedicated unprivileged user.

```bash
# 1. User with serial-port access
sudo useradd --system --create-home --groups dialout sunsynk

# 2. Install
sudo python3 -m venv /opt/sunsynk-modbus
sudo /opt/sunsynk-modbus/bin/pip install "/path/to/sunsynk-modbus[mqtt]"

# 3. Config
sudo cp examples/config.toml /etc/sunsynk-modbus.toml
sudo nano /etc/sunsynk-modbus.toml            # port, json path, mqtt ...

# 4. Make sure the JSON folder is writable by the service user
sudo mkdir -p /var/www/html/jsondata
sudo chown sunsynk /var/www/html/jsondata

# 5. Test by hand as the service user
sudo -u sunsynk /opt/sunsynk-modbus/bin/sunsynk-modbus read -c /etc/sunsynk-modbus.toml

# 6. Service
sudo cp systemd/sunsynk-modbus.service /etc/systemd/system/
sudo sed -i 's#/usr/local/bin/sunsynk-modbus#/opt/sunsynk-modbus/bin/sunsynk-modbus#' \
    /etc/systemd/system/sunsynk-modbus.service
sudo systemctl daemon-reload
sudo systemctl enable --now sunsynk-modbus
```

## Day-to-day

```bash
systemctl status sunsynk-modbus
journalctl -u sunsynk-modbus -f            # follow the log
sudo systemctl restart sunsynk-modbus      # after editing the config
```

A healthy start looks like:

```
INFO sunsynk_modbus.poller: polling /dev/ttyUSB0 every 10.0s -> json, mqtt
INFO sunsynk_modbus.outputs: MQTT connected to 192.168.1.10:1883
INFO sunsynk_modbus.poller: inverter serial 2207123456 on /dev/ttyUSB0 id 1
INFO sunsynk_modbus.poller: inverter data online
```

## MQTT password

Keep the password out of the config file:

```bash
echo 'SUNSYNK_MQTT_PASSWORD=secret' | sudo tee /etc/sunsynk-modbus.env
sudo chmod 600 /etc/sunsynk-modbus.env
```

and uncomment `EnvironmentFile=-/etc/sunsynk-modbus.env` in the unit file.

## Using your own user

To run as your own login instead of a `sunsynk` user, change `User=` and
`Group=` in the unit file. Make sure that user is in `dialout`
(`sudo usermod -aG dialout <user>`) and can write to the JSON folder.

## Hardening note

The unit sets `ProtectSystem=full`, which makes `/usr`, `/boot` and `/etc`
read-only for the service. Write the JSON file somewhere else, such as
`/var/www/...`, `/var/lib/...` or `/run/...`.
