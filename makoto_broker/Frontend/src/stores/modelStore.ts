import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export interface UserModelParameters {
  budget: number;           // Monthly marketing budget (元/月)
  cacBase: number;          // Base customer acquisition cost (元/用户)
  viralK: number;          // Viral coefficient
  churnRate: number;       // Monthly churn rate (percentage)
  churnRateMode: 'fixed' | 'from-cohort';  // 流失率模式：固定值或从Cohort计算
  tam: number;             // Total addressable market
  timeHorizon: number;     // Prediction time horizon (months)
  delta: number;           // Market saturation impact coefficient (δ)
  reach?: number;          // Number of people each user can reach
  conversionRate?: number; // Conversion rate of reached people
}

export interface RevenueModelParameters {
  conversionRates: number[];   // [C0, C1, C2, C3, C4, C5, C6+] 各cohort付费转化率
  tierPrices: {
    basic: number;
    standard: number;
    premium: number;
  };
  tierDistribution: number[][];  // 7x3 矩阵：各cohort的层级分布
  cycleDistribution: number[][]; // 7x3 矩阵：各cohort的支付周期分布
  cycleDiscounts: {
    monthly: number;    // 1.0 (无折扣)
    quarterly: number;  // 0.9 (10% 折扣)
    annual: number;     // 0.8 (20% 折扣)
  };
}

export interface CostModelParameters {
  // Operation Cost - 固定运营成本
  operationCost: {
    salaries: number;
    office: number;
    infrastructure: number;
    other: number;
  };

  // Service Usage Parameters - 使用率参数 [cohort][tier]
  serviceUsage: {
    conversations: number[][];  // conversations/day per user
    tools: number[][];          // tools/day per user
    services: number[][];       // services/day per user
  };

  // Token Costs - LLM成本配置
  tokenCosts: {
    conversationTokens: {
      avgInputTokens: number;
      avgOutputTokens: number;
      inputPricePerK: number;   // 每1000 tokens价格
      outputPricePerK: number;
    };
    toolTokens: {
      avgInputTokens: number;
      avgOutputTokens: number;
      inputPricePerK: number;
      outputPricePerK: number;
    };
    serviceTokens: {
      avgInputTokens: number;
      avgOutputTokens: number;
      inputPricePerK: number;
      outputPricePerK: number;
    };
    memoryTokens: {
      avgInputTokens: number;
      avgOutputTokens: number;
      inputPricePerK: number;
      outputPricePerK: number;
      groupSize: number;        // 每多少条conversation触发一次memory
    };
  };

  // Server Configurations - 服务器配置
  serverConfigs: Array<{
    id: string;
    name: string;
    cpu: number;  // cores
    ram: number;  // GB
    gpu: number;  // units
    count: number;
    pricePerMonth: number;
  }>;

  // Initial Fund - 初始资金
  initialFund: number;
}

export interface CohortModelParameters {
  mode: 'user-driven' | 'cohort-driven';  // 模式：用户驱动或Cohort驱动
  churnWeights: number[];        // [w0, w1, w2, w3, w4, w5, w6] - 流失分配权重（和为1），user-driven模式使用
  churnRates: number[];          // [r0, r1, r2, r3, r4, r5, r6] - 各cohort流失率，cohort-driven模式使用
  constraintMode: 'strict' | 'warning' | 'proportional'; // 暂时保留，后续会移除
}

export interface CohortDistribution {
  month: number;
  C0: number;                  // 当月新增
  C1: number;                  // 1月龄用户
  C2: number;                  // 2月龄用户
  C3: number;                  // 3月龄用户
  C4: number;                  // 4月龄用户
  C5: number;                  // 5月龄用户
  C6Plus: number;              // 6月+成熟用户
  totalUsers: number;
  weightedChurn: number;        // 加权流失率
  validation: {
    expectedTotal: number;      // 期望总数(from User Model)
    deviation: number;          // 偏差百分比
    isValid: boolean;
  };
}

export interface ModelSnapshot {
  id: string;
  name: string;
  timestamp: number;
  userModel: UserModelParameters;
  revenueModel?: RevenueModelParameters;
  costModel?: CostModelParameters;
}

export interface PredictionData {
  month: number;
  totalUsers: number;
  newUsers: number;
  paidUsers: number;
  viralUsers: number;
  churnedUsers: number;
  cac: number;
  saturation: number;
  revenue?: number;
  costs?: number;
  runway?: number;
}

export interface ModelStore {
  // Current parameters for each model
  userModelParams: UserModelParameters;
  revenueModelParams: RevenueModelParameters;
  costModelParams: CostModelParameters;
  cohortModelParams: CohortModelParameters;

  // Saved snapshots
  snapshots: ModelSnapshot[];

  // Actions for User Model
  setUserModelParams: (params: Partial<UserModelParameters>) => void;
  resetUserModelParams: () => void;

  // Actions for Revenue Model
  setRevenueModelParams: (params: Partial<RevenueModelParameters>) => void;
  resetRevenueModelParams: () => void;

  // Actions for Cost Model
  setCostModelParams: (params: Partial<CostModelParameters>) => void;
  resetCostModelParams: () => void;

  // Actions for Cohort Model
  setCohortModelParams: (params: Partial<CohortModelParameters>) => void;
  resetCohortModelParams: () => void;

  // Snapshot actions
  saveSnapshot: (name: string) => void;
  loadSnapshot: (id: string) => void;
  deleteSnapshot: (id: string) => void;

  // Calculation results (computed from parameters)
  predictions: PredictionData[];
  setPredictions: (data: PredictionData[]) => void;

  // Cohort distributions
  cohortDistributions: CohortDistribution[];
  setCohortDistributions: (data: CohortDistribution[]) => void;

  // Get integrated metrics
  getIntegratedMetrics: () => {
    monthlyBurn: number;
    runway: number;
    breakEvenMonth: number | null;
  };
}

const defaultUserParams: UserModelParameters = {
  budget: 100000,
  cacBase: 30,
  viralK: 0.5,
  churnRate: 5,
  churnRateMode: 'fixed',  // 默认为固定流失率模式
  tam: 10000000,
  timeHorizon: 24,
  delta: 0.5,
  reach: 50,
  conversionRate: 0.01
};

const defaultRevenueParams: RevenueModelParameters = {
  conversionRates: [0.02, 0.05, 0.08, 0.10, 0.11, 0.12, 0.15],
  tierPrices: {
    basic: 29,
    standard: 99,
    premium: 299
  },
  tierDistribution: [
    [0.80, 0.18, 0.02],  // C0
    [0.75, 0.22, 0.03],  // C1
    [0.70, 0.25, 0.05],  // C2
    [0.65, 0.28, 0.07],  // C3
    [0.60, 0.30, 0.10],  // C4
    [0.55, 0.33, 0.12],  // C5
    [0.50, 0.35, 0.15],  // C6+
  ],
  cycleDistribution: [
    [0.90, 0.08, 0.02],  // C0: 月付/季付/年付
    [0.85, 0.12, 0.03],  // C1
    [0.75, 0.18, 0.07],  // C2
    [0.65, 0.22, 0.13],  // C3
    [0.55, 0.25, 0.20],  // C4
    [0.45, 0.28, 0.27],  // C5
    [0.35, 0.30, 0.35],  // C6+
  ],
  cycleDiscounts: {
    monthly: 1.0,
    quarterly: 0.9,
    annual: 0.8
  },
};

const defaultCostParams: CostModelParameters = {
  operationCost: {
    salaries: 300000,
    office: 30000,
    infrastructure: 50000,
    other: 20000
  },
  serviceUsage: {
    // [cohort][tier] - Default usage patterns (conversations/day)
    conversations: [
      [0.5, 1.0, 2.0],  // C0: Basic, Standard, Premium
      [1.0, 2.0, 4.0],  // C1
      [2.0, 3.0, 5.0],  // C2
      [2.5, 3.5, 6.0],  // C3
      [3.0, 4.0, 7.0],  // C4
      [3.0, 4.5, 8.0],  // C5
      [3.5, 5.0, 10.0], // C6+
    ],
    tools: [
      [0.2, 0.5, 1.0],  // C0
      [0.5, 1.0, 2.0],  // C1
      [0.8, 1.5, 3.0],  // C2
      [1.0, 2.0, 4.0],  // C3
      [1.2, 2.5, 5.0],  // C4
      [1.5, 3.0, 6.0],  // C5
      [2.0, 4.0, 8.0],  // C6+
    ],
    services: [
      [0.1, 0.2, 0.5],  // C0
      [0.2, 0.4, 0.8],  // C1
      [0.3, 0.6, 1.2],  // C2
      [0.4, 0.8, 1.5],  // C3
      [0.5, 1.0, 2.0],  // C4
      [0.6, 1.2, 2.5],  // C5
      [0.8, 1.5, 3.0],  // C6+
    ]
  },
  tokenCosts: {
    conversationTokens: {
      avgInputTokens: 150,      // 正常对话约150 tokens
      avgOutputTokens: 500,     // 回复约500 tokens
      inputPricePerK: 0.007,    // ¥0.007 per 1K input tokens
      outputPricePerK: 0.014,   // ¥0.014 per 1K output tokens
    },
    toolTokens: {
      avgInputTokens: 100,      // 工具调用约100 tokens
      avgOutputTokens: 300,     // 工具响应约300 tokens
      inputPricePerK: 0.007,    // ¥0.007 per 1K input tokens
      outputPricePerK: 0.014,   // ¥0.014 per 1K output tokens
    },
    serviceTokens: {
      avgInputTokens: 200,      // 服务调用约200 tokens
      avgOutputTokens: 800,     // 服务响应约800 tokens
      inputPricePerK: 0.007,    // ¥0.007 per 1K input tokens
      outputPricePerK: 0.014,   // ¥0.014 per 1K output tokens
    },
    memoryTokens: {
      avgInputTokens: 2000,     // Memory包含历史context，较大
      avgOutputTokens: 100,     // Memory summary较小
      inputPricePerK: 0.007,    // ¥0.007 per 1K input tokens
      outputPricePerK: 0.014,   // ¥0.014 per 1K output tokens
      groupSize: 10             // 每10条conversation触发一次memory
    }
  },
  serverConfigs: [
    {
      id: 'server-1',
      name: 'Web Server',
      cpu: 8,
      ram: 32,
      gpu: 0,
      count: 2,
      pricePerMonth: 500
    },
    {
      id: 'server-2',
      name: 'Database Server',
      cpu: 16,
      ram: 64,
      gpu: 0,
      count: 1,
      pricePerMonth: 1000
    },
    {
      id: 'server-3',
      name: 'ML Server',
      cpu: 32,
      ram: 128,
      gpu: 4,
      count: 1,
      pricePerMonth: 5000
    }
  ],
  initialFund: 5000000  // 500万初始资金
};

// 默认权重：按用户生命周期递减分配
const defaultCohortParams: CohortModelParameters = {
  mode: 'user-driven',
  churnWeights: [0.30, 0.25, 0.20, 0.10, 0.08, 0.05, 0.02],  // 流失分配权重，和=1.0
  churnRates: [0.10, 0.08, 0.06, 0.05, 0.04, 0.03, 0.02],     // 默认流失率（cohort-driven模式使用）
  constraintMode: 'strict'  // 暂时保留
};

export const useModelStore = create<ModelStore>()(
  persist(
    (set, get) => ({
      userModelParams: defaultUserParams,
      revenueModelParams: defaultRevenueParams,
      costModelParams: defaultCostParams,
      cohortModelParams: defaultCohortParams,
      snapshots: [],
      predictions: [],
      cohortDistributions: [],

      setUserModelParams: (params) => set((state) => ({
        userModelParams: { ...state.userModelParams, ...params }
      })),

      resetUserModelParams: () => set({ userModelParams: defaultUserParams }),

      setRevenueModelParams: (params) => set((state) => ({
        revenueModelParams: { ...(state.revenueModelParams || defaultRevenueParams), ...params }
      })),

      resetRevenueModelParams: () => set({ revenueModelParams: defaultRevenueParams }),

      setCostModelParams: (params) => set((state) => ({
        costModelParams: { ...state.costModelParams, ...params }
      })),

      resetCostModelParams: () => set({ costModelParams: defaultCostParams }),

      setCohortModelParams: (params) => set((state) => ({
        cohortModelParams: { ...state.cohortModelParams, ...params }
      })),

      resetCohortModelParams: () => set({ cohortModelParams: defaultCohortParams }),

      saveSnapshot: (name) => {
        const state = get();
        const snapshot: ModelSnapshot = {
          id: `snapshot-${Date.now()}`,
          name,
          timestamp: Date.now(),
          userModel: state.userModelParams,
          revenueModel: state.revenueModelParams,
          costModel: state.costModelParams
        };
        set((state) => ({
          snapshots: [...state.snapshots, snapshot]
        }));
      },

      loadSnapshot: (id) => {
        const snapshot = get().snapshots.find(s => s.id === id);
        if (snapshot) {
          set({
            userModelParams: snapshot.userModel,
            revenueModelParams: snapshot.revenueModel || defaultRevenueParams,
            costModelParams: snapshot.costModel || defaultCostParams
          });
        }
      },

      deleteSnapshot: (id) => set((state) => ({
        snapshots: state.snapshots.filter(s => s.id !== id)
      })),

      setPredictions: (data) => set({ predictions: data }),

      setCohortDistributions: (data) => set({ cohortDistributions: data }),

      getIntegratedMetrics: () => {
        const { userModelParams, revenueModelParams, costModelParams, predictions, cohortDistributions } = get();

        // Calculate monthly burn rate
        // 1. Marketing Cost (from User Model)
        const marketingCost = userModelParams.budget;

        // 2. Operation Cost
        const operationCost = Object.values(costModelParams.operationCost).reduce((a, b) => a + b, 0);

        // 3. Server Cost
        const serverCost = costModelParams.serverConfigs.reduce((sum, server) =>
          sum + (server.pricePerMonth * server.count), 0);

        // 4. Service Cost (simplified for now - will be calculated properly in costCalculations.ts)
        // For now, using a rough estimate based on total users
        const estimatedServiceCost = predictions.length > 0
          ? predictions[predictions.length - 1].totalUsers * 0.01 // $0.01 per user as placeholder
          : 0;

        const monthlyBurn = marketingCost + operationCost + serverCost + estimatedServiceCost;

        // Calculate runway based on initial fund
        const initialFund = costModelParams.initialFund;
        const runway = Math.floor(initialFund / monthlyBurn);

        // Find break-even month (when revenue > costs)
        let breakEvenMonth = null;
        // Will be properly implemented when we have revenue projections integrated

        return { monthlyBurn, runway, breakEvenMonth };
      }
    }),
    {
      name: 'model-store',
      version: 4, // Increment version to support dual modes
      partialize: (state) => ({
        userModelParams: state.userModelParams,
        revenueModelParams: state.revenueModelParams,
        costModelParams: state.costModelParams,
        cohortModelParams: state.cohortModelParams,
        snapshots: state.snapshots
      }),
      migrate: (persistedState: any, version: number) => {
        if (version < 4) {
          // Reset to support dual modes
          return {
            ...persistedState,
            userModelParams: defaultUserParams,
            cohortModelParams: defaultCohortParams,
            revenueModelParams: defaultRevenueParams
          };
        }
        return persistedState;
      }
    }
  )
);