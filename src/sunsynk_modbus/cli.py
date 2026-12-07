"""Command-line interface.

    sunsynk-modbus read  --port /dev/ttyUSB0          one reading, printed
    sunsynk-modbus run   -c /etc/sunsynk-modbus.toml  poll forever (service)
"""
import argparse
import json
import logging
import signal
import sys

from . import __version__
from . import config as config_mod
from .inverter import Inverter
from .outputs import JsonFileOutput, MqttOutput, FORMATS
from .poller import Poller
from .registers import UNITS


def _inverter_args(p):
    p.add_argument("--port", help="serial device (default /dev/ttyUSB0)")
    p.add_argument("--id", type=int, dest="modbus_id", help="inverter Modbus ID (default 1)")
    p.add_argument("--baud", type=int, dest="baudrate", help="baud rate (default 9600)")
    p.add_argument("--timeout", type=float, help="seconds per Modbus reply (default 3)")


def build_parser():
    ap = argparse.ArgumentParser(
        prog="sunsynk-modbus",
        description="Read a Sunsynk / Deye single-phase hybrid inverter over RS485 Modbus.")
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    sub = ap.add_subparsers(dest="command", required=True)

    r = sub.add_parser("read", help="read the inverter once and print the values")
    r.add_argument("-c", "--config", help="TOML config file (for inverter settings)")
    _inverter_args(r)
    r.add_argument("--json", action="store_true", help="print JSON instead of a table")
    r.add_argument("--raw", action="store_true", help="also print raw register values")

    s = sub.add_parser("run", help="poll continuously and write JSON / publish MQTT")
    s.add_argument("-c", "--config", help="TOML config file")
    _inverter_args(s)
    s.add_argument("--interval", type=float, help="seconds between reads (default 10)")
    s.add_argument("--stale-after", type=float, help="seconds before data counts as stale (default 60)")
    s.add_argument("--json-path", help="JSON file to write")
    s.add_argument("--format", choices=sorted(FORMATS), help="JSON layout (default solar_assistant)")
    s.add_argument("--no-json", action="store_true", help="don't write a JSON file")
    s.add_argument("--mqtt-host", help="enable MQTT and publish to this broker")
    s.add_argument("--mqtt-port", type=int)
    s.add_argument("--mqtt-user")
    s.add_argument("--mqtt-prefix")
    s.add_argument("--no-ha-discovery", action="store_true",
                   help="don't publish Home Assistant discovery messages")
    s.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return ap


def apply_overrides(cfg, a):
    inv = cfg["inverter"]
    for k in ("port", "modbus_id", "baudrate", "timeout"):
        if getattr(a, k, None) is not None:
            inv[k] = getattr(a, k)
    if getattr(a, "interval", None) is not None:
        cfg["polling"]["interval"] = a.interval
    if getattr(a, "stale_after", None) is not None:
        cfg["polling"]["stale_after"] = a.stale_after
    if getattr(a, "json_path", None):
        cfg["json"]["path"] = a.json_path
        cfg["json"]["enabled"] = True
    if getattr(a, "format", None):
        cfg["json"]["format"] = a.format
    if getattr(a, "no_json", False):
        cfg["json"]["enabled"] = False
    if getattr(a, "mqtt_host", None):
        cfg["mqtt"]["host"] = a.mqtt_host
        cfg["mqtt"]["enabled"] = True
    if getattr(a, "mqtt_port", None):
        cfg["mqtt"]["port"] = a.mqtt_port
    if getattr(a, "mqtt_user", None):
        cfg["mqtt"]["username"] = a.mqtt_user
    if getattr(a, "mqtt_prefix", None):
        cfg["mqtt"]["prefix"] = a.mqtt_prefix
    if getattr(a, "no_ha_discovery", False):
        cfg["mqtt"]["ha_discovery"] = False
    if getattr(a, "log_level", None):
        cfg["logging"]["level"] = a.log_level
    return cfg


def make_inverter(cfg):
    i = cfg["inverter"]
    return Inverter(i["port"], i["modbus_id"], i["baudrate"], i["timeout"])


def cmd_read(cfg, a):
    inv = make_inverter(cfg)
    try:
        serial = inv.read_serial_number()
        raw = inv.read_raw()
    except Exception as e:
        print("No valid reply from Modbus ID %s on %s: %s" % (inv.modbus_id, inv.port, e),
              file=sys.stderr)
        print("Check: --id (try 0 or 1), A/B wires swapped, the right inverter port, "
              "and that nothing else is using the port.", file=sys.stderr)
        return 2
    finally:
        inv.close()

    from .registers import decode
    values = decode(raw)
    if a.json:
        doc = {"serial": serial, "data": values}
        if a.raw:
            doc["registers"] = {str(k): v for k, v in sorted(raw.items())}
        print(json.dumps(doc, indent=2, ensure_ascii=False))
        return 0

    print("Inverter serial: %s  (port %s, id %d)\n" % (serial, inv.port, inv.modbus_id))
    for k, v in values.items():
        print("  %-26s %s %s" % (k, v, UNITS.get(k, "")))
    if a.raw:
        print("\nRaw registers:")
        for k, v in sorted(raw.items()):
            print("  %3d = %5d   (signed %d)" % (k, v, v - 65536 if v > 32767 else v))
    return 0


def cmd_run(cfg):
    outputs = []
    if cfg["json"]["enabled"]:
        outputs.append(JsonFileOutput(cfg["json"]["path"], cfg["json"]["format"]))
    m = cfg["mqtt"]
    if m["enabled"]:
        outputs.append(MqttOutput(m["host"], m["port"], m["username"] or None,
                                  m["password"] or None, m["prefix"], m["client_id"],
                                  m["tls"], m["retain"], m["per_field"], m["qos"],
                                  m["ha_discovery"], m["discovery_prefix"],
                                  m["device_name"], m["entity_prefix"] or None))
    if not outputs:
        print("Nothing to do: enable the JSON file and/or MQTT.", file=sys.stderr)
        return 2

    poller = Poller(make_inverter(cfg), outputs,
                    cfg["polling"]["interval"], cfg["polling"]["stale_after"])
    signal.signal(signal.SIGTERM, lambda *_: poller.stop())
    signal.signal(signal.SIGINT, lambda *_: poller.stop())
    poller.run()
    return 0


def main(argv=None):
    a = build_parser().parse_args(argv)
    try:
        cfg = config_mod.load(getattr(a, "config", None))
    except (OSError, ValueError) as e:
        print("Config error: %s" % e, file=sys.stderr)
        return 2
    cfg = apply_overrides(cfg, a)
    logging.basicConfig(level=getattr(logging, str(cfg["logging"]["level"]).upper(), logging.INFO),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # pymodbus logs every retry at ERROR; our own warnings are enough
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL)

    if a.command == "read":
        return cmd_read(cfg, a)
    return cmd_run(cfg)


if __name__ == "__main__":
    sys.exit(main())
