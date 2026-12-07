"""Outputs: where readings go after each poll."""
import json
import logging
import os
import tempfile
import time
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
# Our field -> the Solar Assistant topic that carried the same quantity.
# Solar Assistant's naming on Sunsynk/Deye is counter-intuitive, and skins
# built for it (e.g. DivumWX) rely on what it actually published:
#   load_power                -> the non-essential (grid-side) circuit
#   load_power_non-essential  -> the TOTAL of both circuits
#   battery_power / current   -> + charging / - discharging (inverter: the opposite)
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
    "load_power_non_essential": SA + "/inverter_1/load_power",
    "load_power":               SA + "/inverter_1/load_power_non-essential",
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


SA_NEGATE = ("battery_power", "battery_current")


def solar_assistant_value(field, value):
    if field in SA_NEGATE and isinstance(value, (int, float)) and not isinstance(value, bool):
        return -value if value else value
    return value


def solar_assistant_document(st):
    """Solar Assistant-compatible layout (drop-in for skins built for it)."""
    stamp = iso(st.last_good) if st.last_good else None
    data = {topic + "/state": {"value": solar_assistant_value(f, st.readings[f]), "timestamp": stamp}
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
      homeassistant/device/sunsynk_<serial>/config
                               Home Assistant device discovery (ha_discovery = true)
    """
    name = "mqtt"

    def __init__(self, host="localhost", port=1883, username=None, password=None,
                 prefix="sunsynk", client_id="sunsynk-modbus", tls=False,
                 retain=False, per_field=False, qos=0,
                 ha_discovery=True, discovery_prefix="homeassistant",
                 device_name="Sunsynk Inverter", entity_prefix=None):
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            raise SystemExit("MQTT output needs paho-mqtt: pip install 'sunsynk-modbus[mqtt]'")
        self.host, self.port = host, int(port)
        self.prefix = prefix.rstrip("/")
        self.retain, self.per_field, self.qos = bool(retain), bool(per_field), int(qos)
        self.status_topic = self.prefix + "/status"
        self.state_topic = self.prefix + "/state"
        self.ha_discovery = bool(ha_discovery)
        self.discovery_prefix = discovery_prefix.rstrip("/")
        self.device_name = device_name
        self.entity_prefix = entity_prefix or self.prefix.replace("/", "_")
        self._online = None
        self._discovery_needed = True
        # migration of 1.1.0's per-entity discovery topics (done once per run)
        self._legacy_checked = False
        self._legacy_sub_at = None
        self._legacy_filter = None
        self._legacy_topics = set()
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
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=60)

    def _on_connect(self, client, userdata, flags, rc, *args):
        log.info("MQTT connected to %s:%s", self.host, self.port)
        self._online = None            # force a status publish
        self._discovery_needed = True  # (re)announce entities to Home Assistant
        if self.ha_discovery:
            # Home Assistant publishes "online" here when it (re)starts
            client.subscribe(self.discovery_prefix + "/status", qos=1)
            if self._legacy_filter and not self._legacy_checked:
                client.subscribe(self._legacy_filter, qos=1)
                self._legacy_sub_at = time.time()

    def _on_message(self, client, userdata, msg):
        from .homeassistant import is_legacy_topic, MIGRATE_PAYLOAD
        if msg.topic == self.discovery_prefix + "/status" and msg.payload.strip() == b"online":
            log.info("Home Assistant came online; re-sending discovery")
            self._discovery_needed = True
        elif self._serial and is_legacy_topic(msg.topic, self._serial, self.discovery_prefix):
            body = msg.payload.decode(errors="replace").strip()
            if body and body != MIGRATE_PAYLOAD:
                self._legacy_topics.add(msg.topic)
            else:
                self._legacy_topics.discard(msg.topic)

    def start(self):
        self.client.connect_async(self.host, self.port, keepalive=60)
        self.client.loop_start()

    _serial = None

    def send_discovery(self, serial):
        from .homeassistant import device_discovery
        topic, payload = device_discovery(serial, self.state_topic, self.status_topic,
                                          self.discovery_prefix, self.device_name,
                                          self.entity_prefix)
        self.client.publish(topic, json.dumps(payload, ensure_ascii=False), qos=1, retain=True)
        log.info("published Home Assistant device discovery (%d entities) to %s",
                 len(payload["cmps"]), topic)

    def _discovery_step(self, serial):
        """Send discovery when due. Returns True once it has been sent.

        The first time, it looks for retained per-entity topics left by version
        1.1.0 and migrates them to device discovery using Home Assistant's
        procedure: migrate_discovery on the old topics, publish the device
        config, then clear the old topics. Entity history and settings are kept.
        """
        from .homeassistant import legacy_topic_filter, MIGRATE_PAYLOAD
        if not self._legacy_checked:
            if self._legacy_sub_at is None:
                self._serial = serial
                self._legacy_filter = legacy_topic_filter(serial, self.discovery_prefix)
                self.client.subscribe(self._legacy_filter, qos=1)
                self._legacy_sub_at = time.time()
                return False  # give retained messages a moment to arrive
            if time.time() - self._legacy_sub_at < 2:
                return False
            old = sorted(self._legacy_topics)
            if old:
                log.info("migrating %d per-entity discovery topics to device discovery", len(old))
                for t in old:
                    self.client.publish(t, MIGRATE_PAYLOAD, qos=1, retain=True)
            self.send_discovery(serial)
            for t in old:
                self.client.publish(t, "", qos=1, retain=True)
            self.client.unsubscribe(self._legacy_filter)
            self._legacy_checked = True
            return True
        self.send_discovery(serial)
        return True

    def publish(self, st):
        if self.ha_discovery and self._discovery_needed and st.serial and self.client.is_connected():
            if self._discovery_step(st.serial):
                self._discovery_needed = False
                self._online = None  # status after discovery, so entities start available
        online = "online" if st.connected else "offline"
        if online != self._online:
            self.client.publish(self.status_topic, online, qos=1, retain=True)
            self._online = online
        if not st.connected:
            return  # don't republish stale values
        payload = {"dateTime": int(st.last_good), "serial": st.serial}
        payload.update(st.readings)
        self.client.publish(self.state_topic, json.dumps(payload),
                            qos=self.qos, retain=self.retain)
        if self.per_field:
            for k, v in st.readings.items():
                self.client.publish("%s/%s" % (self.prefix, k),
                                    v if isinstance(v, str) else json.dumps(v),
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
