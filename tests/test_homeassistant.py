from sunsynk_modbus.homeassistant import (device_discovery, components, SENSORS, BINARY_SENSORS,
                                         legacy_topic_filter, is_legacy_topic)
from sunsynk_modbus.registers import decode

SERIAL = "2207123456"


def disc(**kw):
    return device_discovery(SERIAL, "sunsynk/state", "sunsynk/status", **kw)


def test_every_component_maps_to_a_real_reading(regs):
    readings = decode(regs)
    for field in list(SENSORS) + list(BINARY_SENSORS):
        assert field in readings, field


def test_device_topic_and_root():
    topic, p = disc()
    assert topic == "homeassistant/device/sunsynk_2207123456/config"
    # required by Home Assistant device discovery
    assert set(p) >= {"dev", "o", "cmps"}
    assert p["dev"]["identifiers"] == ["sunsynk_2207123456"]
    assert p["dev"]["serial_number"] == SERIAL
    assert p["o"]["name"] == "sunsynk-modbus" and "support_url" in p["o"]
    # shared by every component
    assert p["state_topic"] == "sunsynk/state"
    assert p["availability"] == [{"topic": "sunsynk/status", "payload_available": "online",
                                  "payload_not_available": "offline"}]


def test_components_complete_and_unique():
    _, p = disc()
    cmps = p["cmps"]
    assert len(cmps) == len(SENSORS) + len(BINARY_SENSORS)
    for cid, c in cmps.items():
        assert c["p"] in ("sensor", "binary_sensor")
        assert c["unique_id"]
        assert "device" not in c and "state_topic" not in c   # inherited from the root
        assert "object_id" not in c                              # deprecated
    ids = [c["unique_id"] for c in cmps.values()]
    ents = [c["default_entity_id"] for c in cmps.values()]
    assert len(set(ids)) == len(ids) and len(set(ents)) == len(ents)


def test_sensor_component():
    c = disc()[1]["cmps"]["pv_power"]
    assert c == {
        "p": "sensor", "name": "PV power",
        "unique_id": "sunsynk_2207123456_pv_power",
        "default_entity_id": "sensor.sunsynk_pv_power",
        "value_template": "{{ value_json.pv_power }}",
        "device_class": "power", "state_class": "measurement",
        "unit_of_measurement": "W", "suggested_display_precision": 0,
        "icon": "mdi:solar-power",
    }


def test_unique_ids_unchanged_from_1_1_0():
    # Migration relies on the unique_id matching the old per-entity config
    c = components(SERIAL)
    assert c["battery_soc"]["unique_id"] == "sunsynk_2207123456_battery_soc"
    assert c["grid_connected"]["unique_id"] == "sunsynk_2207123456_grid_connected"


def test_energy_dashboard_ready():
    cmps = disc()[1]["cmps"]
    for f in ("pv_energy_total", "grid_import_total", "grid_export_total",
              "battery_charge_total", "battery_discharge_total"):
        assert cmps[f]["device_class"] == "energy"
        assert cmps[f]["state_class"] == "total_increasing"
        assert cmps[f]["unit_of_measurement"] == "kWh"


def test_binary_sensor_component():
    c = disc()[1]["cmps"]["grid_connected"]
    assert c["p"] == "binary_sensor" and c["device_class"] == "connectivity"
    assert c["value_template"] == "{{ 'ON' if value_json.grid_connected else 'OFF' }}"
    assert c["default_entity_id"] == "binary_sensor.sunsynk_grid_connected"


def test_text_sensors_have_no_unit_or_state_class():
    c = disc()[1]["cmps"]["work_mode"]
    assert "unit_of_measurement" not in c and "state_class" not in c


def test_options():
    topic, p = disc(discovery_prefix="ha", device_name="Garage Inverter",
                    entity_prefix="garage", fields=["pv_power", "problem"])
    assert topic == "ha/device/sunsynk_2207123456/config"
    assert list(p["cmps"]) == ["pv_power", "problem"]
    assert p["dev"]["name"] == "Garage Inverter"
    assert p["cmps"]["pv_power"]["default_entity_id"] == "sensor.garage_pv_power"


def test_legacy_topics():
    assert legacy_topic_filter(SERIAL) == "homeassistant/+/sunsynk_2207123456/+/config"
    assert is_legacy_topic("homeassistant/sensor/sunsynk_2207123456/pv_power/config", SERIAL)
    assert is_legacy_topic("homeassistant/binary_sensor/sunsynk_2207123456/problem/config", SERIAL)
    assert not is_legacy_topic("homeassistant/device/sunsynk_2207123456/config", SERIAL)
    assert not is_legacy_topic("homeassistant/sensor/sunsynk_999/pv_power/config", SERIAL)
    assert not is_legacy_topic("homeassistant/light/sunsynk_2207123456/x/config", SERIAL)
