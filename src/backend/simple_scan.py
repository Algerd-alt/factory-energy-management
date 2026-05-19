import win32com.client
import pythoncom
import pywintypes
import json

def browse_all(opc, path=""):
    result = {"name": path.split(".")[-1] if path else "ROOT", "branches": [], "leaves": [], "leaf_count": 0}
    
    browser = opc.CreateBrowser()
    if path:
        for p in path.split("."):
            try:
                browser.MoveDown(p)
            except:
                return result
    
    try:
        browser.ShowBranches()
        try:
            browser.Expand(1)
        except:
            pass
        branch_count = browser.Count
        
        for i in range(1, branch_count + 1):
            try:
                branch_name = browser.Item(i)
                full_path = f"{path}.{branch_name}" if path else branch_name
                child = browse_all(opc, full_path)
                result["branches"].append(child)
            except:
                pass
    except:
        pass
    
    try:
        browser.ShowLeafs()
        try:
            browser.Expand(1)
        except:
            pass
        leaf_count = browser.Count
        result["leaf_count"] = leaf_count
        for j in range(1, min(leaf_count, 6)):
            try:
                result["leaves"].append(browser.Item(j))
            except:
                pass
    except:
        pass
    
    return result

def main():
    pythoncom.CoInitialize()
    try:
        server = "GEFanuc.GES.OPCServer.1"
        opc = win32com.client.Dispatch("Matrikon.OPC.Automation.1")
        opc.Connect(server)
        
        topology = browse_all(opc)
        
        output = {
            "server": server,
            "version": f"{opc.MajorVersion}.{opc.MinorVersion}.{opc.BuildNumber}",
            "topology": topology
        }
        
        print(json.dumps(output, ensure_ascii=False, indent=2))
        opc.Disconnect()
        
    except pywintypes.com_error as e:
        print(json.dumps({"error": f"COM Error: {e.args[1]}"}))
    finally:
        pythoncom.CoUninitialize()

if __name__ == "__main__":
    main()