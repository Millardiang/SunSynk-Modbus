"""Outputs: where readings go after each poll."""
import json
import logging
import os
import tempfile
from datetime import datetime

from . import __version__
from .registers import UNITS

log = logging.getLogger(__name__)


def iso(ts):
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def atomic_write_json(path, doc):
    """Write JSON so readers never see a half-written file."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix="." + os.path.basename(path) + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(doc, f, indent=2, ensure_ascii=False)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ------------------------------------------------------------------ status --

class Status:
    """Snapshot handed to every output after each poll."""

    def __init__(self, readings, connected, last_good, serial, reads_total, reads_ok, source):
        self.readings = readings        # dict of latest good readings ({} if none yet)
        self.connected = connected      # bool: fresh data available
        self.last_good = last_good      # epoch of last good read, or 0
        self.serial = serial
        self.reads_total = reads_total
        self.reads_ok = reads_ok
        self.source = source


# ----------------------------------------------------------- JSON formats --

SA = "solar_assistant"
SOLAR_ASSISTANT_TOPICS = {
    "pv_power":                 SA + "/inverter_1/pv_power",
    "pv1_power":                SA + "/inverter_1/pv_power_1",
    "pv2_power":                SA + "/inverter_1/pv_power_2",
    "pv1_voltage":              SA + "/inverter_1/pv_voltage_1",
    "pv1_current":              SA + "/inverter_1/pv_current_1",
    "pv2_voltage":              SA + "/inverter_1/pv_voltage_2",
    "pv2_current":              SA + "/inverter_1/pv_current_2",
    "grid_power":               SA + "/inverter_1/grid_power",
    "grid_ct_power":            SA + "/inverter_1/grid_power_ct",
    "grid_voltage":             SA + "/inverter_1/grid_voltage",
    "grid_frequency":           SA + "/inverter_1/grid_frequency",
    "load_power_essential":     SA + "/inverter_1/load_power_essential",
    "load_power_non_essential": SA + "/inverter_1/load_power_non-essential",
    "load_power":               SA + "/inverter_1/load_power",
    "inverter_power":           SA + "/inverter_1/inverter_power",
    "battery_voltage":          SA + "/inverter_1/battery_voltage",
    "battery_current":          SA + "/inverter_1/battery_current",
    "dc_temperature":           SA + "/inverter_1/temperature",
    "ac_temperature":           SA + "/inverter_1/ac_temperature",
    "device_mode":              SA + "/inverter_1/device_mode",
    "work_mode":                SA + "/inverter_1/work_mode",
    "battery_power":            SA + "/total/battery_power",
    "battery_soc":              SA + "/total/battery_state_of_charge",
    "battery_temperature":      SA + "/total/battery_temperature",
    "battery_charge_today":     SA + "/total/battery_energy_in",
    "battery_discharge_today":  SA + "/total/battery_energy_out",
    "grid_import_today":        SA + "/total/grid_energy_in",
    "grid_export_today":        SA + "/total/grid_energy_out",
    "load_energy_today":        SA + "/total/load_energy",
    "pv_energy_today":          SA + "/total/pv_energy",
}


def solar_assistant_document(st):
    """Solar Assistant-compatible layout (drop-in for skins built for it)."""
    stamp = iso(st.last_good) if st.last_good else None
    data = {topic + "/state": {"value": st.readings[f], "timestamp": stamp}
            for f, topic in SOLAR_ASSISTANT_TOPICS.items() if f in st.readings}
    return {
        "last_updated": stamp,
        "connected": st.connected,
        "message_count": st.reads_total,
        "packet_count": st.reads_ok,
        "unique_topics": len(data),
        "serial": st.serial,
        "source": st.source,
        "data": data,
    }


def flat_document(st):
    """Simple layout: one object of field -> value."""
    return {
        "last_updated": iso(st.last_good) if st.last_good else None,
        "dateTime": int(st.last_good) if st.last_good else None,
        "connected": st.connected,
        "serial": st.serial,
        "reads_total": st.reads_total,
        "reads_ok": st.reads_ok,
        "source": st.source,
        "units": {k: UNITS[k] for k in st.readings if UNITS.get(k)},
        "data": dict(st.readings),
    }


FORMATS = {"solar_assistant": solar_assistant_document, "flat": flat_document}


# ---------------------------------------------------------------- outputs --

class Output:
    name = "output"

    def start(self):
        pass

    def publish(self, status):
        raise NotImplementedError

    def stop(self, status=None):
        pass


class JsonFileOutput(Output):
    name = "json"

    def __init__(self, path, fmt="solar_assistant"):
        if fmt not in FORMATS:
            raise ValueError("json format must be one of %s" % ", ".join(FORMATS))
        self.path = path
        self.fmt = fmt

    def publish(self, status):
        atomic_write_json(self.path, FORMATS[self.fmt](status))

    def stop(self, status=None):
        if status is not None:
            self.publish(status)  # record final connected state


class MqttOutput(Output):
    """Publishes readings to an MQTT broker (needs paho-mqtt).

    Topics (prefix defaults to "sunsynk"):
      <prefix>/state           JSON object of all readings, every poll
      <prefix>/status          "online" / "offline", retained, with last-will
      <prefix>/<field>         one topic per reading (optional, per_field = true)
    """
    name = "mqtt"

    def __init__(self, host="localhost", port=1883, username=None, password=None,
                 prefix="sunsynk", client_id="sunsynk-modbus", tls=False,
                 retain=False, per_field=False, qos=0):
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            raise SystemExit("MQTT output needs paho-mqtt: pip install 'sunsynk-modbus[mqtt]'")
        self.host, self.port = host, int(port)
        self.prefix = prefix.rstrip("/")
        self.retain, self.per_field, self.qos = bool(retain), bool(per_field), int(qos)
        self.status_topic = self.prefix + "/status"
        self._online = None
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        except AttributeError:  # paho-mqtt < 2.0
            self.client = mqtt.Client(client_id=client_id)
        if username:
            self.client.username_pw_set(username, password)
        if tls:
            self.client.tls_set()
        self.client.will_set(self.status_topic, "offline", qos=1, retain=True)
        self.client.on_connect = self._on_connect
        self.client.reconnect_delay_set(min_delay=1, max_delay=60)

    def _on_connect(self, client, userdata, flags, rc, *args):
        log.info("MQTT connected to %s:%s", self.host, self.port)
        self._online = None  # force a status publish

    def start(self):
        self.client.connect_async(self.host, self.port, keepalive=60)
        self.client.loop_start()

    def publish(self, st):
        online = "online" if st.connected else "offline"
        if online != self._online:
            self.client.publish(self.status_topic, online, qos=1, retain=True)
            self._online = online
        if not st.connected:
            return  # don't republish stale values
        payload = {"dateTime": int(st.last_good), "serial": st.serial}
        payload.update(st.readings)
        self.client.publish(self.prefix + "/state", json.dumps(payload),
                            qos=self.qos, retain=self.retain)
        if self.per_field:
            for k, v in st.readings.items():
                self.client.publish("%s/%s" % (self.prefix, k), str(v),
                                    qos=self.qos, retain=self.retain)

    def stop(self, status=None):
        try:
            self.client.publish(self.status_topic, "offline", qos=1, retain=True).wait_for_publish(2)
        except Exception:
            pass  # broker unreachable; the last-will covers it
        self.client.loop_stop()
        self.client.disconnect()


def source_label(port, modbus_id):
    return "sunsynk-modbus %s %s id %d" % (__version__, port, modbus_id)
