# Cohort Model - 用户分群模型（双模式系统）

## 模式概述

Cohort Model支持两种运行模式：
1. **User-Driven Mode（用户驱动模式）**：User Model设定总流失率，Cohort Model按权重分配
2. **Cohort-Driven Mode（Cohort驱动模式）**：Cohort Model独立设定各分群流失率，计算总流失

## 1. 核心方程

### 1.1 Cohort状态向量
```
cohort_vector(t) = [C0(t), C1(t), C2(t), C3(t), C4(t), C5(t), C6+(t)]
```
- `C0(t)`: t期新增用户（当月加入，月龄=0）
- `C1(t)`: t-1期加入的用户（月龄=1）
- `C2(t)`: t-2期加入的用户（月龄=2）
- `C3(t)`: t-3期加入的用户（月龄=3）
- `C4(t)`: t-4期加入的用户（月龄=4）
- `C5(t)`: t-5期加入的用户（月龄=5）
- `C6+(t)`: 6个月及以上用户（成熟用户池）

### 1.2 状态转移方程

#### User-Driven Mode（用户驱动模式）
```
C0(t+1) = Δusers(t+1)                      # 新增（从User Model继承）
total_churn(t) = total_users(t) × global_churn_rate  # 总流失（从User Model继承）

# 按权重分配流失到各Cohort
churned_i(t) = total_churn(t) × (w_i × C_i(t)) / Σ(w_j × C_j(t))

C1(t+1) = C0(t) - churned_0(t)
C2(t+1) = C1(t) - churned_1(t)
C3(t+1) = C2(t) - churned_2(t)
C4(t+1) = C3(t) - churned_3(t)
C5(t+1) = C4(t) - churned_4(t)
C6+(t+1) = C6+(t) - churned_6(t) + C5(t) - churned_5(t)
```

#### Cohort-Driven Mode（Cohort驱动模式）
```
C0(t+1) = Δusers(t+1)                      # 新增（独立计算）
C1(t+1) = C0(t) × (1 - r0)                 # 0→1月龄
C2(t+1) = C1(t) × (1 - r1)                 # 1→2月龄
C3(t+1) = C2(t) × (1 - r2)                 # 2→3月龄
C4(t+1) = C3(t) × (1 - r3)                 # 3→4月龄
C5(t+1) = C4(t) × (1 - r4)                 # 4→5月龄
C6+(t+1) = C6+(t) × (1 - r6) + C5(t) × (1 - r5)  # 成熟池累积

# 计算总流失供User Model使用
total_churn(t) = Σ(C_i(t) × r_i)
```

### 1.3 参数向量

#### User-Driven Mode
```
weight_vector = [w0, w1, w2, w3, w4, w5, w6]
```
- `w0`: C0流失权重（默认0.30）- 权重之和必须为1.0
- `w1`: C1流失权重（默认0.25）
- `w2`: C2流失权重（默认0.20）
- `w3`: C3流失权重（默认0.10）
- `w4`: C4流失权重（默认0.08）
- `w5`: C5流失权重（默认0.05）
- `w6`: C6+流失权重（默认0.02）

#### Cohort-Driven Mode
```
churn_rate_vector = [r0, r1, r2, r3, r4, r5, r6]
```
- `r0`: 新用户首月流失率（默认10%）
- `r1`: 第2个月流失率（默认8%）
- `r2`: 第3个月流失率（默认6%）
- `r3`: 第4个月流失率（默认5%）
- `r4`: 第5个月流失率（默认4%）
- `r5`: 第6个月流失率（默认3%）
- `r6`: 成熟用户流失率（默认2%）

### 1.4 模式切换约束

#### User-Driven → Cohort-Driven
```
切换时：保持User Model的churn_rate为'fixed'模式
验证：Σ(w_i) = 1.0
```

#### Cohort-Driven → User-Driven
```
切换时：User Model的churn_rate切换为'from-cohort'模式
效果：User Model显示计算得出的有效流失率
```

## 2. 参数详解

### 2.1 模式相关参数

#### User-Driven Mode
```
继承参数：
- Δusers(t) = 从User Model计算
- global_churn_rate = User Model设定（默认5%）

权重参数：
- 权重和必须为1.0：Σ(w_i) = 1.0
- 可手动调整各cohort权重分布
- 自动归一化功能确保和为1
```

#### Cohort-Driven Mode
```
独立参数：
- 各cohort流失率独立设定
- 不受User Model流失率约束
- 计算结果反向更新User Model显示

流失率曲线模型：
r(tenure) = r_min + (r_max - r_min) × exp(-α × tenure)

参数范围：
- r_min: 1.7% ~ 3%   # 成熟用户流失率范围
- r_max: 8.7% ~ 15%  # 新用户流失率范围
- α: 0.3 ~ 0.7       # 衰减速度系数
```

### 2.2 默认值设置

#### User-Driven Mode默认权重
```
默认权重分配（和为1.0）：
[0.30, 0.25, 0.20, 0.10, 0.08, 0.05, 0.02]

设计原则：
- 新用户承担更多流失权重
- 成熟用户流失权重较低
- 符合真实用户生命周期模式
```

#### Cohort-Driven Mode默认流失率
```
默认流失率：
[0.10, 0.08, 0.06, 0.05, 0.04, 0.03, 0.02]

设计原则：
- 递减曲线反映用户成熟过程
- 新用户流失率最高（10%）
- 成熟用户流失率最低（2%）
```

## 3. 关键计算

### 3.1 活跃用户
```
active_users(t) = Σ[i=1 to 6+] Ci(t)
                = total_users(t) - C0(t)
```
- C0(t)为当月新增用户，可能尚未完全活跃

### 3.2 验证等式
```
total_users(t) = Σ[i=0 to 6+] Ci(t)
              = C0(t) + C1(t) + C2(t) + C3(t) + C4(t) + C5(t) + C6+(t)
```
- 必须等于User Model的total_users(t)

## 4. 动态平衡算法

### 4.1 User-Driven Mode权重分配
```python
def allocate_churn_to_cohorts(total_churn, cohorts, weights):
    # 归一化权重
    normalized_weights = weights / sum(weights)

    # 计算加权用户数
    weighted_users = [cohorts[i] * normalized_weights[i] for i in range(7)]
    total_weighted = sum(weighted_users)

    # 分配流失
    if total_weighted > 0:
        for i in range(7):
            allocation_ratio = weighted_users[i] / total_weighted
            churned[i] = total_churn * allocation_ratio

    return churned
```

### 4.2 Cohort-Driven Mode流失计算
```python
def calculate_cohort_independent(new_users_array, churn_rates):
    cohorts = [[0] * 7 for _ in range(months)]

    for month in range(months):
        # 新增用户
        cohorts[month][0] = new_users_array[month]

        if month > 0:
            # Cohort演进
            for age in range(1, 7):
                if age < 6:
                    # C1-C5: 从上一月龄演进
                    surviving = cohorts[month-1][age-1] * (1 - churn_rates[age-1])
                    cohorts[month][age] = surviving
                else:
                    # C6+: 累积
                    from_c5 = cohorts[month-1][5] * (1 - churn_rates[5])
                    staying = cohorts[month-1][6] * (1 - churn_rates[6])
                    cohorts[month][6] = from_c5 + staying

    return cohorts
```

## 5. 时间演化示例

### 5.1 Cohort向量演化（前8个月）
假设每月新增10,000用户：

```
t=1: [10000, 0,    0,    0,    0,    0,    0]
     total = 10,000
     
t=2: [10000, 9000, 0,    0,    0,    0,    0]
     total = 19,000
     
t=3: [10000, 9000, 8280, 0,    0,    0,    0]
     total = 27,280
     
t=4: [10000, 9000, 8280, 7783, 0,    0,    0]
     total = 35,063
     
t=5: [10000, 9000, 8280, 7783, 7394, 0,    0]
     total = 42,457
     
t=6: [10000, 9000, 8280, 7783, 7394, 7098, 0]
     total = 49,555
     
t=7: [10000, 9000, 8280, 7783, 7394, 7098, 6883]
     total = 56,438
     
t=8: [10000, 9000, 8280, 7783, 7394, 7098, 13626]
     total = 63,181
     # C6+ = 6883×0.98 + 6883 = 13,626（开始累积）
```

### 5.2 流失率验证（t=7）
```
加权流失 = (10000×10% + 9000×8% + 8280×6% + 7783×5% + 7394×4% + 7098×3% + 6883×2%) / 56438
        = (1000 + 720 + 497 + 389 + 296 + 213 + 138) / 56438
        = 3253 / 56438
        ≈ 5.76% (需要调整以达到5%)
```

## 6. 稳态分析

### 6.1 稳态Cohort分布
```
设稳态新增 = Δ_ss = 10,000

C0_ss = 10,000
C1_ss = 10,000 × 0.90 = 9,000
C2_ss = 9,000 × 0.92 = 8,280
C3_ss = 8,280 × 0.94 = 7,783
C4_ss = 7,783 × 0.95 = 7,394
C5_ss = 7,394 × 0.96 = 7,098
C6+_ss = Σ[n=6 to ∞] 7,098 × 0.97 × 0.98^(n-6)
       = 7,098 × 0.97 / 0.02
       = 344,253

稳态总用户 = 10,000 + 9,000 + 8,280 + 7,783 + 7,394 + 7,098 + 344,253
          = 393,808
```

### 6.2 稳态验证
```
月流失 = 393,808 × 5% = 19,690
月新增 = 10,000 × 2 = 20,000（含病毒传播）
基本平衡 ✓
```

## 7. 可视化控制参数

### 7.1 用户可调参数
```javascript
{
  // 流失率曲线形状
  churn_curve_type: 'exponential' | 'linear' | 'custom',
  
  // 流失率边界
  max_churn: 0.10,  // 新用户流失率上限
  min_churn: 0.02,  // 成熟用户流失率下限
  
  // 约束模式
  constraint_mode: 'strict' | 'warning' | 'proportional'
}
```

### 7.2 监控指标
```javascript
{
  weighted_churn_actual: number,    // 实际加权流失率
  deviation_from_target: number,    // 与5%的偏差
  cohort_distribution: number[],    // 各cohort占比
  total_validation: boolean          // total_users是否匹配
}
```

## 8. 实现注意事项

- **初始化**：前6个月需要特殊处理，因为C6+为空
- **数值精度**：使用浮点数保持精度，展示时再四舍五入
- **约束检查**：每次调整后立即验证加权流失率
- **缓存优化**：稳态分布可以预计算并缓存
- **默认值计算**：必须基于稳态分析，不能使用固定值
- **比例保持**：调整单个流失率时，其他流失率应保持相对比例
- **边界检查**：流失率必须在1%-30%范围内，避免极端值