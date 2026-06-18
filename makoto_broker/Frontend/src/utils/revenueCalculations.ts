import type { RevenueModelParameters, CohortDistribution } from '../stores/modelStore';

/**
 * 计算单个cohort的ARPU
 */
export function calculateCohortARPU(
  cohortIndex: number,
  params: RevenueModelParameters
): number {
  const { tierPrices, tierDistribution, cycleDistribution, cycleDiscounts } = params;

  // Ensure cohortIndex is within bounds
  const validIndex = Math.min(cohortIndex, tierDistribution.length - 1);
  if (validIndex < 0 || !tierDistribution[validIndex] || !cycleDistribution[validIndex]) {
    return 0;
  }

  const tierDist = tierDistribution[validIndex];
  const cycleDist = cycleDistribution[validIndex];

  let arpu = 0;
  const tiers = ['basic', 'standard', 'premium'] as const;
  const cycles = ['monthly', 'quarterly', 'annual'] as const;

  tiers.forEach((tier, ti) => {
    cycles.forEach((cycle, ci) => {
      arpu += tierPrices[tier] * tierDist[ti] * cycleDist[ci] * cycleDiscounts[cycle];
    });
  });

  return arpu;
}

/**
 * 计算月度MRR
 */
export function calculateMRR(
  cohortDist: CohortDistribution,
  params: RevenueModelParameters
): number {
  if (!cohortDist || !params || !params.conversionRates) {
    return 0;
  }

  const cohortVector = [
    cohortDist.C0 || 0,
    cohortDist.C1 || 0,
    cohortDist.C2 || 0,
    cohortDist.C3 || 0,
    cohortDist.C4 || 0,
    cohortDist.C5 || 0,
    cohortDist.C6Plus || 0
  ];

  return cohortVector.reduce((total, users, index) => {
    if (index >= params.conversionRates.length) return total;
    const arpu = calculateCohortARPU(index, params);
    return total + users * params.conversionRates[index] * arpu;
  }, 0);
}

/**
 * 计算付费用户数
 */
export function calculatePayingUsers(
  cohortDist: CohortDistribution,
  params: RevenueModelParameters
): number {
  if (!cohortDist || !params || !params.conversionRates) {
    return 0;
  }

  const cohortVector = [
    cohortDist.C0 || 0,
    cohortDist.C1 || 0,
    cohortDist.C2 || 0,
    cohortDist.C3 || 0,
    cohortDist.C4 || 0,
    cohortDist.C5 || 0,
    cohortDist.C6Plus || 0
  ];

  return cohortVector.reduce((sum, users, index) => {
    if (index >= params.conversionRates.length) return sum;
    return sum + users * params.conversionRates[index];
  }, 0);
}

/**
 * 生成收入预测数据
 */
export function generateRevenueProjections(
  cohortDistributions: CohortDistribution[],
  params: RevenueModelParameters
): Array<{
  month: number;
  mrr: number;
  payingUsers: number;
  arpu: number;
  growth: number;
  c0Revenue: number;
  c1Revenue: number;
  c2Revenue: number;
  c3Revenue: number;
  c4Revenue: number;
  c5Revenue: number;
  c6PlusRevenue: number;
}> {
  if (!cohortDistributions || !params) {
    return [];
  }

  const projections = [];

  for (let month = 1; month <= 36; month++) {
    if (month === 1) {
      // t=1时收入为0
      projections.push({
        month,
        mrr: 0,
        payingUsers: 0,
        arpu: 0,
        growth: 0,
        c0Revenue: 0,
        c1Revenue: 0,
        c2Revenue: 0,
        c3Revenue: 0,
        c4Revenue: 0,
        c5Revenue: 0,
        c6PlusRevenue: 0
      });
      continue;
    }

    // 使用t-1期的cohort分布计算t期收入
    const cohortIndex = Math.min(month - 2, cohortDistributions.length - 1);
    if (cohortIndex < 0 || !cohortDistributions[cohortIndex]) {
      projections.push({
        month,
        mrr: 0,
        payingUsers: 0,
        arpu: 0,
        growth: 0,
        c0Revenue: 0,
        c1Revenue: 0,
        c2Revenue: 0,
        c3Revenue: 0,
        c4Revenue: 0,
        c5Revenue: 0,
        c6PlusRevenue: 0
      });
      continue;
    }

    const cohortDist = cohortDistributions[cohortIndex];

    // 计算每个cohort的收入
    const cohortRevenues = [
      (cohortDist.C0 || 0) * params.conversionRates[0] * calculateCohortARPU(0, params),
      (cohortDist.C1 || 0) * params.conversionRates[1] * calculateCohortARPU(1, params),
      (cohortDist.C2 || 0) * params.conversionRates[2] * calculateCohortARPU(2, params),
      (cohortDist.C3 || 0) * params.conversionRates[3] * calculateCohortARPU(3, params),
      (cohortDist.C4 || 0) * params.conversionRates[4] * calculateCohortARPU(4, params),
      (cohortDist.C5 || 0) * params.conversionRates[5] * calculateCohortARPU(5, params),
      (cohortDist.C6Plus || 0) * params.conversionRates[6] * calculateCohortARPU(6, params),
    ];

    const mrr = cohortRevenues.reduce((sum, rev) => sum + rev, 0);
    const payingUsers = calculatePayingUsers(cohortDist, params);
    const arpu = payingUsers > 0 ? mrr / payingUsers : 0;

    // 计算增长率
    const lastMonth = projections[projections.length - 1];
    const growth = lastMonth && lastMonth.mrr > 0
      ? ((mrr - lastMonth.mrr) / lastMonth.mrr) * 100
      : 0;

    projections.push({
      month,
      mrr: Math.round(mrr),
      payingUsers: Math.round(payingUsers),
      arpu: Math.round(arpu * 100) / 100,
      growth: Math.round(growth * 10) / 10,
      c0Revenue: Math.round(cohortRevenues[0]),
      c1Revenue: Math.round(cohortRevenues[1]),
      c2Revenue: Math.round(cohortRevenues[2]),
      c3Revenue: Math.round(cohortRevenues[3]),
      c4Revenue: Math.round(cohortRevenues[4]),
      c5Revenue: Math.round(cohortRevenues[5]),
      c6PlusRevenue: Math.round(cohortRevenues[6])
    });
  }

  return projections;
}

/**
 * 计算各cohort的收入贡献
 */
export function calculateCohortRevenue(
  cohortDist: CohortDistribution,
  params: RevenueModelParameters
): Array<{
  cohort: string;
  users: number;
  conversionRate: number;
  arpu: number;
  revenue: number;
}> {
  if (!cohortDist || !params || !params.conversionRates) {
    return [];
  }

  const cohortVector = [
    cohortDist.C0 || 0,
    cohortDist.C1 || 0,
    cohortDist.C2 || 0,
    cohortDist.C3 || 0,
    cohortDist.C4 || 0,
    cohortDist.C5 || 0,
    cohortDist.C6Plus || 0
  ];

  return cohortVector.map((users, index) => {
    const conversionRate = index < params.conversionRates.length
      ? params.conversionRates[index] * 100
      : 0;
    const arpu = calculateCohortARPU(index, params);
    const revenue = index < params.conversionRates.length
      ? Math.round(users * params.conversionRates[index] * arpu)
      : 0;

    return {
      cohort: index === 6 ? 'C6+' : `C${index}`,
      users,
      conversionRate,
      arpu: Math.round(arpu * 100) / 100,
      revenue
    };
  });
}