"""通过 OPCEnum 枚举可用 OPC DA 服务器，并尝试浏览拓扑."""
import pythoncom
import win32com.client

pythoncom.CoInitialize()
try:
    # 方式 1: 通过 OPCEnum 获取真正的 OPC 服务器列表
    print("=== 方式1: OPCEnum (OPC.ServerEnumerator.1) ===")
    try:
        opc_enum = win32com.client.Dispatch("OPC.ServerEnumerator.1")
        servers = opc_enum.GetOPCServers("All")
        print(f"获取到 {len(list(servers)) if servers else 0} 个服务器:")
        if servers:
            for s in servers:
                print(f"  ProgID: {s}")
                # 尝试连接并浏览
                print(f"  尝试连接 {s} ...")
                try:
                    srv = win32com.client.Dispatch(s)
                    name = ""
                    try:
                        name = srv.Name
                    except Exception:
                        pass
                    print(f"    Name: {name}")

                    # 浏览
                    try:
                        browser = srv.CreateBrowser()
                        print(f"    Browser: OK")
                        browser.ShowBranches()
                        browser.Expand(0)
                        cnt = browser.Count
                        print(f"    根分支数: {cnt}")
                        for i in range(1, min(cnt + 1, 30)):
                            item = browser.Item(i)
                            print(f"      [{i}] {item}")
                            # 尝试进入每个分支
                            try:
                                browser.MoveDown(item)
                                browser.ShowBranches()
                                browser.Expand(0)
                                sub_cnt = browser.Count
                                print(f"        -> 子项数: {sub_cnt}")
                                for j in range(1, min(sub_cnt + 1, 20)):
                                    print(f"          [{j}] {browser.Item(j)}")
                                browser.MoveUp()
                            except Exception as e_sub:
                                print(f"        -> 无法进入: {e_sub}")
                    except Exception as e_br:
                        print(f"    Browser 失败: {e_br}")

                    print()
                except Exception as e_srv:
                    print(f"    连接失败: {e_srv}")
                    print()
    except Exception as e:
        print(f"OPCEnum 失败: {e}")

    # 方式 2: 通过注册表查找 GE Fanuc 配置
    print("\n=== 方式2: 注册表查找 GE Fanuc 相关 ===")
    import winreg
    for root_name, root_key in [("HKLM", winreg.HKEY_LOCAL_MACHINE), ("HKCU", winreg.HKEY_CURRENT_USER)]:
        for path in [r"SOFTWARE\GE Fanuc", r"SOFTWARE\WOW6432Node\GE Fanuc",
                     r"SOFTWARE\GE", r"SOFTWARE\WOW6432Node\GE",
                     r"SOFTWARE\Intellution", r"SOFTWARE\WOW6432Node\Intellution"]:
            try:
                with winreg.OpenKey(root_key, path) as key:
                    print(f"[{root_name}\\{path}]")
                    i = 0
                    while True:
                        try:
                            subkey = winreg.EnumKey(key, i)
                            print(f"  {subkey}")
                            i += 1
                        except OSError:
                            break
            except OSError:
                pass

finally:
    pythoncom.CoUninitialize()
