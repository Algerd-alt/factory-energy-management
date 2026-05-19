# 项目架构文档

## 技术栈
- 前端：React 19 + TypeScript + Ant Design 6 + Vite 8 + Axios
- 后端：Python 3.13 + FastAPI + SQLAlchemy 2.0 + Alembic
- 数据库：SQLite (factory_energy.db)
- 采集引擎：pymodbus (Modbus TCP) + OPC DA COM 桥接 (32-bit Python 子进程) + python-snap7 (S7 PLC)
- 后台自动采集：services/collector.py（独立线程，5s 巡检 + 按点位 collect_interval 到期，OPC DA 子进程桥接 + Modbus TCP pymodbus 3.x 批量读，写入 PointHistory）
- Modbus 地址转换：用户填 40001-49999 → 协议地址 0-9998（减 40001）
- data_multiplier：采集引擎/新建点位/大屏/历史曲线全部乘算，统一实际值

## 目录约定
- `src/backend/api/` —— FastAPI 路由
- `src/backend/models/` —— SQLAlchemy 模型
- `src/backend/services/` —— 业务逻辑（含 auth.py, point_templates.py, collector.py）
- `src/backend/_opc_bridge.py` —— OPC DA 32-bit 桥接脚本（子进程调用，递归拓扑扫描）
- `src/backend/_scan_opc.py` —— OPC 服务器枚举诊断脚本
- `src/backend/_scan_ge_topology.py` —— GE Fanuc OPC 递归拓扑扫描（美化输出）
- `src/backend/api/opc.py` —— OPC DA API 路由
- `src/frontend/src/pages/Hierarchy/` —— 组织架构管理
- `src/frontend/src/pages/Points/` —— 点位管理
- `docs/contracts/` —— 接口契约（auth, hierarchy, opc）

## 数据库核心表
- factories, workshops, sections
- meters（电表）
- points（采集点位，含 last_value / last_quality / last_read_at）
- point_history（时序历史，point_id + value + quality + read_at）
- telemetry_15s（时序数据，hypertable）

## API 规范
- 统一响应：`{ code: number, data: any, message: string }`
- RESTful 命名
- 层级：/api/factories, /api/workshops, /api/sections, /api/meters
- 点位：/api/meters/{id}/points
- 查询：/api/telemetry?meter_id=X&point_id=Y&from=Z&to=W
- OPC DA：/api/opc/servers（扫描）, /api/opc/servers/{prog_id}/topology（拓扑）, /api/opc/servers/{prog_id}/devices/{path}/tags（标签）, /api/opc/servers/{prog_id}/read-tags（读值）
- 点位：/api/points/{id}/history（历史查询，支持 raw/hour/day 聚合）
- 采集：/api/meters/{id}/read-values（手动触发读值）
- 大屏：/api/dashboard/summary（KPI + 趋势 + 排行）
- 时序存储：point_history 表（point_id, value, quality, read_at），索引 (point_id, read_at)

## 代理工作目录
- developer：全项目范围
- security-reviewer：全项目只读
- auditor：仅 .claude/logs/

## 代理经验维护流程

### 责任分工

| 角色 | 职责 | 触发时机 |
|------|------|----------|
| **主 Agent（发起方）** | 提炼经验、追加执行记录、更新模板通用经验、维护 Soul 摘要 | 每个任务完成后 |
| **Developer（执行方）** | 按主 Agent 要求写入代理 `.md` 文件和 `.claude/context.md` | 收到主 Agent 指令时 |
| **Auditor（记录方）** | 独立捕获事件写入 `.claude/logs/activity-log.md` | 检测到预委派声明/人工干预时 |

### 经验沉淀流程
1. **任务完成后**：主 Agent 从 activity-log.md 和对话上下文中提炼经验
2. **追加执行记录**：写入对应代理 `.md` 文件的 `## 执行记录` 区块，格式为 `### [日期]：[简述] \n- 成功标准/关键决策/踩坑/相关文件`
3. **提取通用经验**：如果有跨代理复用价值的经验，追加到 `.claude/templates/*.md` 的 `## 通用经验` 区块
4. **更新 Soul**：将代理文件末尾的 `# Soul: 待沉淀` 替换为实际摘要（≥3 次任务后）
5. **同步 context.md**：更新 `.claude/context.md` 中的团队状态和技术栈信息

### 模板选择优先级
- 复杂业务/架构设计 → `specialist.md`
- 简单 CRUD → `crud-worker.md`
- API 契约设计 → `api-designer.md`
- 测试编写 → `test-automator.md`
- Bug 定位 → `debugger.md`
