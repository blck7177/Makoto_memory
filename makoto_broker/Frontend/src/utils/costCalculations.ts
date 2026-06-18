import type { CostModelParameters, CohortDistribution, RevenueModelParameters } from '../stores/modelStore';

/**
 * Calculate token cost for a given number of interactions
 */
function calculateTokenCost(
  interactions: number,
  tokenConfig: {
    avgInputTokens: number;
    avgOutputTokens: number;
    inputPricePerK: number;
    outputPricePerK: number;
  }
): number {
  if (!tokenConfig || !interactions || interactions <= 0) {
    return 0;
  }

  const inputTokens = interactions * (tokenConfig.avgInputTokens || 0);
  const outputTokens = interactions * (tokenConfig.avgOutputTokens || 0);

  const inputCost = (inputTokens / 1000) * (tokenConfig.inputPricePerK || 0);
  const outputCost = (outputTokens / 1000) * (tokenConfig.outputPricePerK || 0);

  return inputCost + outputCost;
}

/**
 * Calculate free user costs
 */
export function calculateFreeUserCost(
  totalUsers: number,
  conversionRates: number[],  // From Revenue Model
  tokenCosts: CostModelParameters['tokenCosts'],
  daysInMonth: number = 30
): number {
  if (!totalUsers || !tokenCosts) return 0;

  // Calculate free users (users who don't convert to paid)
  const averageConversionRate = conversionRates.reduce((sum, rate) => sum + rate, 0) / conversionRates.length;
  const freeUsers = totalUsers * (1 - averageConversionRate);

  // Free users have 20 conversations per day limit
  const conversationsPerDay = Math.min(20, 20); // Capped at 20

  // Calculate conversation cost for free users
  const conversationCost = calculateTokenCost(
    conversationsPerDay * freeUsers * daysInMonth,
    tokenCosts.conversationTokens
  );

  // Calculate memory costs for free users
  let memoryCost = 0;
  if (tokenCosts.memoryTokens && conversationsPerDay > 0) {
    const groupSize = tokenCosts.memoryTokens.groupSize || 10;
    const memoryCallsPerDay = Math.floor(conversationsPerDay / groupSize);
    memoryCost = calculateTokenCost(
      memoryCallsPerDay * freeUsers * daysInMonth,
      tokenCosts.memoryTokens
    );
  }

  // Free users don't have tools or services
  return conversationCost + memoryCost;
}

/**
 * Calculate service costs based on user distribution and usage patterns
 */
export function calculateServiceCost(
  cohortDistribution: CohortDistribution,
  tierDistribution: number[][],  // From Revenue Model (Basic, Standard, Premium)
  serviceUsage: CostModelParameters['serviceUsage'],
  tokenCosts: CostModelParameters['tokenCosts'],
  conversionRates: number[] = [],  // To calculate free users
  daysInMonth: number = 30
): number {
  // Add safety checks
  if (!cohortDistribution || !tierDistribution || !serviceUsage || !tokenCosts) {
    return 0;
  }

  // Ensure serviceUsage has all required properties
  if (!serviceUsage.conversations || !serviceUsage.tools || !serviceUsage.services) {
    return 0;
  }

  const cohortArray = [
    cohortDistribution.C0 || 0,
    cohortDistribution.C1 || 0,
    cohortDistribution.C2 || 0,
    cohortDistribution.C3 || 0,
    cohortDistribution.C4 || 0,
    cohortDistribution.C5 || 0,
    cohortDistribution.C6Plus || 0
  ];

  let totalCost = 0;

  // Calculate costs for each cohort
  for (let cohortIdx = 0; cohortIdx < 7; cohortIdx++) {
    const cohortUsers = cohortArray[cohortIdx];
    const cohortTierDist = tierDistribution[cohortIdx] || [0.33, 0.33, 0.34]; // Default distribution if not available
    const conversionRate = conversionRates[cohortIdx] || 0.05; // Default 5% conversion

    // Calculate free users for this cohort (index 0 in serviceUsage)
    const freeUsers = cohortUsers * (1 - conversionRate);
    if (freeUsers > 0) {
      // Free users: limited to 20 conversations/day, no tools, no services
      const freeConversationsPerDay = Math.min(serviceUsage.conversations?.[cohortIdx]?.[0] || 0, 20);
      const freeConversationCost = calculateTokenCost(
        freeConversationsPerDay * freeUsers * daysInMonth,
        tokenCosts.conversationTokens
      );

      // Memory costs for free users
      let freeMemoryCost = 0;
      if (tokenCosts.memoryTokens && freeConversationsPerDay > 0) {
        const groupSize = tokenCosts.memoryTokens.groupSize || 10;
        const memoryCallsPerDay = Math.floor(freeConversationsPerDay / groupSize);
        freeMemoryCost = calculateTokenCost(
          memoryCallsPerDay * freeUsers * daysInMonth,
          tokenCosts.memoryTokens
        );
      }

      totalCost += freeConversationCost + freeMemoryCost;
    }

    // Calculate costs for paying tiers (Basic=1, Standard=2, Premium=3 in serviceUsage)
    for (let tierIdx = 0; tierIdx < 3; tierIdx++) {
      const usersInTier = cohortUsers * conversionRate * (cohortTierDist[tierIdx] || 0);

      if (usersInTier === 0) continue;

      // Apply tier-based restrictions
      // In serviceUsage array: [0]=Free, [1]=Basic, [2]=Standard, [3]=Premium
      // In tierDistribution: [0]=Basic, [1]=Standard, [2]=Premium
      const serviceUsageIdx = tierIdx + 1; // Shift by 1 since Free is at index 0

      // Calculate conversation costs with safety checks
      let conversationsPerDay = serviceUsage.conversations?.[cohortIdx]?.[serviceUsageIdx] || 0;

      const conversationCost = calculateTokenCost(
        conversationsPerDay * usersInTier * daysInMonth,
        tokenCosts.conversationTokens
      );

      // Calculate tool costs - only for Standard and Premium tiers
      let toolCost = 0;
      if (tierIdx >= 1) { // Standard (tierIdx=1) and Premium (tierIdx=2) have tools
        const toolsPerDay = serviceUsage.tools?.[cohortIdx]?.[serviceUsageIdx] || 0;
        toolCost = calculateTokenCost(
          toolsPerDay * usersInTier * daysInMonth,
          tokenCosts.toolTokens
        );
      }

      // Calculate service costs - only for Premium tier
      let serviceCost = 0;
      if (tierIdx === 2) { // Only Premium (tierIdx=2) has services
        const servicesPerDay = serviceUsage.services?.[cohortIdx]?.[serviceUsageIdx] || 0;
        serviceCost = calculateTokenCost(
          servicesPerDay * usersInTier * daysInMonth,
          tokenCosts.serviceTokens
        );
      }

      // Calculate memory costs - 每10条conversation触发一次memory
      let memoryCost = 0;
      if (tokenCosts.memoryTokens && conversationsPerDay > 0) {
        const groupSize = tokenCosts.memoryTokens.groupSize || 10;
        const memoryCallsPerDay = Math.floor(conversationsPerDay / groupSize);
        memoryCost = calculateTokenCost(
          memoryCallsPerDay * usersInTier * daysInMonth,
          tokenCosts.memoryTokens
        );
      }

      totalCost += conversationCost + toolCost + serviceCost + memoryCost;
    }
  }

  return totalCost;
}

/**
 * Calculate total monthly costs
 */
export function calculateTotalMonthlyCosts(
  marketingBudget: number,
  operationCost: CostModelParameters['operationCost'],
  serverConfigs: CostModelParameters['serverConfigs'],
  serviceCost: number
): {
  total: number;
  breakdown: {
    marketing: number;
    operation: number;
    server: number;
    service: number;
  };
} {
  const marketing = marketingBudget || 0;
  const operation = operationCost
    ? Object.values(operationCost).reduce((sum, cost) => sum + (cost || 0), 0)
    : 0;
  const server = serverConfigs
    ? serverConfigs.reduce((sum, config) => sum + ((config?.pricePerMonth || 0) * (config?.count || 0)), 0)
    : 0;
  const service = serviceCost || 0;

  return {
    total: marketing + operation + server + service,
    breakdown: {
      marketing,
      operation,
      server,
      service
    }
  };
}

/**
 * Calculate runway based on initial fund and monthly projections
 */
export function calculateRunway(
  initialFund: number,
  monthlyProjections: Array<{
    costs: number;
    revenue: number;
  }>
): {
  runwayMonths: number;
  breakEvenMonth: number | null;
  finalBalance: number;
} {
  let balance = initialFund;
  let runwayMonths = 0;
  let breakEvenMonth: number | null = null;

  for (let month = 0; month < monthlyProjections.length; month++) {
    const { costs, revenue } = monthlyProjections[month];
    const netCashFlow = revenue - costs;

    // Check for break-even (first profitable month)
    if (breakEvenMonth === null && netCashFlow > 0) {
      breakEvenMonth = month + 1;
    }

    balance += netCashFlow;

    if (balance > 0) {
      runwayMonths = month + 1;
    } else {
      break;
    }
  }

  // If still have balance after all projections, estimate additional runway
  if (balance > 0 && monthlyProjections.length > 0) {
    const lastMonthBurn = monthlyProjections[monthlyProjections.length - 1].costs -
                          monthlyProjections[monthlyProjections.length - 1].revenue;
    if (lastMonthBurn > 0) {
      runwayMonths += Math.floor(balance / lastMonthBurn);
    }
  }

  return {
    runwayMonths,
    breakEvenMonth,
    finalBalance: balance
  };
}

/**
 * Generate cost projections for multiple months
 */
export function generateCostProjections(
  months: number,
  cohortDistributions: CohortDistribution[],
  userModelBudget: number,
  costParams: CostModelParameters,
  revenueParams: RevenueModelParameters
): Array<{
  month: number;
  costs: number;
  breakdown: {
    marketing: number;
    operation: number;
    server: number;
    service: number;
  };
}> {
  const projections = [];

  // Safety check for parameters
  if (!months || months <= 0) {
    return projections;
  }

  for (let month = 1; month <= months; month++) {
    // Get cohort distribution for this month (or use last available)
    const cohortDist = cohortDistributions?.[month - 1] ||
                      cohortDistributions?.[cohortDistributions.length - 1] ||
                      {
                        month,
                        C0: 0, C1: 0, C2: 0, C3: 0, C4: 0, C5: 0, C6Plus: 0,
                        totalUsers: 0,
                        weightedChurn: 0,
                        validation: { expectedTotal: 0, deviation: 0, isValid: true }
                      };

    // Calculate service cost for this month with safety checks
    const serviceCost = (costParams && revenueParams)
      ? calculateServiceCost(
          cohortDist,
          revenueParams.tierDistribution || [],
          costParams.serviceUsage || { conversations: [], tools: [], services: [] },
          costParams.tokenCosts || {
            conversationTokens: { avgInputTokens: 0, avgOutputTokens: 0, inputPricePerK: 0, outputPricePerK: 0 },
            toolTokens: { avgInputTokens: 0, avgOutputTokens: 0, inputPricePerK: 0, outputPricePerK: 0 },
            serviceTokens: { avgInputTokens: 0, avgOutputTokens: 0, inputPricePerK: 0, outputPricePerK: 0 }
          },
          revenueParams.conversionRates || []
        )
      : 0;

    // Calculate total costs
    const totalCosts = calculateTotalMonthlyCosts(
      userModelBudget || 0,
      costParams?.operationCost || { salaries: 0, office: 0, infrastructure: 0, other: 0 },
      costParams?.serverConfigs || [],
      serviceCost
    );

    projections.push({
      month,
      costs: totalCosts.total,
      breakdown: totalCosts.breakdown
    });
  }

  return projections;
}

/**
 * Helper function to format cost values
 */
export function formatCostValue(value: number, precision: number = 0): string {
  if (value >= 1000000) {
    return `¥${(value / 1000000).toFixed(1)}M`;
  }
  if (value >= 1000) {
    return `¥${(value / 1000).toFixed(precision)}K`;
  }
  return `¥${Math.round(value)}`;
}

/**
 * Calculate cost per user metrics
 */
export function calculateCostPerUser(
  totalCost: number,
  totalUsers: number,
  payingUsers: number
): {
  costPerUser: number;
  costPerPayingUser: number;
} {
  return {
    costPerUser: totalUsers > 0 ? totalCost / totalUsers : 0,
    costPerPayingUser: payingUsers > 0 ? totalCost / payingUsers : 0
  };
}

/**
 * Generate server cost summary
 */
export function getServerCostSummary(serverConfigs: CostModelParameters['serverConfigs']): {
  totalCores: number;
  totalRAM: number;
  totalGPU: number;
  totalServers: number;
  totalMonthlyCost: number;
} {
  if (!serverConfigs || !Array.isArray(serverConfigs)) {
    return {
      totalCores: 0,
      totalRAM: 0,
      totalGPU: 0,
      totalServers: 0,
      totalMonthlyCost: 0
    };
  }

  return serverConfigs.reduce((summary, config) => {
    if (!config) {
      return summary;
    }
    return {
      totalCores: summary.totalCores + ((config.cpu || 0) * (config.count || 0)),
      totalRAM: summary.totalRAM + ((config.ram || 0) * (config.count || 0)),
      totalGPU: summary.totalGPU + ((config.gpu || 0) * (config.count || 0)),
      totalServers: summary.totalServers + (config.count || 0),
      totalMonthlyCost: summary.totalMonthlyCost + ((config.pricePerMonth || 0) * (config.count || 0))
    };
  }, {
    totalCores: 0,
    totalRAM: 0,
    totalGPU: 0,
    totalServers: 0,
    totalMonthlyCost: 0
  });
}