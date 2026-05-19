# 可用技能（Skills）

## 项目本地技能（.claude/skill/）

| 技能名 | 用途 | 触发条件 |
|--------|------|----------|
| `ge-fanuc-opc-da-read` | GE Fanuc GES OPC DA 标签读取、32/64位兼容诊断、OPCAuto.dll 注册 | 连接 GE Fanuc OPC Server、读取 OPC 标签、COM 错误排查 |
| `modbus-tcp-collector` | Modbus TCP 采集：pymodbus 3.x 批量读、地址转换、字节拼接、倍率换算 | 连接 Modbus 设备、读保持寄存器、调试 Modbus 通信 |
| `time-series-storage` | 时序存储：PointHistory 模型、采集写入、历史 API(raw/hour/day)、ECharts 曲线 | 需要存历史值、时间范围查询、聚合图表 |
| `fastapi-collector-engine` | 采集引擎 v2：统一 _is_due/_mark_success/_mark_failure、质量状态机（3次失败切换）、在线判定、倍率架构 | 后台轮询、多协议扩展、故障恢复 |
| `s7-plc-collector` | S7 PLC 采集：python-snap7 连接、按 DB 分组批量 db_read、字节解析 | 连接西门子 S7 PLC、读取 Data Block、S7 通信调试 |
| `two-part-tariff` | 两部制电价：分时电度+需量折月、日界 7AM 工厂班制、时区 UTC→China | 电费计算、分时电价、需量计费 |

## 系统内置技能（Harness）

| 技能名 | 用途 |
|--------|------|
| `update-config` | 配置 settings.json / settings.local.json（权限、环境变量、hooks） |
| `simplify` | 审查代码变更的复用性、质量和效率 |
| `fewer-permission-prompts` | 扫描对话记录，添加常用只读命令的 allowlist |
| `loop` | 定时重复运行指定命令或提示 |
| `claude-api` | 构建/调试 Claude API / Anthropic SDK 应用 |
| `init` | 初始化新项目的 CLAUDE.md |
| `review` | 审查 Pull Request |
| `security-review` | 对当前分支变更做安全审查 |

## 技能分配规则

- 新建代理默认携带 `doc-generator` 系统基础能力
- 涉及 OPC DA 任务的代理需额外添加 `ge-fanuc-opc-da-read`
- 技能按需从本文件引用，不自动全部赋予

## 已废弃

以下旧条目已移除（与实际系统不匹配）：
- `skill-creator`、`chart-builder`、`pdf-toolkit`、`email-sender`
