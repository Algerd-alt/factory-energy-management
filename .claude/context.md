# 项目上下文（由 Developer 自动维护）

## 当前团队
| 代理名称 | 状态 | 权限等级 | 专长描述 |
|---------|------|---------|---------|
| developer | active | Level 3 | 通用全栈开发 |
| security-reviewer | active | Level 3 | 代码安全审查 |
| auditor | active | Level 2 | 独立审计日志 |
| api-designer | idle | Level 1 | API 契约设计（OpenAPI 3.0） |
| backend-specialist | idle | Level 0 | FastAPI 后端 + SQLAlchemy |

活跃代理总数：3 / 8（idle 数：2）

## 已归档代理
（暂无）

## 项目技术栈
- 前端：React 19 + TypeScript + Ant Design 6 + Vite 8 + Axios
- 后端：Python 3.13 + FastAPI + SQLAlchemy 2.0 + Alembic + SQLite
- 采集引擎：pymodbus (Modbus TCP) + OPC DA COM 桥接 (32-bit Python `_opc_bridge.py`)
- 后台自动采集：`services/collector.py`（独立 daemon 线程，15 秒轮询 OPC 点位）

## 关键架构决策
- 层级模型：工厂 → 车间 → 工段 → 电表 → 采集点位
- 电表是物理实体，点位是测量参数（Point 模型含 last_value/last_read_at 实时数据）
- 一台电表一个通信连接，多个点位共享连接
- Modbus TCP 和 OPC DA 双协议支持
- OPC DA 通过 32-bit Python 子进程桥接（Matrikon.OPC.Automation.1）
- 统一 API 响应格式：`{ code, data, message }`
- Meter 在线状态动态计算（任一点位有 last_value → active，否则 inactive）
- 采集周期 15s，后台自动轮询，无需手动触发
- OPC 拓扑扫描使用每次新建浏览器+从根导航模式（共享浏览器 MoveDown/MoveUp 会丢状态）

## 当前活跃任务
- 已完成：第一阶段基础平台（DB 模型 + JWT + 组织架构 CRUD + 21 测试通过 + 前端基础页面）
- 已完成：OPC DA 接口（服务器扫描 + 递归拓扑浏览 + 标签列举 + 批量读值）
- 已完成：后台自动采集引擎（每 5s 巡检 + 按点位 collect_interval 到期读取 + PointHistory 历史写入）
- 已完成：点位管理 + 实时数据列（含 Bad/Not Found 显式）+ OPC 标签浏览器 + 历史数据 Modal
- 已完成：5 项电表管理优化（ProgID 自动填入、通道可扫描、去除额定电压电流、在线状态自适应）
- 已完成：Phase 3 数据展示（历史曲线页 ECharts + 数据大屏 KPI/趋势/排行）
- 已完成：Modbus TCP 采集引擎（pymodbus 3.x 批量读，支持四区：线圈/离散/输入/保持寄存器）
- 已完成：S7 PLC 采集引擎（python-snap7，DB 批量读，字节解析复用 byte_order）
- 已完成：安全修复（JWT 环境变量、CORS 白名单、管理员密码、connection_config 校验）
- 已完成：分时电价两部制（电度电费 + 最大需量×需量电价，按日分时计算）
- 已完成：倍率架构重构（PointHistory 存最终值，3 处写入口统一乘，消费者直接用）
- 已完成：能耗算法收敛（power积分废弃→energy末值减初值，日界7AM，无基线跳过）
- 已完成：Skill 体系（OPC/Modbus/S7 三协议采集 + 时序存储 + 采集引擎 + 两部制电价 6 项）
- 待推进：操作日志审计 / 告警规则

## 本月估算 Token 消耗
约 2 / 100 美元（估算，10 次任务 × 中型约 $0.2）
