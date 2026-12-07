"""Register map for single-phase Sunsynk / Deye hybrid inverters.

Holding registers, function code 3. Three-phase models use a different map.
See docs/registers.md for the full table and sources.
"""

# Blocks of registers read on every poll: (start, count)
REGISTER_BLOCKS = ((59, 61), (150, 50), (244, 1))

# Serial number: ASCII, two characters per register
SERIAL_REGISTERS = range(3, 8)

RUNNING_STATE = {0: "Standby", 1: "Self-test", 2: "Normal", 3: "Alarm", 4: "Fault"}
WORK_MODE = {0: "Selling first", 1: "Zero export to load", 2: "Zero export to CT"}

# Fields that are text or true/false rather than numbers
TEXT_FIELDS = ("device_mode", "work_mode")
BOOL_FIELDS = ("grid_connected", "problem")

# Lifetime energy counters: 32-bit, low word first, 0.1 kWh
TOTAL_REGISTERS = {
    "pv_energy_total":          (96, 97),
    "grid_import_total":        (78, 80),
    "grid_export_total":        (81, 82),
    "battery_charge_total":     (72, 73),
    "battery_discharge_total":  (74, 75),
    "load_energy_total":        (85, 86),
}

# Unit of every numeric field, for documentation, MQTT discovery and display
UNITS = {
    "pv1_power": "W", "pv2_power": "W", "pv_power": "W",
    "pv1_voltage": "V", "pv1_current": "A", "pv2_voltage": "V", "pv2_current": "A",
    "grid_power": "W", "grid_ct_power": "W", "grid_ld_power": "W",
    "grid_voltage": "V", "grid_frequency": "Hz", "inverter_power": "W",
    "load_power_essential": "W", "load_power_non_essential": "W", "load_power": "W",
    "battery_soc": "%", "battery_voltage": "V", "battery_current": "A", "battery_power": "W",
    "battery_temperature": "°C", "dc_temperature": "°C", "ac_temperature": "°C",
    "pv_energy_today": "kWh", "grid_import_today": "kWh", "grid_export_today": "kWh",
    "battery_charge_today": "kWh", "battery_discharge_today": "kWh", "load_energy_today": "kWh",
    "pv_energy_total": "kWh", "grid_import_total": "kWh", "grid_export_total": "kWh",
    "battery_charge_total": "kWh", "battery_discharge_total": "kWh", "load_energy_total": "kWh",
    "grid_import_power": "W", "grid_export_power": "W",
    "running_state": "", "work_mode_code": "",
}


def u32(r, lo, hi):
    """32-bit unsigned value from two registers, low word first."""
    return r[lo] + (r[hi] << 16)


def s16(v):
    """Unsigned 16-bit register value -> signed int."""
    return v - 65536 if v > 32767 else v


def temp(v):
    """Inverter temperature encoding: (raw - 1000) / 10 degC."""
    return round((v - 1000) / 10, 1)


def decode_serial(regs):
    chars = []
    for a in SERIAL_REGISTERS:
        chars += [chr(regs[a] >> 8), chr(regs[a] & 0xFF)]
    return "".join(c for c in chars if c.isprintable()).strip()


def decode(r):
    """Turn a {register: raw_value} dict into named readings.

    Units: W, V, A, Hz, degC, kWh, %.
    Signs: grid_power + import / - export; battery_power + discharge / - charge.
    """
    essential = s16(r[178])
    # Grid-side (non-essential) load, e.g. an EV charger wired before the inverter:
    # external CT total (172) minus the inverter's own grid-port power (169).
    non_essential = max(0, s16(r[172]) - s16(r[169]))
    grid = s16(r[169])
    d = {
        "pv1_power":                r[186],
        "pv2_power":                r[187],
        "pv_power":                 r[186] + r[187],
        "pv1_voltage":              r[109] / 10,
        "pv1_current":              r[110] / 10,
        "pv2_voltage":              r[111] / 10,
        "pv2_current":              r[112] / 10,
        "grid_power":               grid,
        "grid_import_power":        max(0, grid),
        "grid_export_power":        max(0, -grid),
        "grid_ct_power":            s16(r[172]),
        "grid_ld_power":            s16(r[167]),
        "grid_voltage":             r[150] / 10,
        "grid_frequency":           r[79] / 100,
        "inverter_power":           s16(r[175]),
        "load_power_essential":     essential,
        "load_power_non_essential": non_essential,
        "load_power":               essential + non_essential,
        "battery_soc":              r[184],
        "battery_voltage":          r[183] / 100,
        "battery_current":          s16(r[191]) / 100,
        "battery_power":            s16(r[190]),
        "battery_temperature":      temp(r[182]),
        "dc_temperature":           temp(r[90]),
        "ac_temperature":           temp(r[91]),
        "pv_energy_today":          r[108] / 10,
        "grid_import_today":        r[76] / 10,
        "grid_export_today":        r[77] / 10,
        "battery_charge_today":     r[70] / 10,
        "battery_discharge_today":  r[71] / 10,
        "load_energy_today":        r[84] / 10,
        "running_state":            r[59],
        "device_mode":              RUNNING_STATE.get(r[59], "Unknown (%d)" % r[59]),
        "work_mode_code":           r[244],
        "work_mode":                WORK_MODE.get(r[244], "Unknown (%d)" % r[244]),
        "grid_connected":           r[194] != 0,
        "problem":                  r[59] in (3, 4),   # Alarm or Fault
    }
    for name, (lo, hi) in TOTAL_REGISTERS.items():
        d[name] = round(u32(r, lo, hi) / 10, 1)
    return d
