"""后台自动采集引擎，按点位采集间隔轮询 OPC DA 电表实时值."""
import threading
import time
from datetime import datetime, timezone, timedelta

from database import SessionLocal
from models.hierarchy import Meter, Point, PointHistory


def _modbus_reg_type(addr: int) -> str:
  """推断 Modbus 寄存器类型：coil/discrete/input/holding."""
  if 1 <= addr <= 9999 or 1 <= addr <= 65535 and addr < 10000:
    return "coil"
  if 10001 <= addr <= 19999 or 100001 <= addr <= 165535:
    return "discrete"
  if 30001 <= addr <= 39999 or 300001 <= addr <= 365535:
    return "input"
  return "holding"


def _modbus_offset(addr: int) -> int:
  """Modbus 编号 → 协议偏移地址（0-based）."""
  if addr >= 400001:
    return addr - 400001
  if addr >= 300001:
    return addr - 300001
  if addr >= 100001:
    return addr - 100001
  if addr >= 40001:
    return addr - 40001
  if addr >= 30001:
    return addr - 30001
  if addr >= 10001:
    return addr - 10001
  return addr - 1


def _is_due(point, now) -> bool:
  """点位是否该被采集：新点位、上次异常、或采集间隔已过."""
  if point.last_read_at is None:
    return True
  if point.last_quality != "Good" or point.fail_count > 0:
    return True
  last = point.last_read_at
  if last.tzinfo is None:
    last = last.replace(tzinfo=timezone(timedelta(hours=8)))
  return (now - last).total_seconds() >= (point.collect_interval or 15)


def _mark_success(p, val, now, db):
  """标记点位读取成功."""
  final_val = val * (p.data_multiplier or 1.0)
  p.last_value = final_val
  p.last_quality = "Good"
  p.last_read_at = now
  p.fail_count = 0
  db.add(PointHistory(point_id=p.id, value=final_val, quality="Good", read_at=now))


def _mark_failure(p, quality_label, now):
  """标记点位读取失败，连续 3 次才改质量."""
  p.fail_count += 1
  if p.fail_count >= 3:
    p.last_quality = quality_label
    p.last_read_at = now


class CollectorEngine:
  """后台采集引擎，独立线程运行，文件锁防 --reload 多实例."""

  def __init__(self, scan_interval: int = 5):
    self._scan_interval = scan_interval
    self._thread: threading.Thread | None = None
    self._running = False

  def start(self):
    """启动后台采集线程（文件锁防多实例）."""
    import os
    self._lock_file = os.path.join(os.path.dirname(__file__), "..", "collector.lock")
    if os.path.exists(self._lock_file):
      try:
        with open(self._lock_file) as f:
          old_pid = int(f.read().strip())
        # 检查旧进程是否还活着
        os.kill(old_pid, 0)
        print(f"[collector] locked by pid={old_pid}, skip")
        return
      except (OSError, ValueError):
        os.remove(self._lock_file)
    with open(self._lock_file, "w") as f:
      f.write(str(os.getpid()))
    self._running = True
    self._thread = threading.Thread(target=self._loop, daemon=True, name="opc-collector")
    self._thread.start()
    print(f"[collector] started pid={os.getpid()}, interval={self._scan_interval}s")

  def stop(self):
    """停止后台采集线程，清理锁文件."""
    import os
    print("[collector] stopping...")
    self._running = False
    if self._thread:
      self._thread.join(timeout=10)
    if hasattr(self, "_lock_file") and os.path.exists(self._lock_file):
      os.remove(self._lock_file)

  def _loop(self):
    """主循环：每 scan_interval 秒扫描一次."""
    while self._running:
      try:
        self._collect_all()
      except Exception as e:
        print(f"[collector] cycle error: {e}")
      # 分小段 sleep 以便快速响应 stop
      for _ in range(self._scan_interval):
        if not self._running:
          break
        time.sleep(1)

  def _collect_all(self):
    """轮询所有启用的 OPC DA 电表，读取点位实时值."""
    from api.opc import _call_opc_bridge

    db = SessionLocal()
    try:
      now = datetime.now(timezone(timedelta(hours=8)))

      meters = (
        db.query(Meter)
        .filter(Meter.protocol == "opc_da")
        .all()
      )

      for meter in meters:
        conn = meter.connection_config or {}
        prog_id = conn.get("prog_id")
        channel_name = conn.get("channel_name", "")
        device_name = conn.get("device_name", "")
        if not prog_id or not channel_name or not device_name:
          continue

        # 取该电表下所有启用的 OPC 点位
        opc_points = (
          db.query(Point)
          .filter(
            Point.meter_id == meter.id,
            Point.enabled.is_(True),
            Point.tag_name.isnot(None),
            Point.tag_name != "",
          )
          .all()
        )
        if not opc_points:
          continue

        # 按点位各自采集间隔筛选到期点位
        due_points = [p for p in opc_points if _is_due(p, now)]

        if not due_points:
          continue

        # 构造 OPC ItemID 列表
        tag_item_ids = []
        point_by_item_id = {}
        point_item_id_map: dict[int, str] = {}
        for p in due_points:
          # tag_group 含 "." 时表示完整设备路径（如 "Boil.1"），替代电表配置
          if p.tag_group and "." in (p.tag_group or ""):
            item_id = f"{p.tag_group}.{p.tag_name}"
          else:
            parts = [channel_name, device_name]
            if p.tag_group:
              parts.append(p.tag_group)
            parts.append(p.tag_name)
            item_id = ".".join(parts)
          tag_item_ids.append(item_id)
          point_by_item_id[item_id] = p
          point_item_id_map[id(p)] = item_id

        tags_str = ",".join(tag_item_ids)
        try:
          result = _call_opc_bridge("read", prog_id, tags=tags_str)
        except Exception:
          for p in opc_points:
            _mark_failure(p, "No Response", now)
          db.commit()
          continue

        if result.get("code") != 0:
          for p in opc_points:
            _mark_failure(p, "Bad", now)
          db.commit()
          continue

        # 建立 bridge 返回结果的查找表（按 tag / ItemID）
        returned_by_tag: dict[str, dict] = {}
        values = result.get("data", {}).get("values")
        if values:
          for entry in values:
            returned_by_tag[entry.get("tag", "")] = entry

        updated = False

        # 以点位为驱动遍历，确保每个点位都有处理（包括未匹配到的）
        for p in due_points:
          item_id = point_item_id_map.get(id(p))
          entry = returned_by_tag.get(item_id) if item_id else None

          if entry is None:
            _mark_failure(p, "Not Found", now)
            updated = True
            continue

          quality = entry.get("quality", "Bad")
          raw_value = entry.get("value")
          if quality == "Good" and raw_value is not None:
            try:
              val = float(raw_value)
              _mark_success(p, val, now, db)
              updated = True
            except (ValueError, TypeError):
              _mark_failure(p, "Bad", now)
              updated = True
          else:
            _mark_failure(p, quality, now)
            updated = True

        if updated:
          db.commit()

      # --- Modbus TCP 采集 ---
      modbus_meters = (
        db.query(Meter)
        .filter(Meter.protocol == "modbus_tcp")
        .all()
      )

      for meter in modbus_meters:
        conn = meter.connection_config or {}
        ip = conn.get("connect_ip")
        if not ip:
          continue
        port = conn.get("connect_port", 502)
        slave = conn.get("slave_id", 1)

        modbus_points = (
          db.query(Point)
          .filter(
            Point.meter_id == meter.id,
            Point.enabled.is_(True),
            Point.register_address.isnot(None),
          )
          .all()
        )
        if not modbus_points:
          continue

        # 按采集间隔筛选到期点位
        due_mb = [p for p in modbus_points if _is_due(p, now)]

        if not due_mb:
          continue

        # 连接 Modbus TCP，逐个读寄存器
        try:
          from pymodbus.client import ModbusTcpClient
          client = ModbusTcpClient(ip, port=port)
          if not client.connect():
            for p in modbus_points:
              _mark_failure(p, "Not Found", now)
            db.commit()
            continue
        except Exception:
          for p in modbus_points:
            _mark_failure(p, "Bad", now)
          db.commit()
          continue

        # 按寄存器类型分组（线圈/离散/输入/保持 各自独立批量读）
        reg_groups: dict[str, list] = {}
        for p in due_mb:
          reg_groups.setdefault(_modbus_reg_type(p.register_address), []).append(p)

        import struct as _struct
        updated_mb = False
        for reg_type, group_pts in reg_groups.items():
          p_by_addr = {}
          for p in group_pts:
            addr = _modbus_offset(p.register_address)
            p_by_addr[addr] = p
          addrs = sorted(p_by_addr.keys())
          min_addr = addrs[0]
          count = addrs[-1] - min_addr + 1

          try:
            if reg_type == "coil":
              rr = client.read_coils(address=min_addr, count=count, device_id=slave)
            elif reg_type == "discrete":
              rr = client.read_discrete_inputs(address=min_addr, count=count, device_id=slave)
            elif reg_type == "input":
              rr = client.read_input_registers(address=min_addr, count=count, device_id=slave)
            else:
              rr = client.read_holding_registers(address=min_addr, count=count, device_id=slave)

            if rr.isError():
              for p in group_pts:
                _mark_failure(p, "No Response", now)
              continue

            for p in group_pts:
              addr = _modbus_offset(p.register_address)
              idx = addr - min_addr
              bits = rr.bits if reg_type in ("coil", "discrete") else rr.registers
              raw = int(bits[idx]) if isinstance(bits[idx], bool) else bits[idx]

              dt = p.data_type or "int16"
              bo = p.byte_order or "big_endian"
              try:
                if dt in ("int16", "uint16"):
                  val = float(raw)
                  if dt == "int16" and raw >= 0x8000: val = float(raw - 65536)
                elif dt in ("int32", "uint32", "float32"):
                  if idx + 1 < count:
                    regs = [bits[idx], bits[idx+1]]
                    if bo == "big_endian": combined = (regs[0] << 16) | regs[1]
                    elif bo == "little_endian": combined = (regs[1] << 16) | regs[0]
                    elif bo == "middle_endian":
                      b = [int(regs[0]), int(regs[1])]
                      combined = ((b[0] & 0xFF) << 24) | ((b[1] & 0xFF) << 16) | ((b[0] >> 8) << 8) | (b[1] >> 8)
                    else: combined = (regs[0] << 16) | regs[1]
                    if dt == "float32": val = _struct.unpack('!f', _struct.pack('!I', combined))[0]
                    elif dt == "int32" and combined >= 0x80000000: val = float(combined - 0x100000000)
                    else: val = float(combined)
                  else:
                    _mark_failure(p, "Bad", now)
                    continue
                else:
                  _mark_failure(p, "Bad", now)
                  continue

                _mark_success(p, val, now, db)
                updated_mb = True
              except Exception:
                _mark_failure(p, "Bad", now)
          except Exception:
            for p in group_pts:
              _mark_failure(p, "Bad", now)
        if updated_mb:
          db.commit()
        client.close()

      # --- S7 PLC 采集 ---
      s7_meters = (
        db.query(Meter)
        .filter(Meter.protocol == "s7")
        .all()
      )

      for meter in s7_meters:
        conn = meter.connection_config or {}
        ip = conn.get("ip")
        if not ip:
          continue
        rack = conn.get("rack", 0)
        slot = conn.get("slot", 1)

        s7_points = (
          db.query(Point)
          .filter(
            Point.meter_id == meter.id,
            Point.enabled.is_(True),
            Point.db_number.isnot(None),
            Point.byte_offset.isnot(None),
          )
          .all()
        )
        if not s7_points:
          continue

        # 按采集间隔筛选到期点位
        due_s7 = [p for p in s7_points if _is_due(p, now)]
        if not due_s7:
          continue

        # 逐 DB 批量读
        db_points: dict[int, list] = {}
        for p in due_s7:
          db_points.setdefault(p.db_number, []).append(p)

        try:
          import snap7
          client = snap7.client.Client()
          client.connect(ip, rack, slot)
        except Exception:
          for p in s7_points:
            _mark_failure(p, "Not Found", now)
          db.commit()
          continue

        try:
          updated_s7 = False
          for db_num, db_pts in db_points.items():
            offsets = [p.byte_offset for p in db_pts]
            min_off = min(offsets)
            max_off = max(offsets)
            # 根据最大数据类型确定长度
            max_size = 2  # default int16/uint16
            for p in db_pts:
              dt = p.data_type or "int16"
              if dt in ("int32", "uint32", "float32"):
                max_size = max(max_size, 4)
            length = max_off - min_off + max_size
            data = client.db_read(db_num, min_off, length)

            for p in db_pts:
              idx = p.byte_offset - min_off
              dt = p.data_type or "int16"
              bo = p.byte_order or "big_endian"
              try:
                if dt in ("int16", "uint16"):
                  raw = int.from_bytes(data[idx:idx + 2], 'big' if bo == 'big_endian' else 'little')
                  if dt == "int16" and raw >= 0x8000:
                    raw -= 65536
                  val = float(raw)
                elif dt in ("int32", "uint32", "float32"):
                  if bo == "big_endian":
                    combined = int.from_bytes(data[idx:idx + 4], 'big')
                  elif bo == "little_endian":
                    combined = int.from_bytes(data[idx:idx + 4], 'little')
                  elif bo == "middle_endian":
                    b = data[idx:idx + 4]
                    combined = (b[0] << 24) | (b[1] << 16) | (b[2] << 8) | b[3]
                  else:
                    combined = int.from_bytes(data[idx:idx + 4], 'big')
                  if dt == "float32":
                    import struct
                    val = struct.unpack('!f', struct.pack('!I', combined))[0]
                  elif dt == "int32" and combined >= 0x80000000:
                    val = float(combined - 0x100000000)
                  else:
                    val = float(combined)
                else:
                  raise Exception(f"unsupported: {dt}")

                _mark_success(p, val, now, db)
                updated_s7 = True
              except Exception:
                _mark_failure(p, "Bad", now)

          if updated_s7:
            db.commit()
        finally:
          client.disconnect()
          client.destroy()

    finally:
      db.close()


# 全局采集引擎单例
collector = CollectorEngine(scan_interval=15)
