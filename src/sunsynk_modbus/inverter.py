"""Modbus RTU transport for the inverter."""
import time

from pymodbus.client import ModbusSerialClient

from .registers import REGISTER_BLOCKS, decode, decode_serial


class InverterError(IOError):
    pass


class Inverter:
    """A Sunsynk / Deye inverter on an RS485 serial port."""

    def __init__(self, port="/dev/ttyUSB0", modbus_id=1, baudrate=9600, timeout=3.0):
        self.port = port
        self.modbus_id = int(modbus_id)
        self.client = ModbusSerialClient(port=port, baudrate=int(baudrate), parity="N",
                                         stopbits=1, bytesize=8, timeout=float(timeout))

    @property
    def connected(self):
        return self.client.connected

    def connect(self):
        if not self.client.connected and not self.client.connect():
            raise InverterError("cannot open %s" % self.port)

    def close(self):
        self.client.close()

    def read_registers(self, start, count):
        """Read holding registers, coping with pymodbus 3.x keyword changes."""
        for kw in ("device_id", "slave", "unit"):
            try:
                rr = self.client.read_holding_registers(address=start, count=count,
                                                        **{kw: self.modbus_id})
                break
            except TypeError:
                continue
        else:
            raise RuntimeError("unsupported pymodbus version")
        if rr.isError():
            raise InverterError("Modbus error reading %d-%d: %s" % (start, start + count - 1, rr))
        return {start + i: v for i, v in enumerate(rr.registers)}

    def read_serial_number(self):
        self.connect()
        return decode_serial(self.read_registers(0, 10))

    def read_raw(self):
        self.connect()
        regs = {}
        for start, count in REGISTER_BLOCKS:
            regs.update(self.read_registers(start, count))
            time.sleep(0.1)
        return regs

    def read(self):
        """Read and decode all readings."""
        return decode(self.read_raw())
