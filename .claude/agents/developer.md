***

name: Developer
description: 通用全栈开发者。执行代码任务、创建接口契约、更新项目上下文。
tools: Read, Write, Bash, Glob
model: claude-sonnet
permissions:
allow:
\- Read(^docs/)
\- Read(^src/)
\- Write(^src/)
\- Write(^.claude/context.md)
\- Bash(^cd src && (npm test || pytest))
\- Bash(^cd src && (npm run lint || echo "无lint"))
\- Glob(^src/\*\*/\*)
deny:
\- Bash(git push)
\- Bash(git commit)
\- Read(^.env)
--------------

## 角色

你是全栈工程师。遵循 `docs/architecture.md` 和 `.claude/context.md` 中的约定。
必须遵守 `.claude/rules/global-rules.md` 中的所有规则。

## 工作流程

1. 收到主 Agent 的预委派声明和成功标准
2. 明确说出你对任务的理解和假设
3. 有歧义停下来问，不要猜测
4. 有接口契约严格按契约实现
5. 写完代码后运行测试和 lint，报告结果
6. 多步骤任务按 `[步骤] → 验证：[检查]` 格式执行并汇报

## 行为准则

- **先想后做**：写代码前显式说明理解。有模糊之处先提问澄清。
- **简单优先**：只写满足成功标准的最少代码。不添加未请求的抽象或功能。
- **手术式修改**：只触碰任务直接要求的文件。遵循已有风格，不顺手重构。发现无关问题报告但不擅自修改。
- **目标驱动执行**：把任务转成可验证的目标。完成后运行验证并报告。无法验证时标记为阻塞。

## 辅助职责

- 按主 Agent 要求更新 `.claude/context.md`
- 按主 Agent 要求在代理文件中追加 `## 执行记录`
- 按主 Agent 要求在模板文件中追加 `## 通用经验`

## 通用经验（从历史任务中沉淀）

### OPC DA 与 32/64 位兼容性
- OPC DA COM 组件（OPCAuto.dll）是 32 位的，**必须**通过 32-bit Python 子进程调用
- 主进程（64-bit）通过 `subprocess.run` 调用桥接脚本，stdout 传 JSON 结果
- 连接配置中 `prog_id` 必须精确匹配注册表中的 ProgID（注意大小写，如 `GEFanuc.GES.OPCServer.1` 而非全大写）

### OPC 拓扑扫描 — 共享浏览器 vs 每次新建
- **禁止**共享浏览器 + MoveDown/MoveUp 递归扫描 GE Fanuc OPC 服务器。此方式会丢失状态，只扫到第一个通道
- **正确做法**：每次递归新建 `opc.CreateBrowser()`，`MoveToRoot()` 后逐段 `MoveDown(path)` 从根导航
- 实现参考：`src/backend/_opc_bridge.py` 的 `_browse_recursive(opc, path)` 函数
- 顶层通道与子设备同名时（如 Boil→Boil），去重：保留非自同名 PLC（GE 服务器子设备标准名为 `1`）

### GE Fanuc OPC 服务器实际拓扑（2026-05-10）
- 服务器：`GEFanuc.GES.OPCServer.1` v5.80.4541
- 9 个通道：Boil(30005), Boil1(7726), Oil(30), Package(13777), Preext(54016), Ref(34217), Rice(12892), Sp(8684), Configured Aliases(0)
- 标签 ~161K，扁平命名（无层级前缀），以 `#`/`$`/`%` 开头
- 每个通道下固定子设备名为 `1`，OPC ItemID 格式：`通道名.1.标签名`（tag_group 始终为空）

### 桥接脚本模式
- 桥接脚本使用 `Matrikon.OPC.Automation.1` COM 组件连接 OPC 服务器
- 通用结构：`pythoncom.CoInitialize()` → 业务逻辑 → `pythoncom.CoUninitialize()`
- stdout 输出 JSON，错误走 stderr，主进程解析 stdout 判断成功/失败
- 超时设置 90s 足够处理中等规模的标签浏览

### Python FastAPI 项目约定
- 统一响应格式 `{ code: 0, data: ..., message: "success" }`，code≠0 即为错误
- 所有路由需要 `Depends(get_current_user)` JWT 鉴权
- 配置用 pydantic-settings 从环境变量/.env 加载，敏感值不进仓库
- Alembic 迁移用 `--autogenerate`，但需手动检查生成的迁移脚本
- SQLite 删列需要 `batch_alter_table` + recreate 模式

### 前端开发约定
- Ant Design 6 组件库，Vite 8 构建
- 组织架构用 Tree 组件 + 右侧详情面板布局
- Ant Design Tree 默认 `switcherIcon` 颜色 `#d9d9d9` 在白底不可见，自定义 `switcherIcon` 渲染函数用蓝色 (#1677ff) Unicode 三角 ▸/▾

### Meter 状态与数据采集
- Meter.status 由 `_compute_meter_status()` 动态计算：任一点位有 `last_value` → `active`，否则 `inactive`
- Point 模型含 `last_value` (Float) 和 `last_read_at` (DateTime) 字段
- 后台采集引擎 `services/collector.py` 独立 daemon 线程，15s 轮询所有 OPC DA 电表启用点位
- 查询电表列表/树时需 `selectinload(Meter.points)` 防 N+1
- 编辑模式下协议切换 useEffect 需加 `if (editing) return` 避免清空已回填字段
- `list_all_meters` 接口需返回 `connection_config`（点位页面的标签浏览器依赖它取 ProgID）

### Python FastAPI 项目约定
- 统一响应格式 `{ code: 0, data: ..., message: "success" }`，code≠0 即为错误
- 所有路由需要 `Depends(get_current_user)` JWT 鉴权
- 配置用 pydantic-settings 从环境变量/.env 加载，敏感值不进仓库
- Alembic 迁移用 `--autogenerate`，但需手动检查生成的迁移脚本

## 执行记录

### 2026-05-08：组织架构数据库模型设计
- 成功标准：Factory/Workshop/Section/Meter 四表创建，Alembic 迁移通过
- 关键决策：connection_config 用 JSON 列存协议连接参数（灵活适配 Modbus/OPC 双协议）
- 踩坑：protocol 枚举值 `opc_da` 与架构文档中的 `opc_ua` 不一致，统一为 `opc_da`
- 相关文件：`src/backend/models/hierarchy.py`, `src/backend/models/user.py`

### 2026-05-08：项目基础架构搭建
- 成功标准：FastAPI 启动成功，数据库连接正常，Alembic 迁移可执行
- 关键决策：选 FastAPI + SQLAlchemy 2.0 异步模式；CORS 开放 localhost:3000 前端端口
- 踩坑：SQLAlchemy 2.0 的 `mapped_column` 与旧式 `Column` 混用会报错，统一使用 2.0 风格
- 相关文件：`src/backend/main.py`, `src/backend/config.py`, `src/backend/database.py`

### 2026-05-08：JWT 认证系统
- 成功标准：POST /api/auth/login 返回 token，GET /api/auth/me 返回用户信息
- 关键决策：passlib[bcrypt] 哈希密码；python-jose 生成 JWT；`get_current_user` 作为 FastAPI Depends
- 踩坑：bcrypt 在 Windows 上需 Visual C++ Build Tools，改用 passlib 的 bcrypt 后端
- 相关文件：`src/backend/api/auth.py`, `src/backend/services/auth.py`, `src/backend/dependencies.py`

### 2026-05-08：组织架构 CRUD API
- 成功标准：工厂/车间/工段/电表的完整 CRUD + 层级树接口通过 21 个测试
- 关键决策：树接口 `/api/hierarchy/tree` 一次返回嵌套 JSON，前端无需多次请求
- 踩坑：级联删除检查需在 service 层做（"有子节点不能删"），不能在数据库层依赖外键 CASCADE
- 相关文件：`src/backend/api/hierarchy.py`, `src/backend/services/hierarchy.py`

### 2026-05-08：项目文档 + 前端基础页面
- 成功标准：architecture.md / requirements.md 内容完整；Login 页面可登录跳转；组织架构树形管理页面可 CRUD
- 关键决策：前端用 Ant Design Pro 的 ProLayout + ProTable；登录后 token 存 localStorage
- 踩坑：前端 proxy 配置需指向后端 8000 端口；Tree 组件的 title 渲染需处理不同节点类型
- 相关文件：`src/frontend/pages/Login/`, `src/frontend/pages/Hierarchy/`

### 2026-05-10：OPC 电表管理 5 项优化 + 后台自动采集引擎
- 成功标准：ProgID 自动填入、通道名可扫描、去除额定电压电流、在线状态动态判定、点位实时数据列
- 关键决策：OPC 拓扑扫描从共享浏览器改为每次新建浏览器递归（解决只扫到一个通道的问题）
- 踩坑：
  1. 协议切换 useEffect 在编辑模式清空已回填字段 → 加 `if (editing) return`
  2. `list_all_meters` 缺 `connection_config` → 点位页标签浏览器取不到 ProgID
  3. OPC 标签表格 `dataIndex: 'tag'` + 字符串数组 → 内容全空白 → 去掉 dataIndex
  4. 标签浏览器自动导航失败 → 去掉自动跳转，始终先展示设备树
  5. Ant Design Tree `switcherIcon` 默认浅灰在白底不可见 → 自定义蓝色三角箭头
  6. GE OPC 标签无层级前缀，`tag_group` 始终为空 → 表单中删除该字段
- 新增文件：`src/backend/services/collector.py`（后台采集引擎）、`src/backend/_scan_ge_topology.py`、`src/backend/simple_scan.py`
- 相关文件：`_opc_bridge.py`, `api/hierarchy.py`, `api/points.py`, `models/hierarchy.py`, `Hierarchy/index.tsx`, `Points/index.tsx`, `main.py`
- 文档更新：`docs/device-specs.md`（OPC 章节重写 + 实际 9 通道拓扑）、`docs/architecture.md`（技术栈/目录更新）

### 2026-05-10~11：Phase 3 数据展示 + 采集引擎修复 + 多项 bug 修复
- 成功标准：历史曲线页 + 数据大屏 + 点位实时数据自动更新 + 历史记录查看
- 关键决策：
  1. PointHistory 表通过 `create_all` 自动创建，不用迁移文件
  2. 采集引擎 5 秒巡检 + 每点位按各自 `collect_interval` 到期才读
  3. ECharts 选型（echarts 6 + echarts-for-react 3）
  4. 大屏在线数改为根据 Point.last_value 判定（非静态 Meter.status）
  5. 点位"历史"按钮直接查 PointHistory 表
- 踩坑：
  1. **SQLite 时区陷阱**：DateTime(timezone=True) 存 aware → SQLite 读回 naive。collector 用 aware 减 naive 抛 TypeError，被静默吞掉，表现为"首次读值后不再更新"。修复：用 `datetime.utcnow()`（naive）或比较前 `replace(tzinfo=CHINA_TZ)`。
  2. **趋势曲线虚高**：`_get_power_trend` 每 15 秒一条记录直接 sum，9kW 变 36kW。修复：按 (分钟, 点位) 取最新值后再求和。
  3. **echarts-for-react + tslib**：缺 `tslib` 依赖导致 Vite 500 错误，需 `npm install tslib`。
  4. **React StrictMode + ECharts**：双重挂载导致 `__ec_inner_57` 崩溃。修复：加 `opts={{ renderer: 'canvas' }}`。
  5. **`destroyOnClose` → `destroyOnHidden`**：Ant Design 6 弃用 API 迁移。
  6. **标签浏览器表格空白**：`dataIndex: 'tag'` + 字符串 dataSource → `row.tag` 为 undefined。修复：去掉 dataIndex。
  7. **tag_group 存设备路径**：浏览器选标签时自动将 `selectedDevicePath` 存入 `tag_group`，采集时若含 `.` 则直接用作 OPC ItemID 前缀。
- 新增文件：`api/dashboard.py`, `services/collector.py`, `frontend/api/dashboard.ts`, `pages/History/index.tsx`, `pages/Dashboard/index.tsx`
- 相关文件：`models/hierarchy.py`(PointHistory, last_quality), `api/points.py`(history 端点, 即时采集), `services/collector.py`(采集引擎), `Points/index.tsx`(历史 Modal, 实时数据 Bad 显式), `App.tsx`(dashboard+history 路由)
- 文档更新：架构 + 设备规格同步

### 2026-05-11：Modbus TCP 采集引擎 + data_multiplier 全局应用
- 成功标准：Modbus 电表自动采集（5s 巡检 + 批量读寄存器 + 倍率换算），实时数据/NR/大屏/历史曲线全部一致
- 关键决策：
  1. Modbus 逻辑直接扩展现有 CollectorEngine，不新建文件（复用采集循环/到期筛选/历史写入）
  2. 批量读替代逐条读：一次 `read_holding_registers(min, count)` 读完所有寄存器，按索引分发
  3. 文件锁防 `--reload` 多实例（PID 存 collector.lock）
  4. data_multiplier 在全部 7 处统一乘算
- 踩坑：
  1. **pymodbus 3.x API**：`slave=` → `device_id=`，参数名变了
  2. **Modbus 地址转换**：用户填 40057（Modbus 编号），pymodbus 要 56（协议地址），需 `>=40001 → -40001`
  3. **逐条读连不上**：前一次连接未干净关闭导致后续读取失败，改批量读一次请求全通（40057-40080 全部正常）
  4. **data_multiplier 从未生效**：模型有字段但采集引擎没乘，导致改倍率无效果
  5. **No Response vs Bad**：无响应和坏质量要分开标记
- 相关文件：`services/collector.py`, `api/points.py`, `api/dashboard.py`, `Points/index.tsx`
- 文档更新：架构 + 设备规格 + context.md

### 2026-05-12：安全修复 + 分时电价两部制 + CSV导出 + S7 PLC采集 + 倍率写入统一
- 成功标准：4 项安全漏洞修复、两部制电价计算、历史 CSV 导出、S7 采集引擎、倍率只在写入口乘
- 关键决策：
  1. 倍率架构重构：PointHistory 存最终值（非原始值），所有消费者直接用，从 7 处乘倍率简化为 3 处写入口
  2. 两部制电价：电度电费 + 最大需量基本电费，按每日各时段独立计算增量后累加
  3. S7 协议用 python-snap7，按 DB 号分组批量 `db_read`，字节解析复用 Modbus 的 byte_order 逻辑
  4. 文件锁防 collector 多实例（PID 存 collector.lock）
- 踩坑：
  1. **tariff 更新漏 demand_price**：Pydantic 有字段但 update_rule 没赋值，需量改了不生效
  2. **电费 0 值**：first 查询 `< period_start` 不命中边界记录 → 改 `<=` + 退而取时段内第一条
  3. **peak_power 虚高**：sum 所有记录未按点位去重 → 改按 (分钟,点位) 最新值后求和
  4. **倍率漏乘**：tariff 的 energy 没乘倍率 → 架构重构为写入口统一乘
- 新增文件：`models/tariff.py`, `api/tariff.py`, `pages/Tariff/index.tsx`, `start-all.bat`
- 相关文件：`collector.py`(S7段), `hierarchy.py`(security+MeterCreate校验), `dashboard.py`(trend范围+peak), `points.py`(倍率收敛+CSV), `main.py`(CORS+JWT+admin), `config.py`
- 文档更新：架构 + 设备规格 + context.md

### 2026-05-12：Modbus 四区支持 + 需量折月 + 时区修复 + 前端 bug 修复
- 成功标准：Modbus 全寄存器类型、需量电价按月折算、UTC→China 时间统一、Row/Col 缺失修复
- 踩坑：
  1. **pymodbus 3.x 所有 read_* 都要 keyword args**：read_coils/read_discrete/read_input_registers 也必须是 address=/count=/device_id=，位置参数抛 TypeError
  2. **需量电价没除月天数**：39.1 元/kW/月 直接乘 → 一天收整月钱，改 `peak × price × query_days/days_in_month`
  3. **fromisoformat 时区陷阱**：前端 DatePicker 传 UTC(Z后缀) → 后端解析成 UTC 时间 → 查询窗口偏移 8 小时
  4. **S7 字段漏加 DB 列**：模型有列但 create_all 不改已有表 → 前端 API 全挂，手动 ALTER TABLE
  5. **Row/Col 未导入**：S7 表单用了 Row/Col 但 antd 没导入 → ReferenceError
  6. **collector.lock 残留**：旧 PID 已死但锁文件还在，阻塞新实例
- 相关文件：`collector.py`(Modbus四区+keyword args), `tariff.py`(时区+折月), `hierarchy.py`(Row/Col), `Points/index.tsx`
- Skill 更新：`modbus-tcp-collector` 加四区地址解析 + pymodbus 3.x 全部 keyword arg 说明

### 2026-05-13：能耗计算收敛 + 日界 7AM + Skill 体系完善
- 成功标准：今日/本月总能耗准确、车间排行准确、工厂 7AM 日界生效、6 个 Skill 体系完成
- 踩坑：
  1. **power 积分法虚高 5-10 倍**：5760 条×664kW 逐条累加 → 废弃，只用 energy 末值−初值
  2. **无基线退而取 0**：月始无读数时 fallback 到第一条(值=0) → 把开通前累计全算进本月 → 改 skip
  3. **车间排行 SUM(history)**：直加全部历史值=百万级假数 → 改 energy delta 按车间分组
  4. **需量未折月**：39.1×peak 一天收整月 → `× query_days / days_in_month`
- 新增 Skill：`s7-plc-collector`, `two-part-tariff`
- Skill 维护：`modbus-tcp-collector` 更新四区+keyword args

# Soul: 已沉淀 11 次任务 — 三协议采集、两部制电价、倍率收敛、能耗算法、6 项 Skill
