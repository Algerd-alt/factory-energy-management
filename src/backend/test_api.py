"""API 集成测试 — 使用 TestClient 直接测试（SQLite 内存模式）"""
import os
os.environ["DATABASE_URL"] = "sqlite:///./test.db"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base, get_db
from main import app

# SQLite 文件数据库
engine = create_engine("sqlite:///./test.db", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
  db = TestingSessionLocal()
  try:
    yield db
  finally:
    db.close()


app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

# 重置数据库
Base.metadata.create_all(bind=engine)

# 手动创建 admin 用户
from models.user import User
from services.auth import get_password_hash
db = TestingSessionLocal()
if not db.query(User).filter(User.username == "admin").first():
  admin = User(username="admin", password_hash=get_password_hash("admin123"), role="super_admin", is_active=True)
  db.add(admin)
  db.commit()
db.close()


def get_token():
  resp = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
  assert resp.status_code == 200, resp.text
  return resp.json()["data"]["access_token"]


TOKEN = get_token()
HEADERS = {"Authorization": f"Bearer {TOKEN}"}

# 验证 token
me = client.get("/api/auth/me", headers=HEADERS)
assert me.status_code == 200 and me.json()["code"] == 0, f"Token 验证失败: {me.text}"
print(f"Token 验证通过 (用户: {me.json()['data']['username']}, role: {me.json()['data']['role']})")


# ========== 测试用例 ==========

def test_unauthorized():
  resp = client.get("/api/factories")
  assert resp.status_code == 403, resp.status_code
  print("  [PASS] 未授权访问被拒绝")


def test_create_factory():
  resp = client.post("/api/factories", json={"name": "一号工厂", "address": "上海"}, headers=HEADERS)
  assert resp.status_code == 200, resp.text
  data = resp.json()
  assert data["code"] == 0
  assert data["data"]["name"] == "一号工厂"
  assert data["data"]["workshop_count"] == 0
  print(f"  [PASS] 创建工厂: id={data['data']['id']}")


def test_create_factory_empty_name():
  resp = client.post("/api/factories", json={"name": ""}, headers=HEADERS)
  assert resp.status_code == 400
  print("  [PASS] 空名称工厂被拒绝")


def test_list_factories():
  resp = client.get("/api/factories", headers=HEADERS)
  assert resp.status_code == 200
  data = resp.json()
  assert data["code"] == 0
  assert len(data["data"]["items"]) == 1
  assert data["data"]["total"] == 1
  print("  [PASS] 工厂列表分页")


def test_update_factory():
  resp = client.put("/api/factories/1", json={"name": "一号工厂（南区）"}, headers=HEADERS)
  assert resp.status_code == 200
  assert resp.json()["data"]["name"] == "一号工厂（南区）"
  print("  [PASS] 编辑工厂")


def test_create_workshop():
  resp = client.post("/api/workshops", json={"factory_id": 1, "name": "冲压车间", "area": 1200.5}, headers=HEADERS)
  assert resp.status_code == 200, resp.text
  data = resp.json()["data"]
  assert data["name"] == "冲压车间"
  assert data["code"] == "WS-001"
  assert data["section_count"] == 0
  print(f"  [PASS] 创建车间: code={data['code']}")


def test_create_workshop_auto_code():
  resp = client.post("/api/workshops", json={"factory_id": 1, "name": "焊接车间"}, headers=HEADERS)
  assert resp.status_code == 200
  assert resp.json()["data"]["code"] == "WS-002"
  print("  [PASS] 车间编号自增")


def test_list_workshops():
  resp = client.get("/api/factories/1/workshops", headers=HEADERS)
  assert resp.status_code == 200
  assert len(resp.json()["data"]) == 2
  print("  [PASS] 车间列表")


def test_delete_factory_with_children_fails():
  resp = client.delete("/api/factories/1", headers=HEADERS)
  assert resp.status_code == 400
  print("  [PASS] 有子车间时删除工厂被拒绝")


def test_create_section():
  resp = client.post("/api/sections", json={"workshop_id": 1, "name": "冲压线A"}, headers=HEADERS)
  assert resp.status_code == 200, resp.text
  data = resp.json()["data"]
  assert data["name"] == "冲压线A"
  assert data["code"] == "SEC-001"
  print(f"  [PASS] 创建工段: code={data['code']}")


def test_create_section_auto_code():
  resp = client.post("/api/sections", json={"workshop_id": 1, "name": "冲压线B"}, headers=HEADERS)
  assert resp.status_code == 200
  assert resp.json()["data"]["code"] == "SEC-002"
  print("  [PASS] 工段编号自增")


def test_list_sections():
  resp = client.get("/api/workshops/1/sections", headers=HEADERS)
  assert resp.status_code == 200
  assert len(resp.json()["data"]) == 2
  print("  [PASS] 工段列表")


def test_create_meter():
  resp = client.post("/api/meters", json={
    "section_id": 1, "name": "冲压线A总电表", "code": "MT-001",
    "model": "DTZ-666", "protocol": "modbus_tcp",
    "connection_config": {"ip": "192.168.1.100", "port": 502, "slave_id": 1},
    "install_location": "配电室A-01",
  }, headers=HEADERS)
  assert resp.status_code == 200, resp.text
  data = resp.json()["data"]
  assert data["name"] == "冲压线A总电表"
  assert data["code"] == "MT-001"
  assert data["protocol"] == "modbus_tcp"
  print(f"  [PASS] 创建电表: id={data['id']}")


def test_create_meter_duplicate_code():
  resp = client.post("/api/meters", json={
    "section_id": 1, "name": "重复编号", "code": "MT-001",
    "model": "X", "protocol": "modbus_tcp",
    "connection_config": {"ip": "1.2.3.4", "port": 502, "slave_id": 2},
  }, headers=HEADERS)
  assert resp.status_code == 400
  print("  [PASS] 重复电表编号被拒绝")


def test_list_meters():
  resp = client.get("/api/sections/1/meters", headers=HEADERS)
  assert resp.status_code == 200
  assert len(resp.json()["data"]) == 1
  print("  [PASS] 电表列表")


def test_update_meter():
  resp = client.put("/api/meters/1", json={"name": "冲压线A总电表-改"}, headers=HEADERS)
  assert resp.status_code == 200
  data = resp.json()["data"]
  assert data["name"] == "冲压线A总电表-改"
  assert data["status"] == "inactive"
  print("  [PASS] 编辑电表")


def test_hierarchy_tree():
  resp = client.get("/api/hierarchy/tree", headers=HEADERS)
  assert resp.status_code == 200
  tree = resp.json()["data"]
  assert len(tree) == 1
  assert tree[0]["type"] == "factory"
  assert len(tree[0]["children"]) == 2
  assert tree[0]["children"][0]["children"][0]["type"] == "section"
  assert tree[0]["children"][0]["children"][0]["children"][0]["type"] == "meter"
  print("  [PASS] 组织架构树")


def test_delete_section_with_meter_fails():
  resp = client.delete("/api/sections/1", headers=HEADERS)
  assert resp.status_code == 400
  print("  [PASS] 有子电表时删除工段被拒绝")


def test_delete_workshop_with_section_fails():
  resp = client.delete("/api/workshops/1", headers=HEADERS)
  assert resp.status_code == 400
  print("  [PASS] 有子工段时删除车间被拒绝")


def test_clean_delete_flow():
  client.delete("/api/meters/1", headers=HEADERS)
  assert client.delete("/api/sections/1", headers=HEADERS).status_code == 200
  assert client.delete("/api/sections/2", headers=HEADERS).status_code == 200
  assert client.delete("/api/workshops/1", headers=HEADERS).status_code == 200
  assert client.delete("/api/workshops/2", headers=HEADERS).status_code == 200
  assert client.delete("/api/factories/1", headers=HEADERS).status_code == 200
  assert client.get("/api/factories", headers=HEADERS).json()["data"]["total"] == 0
  print("  [PASS] 完整级联删除流程")


def test_404_errors():
  assert client.put("/api/factories/999", json={"name": "不存在"}, headers=HEADERS).status_code == 404
  assert client.put("/api/workshops/999", json={"name": "不存在"}, headers=HEADERS).status_code == 404
  assert client.put("/api/sections/999", json={"name": "不存在"}, headers=HEADERS).status_code == 404
  assert client.put("/api/meters/999", json={"name": "不存在"}, headers=HEADERS).status_code == 404
  print("  [PASS] 404 错误处理")


# ========== 执行 ==========
tests = [
  ("未授权访问", test_unauthorized),
  ("创建工厂", test_create_factory),
  ("空名称工厂", test_create_factory_empty_name),
  ("工厂列表", test_list_factories),
  ("编辑工厂", test_update_factory),
  ("创建车间", test_create_workshop),
  ("车间编号自增", test_create_workshop_auto_code),
  ("车间列表", test_list_workshops),
  ("有子车间删除工厂", test_delete_factory_with_children_fails),
  ("创建工段", test_create_section),
  ("工段编号自增", test_create_section_auto_code),
  ("工段列表", test_list_sections),
  ("创建电表", test_create_meter),
  ("重复电表编号", test_create_meter_duplicate_code),
  ("电表列表", test_list_meters),
  ("编辑电表", test_update_meter),
  ("组织架构树", test_hierarchy_tree),
  ("有子电表删除工段", test_delete_section_with_meter_fails),
  ("有子工段删除车间", test_delete_workshop_with_section_fails),
  ("完整级联删除流程", test_clean_delete_flow),
  ("404 错误处理", test_404_errors),
]

passed = 0
failed = 0
for name, fn in tests:
  try:
    fn()
    passed += 1
  except Exception as e:
    print(f"  [FAIL] {name}: {e}")
    failed += 1

# 清理
if os.path.exists("./test.db"):
  try:
    os.remove("./test.db")
  except:
    pass

print(f"\n{'='*40}")
print(f"结果: {passed} 通过, {failed} 失败")
if failed == 0:
  print("全部通过！")
else:
  print("有失败项")
