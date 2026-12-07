import pytest

SERIAL = "2207123456"

# Raw register values for a plausible sunny afternoon:
# 2.3 kW PV, exporting 350 W, battery charging at 1.3 kW, 76 % SOC.
SAMPLE = {
    59: 2,            # running state: Normal
    70: 52, 71: 18,   # battery charge / discharge today (0.1 kWh)
    76: 41, 77: 35,   # grid import / export today
    79: 5001,         # 50.01 Hz
    84: 96,           # load today
    90: 1350, 91: 1400,  # DC / AC temperature
    108: 123,         # PV today
    109: 3801, 110: 42, 111: 0, 112: 0,
    150: 2412,        # grid voltage
    167: 65536 - 1200,  # grid LD power (signed)
    169: 65536 - 350,   # grid power: exporting
    172: 65536 - 340,   # CT power
    175: 1200,
    178: 900,         # essential load
    182: 1215,        # battery 21.5 C
    183: 5230,        # 52.30 V
    184: 76,          # SOC
    186: 1500, 187: 800,
    190: 65536 - 1300,  # battery charging
    191: 65536 - 2500,  # -25.00 A
    244: 2,           # zero export to CT
    194: 1,           # grid connected
    # lifetime totals, 32-bit low word first, 0.1 kWh
    96: 4614, 97: 15,     # PV 98765.4
    78: 54919, 80: 18,    # grid import 123456.7
    81: 5678, 82: 0,      # grid export 567.8
    72: 34567, 73: 0,     # battery charge 3456.7
    74: 23456, 75: 0,     # battery discharge 2345.6
    85: 33920, 86: 30,    # load 200000.0
}


def full_registers():
    regs = {a: 0 for a in range(0, 260)}
    for i in range(5):
        regs[3 + i] = (ord(SERIAL[2 * i]) << 8) | ord(SERIAL[2 * i + 1])
    regs.update(SAMPLE)
    return regs


class FakeInverter:
    """Stands in for sunsynk_modbus.inverter.Inverter."""

    port = "/dev/fake"
    modbus_id = 1

    def __init__(self):
        self.regs = full_registers()
        self.fail = False
        self.closed = 0

    def read_serial_number(self):
        if self.fail:
            raise IOError("no response")
        from sunsynk_modbus.registers import decode_serial
        return decode_serial(self.regs)

    def read(self):
        if self.fail:
            raise IOError("no response")
        from sunsynk_modbus.registers import decode
        return decode(self.regs)

    def close(self):
        self.closed += 1


@pytest.fixture
def regs():
    return full_registers()


@pytest.fixture
def fake_inverter():
    return FakeInverter()
