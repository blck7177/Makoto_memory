# Revenue Model - 收入模型

## 1. 核心方程

### 1.1 月度收入总方程
```
Revenue(t) = MRR(t) + NRR(t)
```
- `MRR(t)`: Monthly Recurring Revenue - 月度经常性收入
- `NRR(t)`: New Revenue Recognition - 新增预付费收入确认

### 1.2 MRR计算方程
```
MRR(t) = Σ[i=0 to 6+] Ci(t-1) × conversion_rate[i] × ARPU[i]
```
- `Ci(t-1)`: t-1期第i个cohort的用户数（从Cohort Model继承）
- `conversion_rate[i]`: 第i个cohort的付费转化率
- `ARPU[i]`: 第i个cohort的平均每用户收入

### 1.3 ARPU计算方程
```
ARPU[cohort] = Σ[tier] Σ[cycle] (
    base_price[tier] ×
    tier_dist[cohort][tier] ×
    cycle_dist[cohort][cycle] ×
    effective_discount[cycle]
)
```
- `base_price[tier]`: 各层级基础月价
- `tier_dist[cohort][tier]`: cohort内层级分布
- `cycle_dist[cohort][cycle]`: cohort内支付周期分布
- `effective_discount[cycle]`: 周期等效折扣率

### 1.4 收入确认方程
```
NRR(t) = prepaid_pool(t) / remaining_months(t)
prepaid_pool(t) = Σ[annual_payments(t) + quarterly_payments(t)]
```
- 预付费按月摊销确认收入

## 2. 参数体系

### 2.1 付费转化率矩阵
```
conversion_rates = [
    0.02,  # C0: 新用户 - 2%（观望期）
    0.05,  # C1: 1月龄 - 5%（初步了解）
    0.08,  # C2: 2月龄 - 8%（建立信任）
    0.10,  # C3: 3月龄 - 10%（稳定转化）
    0.11,  # C4: 4月龄 - 11%
    0.12,  # C5: 5月龄 - 12%
    0.15   # C6+: 成熟用户 - 15%（高忠诚度）
]
```

### 2.2 定价层级系统
```
tiers = {
    'basic':    { price: 29,  multiplier: 1.0 },   # 基础版
    'standard': { price: 99,  multiplier: 3.4 },   # 标准版
    'premium':  { price: 299, multiplier: 10.3 }   # 高级版
}
```
- 价格单位：元/月
- multiplier用于快速调整相对价格

### 2.3 Cohort层级分布矩阵
```
tier_distribution[cohort][tier] =
           [Basic,  Standard, Premium]
    C0:    [0.80,   0.18,     0.02]    # 新用户：80%选基础版
    C1:    [0.75,   0.22,     0.03]
    C2:    [0.70,   0.25,     0.05]
    C3:    [0.65,   0.28,     0.07]
    C4:    [0.60,   0.30,     0.10]
    C5:    [0.55,   0.33,     0.12]
    C6+:   [0.50,   0.35,     0.15]    # 成熟用户：更多选择高级版
```
- 随着用户成熟度增加，高层级占比逐渐提高
- 每行总和必须等于1.0

### 2.4 支付周期分布矩阵
```
cycle_distribution[cohort][cycle] =
           [Monthly, Quarterly, Annual]
    C0:    [0.90,    0.08,      0.02]   # 新用户：90%月付
    C1:    [0.85,    0.12,      0.03]
    C2:    [0.75,    0.18,      0.07]
    C3:    [0.65,    0.22,      0.13]
    C4:    [0.55,    0.25,      0.20]
    C5:    [0.45,    0.28,      0.27]
    C6+:   [0.35,    0.30,      0.35]   # 成熟用户：35%年付
```
- 新用户偏好月付（降低风险）
- 成熟用户偏好长期付费（享受折扣）

### 2.5 支付周期折扣系统
```
cycle_discounts = {
    'monthly':   1.00,  # 无折扣
    'quarterly': 0.90,  # 10%折扣
    'annual':    0.80   # 20%折扣
}
```
- 折扣应用于基础月价
- 实际付费 = base_price × months × discount

## 3. 动态计算示例

### 3.1 单Cohort ARPU计算
以C3（3月龄用户）为例：
```
ARPU[C3] = (29×0.65×0.65×1.00) + (29×0.65×0.22×0.90) + (29×0.65×0.13×0.80) +
           (99×0.28×0.65×1.00) + (99×0.28×0.22×0.90) + (99×0.28×0.13×0.80) +
           (299×0.07×0.65×1.00) + (299×0.07×0.22×0.90) + (299×0.07×0.13×0.80)
         = 12.26 + 3.74 + 1.96 +    # Basic层级
           18.02 + 5.49 + 2.88 +    # Standard层级
           13.61 + 4.15 + 2.18       # Premium层级
         = 64.29 元/月
```

### 3.2 月度MRR计算
假设t-1期Cohort分布为：
```
C0: 10,000, C1: 9,000, C2: 8,280, C3: 7,783,
C4: 7,394,  C5: 7,098, C6+: 344,253

MRR(t) = 10,000×0.02×ARPU[0] + 9,000×0.05×ARPU[1] + ...
       = 各cohort付费用户数 × 各cohort ARPU之和
```

## 4. 收入确认机制

### 4.1 预付费处理
```
当用户选择年付或季付时：
1. 立即记录预付总额到 prepaid_pool
2. 按月摊销确认收入

示例：
用户年付 299×12×0.8 = 2,870.4元
- 立即收款：2,870.4元
- 月度确认：2,870.4/12 = 239.2元/月

注：流失用户已通过t-1期用户数自动处理，无需额外考虑
```


## 5. 关键指标

### 5.1 核心指标
```
- Total MRR: 总月度经常性收入
- ARPU: 平均每用户收入
- ARPPU: 平均每付费用户收入 = MRR / paying_users
- Conversion Rate: 整体付费转化率
- LTV: 用户生命周期价值 = ARPU / churn_rate
```

### 5.2 增长指标
```
- MRR Growth Rate: (MRR(t) - MRR(t-1)) / MRR(t-1)
- Net Revenue Retention: 考虑升级/降级后的收入留存
- Revenue Churn: 流失用户带走的收入占比
```

### 5.3 分层指标
```
tier_metrics = {
    basic:    { users, MRR, ARPU, retention },
    standard: { users, MRR, ARPU, retention },
    premium:  { users, MRR, ARPU, retention }
}
```

## 6. 模型假设与约束

### 6.1 核心假设
1. **时间延迟**：t月收入基于t-1月用户（1月延迟）
2. **归一化处理**：所有支付周期归一化为月付等价
3. **流失自动处理**：t期基于t-1期用户数，已包含t-2到t-1的流失影响
4. **稳定性假设**：价格和折扣在模拟期间保持不变
5. **比例覆盖**：层级分布比例已涵盖用户升降级行为

### 6.2 约束条件
```
1. Σ tier_dist[cohort] = 1.0  # 层级分布归一
2. Σ cycle_dist[cohort] = 1.0  # 周期分布归一
3. 0 ≤ conversion_rate ≤ 1.0   # 转化率范围
4. discount ≤ 1.0              # 折扣不超过100%
```

### 6.3 边界处理
```
- 首月（t=1）：Revenue(1) = 0（无t-1期用户）
- 次月开始（t≥2）：基于t-1期用户产生收入
- 负增长：MRR可以下降（用户流失>新增付费）
```

## 7. 稳态分析

### 7.1 稳态MRR
```
设稳态用户分布已知（从Cohort Model），则：
MRR_steady = Σ C_steady[i] × conversion_rate[i] × ARPU[i]
```

### 7.2 稳态验证
```
验证条件：
1. 新增付费收入 = 流失付费收入
2. 付费用户增长率 = 0
3. Revenue Growth Rate → 0
```

## 8. 敏感性分析参数

### 8.1 可调参数
```javascript
adjustable_params = {
    // 价格调整
    price_multiplier: 1.0,        // 全局价格倍数
    tier_price_ratio: [1, 3.4, 10.3],  // 层级价格比例

    // 折扣调整
    quarterly_discount: 0.10,     // 季付折扣率
    annual_discount: 0.20,        // 年付折扣率

    // 转化率调整
    conversion_boost: 0,          // 转化率提升（百分点）

    // 分布调整模式
    distribution_mode: 'default' | 'aggressive' | 'conservative'
}
```

### 8.2 场景模拟
```
scenarios = {
    'conservative': {  // 保守场景
        conversion_rates: base_rates * 0.8,
        premium_ratio: base_ratio * 0.7
    },
    'base': {         // 基准场景
        conversion_rates: base_rates,
        premium_ratio: base_ratio
    },
    'optimistic': {   // 乐观场景
        conversion_rates: base_rates * 1.2,
        premium_ratio: base_ratio * 1.3
    }
}
```

## 9. 实施注意事项

1. **数据精度**：金额计算保留2位小数，百分比保留4位
2. **缓存策略**：ARPU可预计算并缓存，分布改变时更新
3. **审计跟踪**：记录所有价格调整和升降级操作
4. **预测准确性**：定期回测模型预测vs实际收入
5. **退款处理**：建立明确的退款政策和会计处理
6. **汇率考虑**：如涉及多币种，需要汇率转换机制

## 10. 与其他模型的接口

### 10.1 输入（从其他模型）
```
From User Model:
- total_users(t)
- Δusers(t)

From Cohort Model:
- cohort_vector(t) = [C0, C1, C2, C3, C4, C5, C6+]
- churn_rates by cohort
```

### 10.2 输出（供其他模型使用）
```
To Financial Model:
- MRR(t)
- Cash_collected(t)  # 实际现金流
- Deferred_revenue(t) # 递延收入

To Metrics Dashboard:
- ARPU, ARPPU, LTV
- Conversion rates
- Revenue growth metrics
```