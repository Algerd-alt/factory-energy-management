"""采集点位默认模板定义，按通信协议区分."""

MEASURE_TYPE_UNITS: dict[str, str] = {
    "voltage": "V",
    "current": "A",
    "power": "kW",
    "energy": "kWh",
    "factor": "",
    "frequency": "Hz",
}

VALID_MEASURE_TYPES: set[str] = {"voltage", "current", "power", "energy", "factor", "frequency"}

MODBUS_DEFAULT_POINTS: list[dict] = [
    {
        "name": "正向有功总电能",
        "measure_type": "energy",
        "unit": "kWh",
        "register_address": 40001,
        "data_type": "uint32",
        "byte_order": "big_endian",
        "data_multiplier": 0.01,
    },
    {
        "name": "尖峰有功总电能",
        "measure_type": "energy",
        "unit": "kWh",
        "register_address": 40003,
        "data_type": "uint32",
        "byte_order": "big_endian",
        "data_multiplier": 0.01,
    },
    {
        "name": "峰时有功总电能",
        "measure_type": "energy",
        "unit": "kWh",
        "register_address": 40005,
        "data_type": "uint32",
        "byte_order": "big_endian",
        "data_multiplier": 0.01,
    },
    {
        "name": "平段有功总电能",
        "measure_type": "energy",
        "unit": "kWh",
        "register_address": 40007,
        "data_type": "uint32",
        "byte_order": "big_endian",
        "data_multiplier": 0.01,
    },
    {
        "name": "谷时有功总电能",
        "measure_type": "energy",
        "unit": "kWh",
        "register_address": 40009,
        "data_type": "uint32",
        "byte_order": "big_endian",
        "data_multiplier": 0.01,
    },
    {
        "name": "A相电压",
        "measure_type": "voltage",
        "unit": "V",
        "register_address": 40011,
        "data_type": "uint16",
        "byte_order": "big_endian",
        "data_multiplier": 0.1,
    },
    {
        "name": "B相电压",
        "measure_type": "voltage",
        "unit": "V",
        "register_address": 40012,
        "data_type": "uint16",
        "byte_order": "big_endian",
        "data_multiplier": 0.1,
    },
    {
        "name": "C相电压",
        "measure_type": "voltage",
        "unit": "V",
        "register_address": 40013,
        "data_type": "uint16",
        "byte_order": "big_endian",
        "data_multiplier": 0.1,
    },
    {
        "name": "A相电流",
        "measure_type": "current",
        "unit": "A",
        "register_address": 40014,
        "data_type": "uint32",
        "byte_order": "big_endian",
        "data_multiplier": 0.001,
    },
    {
        "name": "瞬时有功功率",
        "measure_type": "power",
        "unit": "kW",
        "register_address": 40016,
        "data_type": "int32",
        "byte_order": "big_endian",
        "data_multiplier": 0.001,
    },
    {
        "name": "总功率因数",
        "measure_type": "factor",
        "unit": "",
        "register_address": 40018,
        "data_type": "int16",
        "byte_order": "big_endian",
        "data_multiplier": 0.001,
    },
]

OPC_DA_DEFAULT_POINTS: list[dict] = [
    {"name": "A相电压", "measure_type": "voltage", "unit": "V", "tag_name": "Voltage_A"},
    {"name": "B相电压", "measure_type": "voltage", "unit": "V", "tag_name": "Voltage_B"},
    {"name": "C相电压", "measure_type": "voltage", "unit": "V", "tag_name": "Voltage_C"},
    {"name": "A相电流", "measure_type": "current", "unit": "A", "tag_name": "Current_A"},
    {"name": "B相电流", "measure_type": "current", "unit": "A", "tag_name": "Current_B"},
    {"name": "C相电流", "measure_type": "current", "unit": "A", "tag_name": "Current_C"},
    {"name": "有功功率", "measure_type": "power", "unit": "kW", "tag_name": "Active_Power_Total"},
    {"name": "无功功率", "measure_type": "power", "unit": "kW", "tag_name": "Reactive_Power_Total"},
    {"name": "功率因数", "measure_type": "factor", "unit": "", "tag_name": "Power_Factor"},
    {"name": "频率", "measure_type": "frequency", "unit": "Hz", "tag_name": "Frequency"},
    {"name": "正向有功总电能", "measure_type": "energy", "unit": "kWh", "tag_name": "Total_Energy"},
    {"name": "尖峰电能", "measure_type": "energy", "unit": "kWh", "tag_name": "Peak_Energy"},
    {"name": "平段电能", "measure_type": "energy", "unit": "kWh", "tag_name": "Flat_Energy"},
    {"name": "谷时电能", "measure_type": "energy", "unit": "kWh", "tag_name": "Valley_Energy"},
]


S7_DEFAULT_POINTS: list[dict] = [
  {"name": "正向有功总电能", "measure_type": "energy", "unit": "kWh", "db_number": 1, "byte_offset": 0, "data_type": "float32", "byte_order": "big_endian", "data_multiplier": 1.0},
  {"name": "A相电压", "measure_type": "voltage", "unit": "V", "db_number": 1, "byte_offset": 4, "data_type": "float32", "byte_order": "big_endian", "data_multiplier": 1.0},
  {"name": "B相电压", "measure_type": "voltage", "unit": "V", "db_number": 1, "byte_offset": 8, "data_type": "float32", "byte_order": "big_endian", "data_multiplier": 1.0},
  {"name": "C相电压", "measure_type": "voltage", "unit": "V", "db_number": 1, "byte_offset": 12, "data_type": "float32", "byte_order": "big_endian", "data_multiplier": 1.0},
  {"name": "A相电流", "measure_type": "current", "unit": "A", "db_number": 1, "byte_offset": 16, "data_type": "float32", "byte_order": "big_endian", "data_multiplier": 1.0},
  {"name": "B相电流", "measure_type": "current", "unit": "A", "db_number": 1, "byte_offset": 20, "data_type": "float32", "byte_order": "big_endian", "data_multiplier": 1.0},
  {"name": "C相电流", "measure_type": "current", "unit": "A", "db_number": 1, "byte_offset": 24, "data_type": "float32", "byte_order": "big_endian", "data_multiplier": 1.0},
  {"name": "有功功率", "measure_type": "power", "unit": "kW", "db_number": 1, "byte_offset": 28, "data_type": "float32", "byte_order": "big_endian", "data_multiplier": 1.0},
  {"name": "功率因数", "measure_type": "factor", "unit": "", "db_number": 1, "byte_offset": 32, "data_type": "float32", "byte_order": "big_endian", "data_multiplier": 1.0},
  {"name": "频率", "measure_type": "frequency", "unit": "Hz", "db_number": 1, "byte_offset": 36, "data_type": "float32", "byte_order": "big_endian", "data_multiplier": 1.0},
]


def get_templates(protocol: str) -> list[dict]:
  """根据协议返回默认点位模板列表."""
  if protocol == "modbus_tcp":
    return MODBUS_DEFAULT_POINTS
  elif protocol == "opc_da":
    return OPC_DA_DEFAULT_POINTS
  elif protocol == "s7":
    return S7_DEFAULT_POINTS
  else:
    raise ValueError(f"不支持的协议: {protocol}")
