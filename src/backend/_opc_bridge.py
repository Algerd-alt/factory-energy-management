"""GE OPC 服务器拓扑和标签浏览 CLI 桥接脚本 (32-bit Python)."""
import argparse
import json
import sys

import pywintypes
import pythoncom
import win32com.client


def _safe_expand(browser):
  """Expand 在根级可能失败但不影响 Count/Item."""
  try:
    browser.Expand(1)
  except Exception:
    try:
      browser.Expand()
    except Exception:
      pass


def _browse_recursive(opc, path=""):
  """递归浏览 OPC 树（每层新建浏览器从根导航），返回 {name, branches: [...], leaf_count, sample_leaves}."""
  browser = opc.CreateBrowser()
  if path:
    try:
      browser.MoveToRoot()
    except Exception:
      pass
    parts = path.split(".")
    for p in parts:
      try:
        browser.MoveDown(p)
      except Exception:
        return {
          "name": path.split(".")[-1] if path else "",
          "branches": [],
          "leaf_count": 0,
          "sample_leaves": [],
        }

  node = {
    "name": path.split(".")[-1] if path else "",
    "branches": [],
    "leaf_count": 0,
    "sample_leaves": [],
  }

  branch_count = 0
  try:
    browser.ShowBranches()
    _safe_expand(browser)
    branch_count = browser.Count
  except Exception:
    pass

  for i in range(1, branch_count + 1):
    try:
      child_name = str(browser.Item(i))
    except Exception:
      continue

    child_path = f"{path}.{child_name}" if path else child_name
    child_node = _browse_recursive(opc, child_path)
    child_node["name"] = child_name
    node["branches"].append(child_node)

  # 获取当前层级的叶子（点位）
  try:
    browser.ShowLeafs()
    _safe_expand(browser)
    leaf_count = browser.Count
    node["leaf_count"] = leaf_count
    sample_count = min(leaf_count, 5)
    for k in range(1, sample_count + 1):
      try:
        node["sample_leaves"].append(str(browser.Item(k)))
      except Exception:
        pass
  except Exception:
    pass

  return node


def _collect_tag_paths(node, prefix=""):
  """从递归树中收集所有叶子路径: [(full_path, leaf_count), ...]."""
  paths = []
  current = f"{prefix}.{node['name']}" if prefix else node["name"]

  # 如果当前节点有叶子，收集叶子路径
  if node["leaf_count"] > 0:
    paths.append((current, node["leaf_count"], node.get("sample_leaves", [])))

  # 递归收集子分支的叶子路径
  for child in node.get("branches", []):
    paths.extend(_collect_tag_paths(child, current))

  return paths


def _flatten_to_devices(root) -> list:
  """将递归树扁平化为 device -> plc 两级结构，去掉与通道同名的冗余 PLC."""
  devices = []
  for channel in root.get("branches", []):
    channel_name = channel["name"]
    # 收集该通道下所有含叶子的路径
    tag_paths = _collect_tag_paths(channel)

    if not tag_paths:
      devices.append({"name": channel_name, "plcs": []})
      continue

    # 按设备/PLC 路径分组
    plc_map: dict[str, dict] = {}
    for full_path, leaf_count, sample_leaves in tag_paths:
      if full_path.startswith(channel_name + "."):
        remainder = full_path[len(channel_name) + 1:]
      elif full_path == channel_name:
        remainder = ""
      else:
        remainder = full_path

      plc_name = remainder if remainder else channel_name

      if plc_name not in plc_map:
        plc_map[plc_name] = {"point_count": 0, "sample_tags": []}
      plc_map[plc_name]["point_count"] += leaf_count
      for leaf in sample_leaves:
        if len(plc_map[plc_name]["sample_tags"]) < 5:
          plc_map[plc_name]["sample_tags"].append(leaf)

    # 去重：如果存在与通道同名的 PLC 且还有其他 PLC，去掉同名 PLC
    if channel_name in plc_map and len(plc_map) > 1:
      del plc_map[channel_name]

    plcs = [{"name": k, **v} for k, v in plc_map.items()]
    devices.append({"name": channel_name, "plcs": plcs})

  return devices


def browse_topology(server_prog_id: str) -> dict:
  """递归浏览 OPC 服务器完整拓扑，返回扁平化的 device -> plc 两级结构."""
  opc = win32com.client.Dispatch("Matrikon.OPC.Automation.1")
  opc.Connect(server_prog_id)
  version = f"{opc.MajorVersion}.{opc.MinorVersion}.{opc.BuildNumber}"

  root = _browse_recursive(opc)
  devices = _flatten_to_devices(root)

  opc.Disconnect()
  return {"server": server_prog_id, "version": version, "devices": devices}


def read_tags(server_prog_id: str, tag_list: list[str]) -> dict:
  """批量读取 OPC 标签实时值，返回每个标签的值、质量、时间戳."""
  opc = win32com.client.Dispatch("Matrikon.OPC.Automation.1")
  opc.Connect(server_prog_id)

  group = opc.OPCGroups.Add("ReadGroup")
  group.IsActive = True
  group.UpdateRate = 250

  item_objs = [
    group.OPCItems.AddItem(tag, idx + 1)
    for idx, tag in enumerate(tag_list)
  ]

  quality_map = {0xC0: "Good", 0x00: "Bad", 0x40: "Uncertain"}
  values = []
  for tag, item_obj in zip(tag_list, item_objs):
    try:
      val, quality, timestamp = item_obj.Read(2)  # 2 = Device
      q_str = quality_map.get(quality & 0xC0, f"Unknown({quality:#04x})")
      values.append({
        "tag": tag,
        "value": val,
        "quality": q_str,
        "quality_raw": quality,
        "timestamp": str(timestamp),
      })
    except Exception as e:
      values.append({
        "tag": tag,
        "value": None,
        "quality": "Bad",
        "quality_raw": 0,
        "timestamp": "",
        "error": str(e),
      })

  opc.OPCGroups.Remove("ReadGroup")
  opc.Disconnect()
  return {"server": server_prog_id, "values": values}


def browse_tags(server_prog_id: str, device_path: str) -> dict:
  """浏览指定设备路径下所有标签."""
  opc = win32com.client.Dispatch("Matrikon.OPC.Automation.1")
  opc.Connect(server_prog_id)

  browser = opc.CreateBrowser()
  parts = device_path.split(".")
  for part in parts:
    browser.MoveDown(part)

  browser.ShowLeafs()
  _safe_expand(browser)
  leaf_count = browser.Count

  tags = []
  for i in range(1, leaf_count + 1):
    try:
      tags.append(str(browser.Item(i)))
    except Exception:
      tags.append(f"<item_{i}>")

  opc.Disconnect()
  return {"device": device_path, "point_count": leaf_count, "tags": tags}


def main():
  try:
    sys.stdout.reconfigure(encoding="utf-8")
  except AttributeError:
    pass

  parser = argparse.ArgumentParser(description="GE OPC 服务器桥接脚本")
  parser.add_argument("--action", required=True, choices=["topology", "tags", "read"])
  parser.add_argument("--server", required=True)
  parser.add_argument("--device", default=None)
  parser.add_argument("--tags", default=None, help="逗号分隔的标签路径列表，用于 read 动作")
  args = parser.parse_args()

  pythoncom.CoInitialize()
  try:
    if args.action == "topology":
      data = browse_topology(args.server)
    elif args.action == "tags":
      if not args.device:
        print(json.dumps({"code": 1, "data": None, "message": "tags 动作需要 --device 参数"}, ensure_ascii=False))
        sys.exit(1)
      data = browse_tags(args.server, args.device)
    elif args.action == "read":
      if not args.tags:
        print(json.dumps({"code": 1, "data": None, "message": "read 动作需要 --tags 参数"}, ensure_ascii=False))
        sys.exit(1)
      tag_list = [t.strip() for t in args.tags.split(",") if t.strip()]
      data = read_tags(args.server, tag_list)
    else:
      print(json.dumps({"code": 1, "data": None, "message": f"未知动作: {args.action}"}, ensure_ascii=False))
      sys.exit(1)

    print(json.dumps({"code": 0, "data": data, "message": "success"}, ensure_ascii=False))

  except pywintypes.com_error as e:
    output = {"code": 1, "data": None, "message": f"无法连接到 OPC 服务器: {e}"}
    print(json.dumps(output, ensure_ascii=False))
    sys.exit(1)
  except Exception as e:
    output = {"code": 1, "data": None, "message": f"桥接脚本运行错误: {e}"}
    print(json.dumps(output, ensure_ascii=False))
    sys.exit(1)
  finally:
    pythoncom.CoUninitialize()


if __name__ == "__main__":
  main()
