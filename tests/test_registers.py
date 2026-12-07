from sunsynk_modbus.registers import decode, decode_serial, s16, temp, u32, UNITS, TEXT_FIELDS, BOOL_FIELDS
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
    # CT -340 minus inverter grid port -350 = 10 W on the grid side
    assert d["load_power_essential"] == 900
    assert d["load_power_non_essential"] == 10
    assert d["load_power"] == 910


def test_load_split_real_inverter(regs):
    # Values read from a real SUN-5K-SG01LP1 at night, EV charger idle:
    # inverter screen showed Load 307 W, Grid 347 W.
    regs.update({167: 59, 169: 349, 172: 349, 178: 309})
    d = decode(regs)
    assert d["load_power_non_essential"] == 0
    assert d["load_power"] == 309


def test_load_split_ev_charging(regs):
    # EV charger (grid side) drawing 7 kW: CT sees it, inverter port doesn't
    regs.update({169: 349, 172: 7349, 178: 309})
    d = decode(regs)
    assert d["load_power_non_essential"] == 7000
    assert d["load_power"] == 7309


def test_non_essential_never_negative(regs):
    regs[172] = 65536 - 2000
    regs[169] = 0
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
        elif k in BOOL_FIELDS:
            assert isinstance(v, bool)
        else:
            assert k in UNITS, k


def test_u32():
    assert u32({1: 5, 2: 0}, 1, 2) == 5
    assert u32({1: 54919, 2: 18}, 1, 2) == 1234567


def test_lifetime_totals(regs):
    d = decode(regs)
    assert d["pv_energy_total"] == 98765.4
    assert d["grid_import_total"] == 123456.7
    assert d["grid_export_total"] == 567.8
    assert d["battery_charge_total"] == 3456.7
    assert d["battery_discharge_total"] == 2345.6
    assert d["load_energy_total"] == 200000.0


def test_grid_split(regs):
    d = decode(regs)
    assert (d["grid_import_power"], d["grid_export_power"]) == (0, 350)
    regs[169] = 1200
    d = decode(regs)
    assert (d["grid_import_power"], d["grid_export_power"]) == (1200, 0)


def test_flags(regs):
    d = decode(regs)
    assert d["grid_connected"] is True and d["problem"] is False
    regs[194] = 0
    regs[59] = 4
    d = decode(regs)
    assert d["grid_connected"] is False and d["problem"] is True
