# Debugger Template

## 模板说明

此模板用于系统化地排查和修复问题。

## 模板内容

```markdown
# 调试: {问题简述}

## 问题描述

- **现象**: {用户看到的现象}
- **复现步骤**:
  1. {步骤 1}
  2. {步骤 2}
  3. {步骤 3}
- **期望行为**: {应该怎样}
- **实际行为**: {实际发生了什么}
- **影响范围**: {哪些功能、哪些用户受影响}

## 排查步骤

### 1. 日志检查

查看相关日志，关注以下关键词：
```bash
# 后端日志
npm run dev 2>&1 | grep -i "error\|exception\|{关键词}"

# 数据库日志
tail -f /var/log/postgresql/postgresql-16-main.log
```

### 2. 数据验证

```sql
-- 检查电表读数是否正常入库
SELECT meter_id, COUNT(*), MAX(read_at)
FROM meter_readings
WHERE read_at > NOW() - INTERVAL '1 hour'
GROUP BY meter_id;
```

### 3. API 测试

使用 MCP Playwright 或 curl 测试接口：
```bash
curl -X GET "http://localhost:3000/api/{path}" -H "Authorization: Bearer $TOKEN"
```

## 根因分析

- **根因**: {根本原因}
- **触发条件**: {什么情况下会触发}
- **为何未被发现**: {测试遗漏、边界条件等}

## 修复方案

### 代码修复

```typescript
// 修复前
{before}

// 修复后
{after}
```

### 验证修复

1. 添加回归测试
2. 在本地环境复现问题 → 确认修复 → 问题不再出现
3. 运行全量测试确保无回归

## 预防措施

- [ ] 添加对应的单元测试/集成测试
- [ ] 更新相关文档或代码注释
- [ ] 检查同类代码是否存在相同模式的问题
```
