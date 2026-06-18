import type { CohortModelParameters, CohortDistribution, PredictionData } from '../stores/modelStore';

/**
 * 根据曲线类型和参数生成流失率数组
 */
export function generateChurnRates(params: CohortModelParameters['curveParams'], curveType: CohortModelParameters['curveType']): number[] {
  const { maxChurn, minChurn, decayRate } = params;
  const rates: number[] = [];

  for (let i = 0; i < 7; i++) {
    if (curveType === 'exponential') {
      // r(i) = r_min + (r_max - r_min) × exp(-α × i)
      rates.push(minChurn + (maxChurn - minChurn) * Math.exp(-decayRate * i));
    } else if (curveType === 'linear') {
      // Linear decay from max to min
      const step = (maxChurn - minChurn) / 6;
      rates.push(maxChurn - step * i);
    } else {
      // Custom - will be set directly
      rates.push(maxChurn - ((maxChurn - minChurn) * i / 6));
    }
  }

  return rates;
}

/**
 * 计算加权平均流失率
 */
export function calculateWeightedChurn(cohorts: Omit<CohortDistribution, 'month' | 'validation'>[], churnRates: number[]): number {
  let totalUsers = 0;
  let totalChurn = 0;

  cohorts.forEach((cohort) => {
    const users = [cohort.C0, cohort.C1, cohort.C2, cohort.C3, cohort.C4, cohort.C5, cohort.C6Plus];
    users.forEach((userCount, index) => {
      totalUsers += userCount;
      totalChurn += userCount * churnRates[index];
    });
  });

  return totalUsers > 0 ? totalChurn / totalUsers : 0;
}

/**
 * 等比缩放流失率以满足目标加权平均
 */
export function proportionalRebalance(
  currentRates: number[],
  currentCohorts: Omit<CohortDistribution, 'month' | 'validation'>[],
  targetAverage: number = 0.05
): number[] {
  const currentWeighted = calculateWeightedChurn(currentCohorts, currentRates);

  if (currentWeighted === 0) return currentRates;

  const scale = targetAverage / currentWeighted;
  return currentRates.map(r => Math.min(Math.max(r * scale, 0), 1)); // Clamp between 0 and 1
}

/**
 * 单点调整并重新平衡其他流失率
 */
export function singlePointRebalance(
  currentRates: number[],
  fixedIndex: number,
  newValue: number,
  cohortSizes: number[],
  targetAverage: number = 0.05
): number[] {
  const newRates = [...currentRates];
  newRates[fixedIndex] = newValue;

  // 计算总用户数
  const totalUsers = cohortSizes.reduce((a, b) => a + b, 0);

  // 如果没有用户，返回原始率
  if (totalUsers === 0) return currentRates;

  // 计算当前除了固定点外的其他cohort的加权流失贡献
  let otherWeightedChurn = 0;
  let otherTotalUsers = 0;
  for (let i = 0; i < currentRates.length; i++) {
    if (i !== fixedIndex) {
      otherWeightedChurn += currentRates[i] * cohortSizes[i];
      otherTotalUsers += cohortSizes[i];
    }
  }

  // 如果没有其他用户，返回
  if (otherTotalUsers === 0) return newRates;

  // 计算固定点的贡献
  const fixedContribution = newValue * cohortSizes[fixedIndex];
  const targetTotal = targetAverage * totalUsers;

  // 计算其他cohort需要承担的总流失
  const remainingChurn = targetTotal - fixedContribution;

  // 如果剩余流失为负，将其他流失率按比例缩小到0
  if (remainingChurn < 0) {
    for (let i = 0; i < newRates.length; i++) {
      if (i !== fixedIndex) {
        newRates[i] = 0;
      }
    }
    return newRates;
  }

  // 计算缩放因子，保持其他cohort的相对比例
  const currentOtherChurn = otherWeightedChurn;

  // 如果当前其他流失为0，则按照原始比例分配
  if (currentOtherChurn === 0) {
    // 使用默认的递减模式
    const defaultRates = [0.10, 0.08, 0.06, 0.05, 0.04, 0.03, 0.02];
    let defaultSum = 0;
    for (let i = 0; i < newRates.length; i++) {
      if (i !== fixedIndex) {
        defaultSum += defaultRates[i] * cohortSizes[i];
      }
    }

    if (defaultSum > 0) {
      const scale = remainingChurn / defaultSum;
      for (let i = 0; i < newRates.length; i++) {
        if (i !== fixedIndex) {
          newRates[i] = defaultRates[i] * scale;
          newRates[i] = Math.min(Math.max(newRates[i], 0), 1);
        }
      }
    }
  } else {
    // 按比例缩放其他cohort的流失率
    const scale = remainingChurn / currentOtherChurn;

    for (let i = 0; i < newRates.length; i++) {
      if (i !== fixedIndex) {
        newRates[i] = currentRates[i] * scale;
        // Clamp between 0 and 1
        newRates[i] = Math.min(Math.max(newRates[i], 0), 1);
      }
    }
  }

  return newRates;
}

/**
 * 验证权重数组，确保和为1
 */
export function validateWeights(weights: number[]): boolean {
  const sum = weights.reduce((a, b) => a + b, 0);
  return Math.abs(sum - 1.0) < 0.001; // 允许小误差
}

/**
 * 归一化权重数组，使其和为1
 */
export function normalizeWeights(weights: number[]): number[] {
  if (!weights || weights.length === 0) {
    // 如果没有权重，返回默认的7个权重
    return [0.30, 0.25, 0.20, 0.10, 0.08, 0.05, 0.02];
  }
  const sum = weights.reduce((a, b) => a + b, 0);
  if (sum === 0) return weights.map(() => 1 / weights.length);
  return weights.map(w => w / sum);
}

/**
 * 分配流失量到各个cohort
 */
function allocateChurnToCohorts(
  totalChurnTarget: number,
  cohortSizes: number[],
  weights: number[]
): number[] {
  // 初始分配：按权重分配流失量
  const plannedChurns = weights.map(w => totalChurnTarget * w);
  const actualChurns = new Array(7).fill(0);
  let unallocated = 0;

  // 第一轮：分配不超过实际人数的流失
  for (let i = 0; i < 7; i++) {
    if (cohortSizes[i] === 0) {
      // 该cohort没有人，无法流失
      unallocated += plannedChurns[i];
    } else if (plannedChurns[i] <= cohortSizes[i]) {
      // 可以按计划流失
      actualChurns[i] = plannedChurns[i];
    } else {
      // 超过实际人数，最多流失全部
      actualChurns[i] = cohortSizes[i];
      unallocated += plannedChurns[i] - cohortSizes[i];
    }
  }

  // 第二轮：如果有未分配的流失量，按剩余容量比例重新分配
  if (unallocated > 0.01) { // 有显著的未分配量
    const availableCapacity: number[] = [];
    let totalCapacity = 0;

    for (let i = 0; i < 7; i++) {
      const capacity = cohortSizes[i] - actualChurns[i];
      availableCapacity[i] = capacity;
      totalCapacity += capacity;
    }

    if (totalCapacity > 0) {
      // 按剩余容量比例分配
      for (let i = 0; i < 7; i++) {
        if (availableCapacity[i] > 0) {
          const additionalChurn = unallocated * (availableCapacity[i] / totalCapacity);
          actualChurns[i] += Math.min(additionalChurn, availableCapacity[i]);
        }
      }
    }
  }

  return actualChurns;
}

/**
 * 计算cohort分布 - Cohort-Driven模式（独立流失率）
 */
export function calculateCohortIndependent(
  newUsersPerMonth: number[],  // 每月新增用户数组
  churnRates: number[]          // 各cohort的独立流失率
): {
  distributions: CohortDistribution[],
  totalUsers: number[],
  totalChurned: number[]
} {
  const distributions: CohortDistribution[] = [];
  const totalUsers: number[] = [];
  const totalChurned: number[] = [];

  // 初始化cohort状态
  let cohortState = {
    C0: 0,
    C1: 0,
    C2: 0,
    C3: 0,
    C4: 0,
    C5: 0,
    C6Plus: 0
  };

  for (let month = 0; month < newUsersPerMonth.length; month++) {
    const newUsers = newUsersPerMonth[month];
    let monthlyChurned = 0;

    if (month === 0) {
      // 第一个月：只有新用户，没有流失
      cohortState = {
        C0: newUsers,
        C1: 0,
        C2: 0,
        C3: 0,
        C4: 0,
        C5: 0,
        C6Plus: 0
      };
      monthlyChurned = 0;
    } else {
      // 计算各cohort的流失
      const churned = [
        cohortState.C0 * churnRates[0],  // C0流失
        cohortState.C1 * churnRates[1],  // C1流失
        cohortState.C2 * churnRates[2],  // C2流失
        cohortState.C3 * churnRates[3],  // C3流失
        cohortState.C4 * churnRates[4],  // C4流失
        cohortState.C5 * churnRates[5],  // C5流失
        cohortState.C6Plus * churnRates[6] // C6+流失
      ];

      monthlyChurned = churned.reduce((sum, c) => sum + c, 0);

      // 应用流失进行状态转移
      cohortState = {
        C0: newUsers,                                    // 当月新增用户
        C1: cohortState.C0 * (1 - churnRates[0]),       // C0存活变成C1
        C2: cohortState.C1 * (1 - churnRates[1]),       // C1存活变成C2
        C3: cohortState.C2 * (1 - churnRates[2]),       // C2存活变成C3
        C4: cohortState.C3 * (1 - churnRates[3]),       // C3存活变成C4
        C5: cohortState.C4 * (1 - churnRates[4]),       // C4存活变成C5
        C6Plus: cohortState.C6Plus * (1 - churnRates[6]) + cohortState.C5 * (1 - churnRates[5])  // C6+保留 + C5进入
      };
    }

    // 计算总数
    const total = Object.values(cohortState).reduce((a, b) => a + b, 0);
    totalUsers.push(total);
    totalChurned.push(monthlyChurned);

    // 计算加权流失率
    const weightedChurn = total > 0 ? monthlyChurned / total : 0;

    distributions.push({
      month: month + 1,
      ...cohortState,
      totalUsers: total,
      weightedChurn,
      validation: {
        expectedTotal: total,  // 在cohort-driven模式下，这就是期望值
        deviation: 0,          // 没有偏差
        isValid: true
      }
    });
  }

  return { distributions, totalUsers, totalChurned };
}

/**
 * 计算cohort分布 - 基于User Model的总流失量和权重进行分配
 */
export function calculateCohortDistributions(
  userPredictions: PredictionData[],
  churnWeights: number[],
  constraintMode: CohortModelParameters['constraintMode']
): CohortDistribution[] {
  const distributions: CohortDistribution[] = [];

  // 初始化cohort状态
  let cohortState = {
    C0: 0,
    C1: 0,
    C2: 0,
    C3: 0,
    C4: 0,
    C5: 0,
    C6Plus: 0
  };

  // 确保权重存在且归一化
  const normalizedWeights = normalizeWeights(churnWeights || [0.30, 0.25, 0.20, 0.10, 0.08, 0.05, 0.02]);

  for (let month = 0; month < userPredictions.length; month++) {
    const newUsers = userPredictions[month].newUsers;
    const totalChurnTarget = userPredictions[month].churnedUsers; // 从User Model获取总流失目标

    let newState;

    if (month === 0) {
      // 第一个月：只有新用户，没有流失
      newState = {
        C0: newUsers,
        C1: 0,
        C2: 0,
        C3: 0,
        C4: 0,
        C5: 0,
        C6Plus: 0
      };
    } else {
      // 当前各cohort的人数
      const cohortSizes = [
        cohortState.C0,     // C0 -> C1 transition
        cohortState.C1,     // C1 -> C2 transition
        cohortState.C2,     // C2 -> C3 transition
        cohortState.C3,     // C3 -> C4 transition
        cohortState.C4,     // C4 -> C5 transition
        cohortState.C5,     // C5 -> C6+ transition
        cohortState.C6Plus  // C6+ retention
      ];

      // 使用权重分配流失量
      const actualChurns = allocateChurnToCohorts(totalChurnTarget, cohortSizes, normalizedWeights);

      // 应用流失进行状态转移
      newState = {
        C0: newUsers,                               // 当月新增用户（不流失）
        C1: cohortState.C0 - actualChurns[0],      // C0减去流失变成C1
        C2: cohortState.C1 - actualChurns[1],      // C1减去流失变成C2
        C3: cohortState.C2 - actualChurns[2],      // C2减去流失变成C3
        C4: cohortState.C3 - actualChurns[3],      // C3减去流失变成C4
        C5: cohortState.C4 - actualChurns[4],      // C4减去流失变成C5
        C6Plus: cohortState.C6Plus - actualChurns[6] + cohortState.C5 - actualChurns[5]  // C6+保留 + C5进入
      };
    }

    // 计算总数和验证
    const totalCalc = Object.values(newState).reduce((a, b) => a + b, 0);
    const expectedTotal = userPredictions[month].totalUsers;
    const deviation = Math.abs(totalCalc - expectedTotal) / expectedTotal;

    // 计算实际加权流失率（用于展示）
    let weightedChurn = 0;
    if (month === 0) {
      // 第一个月没有流失
      weightedChurn = 0;
    } else {
      // 基于实际流失计算加权流失率
      const actualChurn = totalChurnTarget;
      const previousTotal = userPredictions[month - 1].totalUsers;
      weightedChurn = previousTotal > 0 ? actualChurn / previousTotal : 0;
    }

    // 不再需要严格模式调整，因为我们已经精确匹配了流失量
    let finalState = newState;

    distributions.push({
      month: month + 1,
      ...finalState,
      totalUsers: totalCalc,
      weightedChurn,
      validation: {
        expectedTotal,
        deviation: deviation * 100, // 转换为百分比
        isValid: deviation < 0.01 // 1%以内认为有效（应该接近0）
      }
    });

    cohortState = finalState;
  }

  return distributions;
}

/**
 * 从稳态反推流失率
 */
export function calculateDefaultRatesFromSteadyState(
  steadyStateNewUsers: number,
  steadyStateTotalUsers: number,
  targetChurn: number = 0.05
): number[] {
  // 使用调整后的指数衰减模式，确保加权平均接近5%
  const maxChurn = 0.15;  // 提高初始流失率
  const minChurn = 0.03;  // 略微提高成熟用户流失率
  const decayRate = 0.5;

  const baseRates: number[] = [];
  for (let i = 0; i < 7; i++) {
    baseRates.push(minChurn + (maxChurn - minChurn) * Math.exp(-decayRate * i));
  }

  // 计算稳态分布
  const steadyDistribution = calculateSteadyStateDistribution(steadyStateNewUsers, baseRates);

  // 计算当前加权流失率
  const currentWeighted = calculateWeightedChurnFromDistribution(steadyDistribution, baseRates);

  // 缩放以达到目标流失率
  const scale = targetChurn / currentWeighted;
  return baseRates.map(r => Math.min(Math.max(r * scale, 0.01), 0.30)); // 限制在1%-30%之间
}

/**
 * 计算最优的默认流失率（基于稳态分析）
 */
export function calculateOptimalDefaultRates(
  steadyStateNewUsers: number,
  targetChurn: number = 0.05
): number[] {
  // 初始模式：递减的流失率
  let rates = [0.10, 0.08, 0.06, 0.05, 0.04, 0.03, 0.02];

  // 迭代优化，最多10次
  for (let iteration = 0; iteration < 10; iteration++) {
    // 计算稳态分布
    const distribution = calculateSteadyStateDistribution(steadyStateNewUsers, rates);

    // 计算加权流失率
    const cohortArray = Object.values(distribution) as number[];
    const weighted = calculateWeightedChurnFromDistribution(distribution, rates);

    // 如果已经接近目标，返回
    if (Math.abs(weighted - targetChurn) < 0.0001) {
      return rates;
    }

    // 缩放调整，保持相对比例
    const scale = targetChurn / weighted;

    // 应用缩放，但保持合理范围
    rates = rates.map(r => {
      const newRate = r * scale;
      return Math.min(Math.max(newRate, 0.01), 0.30); // 限制在1%-30%
    });
  }

  return rates;
}

/**
 * 根据User Model预测自动调整流失率以达到目标加权平均
 */
export function autoAdjustChurnRates(
  predictions: PredictionData[],
  targetAverage: number = 0.05
): number[] {
  if (predictions.length === 0) {
    // 如果没有预测数据，使用默认稳态计算
    return calculateOptimalDefaultRates(10000, targetAverage);
  }

  // 使用最后的预测作为稳态估计
  const steadyStateNewUsers = predictions[predictions.length - 1].newUsers;

  // 计算最优流失率
  return calculateOptimalDefaultRates(steadyStateNewUsers, targetAverage);
}

/**
 * 计算稳态cohort分布
 */
export function calculateSteadyStateDistribution(newUsers: number, churnRates: number[]) {
  // 计算各cohort的留存率
  const retentions = churnRates.map(r => 1 - r);

  // C0到C5的计算
  let cumulativeRetention = 1;
  const distribution: any = {
    C0: newUsers
  };

  distribution.C1 = newUsers * retentions[0];
  cumulativeRetention *= retentions[0];

  distribution.C2 = newUsers * cumulativeRetention * retentions[1];
  cumulativeRetention *= retentions[1];

  distribution.C3 = newUsers * cumulativeRetention * retentions[2];
  cumulativeRetention *= retentions[2];

  distribution.C4 = newUsers * cumulativeRetention * retentions[3];
  cumulativeRetention *= retentions[3];

  distribution.C5 = newUsers * cumulativeRetention * retentions[4];
  cumulativeRetention *= retentions[4];

  // C6+是累积池，稳态时流入=流出
  // 流入: C5 * (1-r5)
  // 流出: C6+ * r6
  // 稳态: C6+ = C5 * (1-r5) / r6
  const inflowToC6Plus = distribution.C5 * retentions[5];
  distribution.C6Plus = churnRates[6] > 0 ? inflowToC6Plus / churnRates[6] : inflowToC6Plus * 50; // 避免除零

  return distribution;
}

/**
 * 从分布计算加权流失率
 */
function calculateWeightedChurnFromDistribution(distribution: any, churnRates: number[]): number {
  const cohorts = Object.values(distribution) as number[];
  let totalUsers = 0;
  let totalChurn = 0;

  cohorts.forEach((count, index) => {
    totalUsers += count;
    totalChurn += count * churnRates[index];
  });

  return totalUsers > 0 ? totalChurn / totalUsers : 0;
}

/**
 * 格式化流失率为百分比字符串
 */
export function formatChurnRate(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`;
}

/**
 * 获取cohort颜色
 */
export function getCohortColor(index: number): string {
  const colors = [
    '#ef4444', // red - C0 (newest)
    '#f97316', // orange - C1
    '#f59e0b', // amber - C2
    '#84cc16', // lime - C3
    '#22c55e', // green - C4
    '#06b6d4', // cyan - C5
    '#3b82f6'  // blue - C6+ (oldest)
  ];
  return colors[index] || '#9ca3af';
}

/**
 * 获取cohort标签
 */
export function getCohortLabel(index: number): string {
  if (index === 6) return 'C6+ (成熟用户)';
  return `C${index} (${index}月龄)`;
}