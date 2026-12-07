import json
import time

import pytest

from sunsynk_modbus import config
from sunsynk_modbus.outputs import JsonFileOutput, solar_assistant_document, flat_document
from sunsynk_modbus.poller import Poller

# Keys the DivumWX skin (and other Solar Assistant consumers) read
SKIN_TOPICS = [
    "inverter_1/pv_power", "total/pv_energy", "total/grid_energy_out",
    "total/battery_state_of_charge", "total/battery_power", "total/battery_energy_in",
    "total/battery_energy_out", "inverter_1/grid_power", "total/grid_energy_in",
    "inverter_1/load_power",
]


def test_solar_assistant_file(tmp_path, fake_inverter):
    path = tmp_path / "web" / "jsondata" / "solar_data.json"
    p = Poller(fake_inverter, [JsonFileOutput(str(path))], poll_interval=1, stale_after=60)
    p.poll_once()
    doc = json.loads(path.read_text())
    assert doc["connected"] is True
    assert doc["serial"] == "2207123456"
    for t in SKIN_TOPICS:
        assert "solar_assistant/%s/state" % t in doc["data"], t
    v = lambda t: doc["data"]["solar_assistant/%s/state" % t]["value"]
    assert v("inverter_1/pv_power") == 2300
    assert v("total/battery_state_of_charge") == 76
    assert v("inverter_1/work_mode") == "Zero export to CT"
    assert doc["unique_topics"] == len(doc["data"])
    # no temp files left behind
    assert [f.name for f in path.parent.iterdir()] == ["solar_data.json"]


def test_flat_file(tmp_path, fake_inverter):
    path = tmp_path / "flat.json"
    p = Poller(fake_inverter, [JsonFileOutput(str(path), "flat")])
    p.poll_once()
    doc = json.loads(path.read_text())
    assert doc["data"]["pv_power"] == 2300
    assert doc["units"]["pv_power"] == "W"
    assert isinstance(doc["dateTime"], int)


def test_bad_format():
    with pytest.raises(ValueError):
        JsonFileOutput("x.json", "nope")


def test_stale_and_recovery(tmp_path, fake_inverter):
    path = tmp_path / "s.json"
    p = Poller(fake_inverter, [JsonFileOutput(str(path))], stale_after=0.2)
    p.poll_once()
    assert json.loads(path.read_text())["connected"] is True

    fake_inverter.fail = True
    time.sleep(0.3)
    for _ in range(3):
        p.poll_once()
    doc = json.loads(path.read_text())
    assert doc["connected"] is False
    assert doc["data"]["solar_assistant/inverter_1/pv_power/state"]["value"] == 2300  # last good kept
    assert fake_inverter.closed >= 1          # serial port reopened after repeated failures
    assert p.reads_total == 4 and p.reads_ok == 1

    fake_inverter.fail = False
    p.poll_once()
    assert json.loads(path.read_text())["connected"] is True


def test_no_data_yet(fake_inverter):
    fake_inverter.fail = True
    p = Poller(fake_inverter, [])
    st = p.poll_once()
    assert st.connected is False
    doc = solar_assistant_document(st)
    assert doc["last_updated"] is None and doc["data"] == {}
    assert flat_document(st)["data"] == {}


def test_output_failure_does_not_stop_polling(fake_inverter):
    class Broken:
        name = "broken"

        def publish(self, st):
            raise RuntimeError("boom")

    p = Poller(fake_inverter, [Broken()])
    assert p.poll_once().connected is True


def test_config_defaults_and_file(tmp_path, monkeypatch):
    assert config.load()["inverter"]["port"] == "/dev/ttyUSB0"
    f = tmp_path / "c.toml"
    f.write_text('[inverter]\nport = "/dev/ttyUSB1"\n[mqtt]\nenabled = true\n')
    monkeypatch.setenv("SUNSYNK_MQTT_PASSWORD", "secret")
    c = config.load(str(f))
    assert c["inverter"]["port"] == "/dev/ttyUSB1"
    assert c["inverter"]["modbus_id"] == 1          # default kept
    assert c["mqtt"]["enabled"] is True
    assert c["mqtt"]["password"] == "secret"


def test_config_rejects_unknown_section(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text("[invertor]\nport = 'x'\n")
    with pytest.raises(ValueError):
        config.load(str(f))


def test_solar_assistant_semantics(tmp_path, fake_inverter):
    # What Solar Assistant actually published on Sunsynk, which DivumWX relies on:
    # load_power = grid-side circuit, load_power_non-essential = TOTAL,
    # battery + charging. Sample: essential 900, grid-side 10, battery charging 1300 W.
    path = tmp_path / "sa.json"
    Poller(fake_inverter, [JsonFileOutput(str(path))]).poll_once()
    d = json.loads(path.read_text())["data"]
    v = lambda t: d["solar_assistant/%s/state" % t]["value"]
    assert v("inverter_1/load_power_essential") == 900
    assert v("inverter_1/load_power") == 10
    assert v("inverter_1/load_power_non-essential") == 910
    assert v("total/battery_power") == 1300
    assert v("inverter_1/battery_current") == 25.0


def test_flat_keeps_inverter_convention(tmp_path, fake_inverter):
    path = tmp_path / "flat.json"
    Poller(fake_inverter, [JsonFileOutput(str(path), "flat")]).poll_once()
    d = json.loads(path.read_text())["data"]
    assert d["battery_power"] == -1300 and d["load_power"] == 910
