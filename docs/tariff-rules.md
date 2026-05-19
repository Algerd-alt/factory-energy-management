# 电价规则

> 版本: 3.0.0 | 最后更新: 2026-05-08
> 适用地区: 江西省南昌市 | 电压等级: 110KV | 计费方式: 两部制（最大需量）| 电价模式: 单一电价

---

## 一、两部制电价结构

总电费 = 基本电费（需量电费） + 电度电费（单一电价）

### 1. 基本电费（按最大需量计费）

```
基本电费 = 最大需量(kW) × 需量电价
```

**江西省110KV工业用户标准**：
- **需量电价**: 39.1 元/千瓦·月
- **变压器容量电价（备选）**: 24.4 元/千伏安·月

### 2. 电度电费（单一固定电价）

```
电度电费 = 总用电量(kWh) × 固定电价
```

**江西省110KV工业用户标准**（2025年5月）：

| 项目 | 电价（元/kWh） |
|------|---------------|
| 固定单价 | 0.5774835 |

---

## 二、计费计算逻辑

### 2.1 基本电费计算

```typescript
interface BasicChargeParams {
  maxDemand: number;      // 最大需量 (kW)
  demandPrice?: number;   // 需量电价，默认 39.1 元/kW·月
}

function calculateBasicCharge(params: BasicChargeParams): number {
  const demandPrice = params.demandPrice ?? 39.1;
  return params.maxDemand * demandPrice;
}
```

### 2.2 电度电费计算

```typescript
interface EnergyChargeParams {
  totalEnergy: number;    // 总用电量 (kWh)
  unitPrice?: number;     // 固定单价，默认 0.5774835 元/kWh
}

const FIXED_UNIT_PRICE = 0.5774835;  // 固定单价

function calculateEnergyCharge(params: EnergyChargeParams): number {
  const unitPrice = params.unitPrice ?? FIXED_UNIT_PRICE;
  return params.totalEnergy * unitPrice;
}
```

### 2.3 总电费计算

```typescript
interface BillingResult {
  basicCharge: number;    // 基本电费
  energyCharge: number;   // 电度电费
  totalCharge: number;    // 总电费
}

function calculateTotalBill(maxDemand: number, totalEnergy: number): BillingResult {
  const basicCharge = calculateBasicCharge({ maxDemand });
  const energyCharge = calculateEnergyCharge({ totalEnergy });
  return {
    basicCharge,
    energyCharge,
    totalCharge: basicCharge + energyCharge
  };
}
```

### 2.4 特殊规则

1. **需量超标加倍**：实际最大需量超过合同核定值 5% 时，超出部分加倍收取
2. **低于 40% 核定**：实际最大需量低于变压器容量总和 40% 时，按 40% 核定

---

## 三、示例计算

假设某工厂：
- 合同最大需量：1000 kW
- 当月实际最大需量：950 kW（未超标）
- 当月用电量：150,000 kWh

```
基本电费 = 950 kW × 39.1 元/kW·月 = 37,145 元

电度电费 = 150,000 kWh × 0.5774835 元/kWh = 86,622.53 元

总电费 = 37,145 + 86,622.53 = 123,767.53 元
```

---

## 四、执行文件

- 输配电价执行依据：赣发改价管〔2023〕299号
- 代理购电价格：国网江西省电力有限公司月度公告
