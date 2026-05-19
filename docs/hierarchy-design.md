# 层级设计 + 管理页面

> 版本: 1.0.0 | 最后更新: 2026-05-08

## 1. 层级模型设计

### 1.1 概述

系统采用树形层级结构管理电表设备，支持典型的工厂组织结构：
工厂 → 车间 → 产线 → 设备组 → 电表

### 1.2 数据模型

```typescript
interface HierarchyNode {
  id: number;
  parentId: number | null;       // 父节点 ID，null 表示根节点
  path: string;                   // 物化路径，如 "/1/3/15"
  name: string;                   // 节点名称
  level: number;                  // 层级深度，根节点 level=1
  sortOrder: number;              // 排序序号
  nodeType: "org" | "meter";     // 节点类型
  meterId: number | null;         // 关联电表 ID（nodeType=meter 时）
  createdAt: Date;
  updatedAt: Date;
}
```

### 1.3 物化路径规则

- 路径格式: `/根ID/父ID/.../当前ID`
- 通过路径可快速查询子树: `WHERE path LIKE '/1/3/%'`
- 节点移动时需更新自身及所有子节点的 path

### 1.4 约束条件

| 约束 | 值 | 说明 |
|------|-----|------|
| 最大深度 | 8 层 | 防止过度嵌套 |
| 名称最大长度 | 50 字符 | 显示友好 |
| 同级名称唯一 | parentId + name UNIQUE | 同级不可重名 |
| 根节点 | parentId = NULL | 允许多根节点 |

## 2. 层级操作

### 2.1 节点 CRUD

| 操作 | API | 校验规则 |
|------|-----|----------|
| 创建节点 | POST /api/hierarchy | 名称非空、父节点存在、深度不超限 |
| 更新节点 | PUT /api/hierarchy/:id | 仅允许修改名称和排序 |
| 删除节点 | DELETE /api/hierarchy/:id | 无子节点、无关联电表时才允许删除 |
| 查询子树 | GET /api/hierarchy?parentId= | 返回指定节点下的完整树 |

### 2.2 节点移动

```
PUT /api/hierarchy/:id/move
Body: { targetParentId: number, position: number }

校验:
1. 目标父节点存在
2. 目标深度不超过最大深度（需计算移动后的子树深度）
3. 目标不是自身或自身的子节点（防止环路）
```

### 2.3 电表挂载

```
POST /api/hierarchy/attach-meter
Body: { meterId: number, parentNodeId: number }
```

挂载时自动创建 `nodeType="meter"` 的叶子节点。

## 3. 管理页面设计

### 3.1 页面布局

```
┌─────────────────────────────────────────────────┐
│  层级管理                                         │
├──────────────┬──────────────────────────────────┤
│   树形导航    │         详情 / 操作区              │
│              │                                  │
│  📁 一车间   │   节点名称: [一车间         ]      │
│   📁 产线A  │   父节点:   工厂总部               │
│    📄 电表1 │   电表数:   5 台                   │
│    📄 电表2 │   子节点:   3 个                    │
│   📁 产线B  │                                  │
│  📁 二车间   │   [保存]  [删除]  [添加子节点]    │
│              │                                  │
│ [+ 新增]    │   ─── 关联电表 ───                │
│             │   [电表列表表格]                   │
│             │   [+ 挂载电表]  [解除挂载]         │
└──────────────┴──────────────────────────────────┘
```

### 3.2 树形导航交互

| 操作 | 交互方式 |
|------|----------|
| 展开/折叠 | 点击箭头图标 |
| 选中节点 | 点击节点名称，右侧展示详情 |
| 右键菜单 | 新增子节点、重命名、上移/下移、删除 |
| 拖拽移动 | 拖拽节点到目标父节点，弹出确认框 |
| 搜索定位 | 顶部搜索框，输入名称模糊搜索并高亮定位 |

### 3.3 右键菜单

```
┌──────────────┐
│ ➕ 添加子节点  │
│ ✏️ 重命名     │
│ ⬆️ 上移       │
│ ⬇️ 下移       │
│ 🗑️ 删除       │
│──────────────│
│ 📋 复制节点   │
│ 📌 在此挂载电表│
└──────────────┘
```

### 3.4 电表挂载流程

1. 在树中选中目标组织节点
2. 点击「挂载电表」按钮
3. 弹出电表选择弹窗（表格 + 搜索 + 多选）
4. 确认后批量创建叶子节点并关联电表

### 3.5 状态管理（Zustand）

```typescript
interface HierarchyStore {
  tree: TreeNode[];                    // 完整树数据
  selectedNode: TreeNode | null;       // 当前选中
  expandedKeys: number[];              // 展开的节点 ID

  loadTree: () => Promise<void>;
  selectNode: (node: TreeNode) => void;
  toggleExpand: (nodeId: number) => void;
  addNode: (parentId: number, name: string) => Promise<void>;
  updateNode: (id: number, data: Partial<HierarchyNode>) => Promise<void>;
  deleteNode: (id: number) => Promise<void>;
  moveNode: (id: number, targetParentId: number, pos: number) => Promise<void>;
  attachMeters: (parentId: number, meterIds: number[]) => Promise<void>;
  detachMeter: (nodeId: number) => Promise<void>;
}
```

## 4. 能源层级统计

选中任意层级节点时，展示该节点下所有电表的用电汇总：

```
┌─────────────────────────────────────────────┐
│  一车间 - 用电统计                           │
├─────────────────────────────────────────────┤
│  今日用电                                     │
│  总: 1,250.5 kWh                            │
│  ┌──────────────────────────────────────┐   │
│  │     峰: 450.2 kWh  ████████████      │   │
│  │     平: 520.8 kWh  ██████████████    │   │
│  │     谷: 279.5 kWh  ████████          │   │
│  └──────────────────────────────────────┘   │
│                                              │
│  今日电费: ¥1,087.36                         │
│  本月累计: 28,560 kWh / ¥24,893.20          │
│                                              │
│  [查看详细报表]                               │
└─────────────────────────────────────────────┘
```

## 5. 前端路由

```typescript
// src/frontend/App.tsx
const routes = [
  { path: "/",           component: Dashboard },
  { path: "/hierarchy",  component: HierarchyPage },
  { path: "/meters",     component: MeterList },
  { path: "/meters/:id", component: MeterDetail },
  { path: "/billing",    component: BillingPage },
  { path: "/reports",    component: ReportsPage },
  { path: "/alerts",     component: AlertPage },
  { path: "/system",     component: SystemSettings },
];
```
