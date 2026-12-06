from sunsynk_modbus.registers import decode, decode_serial, s16, temp, UNITS, TEXT_FIELDS
from conftest import SERIAL


def test_s16():
    assert s16(0) == 0
    assert s16(32767) == 32767
    assert s16(65535) == -1
    assert s16(65536 - 350) == -350


def test_temp():
    assert temp(1000) == 0.0
    assert temp(1215) == 21.5
    assert temp(950) == -5.0


def test_serial(regs):
    assert decode_serial(regs) == SERIAL


def test_decode_values(regs):
    d = decode(regs)
    assert d["pv_power"] == 2300
    assert d["pv1_voltage"] == 380.1
    assert d["grid_power"] == -350           # exporting is negative
    assert d["battery_power"] == -1300       # charging is negative
    assert d["battery_current"] == -25.0
    assert d["battery_soc"] == 76
    assert d["battery_voltage"] == 52.3
    assert d["grid_frequency"] == 50.01
    assert d["grid_voltage"] == 241.2
    assert d["battery_temperature"] == 21.5
    assert d["pv_energy_today"] == 12.3
    assert d["device_mode"] == "Normal"
    assert d["work_mode"] == "Zero export to CT"


def test_load_split(regs):
    d = decode(regs)
    # CT -340 minus inverter grid port -1200 = 860 W on the grid side
    assert d["load_power_essential"] == 900
    assert d["load_power_non_essential"] == 860
    assert d["load_power"] == 1760


def test_non_essential_never_negative(regs):
    regs[172] = 65536 - 2000
    regs[167] = 0
    assert decode(regs)["load_power_non_essential"] == 0


def test_unknown_codes(regs):
    regs[59] = 9
    regs[244] = 7
    d = decode(regs)
    assert d["device_mode"] == "Unknown (9)"
    assert d["work_mode"] == "Unknown (7)"


def test_every_numeric_field_has_a_unit(regs):
    for k, v in decode(regs).items():
        if k in TEXT_FIELDS:
            assert isinstance(v, str)
        else:
            assert k in UNITS, k
