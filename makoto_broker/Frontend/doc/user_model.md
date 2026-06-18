# User Model - 用户增长模型

## 1. 核心方程

### 1.1 新增用户总方程
```
Δusers(t) = Δpaid(t) + Δviral(t)
```
- `Δusers(t)`: t期总新增用户数
- `Δpaid(t)`: t期通过付费渠道获得的新用户数  
- `Δviral(t)`: t期通过病毒传播获得的新用户数

### 1.2 付费获客方程
```
Δpaid(t) = budget(t) / CAC(t)
```
- `budget(t)`: t期市场营销预算（元/月）
- `CAC(t)`: t期客户获取成本（元/用户）

### 1.3 病毒传播方程
```
Δviral(t) = K × Δusers(t-1)
```
- `K`: 病毒传播系数
- `Δusers(t-1)`: 上一期的新增用户数（只有新用户会传播）

### 1.4 用户存量更新
```
total_users(t) = total_users(t-1) + Δusers(t) - churned_users(t)
churned_users(t) = total_users(t-1) × churn_rate
```
- `total_users(t)`: t期末总用户数
- `churned_users(t)`: t期流失的用户数
- `churn_rate`: 月度流失率

## 2. 参数详解

### 2.1 K (病毒传播系数)
```
K = reach × conversion_rate
```
- `reach`: 每个用户分享能触达的人数
  - 假设值：50人
  - 逻辑：朋友圈200人 × 25%看到率 = 50人
- `conversion_rate`: 看到后的转化率
  - 假设值：1% (0.01)
  - 逻辑：朋友推荐的转化率，保守估计
- **K = 50 × 0.01 = 0.5**

### 2.2 CAC (客户获取成本)
```
CAC(t) = CAC_base × (1 + δ × saturation(t))
saturation(t) = total_users(t) / TAM
```
- `CAC_base`: 基础获客成本
  - 初始值：50元/用户
- `δ`: 市场饱和影响系数
  - 建议值：0.5
- `TAM`: 总目标市场
  - 假设：10,000,000用户

### 2.3 Budget (营销预算)
- 初始值：500,000元/月
- 可按融资阶段调整

### 2.4 Churn Rate (流失率)

#### 双模式支持
User Model支持两种流失率模式：

1. **Fixed Mode（固定模式）**
   - 用户直接设定固定流失率
   - 基准值：5%/月
   - 范围：1%-20%
   - 该流失率将应用于所有用户

2. **From-Cohort Mode（从Cohort计算）**
   - 流失率由Cohort Model独立计算
   - 需要Cohort Model处于"Cohort-Driven"模式
   - 显示有效流失率（加权平均）
   - 用户无法直接调整，由cohort分群流失率决定

## 3. 收敛性证明

### 3.1 病毒传播的长期影响
```
总影响 = paid_users × (1 + K + K² + K³ + ...)
      = paid_users × 1/(1-K)
      = paid_users × 2  (当K=0.5时)
```

### 3.2 收敛条件
- 要求：K < 1
- 我们的K = 0.5 < 1 ✓
- 意味着：每个付费用户最终带来1个额外用户

## 4. 时间动力学

- **Paid**: t期预算 → t期获客（瞬时）
- **Viral**: t-1期新用户 → t期传播（1期延迟）
- **Churn**: t期存量 → t期流失（瞬时）

## 5. Aggregate User Model (累积用户模型)

### 5.1 完整递推方程
```
total_users(t) = total_users(t-1) × (1 - churn_rate) + Δpaid(t) + Δviral(t)
```

展开后：
```
total_users(t) = total_users(t-1) × (1 - churn_rate) 
                + budget(t)/CAC(t) 
                + K × Δusers(t-1)
```

### 5.2 进一步展开
```
total_users(t) = total_users(t-1) × (1 - churn_rate) 
                + budget(t)/CAC(t) 
                + K × [budget(t-1)/CAC(t-1) + K × Δusers(t-2)]
```

### 5.3 稳态解（Steady State）
当系统达到稳态时，Δusers(t) = churned_users(t)

```
设稳态新增为 Δ_ss，则：
Δ_ss = budget/CAC + K × Δ_ss

解得：
Δ_ss = (budget/CAC) / (1 - K)
     = 2 × budget/CAC  (当K=0.5时)

稳态总用户数：
total_users_ss = Δ_ss / churn_rate
               = 2 × budget / (CAC × churn_rate)
```

### 5.4 数值示例
假设：
- budget = 500,000元/月
- CAC = 50元/用户
- K = 0.5
- churn_rate = 5%

则：
- 每月付费获客 = 500,000/50 = 10,000用户
- 稳态每月总获客 = 10,000 × 2 = 20,000用户
- 稳态总用户数 = 20,000 / 0.05 = 400,000用户