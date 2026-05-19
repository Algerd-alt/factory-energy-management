"""扫描 GE Fanuc OPC 服务器设备拓扑和点位."""
import win32com.client
import pythoncom
import pywintypes
import json


def browse_all(opc, path="", indent=0):
  """递归浏览 OPC 树, 返回结构化数据."""
  prefix = "  " * indent
  result = {"name": path.split(".")[-1] if path else "ROOT", "branches": [], "leaves": []}

  browser = opc.CreateBrowser()
  if path:
    parts = path.split(".")
    try:
      browser.MoveToRoot()
    except Exception:
      pass
    for p in parts:
      try:
        browser.MoveDown(p)
      except Exception:
        return result

  # 分支
  try:
    browser.ShowBranches()
    try:
      browser.Expand(1)
    except Exception:
      pass
    branch_count = browser.Count
  except Exception:
    branch_count = 0

  for i in range(1, branch_count + 1):
    try:
      branch_name = browser.Item(i)
      full_path = f"{path}.{branch_name}" if path else branch_name
      print(f"{prefix}|-- [BRANCH] {branch_name}")
      child = browse_all(opc, full_path, indent + 1)
      result["branches"].append(child)
    except Exception as e:
      print(f"{prefix}[{i}] 错误: {e}")

  # 叶子/点位
  try:
    browser.ShowLeafs()
    try:
      browser.Expand(1)
    except Exception:
      pass
    leaf_count = browser.Count
    for j in range(1, leaf_count + 1):
      try:
        leaf = browser.Item(j)
        if j <= 5 or j == leaf_count:
          marker = "..." if (j == 5 and leaf_count > 5) else ""
          print(f"{prefix}    [LEAF] {leaf} {marker}")
        result["leaves"].append(leaf)
      except Exception:
        pass
    if leaf_count > 5:
      print(f"{prefix}    ... 共 {leaf_count} 个点位")
    result["leaf_count"] = leaf_count
  except Exception:
    pass

  return result


def get_statistics(node, depth=0):
  """递归统计设备树的点位数量."""
  stats = []
  for branch in node.get("branches", []):
    sub = get_statistics(branch, depth + 1)
    stats.extend(sub)
  leaf_count = node.get("leaf_count", 0)
  if depth == 0:
    stats.append({"node": node["name"], "leaf_count": leaf_count})
  elif depth > 0 and node["branches"]:
    # 非根非纯叶子节点
    stats.append({"node": node["name"], "leaf_count": leaf_count, "depth": depth})
  return stats


def build_full_topology(node):
  """递归构建完整的多层拓扑结构."""
  result = {
    "name": node["name"],
    "leaf_count": node.get("leaf_count", 0),
    "sample_leaves": node.get("leaves", [])[:5]
  }
  
  if node.get("branches"):
    result["branches"] = [build_full_topology(child) for child in node["branches"]]
  
  return result


def main():
  pythoncom.CoInitialize()
  try:
    print("=" * 60)
    print("  GE Fanuc GES OPC Server — 设备拓扑扫描")
    print("=" * 60)

    server = "GEFanuc.GES.OPCServer.1"
    opc = win32com.client.Dispatch("Matrikon.OPC.Automation.1")
    opc.Connect(server)

    print(f"\n服务器: {server}")
    print(f"版本:   {opc.MajorVersion}.{opc.MinorVersion}.{opc.BuildNumber}")
    print(f"状态:   Running\n")

    topology = browse_all(opc)

    # 摘要统计
    print(f"\n{'=' * 60}")
    print("  拓扑摘要")
    print("=" * 60)

    devices = topology.get("branches", [])
    total_leaves = 0
    for dev in devices:
      dev_name = dev["name"]
      dev_leaves = dev.get("leaf_count", 0)
      # Also count leaves in sub-branches (PLC levels)
      sub_leaves = sum(b.get("leaf_count", 0) for b in dev.get("branches", []))
      all_leaves = max(dev_leaves, sub_leaves)
      total_leaves += all_leaves

      print(f"\n  {dev_name}")
      for sub in dev.get("branches", []):
        lc = sub.get("leaf_count", 0)
        print(f"    └── {sub['name']} ({lc} 个点位)")
        # 列出前几个点位示例
        for leaf in sub.get("leaves", [])[:3]:
          print(f"         - {leaf}")
        if lc > 3:
          print(f"         ... 等 {lc} 个")

    print(f"\n  总计: {len(devices)} 个设备, ~{total_leaves} 个点位")

    # 输出 JSON (前 200 字符)
    simple_topology = {
      "server": server,
      "version": f"{opc.MajorVersion}.{opc.MinorVersion}.{opc.BuildNumber}",
      "devices": []
    }
    for dev in devices:
      dev_info = {"name": dev["name"]}
      for sub in dev.get("branches", []):
        dev_info["plc"] = sub["name"]
        dev_info["point_count"] = sub.get("leaf_count", 0)
        dev_info["sample_points"] = sub.get("leaves", [])[:5]
      simple_topology["devices"].append(dev_info)

    # 输出完整的多层拓扑 JSON
    full_topology = {
      "server": server,
      "version": f"{opc.MajorVersion}.{opc.MinorVersion}.{opc.BuildNumber}",
      "topology": build_full_topology(topology)
    }
    
    print(f"\n[完整拓扑 JSON]")
    print(json.dumps(full_topology, ensure_ascii=False, indent=2))
    
    # 输出扁平化的设备列表（兼容原有格式）
    print(f"\n[简化格式 JSON]")
    print(json.dumps(simple_topology, ensure_ascii=False, indent=2))

    opc.Disconnect()

  except pywintypes.com_error as e:
    hr = e.args[0]
    msg = e.args[1]
    print(f"\n[COM 错误] 0x{hr & 0xFFFFFFFF:08X}: {msg}")
  finally:
    pythoncom.CoUninitialize()


if __name__ == "__main__":
  main()
