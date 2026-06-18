import React, { useState, useMemo, useEffect } from 'react';
import {
  TrendingUp, Users, DollarSign, ChevronRight, X,
  RefreshCw, Download, Eye, Zap, Activity, AlertCircle, Layers, Bug, Percent
} from 'lucide-react';
import {
  LineChart, Line, AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  ComposedChart, PieChart, Pie, Cell
} from 'recharts';
import { PageLayout, PageHeader, PageSection, Card } from './common';
import { UserModelOverlay } from './UserModelOverlay';
import { CohortModelOverlay } from './CohortModelOverlay';
import { RevenueModelOverlay } from './RevenueModelOverlay';
import { CostModelOverlay } from './CostModelOverlay';
import { DebugTable } from './DebugTable';
import { useModelStore } from '../stores/modelStore';
import type { PredictionData, CohortDistribution } from '../stores/modelStore';
import { cn } from '../utils/helpers';
import {
  calculateCohortDistributions,
  calculateCohortIndependent,
  formatChurnRate,
  getCohortColor,
  getCohortLabel
} from '../utils/cohortCalculations';
import {
  generateRevenueProjections,
  calculateCohortRevenue
} from '../utils/revenueCalculations';
import {
  calculateServiceCost,
  calculateTotalMonthlyCosts,
  generateCostProjections,
  calculateRunway
} from '../utils/costCalculations';

export const RunwayPrediction: React.FC = () => {
  const [selectedModel, setSelectedModel] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [showPreciseValues, setShowPreciseValues] = useState(false);
  const [debugMode, setDebugMode] = useState(false);
  const [projectionView, setProjectionView] = useState<'chart' | 'table'>('chart');
  const [showRevenueChart, setShowRevenueChart] = useState(true);
  const [selectedRevenueMonth, setSelectedRevenueMonth] = useState(12);

  const {
    userModelParams,
    cohortModelParams,
    revenueModelParams,
    costModelParams,
    predictions,
    setPredictions,
    cohortDistributions,
    setCohortDistributions,
    getIntegratedMetrics
  } = useModelStore();

  // Calculate predictions based on user model parameters and cohort mode
  const calculatedPredictions = useMemo(() => {
    const data: PredictionData[] = [];

    if (cohortModelParams.mode === 'cohort-driven' && userModelParams.churnRateMode === 'from-cohort') {
      // Cohort-driven模式：先计算新用户序列，然后由Cohort Model决定总用户数
      const newUsersArray: number[] = [];
      let previousNewUsers = 0;
      let tempTotalUsers = 0; // 临时用于计算饱和度

      // 首先计算所有月份的新用户（不考虑流失）
      for (let month = 1; month <= userModelParams.timeHorizon; month++) {
        const saturation = tempTotalUsers / userModelParams.tam;
        const dynamicCac = userModelParams.cacBase * (1 + userModelParams.delta * saturation);

        const paidUsers = userModelParams.budget / dynamicCac;
        const viralUsers = userModelParams.viralK * previousNewUsers;
        const newUsers = paidUsers + viralUsers;

        newUsersArray.push(newUsers);
        previousNewUsers = newUsers;
        tempTotalUsers += newUsers; // 粗略估计用于饱和度计算
      }

      // 使用Cohort Model计算实际的总用户数和流失
      const cohortResult = calculateCohortIndependent(newUsersArray, cohortModelParams.churnRates);

      // 构建predictions数据
      for (let i = 0; i < newUsersArray.length; i++) {
        const month = i + 1;
        const saturation = (cohortResult.totalUsers[i] || 0) / userModelParams.tam;
        const dynamicCac = userModelParams.cacBase * (1 + userModelParams.delta * saturation);
        const paidUsers = userModelParams.budget / dynamicCac;
        const viralUsers = newUsersArray[i] - paidUsers;

        data.push({
          month,
          totalUsers: cohortResult.totalUsers[i] || 0,
          newUsers: newUsersArray[i],
          paidUsers,
          viralUsers,
          churnedUsers: cohortResult.totalChurned[i] || 0,
          cac: dynamicCac,
          saturation: saturation * 100
        });
      }
    } else {
      // User-driven模式：原有逻辑
      let totalUsers = 0;
      let previousNewUsers = 0;

      for (let month = 1; month <= userModelParams.timeHorizon; month++) {
        const saturation = totalUsers / userModelParams.tam;
        const dynamicCac = userModelParams.cacBase * (1 + userModelParams.delta * saturation);

        const paidUsers = userModelParams.budget / dynamicCac;
        const viralUsers = userModelParams.viralK * previousNewUsers;
        const newUsers = paidUsers + viralUsers;

        const churnedUsers = totalUsers * (userModelParams.churnRate / 100);
        totalUsers = totalUsers + newUsers - churnedUsers;

        data.push({
          month,
          totalUsers,
          newUsers,
          paidUsers,
          viralUsers,
          churnedUsers,
          cac: dynamicCac,
          saturation: saturation * 100
        });

        previousNewUsers = newUsers;
      }
    }

    return data;
  }, [userModelParams, cohortModelParams]);

  // Update predictions in store when calculated
  useEffect(() => {
    setPredictions(calculatedPredictions);
  }, [calculatedPredictions, setPredictions]);

  // Calculate cohort distributions based on predictions and cohort parameters
  const calculatedCohortDistributions = useMemo(() => {
    if (calculatedPredictions.length === 0) return [];

    if (cohortModelParams.mode === 'cohort-driven') {
      // Cohort-driven模式：使用独立流失率计算
      const newUsersArray = calculatedPredictions.map(p => p.newUsers);
      const result = calculateCohortIndependent(newUsersArray, cohortModelParams.churnRates);
      return result.distributions;
    } else {
      // User-driven模式：使用权重分配
      return calculateCohortDistributions(
        calculatedPredictions,
        cohortModelParams.churnWeights,
        cohortModelParams.constraintMode
      );
    }
  }, [calculatedPredictions, cohortModelParams]);

  // Update cohort distributions in store
  useEffect(() => {
    setCohortDistributions(calculatedCohortDistributions);
  }, [calculatedCohortDistributions, setCohortDistributions]);

  // Calculate revenue projections
  const revenueProjections = useMemo(() => {
    if (calculatedCohortDistributions.length === 0) return [];
    return generateRevenueProjections(calculatedCohortDistributions, revenueModelParams);
  }, [calculatedCohortDistributions, revenueModelParams]);

  // Calculate cohort revenue breakdown
  const cohortRevenueBreakdown = useMemo(() => {
    if (calculatedCohortDistributions.length === 0) return [];
    const lastDist = calculatedCohortDistributions[calculatedCohortDistributions.length - 1];
    return calculateCohortRevenue(lastDist, revenueModelParams);
  }, [calculatedCohortDistributions, revenueModelParams]);

  // Calculate cost projections
  const costProjections = useMemo(() => {
    return generateCostProjections(
      userModelParams.timeHorizon,
      calculatedCohortDistributions,
      userModelParams.budget,
      costModelParams,
      revenueModelParams
    );
  }, [userModelParams, calculatedCohortDistributions, costModelParams, revenueModelParams]);

  // Calculate runway with actual costs and revenue
  const runwayMetrics = useMemo(() => {
    const monthlyProjections = costProjections.map((cost, index) => {
      const revenue = revenueProjections[index] || { mrr: 0 };
      return {
        costs: cost.costs,
        revenue: revenue.mrr
      };
    });

    return calculateRunway(costModelParams.initialFund, monthlyProjections);
  }, [costProjections, revenueProjections, costModelParams.initialFund]);

  const handleRefresh = () => {
    setRefreshing(true);
    setTimeout(() => setRefreshing(false), 1000);
  };

  const formatLastUpdate = () => {
    return new Date().toLocaleTimeString();
  };

  const formatNumber = (num: number) => {
    if (!num) return '0';
    const rounded = Math.round(num);
    const precision = showPreciseValues ? 1 : 0;
    if (rounded >= 1000000) return `${(rounded / 1000000).toFixed(1)}M`;
    if (rounded >= 1000) return `${(rounded / 1000).toFixed(precision)}K`;
    return rounded.toString();
  };

  const formatCurrency = (num: number) => {
    return `¥${formatNumber(num)}`;
  };

  const headerActions = (
    <>
      <button
        onClick={() => setDebugMode(!debugMode)}
        className={cn(
          "px-4 py-2 rounded-lg flex items-center space-x-2 transition-colors",
          debugMode
            ? "bg-yellow-100 text-yellow-800 hover:bg-yellow-200"
            : "bg-gray-50 text-gray-600 hover:bg-gray-100"
        )}
        title="Toggle Debug Mode"
      >
        <Bug className="w-4 h-4" />
        <span>Debug</span>
      </button>

      <button
        onClick={handleRefresh}
        className="px-4 py-2 bg-primary-600 text-white rounded-lg flex items-center space-x-2 hover:bg-primary-700 transition-colors"
      >
        <RefreshCw className={cn("w-4 h-4", refreshing && "animate-spin")} />
        <span>Refresh</span>
      </button>

      <button className="p-2 bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors">
        <Download className="w-5 h-5 text-gray-600" />
      </button>
    </>
  );

  // Use real calculated metrics instead of simplified getIntegratedMetrics
  const integratedMetrics = useMemo(() => {
    const latestCost = costProjections[costProjections.length - 1] || { costs: 0, breakdown: {} };
    return {
      monthlyBurn: latestCost.costs,
      runway: runwayMetrics.runwayMonths,
      breakEvenMonth: runwayMetrics.breakEvenMonth
    };
  }, [costProjections, runwayMetrics]);

  // Add revenue metrics
  const currentRevenue = revenueProjections[revenueProjections.length - 1] || { mrr: 0, payingUsers: 0, arpu: 0 };
  const revenueMetrics = {
    mrr: currentRevenue.mrr,
    arpu: currentRevenue.arpu,
    payingUsers: currentRevenue.payingUsers,
    conversionRate: calculatedCohortDistributions.length > 0 && calculatedCohortDistributions[calculatedCohortDistributions.length - 1].totalUsers > 0
      ? (currentRevenue.payingUsers / calculatedCohortDistributions[calculatedCohortDistributions.length - 1].totalUsers) * 100
      : 0
  };

  return (
    <PageLayout>
      {/* Page Header */}
      <PageHeader
        title="Runway Prediction"
        subtitle="Business runway forecasting and analysis"
        icon={Zap}
        iconGradient="from-purple-500 to-pink-600"
        lastUpdate={formatLastUpdate()}
        actions={headerActions}
      />

      {/* Prediction Models Section - At the top */}
      <PageSection title="Prediction Models">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          <Card
            className="hover:shadow-lg transition-shadow cursor-pointer"
            onClick={() => setSelectedModel('user-model')}
          >
            <div className="flex items-center space-x-3 mb-4">
              <div className="w-12 h-12 bg-blue-50 rounded-lg flex items-center justify-center">
                <Users className="w-6 h-6 text-blue-600" />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-gray-900">User Model</h3>
                <p className="text-sm text-gray-500">User growth predictions</p>
              </div>
            </div>

            <div className="space-y-2 mb-4">
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">Budget:</span>
                <span className="text-gray-900 font-medium">{formatCurrency(userModelParams.budget)}/mo</span>
              </div>
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">CAC:</span>
                <span className="text-gray-900 font-medium">¥{userModelParams.cacBase}</span>
              </div>
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">Viral K:</span>
                <span className="text-gray-900 font-medium">{userModelParams.viralK}</span>
              </div>
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">Churn:</span>
                <span className="text-gray-900 font-medium">{userModelParams.churnRate}%</span>
              </div>
            </div>

            <button
              onClick={(e) => {
                e.stopPropagation();
                setSelectedModel('user-model');
              }}
              className="w-full px-4 py-2 bg-primary-50 text-primary-700 rounded-lg hover:bg-primary-100 transition-colors"
            >
              Configure Model
            </button>
          </Card>

          <Card
            className="hover:shadow-lg transition-shadow cursor-pointer"
            onClick={() => setSelectedModel('cohort-model')}
          >
            <div className="flex items-center space-x-3 mb-4">
              <div className="w-12 h-12 bg-indigo-50 rounded-lg flex items-center justify-center">
                <Layers className="w-6 h-6 text-indigo-600" />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-gray-900">Cohort Model</h3>
                <p className="text-sm text-gray-500">用户分群留存</p>
              </div>
            </div>

            <div className="space-y-2 mb-4">
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">分配模式:</span>
                <span className="text-gray-900 font-medium">权重分配</span>
              </div>
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">最高权重:</span>
                <span className="text-gray-900 font-medium">
                  C{cohortModelParams.churnWeights.indexOf(Math.max(...cohortModelParams.churnWeights))} ({(Math.max(...cohortModelParams.churnWeights) * 100).toFixed(0)}%)
                </span>
              </div>
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">总流失率:</span>
                <span className="text-gray-900 font-medium">
                  {userModelParams.churnRate}%
                </span>
              </div>
            </div>

            <button
              onClick={(e) => {
                e.stopPropagation();
                setSelectedModel('cohort-model');
              }}
              className="w-full px-4 py-2 bg-primary-50 text-primary-700 rounded-lg hover:bg-primary-100 transition-colors"
            >
              Configure Model
            </button>
          </Card>

          <Card
            className="hover:shadow-lg transition-shadow cursor-pointer"
            onClick={() => setSelectedModel('revenue-model')}
          >
            <div className="flex items-center space-x-3 mb-4">
              <div className="w-12 h-12 bg-emerald-50 rounded-lg flex items-center justify-center">
                <TrendingUp className="w-6 h-6 text-emerald-600" />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-gray-900">Revenue Model</h3>
                <p className="text-sm text-gray-500">收入预测模型</p>
              </div>
            </div>

            <div className="space-y-2 mb-4">
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">MRR:</span>
                <span className="text-gray-900 font-medium">¥{revenueMetrics.mrr.toLocaleString()}</span>
              </div>
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">ARPU:</span>
                <span className="text-gray-900 font-medium">¥{revenueMetrics.arpu}</span>
              </div>
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">Conv. Rate:</span>
                <span className="text-gray-900 font-medium">{revenueMetrics.conversionRate.toFixed(1)}%</span>
              </div>
            </div>

            <button
              onClick={(e) => {
                e.stopPropagation();
                setSelectedModel('revenue-model');
              }}
              className="w-full px-4 py-2 bg-primary-50 text-primary-700 rounded-lg hover:bg-primary-100 transition-colors"
            >
              Configure Model
            </button>
          </Card>

          <Card
            className="hover:shadow-lg transition-shadow cursor-pointer"
            onClick={() => setSelectedModel('cost-model')}
          >
            <div className="flex items-center space-x-3 mb-4">
              <div className="w-12 h-12 bg-purple-50 rounded-lg flex items-center justify-center">
                <DollarSign className="w-6 h-6 text-purple-600" />
              </div>
              <div>
                <h3 className="text-lg font-semibold text-gray-900">Cost Model</h3>
                <p className="text-sm text-gray-500">成本分析模型</p>
              </div>
            </div>

            <div className="space-y-2 mb-4">
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">Operation:</span>
                <span className="text-gray-900 font-medium">
                  ¥{costModelParams.operationCost
                    ? Object.values(costModelParams.operationCost).reduce((a, b) => a + b, 0).toLocaleString()
                    : '0'}/mo
                </span>
              </div>
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">Servers:</span>
                <span className="text-gray-900 font-medium">
                  {costModelParams.serverConfigs?.length || 0} configs
                </span>
              </div>
              <div className="flex justify-between text-xs">
                <span className="text-gray-600">Initial Fund:</span>
                <span className="text-gray-900 font-medium">
                  ¥{((costModelParams.initialFund || 0) / 1000000).toFixed(1)}M
                </span>
              </div>
            </div>

            <button
              onClick={(e) => {
                e.stopPropagation();
                setSelectedModel('cost-model');
              }}
              className="w-full px-4 py-2 bg-primary-50 text-primary-700 rounded-lg hover:bg-primary-100 transition-colors"
            >
              Configure Model
            </button>
          </Card>
        </div>

      </PageSection>

      {/* Unified Key Metrics Dashboard */}
      <PageSection title="Key Metrics Dashboard">
        {/* Primary Business Health Metrics */}
        <Card className="bg-gradient-to-br from-gray-50 to-white mb-6">
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-6">
            {/* Monthly Burn */}
            <div className="flex items-center space-x-3">
              <div className="w-12 h-12 bg-gradient-to-br from-red-500 to-orange-600 rounded-xl flex items-center justify-center shadow-lg">
                <DollarSign className="w-6 h-6 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider font-medium">Monthly Burn</p>
                <p className="text-2xl font-bold text-gray-900">{formatCurrency(integratedMetrics.monthlyBurn)}</p>
                <p className="text-xs text-orange-600 mt-0.5">Operating expenses</p>
              </div>
            </div>

            {/* Runway */}
            <div className="flex items-center space-x-3">
              <div className="w-12 h-12 bg-gradient-to-br from-blue-500 to-indigo-600 rounded-xl flex items-center justify-center shadow-lg">
                <Activity className="w-6 h-6 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider font-medium">Runway</p>
                <p className="text-2xl font-bold text-gray-900">{integratedMetrics.runway} <span className="text-sm font-normal text-gray-600">months</span></p>
                <p className="text-xs text-blue-600 mt-0.5">Time to profitability</p>
              </div>
            </div>

            {/* Viral Coefficient */}
            <div className="flex items-center space-x-3">
              <div className="w-12 h-12 bg-gradient-to-br from-emerald-500 to-green-600 rounded-xl flex items-center justify-center shadow-lg">
                <Zap className="w-6 h-6 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider font-medium">Viral Coefficient</p>
                <p className="text-2xl font-bold text-gray-900">{userModelParams.viralK.toFixed(2)}</p>
                <p className="text-xs text-green-600 mt-0.5">{userModelParams.viralK > 1 ? 'Viral growth' : 'Sub-viral'}</p>
              </div>
            </div>

            {/* Cohort Health */}
            <div className="flex items-center space-x-3">
              <div className="w-12 h-12 bg-gradient-to-br from-purple-500 to-pink-600 rounded-xl flex items-center justify-center shadow-lg">
                <Layers className="w-6 h-6 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider font-medium">Cohort Health</p>
                <p className="text-2xl font-bold text-gray-900">
                  {calculatedCohortDistributions.length > 0
                    ? formatChurnRate(calculatedCohortDistributions[calculatedCohortDistributions.length - 1].weightedChurn)
                    : '5.0%'}
                </p>
                <p className="text-xs text-purple-600 mt-0.5">Weighted churn rate</p>
              </div>
            </div>

            {/* Current MRR */}
            <div className="flex items-center space-x-3">
              <div className="w-12 h-12 bg-gradient-to-br from-green-500 to-emerald-600 rounded-xl flex items-center justify-center shadow-lg">
                <DollarSign className="w-6 h-6 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider font-medium">Current MRR</p>
                <p className="text-2xl font-bold text-gray-900">¥{revenueMetrics.mrr.toLocaleString()}</p>
                <p className="text-xs text-green-600 mt-0.5">Monthly recurring</p>
              </div>
            </div>

            {/* ARPU */}
            <div className="flex items-center space-x-3">
              <div className="w-12 h-12 bg-gradient-to-br from-blue-500 to-cyan-600 rounded-xl flex items-center justify-center shadow-lg">
                <TrendingUp className="w-6 h-6 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider font-medium">ARPU</p>
                <p className="text-2xl font-bold text-gray-900">¥{revenueMetrics.arpu}</p>
                <p className="text-xs text-blue-600 mt-0.5">Per paying user</p>
              </div>
            </div>

            {/* Paying Users */}
            <div className="flex items-center space-x-3">
              <div className="w-12 h-12 bg-gradient-to-br from-purple-500 to-violet-600 rounded-xl flex items-center justify-center shadow-lg">
                <Users className="w-6 h-6 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider font-medium">Paying Users</p>
                <p className="text-2xl font-bold text-gray-900">{revenueMetrics.payingUsers.toLocaleString()}</p>
                <p className="text-xs text-purple-600 mt-0.5">Active subscribers</p>
              </div>
            </div>

            {/* Conversion Rate */}
            <div className="flex items-center space-x-3">
              <div className="w-12 h-12 bg-gradient-to-br from-orange-500 to-amber-600 rounded-xl flex items-center justify-center shadow-lg">
                <Percent className="w-6 h-6 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider font-medium">Conv. Rate</p>
                <p className="text-2xl font-bold text-gray-900">{revenueMetrics.conversionRate.toFixed(1)}%</p>
                <p className="text-xs text-orange-600 mt-0.5">Free to paid</p>
              </div>
            </div>
          </div>
        </Card>

        {/* Growth Performance Metrics Grid */}
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
          {/* Total Active Users */}
          <Card padding="sm">
            <div className="flex items-center space-x-3">
              <div className="w-10 h-10 bg-gradient-to-br from-blue-500 to-blue-600 rounded-lg flex items-center justify-center">
                <Users className="w-5 h-5 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider">Total Users</p>
                <p className="text-lg font-bold text-gray-900">
                  {formatNumber(calculatedPredictions[calculatedPredictions.length - 1]?.totalUsers || 0)}
                </p>
                <div className="flex items-center space-x-1 mt-0.5">
                  <span className="text-xs text-blue-600">Month {userModelParams.timeHorizon}</span>
                </div>
              </div>
            </div>
          </Card>

          {/* Monthly Growth Rate */}
          <Card padding="sm">
            <div className="flex items-center space-x-3">
              <div className="w-10 h-10 bg-gradient-to-br from-green-500 to-emerald-600 rounded-lg flex items-center justify-center">
                <TrendingUp className="w-5 h-5 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider">Growth Rate</p>
                <p className="text-lg font-bold text-gray-900">
                  {calculatedPredictions.length > 1 ?
                    `${(((calculatedPredictions[calculatedPredictions.length - 1]?.newUsers || 0) /
                    (calculatedPredictions[calculatedPredictions.length - 1]?.totalUsers || 1)) * 100).toFixed(1)}%`
                    : '0%'}
                </p>
                <div className="flex items-center space-x-1 mt-0.5">
                  <span className="text-xs text-green-600">Monthly</span>
                </div>
              </div>
            </div>
          </Card>

          {/* Blended CAC */}
          <Card padding="sm">
            <div className="flex items-center space-x-3">
              <div className="w-10 h-10 bg-gradient-to-br from-purple-500 to-purple-600 rounded-lg flex items-center justify-center">
                <DollarSign className="w-5 h-5 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider">Blended CAC</p>
                <p className="text-lg font-bold text-gray-900">
                  {calculatedPredictions[calculatedPredictions.length - 1]?.newUsers > 0 ?
                    formatCurrency(userModelParams.budget / (calculatedPredictions[calculatedPredictions.length - 1]?.newUsers || 1))
                    : formatCurrency(userModelParams.cacBase)}
                </p>
                <div className="flex items-center space-x-1 mt-0.5">
                  <span className="text-xs text-purple-600">Paid + Viral</span>
                </div>
              </div>
            </div>
          </Card>

          {/* Acquisition Mix */}
          <Card padding="sm">
            <div className="flex items-center space-x-3">
              <div className="w-10 h-10 bg-gradient-to-br from-orange-500 to-red-600 rounded-lg flex items-center justify-center">
                <Activity className="w-5 h-5 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider">Viral Share</p>
                <p className="text-lg font-bold text-gray-900">
                  {calculatedPredictions[calculatedPredictions.length - 1]?.newUsers > 0 ?
                    `${((calculatedPredictions[calculatedPredictions.length - 1]?.viralUsers /
                    calculatedPredictions[calculatedPredictions.length - 1]?.newUsers) * 100).toFixed(0)}%`
                    : '0%'}
                </p>
                <div className="flex items-center space-x-1 mt-0.5">
                  <span className="text-xs text-orange-600">Of new users</span>
                </div>
              </div>
            </div>
          </Card>

          {/* Market Penetration */}
          <Card padding="sm">
            <div className="flex items-center space-x-3">
              <div className="w-10 h-10 bg-gradient-to-br from-indigo-500 to-indigo-600 rounded-lg flex items-center justify-center">
                <ChevronRight className="w-5 h-5 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-xs text-gray-500 uppercase tracking-wider">Market Pen.</p>
                <p className="text-lg font-bold text-gray-900">
                  {(calculatedPredictions[calculatedPredictions.length - 1]?.saturation || 0).toFixed(1)}%
                </p>
                <div className="flex items-center space-x-1 mt-0.5">
                  <span className="text-xs text-indigo-600">TAM reached</span>
                </div>
              </div>
            </div>
          </Card>
        </div>


        {/* Detailed Analysis Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-6">
          {/* New vs Churned Users */}
          <Card padding="sm" className="bg-gradient-to-r from-gray-50 to-white">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs text-gray-500 uppercase tracking-wider">User Flow Balance</p>
                <div className="flex items-center space-x-4 mt-2">
                  <div>
                    <p className="text-sm text-green-600">+{formatNumber(calculatedPredictions[calculatedPredictions.length - 1]?.newUsers || 0)}</p>
                    <p className="text-xs text-gray-500">New</p>
                  </div>
                  <div className="text-gray-400">vs</div>
                  <div>
                    <p className="text-sm text-red-600">-{formatNumber(calculatedPredictions[calculatedPredictions.length - 1]?.churnedUsers || 0)}</p>
                    <p className="text-xs text-gray-500">Churned</p>
                  </div>
                </div>
              </div>
              <div className="text-right">
                <p className="text-lg font-bold text-gray-900">
                  {((calculatedPredictions[calculatedPredictions.length - 1]?.newUsers || 0) -
                    (calculatedPredictions[calculatedPredictions.length - 1]?.churnedUsers || 0)) > 0 ? '+' : ''}
                  {formatNumber((calculatedPredictions[calculatedPredictions.length - 1]?.newUsers || 0) -
                    (calculatedPredictions[calculatedPredictions.length - 1]?.churnedUsers || 0))}
                </p>
                <p className="text-xs text-gray-500">Net growth</p>
              </div>
            </div>
          </Card>

          {/* Cohort Distribution Health */}
          <Card padding="sm" className="bg-gradient-to-r from-gray-50 to-white">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs text-gray-500 uppercase tracking-wider">Cohort Maturity</p>
                <div className="flex items-center space-x-3 mt-2">
                  {calculatedCohortDistributions.length > 0 && (
                    <>
                      <div>
                        <p className="text-sm font-medium text-gray-900">
                          {((calculatedCohortDistributions[calculatedCohortDistributions.length - 1].C0 /
                            calculatedCohortDistributions[calculatedCohortDistributions.length - 1].totalUsers) * 100).toFixed(0)}%
                        </p>
                        <p className="text-xs text-gray-500">New (C0)</p>
                      </div>
                      <div className="text-gray-400">·</div>
                      <div>
                        <p className="text-sm font-medium text-gray-900">
                          {((calculatedCohortDistributions[calculatedCohortDistributions.length - 1].C6Plus /
                            calculatedCohortDistributions[calculatedCohortDistributions.length - 1].totalUsers) * 100).toFixed(0)}%
                        </p>
                        <p className="text-xs text-gray-500">Mature (C6+)</p>
                      </div>
                    </>
                  )}
                </div>
              </div>
              <div className={cn(
                "px-2 py-1 rounded-full text-xs font-medium",
                calculatedCohortDistributions.length > 0 &&
                calculatedCohortDistributions[calculatedCohortDistributions.length - 1].validation.isValid
                  ? "bg-green-100 text-green-700"
                  : "bg-red-100 text-red-700"
              )}>
                {calculatedCohortDistributions.length > 0 &&
                  (calculatedCohortDistributions[calculatedCohortDistributions.length - 1].validation.isValid
                    ? "Healthy"
                    : "Warning")}
              </div>
            </div>
          </Card>

          {/* Efficiency Score */}
          <Card padding="sm" className="bg-gradient-to-r from-gray-50 to-white">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs text-gray-500 uppercase tracking-wider">Acquisition Efficiency</p>
                <div className="mt-2">
                  <p className="text-lg font-bold text-gray-900">
                    {((1 + userModelParams.viralK) * 100).toFixed(0)}%
                  </p>
                  <p className="text-xs text-gray-500">Amplification factor</p>
                </div>
              </div>
              <div className="text-right">
                <div className="text-2xl">
                  {userModelParams.viralK >= 1 ? '🚀' :
                   userModelParams.viralK >= 0.5 ? '📈' :
                   userModelParams.viralK >= 0.2 ? '📊' : '📉'}
                </div>
              </div>
            </div>
          </Card>
        </div>
      </PageSection>

      {/* Combined User Growth Projection and Detailed Projections */}
      <PageSection title="User Growth Analysis">
        <Card>
          <div className="flex justify-between items-center mb-6">
            <div className="flex items-center space-x-2">
              <button
                onClick={() => setProjectionView('chart')}
                className={cn(
                  "px-4 py-2 rounded-lg font-medium transition-colors",
                  projectionView === 'chart'
                    ? "bg-primary-600 text-white"
                    : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                )}
              >
                <div className="flex items-center space-x-2">
                  <TrendingUp className="w-4 h-4" />
                  <span>Growth Chart</span>
                </div>
              </button>
              <button
                onClick={() => setProjectionView('table')}
                className={cn(
                  "px-4 py-2 rounded-lg font-medium transition-colors",
                  projectionView === 'table'
                    ? "bg-primary-600 text-white"
                    : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                )}
              >
                <div className="flex items-center space-x-2">
                  <Activity className="w-4 h-4" />
                  <span>Detailed Table</span>
                </div>
              </button>
            </div>
            {projectionView === 'table' && (
              <button
                onClick={() => setShowPreciseValues(!showPreciseValues)}
                className="px-3 py-1 text-sm bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors"
              >
                {showPreciseValues ? 'Show Rounded' : 'Show Precise Values'}
              </button>
            )}
          </div>

          {projectionView === 'chart' ? (
            <ResponsiveContainer width="100%" height={400}>
              <LineChart data={calculatedPredictions}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis
                  dataKey="month"
                  label={{ value: 'Month', position: 'insideBottom', offset: -5 }}
                />
                <YAxis
                  label={{ value: 'Users', angle: -90, position: 'insideLeft' }}
                  tickFormatter={(value) => formatNumber(value)}
                />
                <Tooltip
                  formatter={(value: number) => formatNumber(value)}
                  contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }}
                />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="totalUsers"
                  stroke="#3b82f6"
                  strokeWidth={2}
                  name="Total Users"
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="newUsers"
                  stroke="#10b981"
                  strokeWidth={2}
                  name="New Users"
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="churnedUsers"
                  stroke="#ef4444"
                  strokeWidth={2}
                  name="Churned Users"
                  strokeDasharray="5 5"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full">
                <thead>
                  <tr className="border-b border-gray-200">
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Month</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Total Users</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">New Users</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Paid</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Viral</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Churned</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">CAC</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Saturation</th>
                  </tr>
                </thead>
                <tbody>
                  {calculatedPredictions.slice(0, 12).map((row, index) => (
                    <tr key={row.month} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                      <td className="py-3 px-4 text-sm text-gray-900">{row.month}</td>
                      <td className="py-3 px-4 text-sm text-gray-900 text-right">
                        {showPreciseValues ? Math.round(row.totalUsers).toLocaleString() : formatNumber(row.totalUsers)}
                      </td>
                      <td className="py-3 px-4 text-sm text-gray-900 text-right">
                        {showPreciseValues ? Math.round(row.newUsers).toLocaleString() : formatNumber(row.newUsers)}
                      </td>
                      <td className="py-3 px-4 text-sm text-gray-900 text-right">
                        {showPreciseValues ? Math.round(row.paidUsers).toLocaleString() : formatNumber(row.paidUsers)}
                      </td>
                      <td className="py-3 px-4 text-sm text-gray-900 text-right">
                        {showPreciseValues ? Math.round(row.viralUsers).toLocaleString() : formatNumber(row.viralUsers)}
                      </td>
                      <td className="py-3 px-4 text-sm text-gray-900 text-right">
                        {showPreciseValues ? Math.round(row.churnedUsers).toLocaleString() : formatNumber(row.churnedUsers)}
                      </td>
                      <td className="py-3 px-4 text-sm text-gray-900 text-right">¥{Math.round(row.cac)}</td>
                      <td className="py-3 px-4 text-sm text-gray-900 text-right">{row.saturation.toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </PageSection>

      {/* Cohort Distribution Chart */}
      {calculatedCohortDistributions.length > 0 && (
        <PageSection title="Cohort Distribution Evolution">
          <Card>
            <div className="mb-4">
              <p className="text-sm text-gray-600">用户分群随时间的演化（堆叠条形图）</p>
            </div>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={calculatedCohortDistributions}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="month" />
                <YAxis tickFormatter={(value) => formatNumber(value)} />
                <Tooltip
                  formatter={(value: number) => formatNumber(Math.round(value))}
                  contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }}
                />
                <Legend />
                <Bar dataKey="C0" stackId="1" fill={getCohortColor(0)} name="C0 (新用户)" />
                <Bar dataKey="C1" stackId="1" fill={getCohortColor(1)} name="C1 (1月龄)" />
                <Bar dataKey="C2" stackId="1" fill={getCohortColor(2)} name="C2 (2月龄)" />
                <Bar dataKey="C3" stackId="1" fill={getCohortColor(3)} name="C3 (3月龄)" />
                <Bar dataKey="C4" stackId="1" fill={getCohortColor(4)} name="C4 (4月龄)" />
                <Bar dataKey="C5" stackId="1" fill={getCohortColor(5)} name="C5 (5月龄)" />
                <Bar dataKey="C6Plus" stackId="1" fill={getCohortColor(6)} name="C6+ (成熟)" />
              </BarChart>
            </ResponsiveContainer>

            {/* Cohort Metrics Summary */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4 pt-4 border-t">
              {calculatedCohortDistributions.length > 0 && (
                <>
                  <div className="text-center">
                    <p className="text-sm text-gray-600">最新加权流失率</p>
                    <p className={cn(
                      "text-xl font-bold",
                      Math.abs(calculatedCohortDistributions[calculatedCohortDistributions.length - 1].weightedChurn - 0.05) < 0.001
                        ? "text-green-600"
                        : Math.abs(calculatedCohortDistributions[calculatedCohortDistributions.length - 1].weightedChurn - 0.05) < 0.005
                        ? "text-yellow-600"
                        : "text-red-600"
                    )}>
                      {formatChurnRate(calculatedCohortDistributions[calculatedCohortDistributions.length - 1].weightedChurn)}
                    </p>
                  </div>
                  <div className="text-center">
                    <p className="text-sm text-gray-600">成熟用户占比</p>
                    <p className="text-xl font-bold text-gray-900">
                      {((calculatedCohortDistributions[calculatedCohortDistributions.length - 1].C6Plus /
                        calculatedCohortDistributions[calculatedCohortDistributions.length - 1].totalUsers) * 100).toFixed(1)}%
                    </p>
                  </div>
                  <div className="text-center">
                    <p className="text-sm text-gray-600">验证状态</p>
                    <p className={cn(
                      "text-xl font-bold",
                      calculatedCohortDistributions[calculatedCohortDistributions.length - 1].validation.isValid
                        ? "text-green-600"
                        : "text-red-600"
                    )}>
                      {calculatedCohortDistributions[calculatedCohortDistributions.length - 1].validation.isValid
                        ? "✓ 有效"
                        : "⚠ 偏差过大"}
                    </p>
                  </div>
                </>
              )}
            </div>
          </Card>
        </PageSection>
      )}

      {/* Revenue Projections Section */}
      {revenueProjections.length > 0 && (
        <PageSection title="Revenue Projections">
          <Card>
            <div className="p-6">
              {/* View Toggle and Month Selector */}
              <div className="flex justify-between items-center mb-4">
                <h3 className="text-lg font-semibold">Monthly Recurring Revenue (MRR)</h3>
                <div className="flex items-center gap-4">
                  {/* Month Selector for Details View */}
                  {!showRevenueChart && (
                    <div className="flex items-center gap-2">
                      <label className="text-sm text-gray-600">Month:</label>
                      <select
                        value={selectedRevenueMonth}
                        onChange={(e) => setSelectedRevenueMonth(Number(e.target.value))}
                        className="px-3 py-1 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                      >
                        {revenueProjections.map((proj) => (
                          <option key={proj.month} value={proj.month}>
                            Month {proj.month}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  {/* View Toggle */}
                  <div className="flex items-center bg-gray-100 rounded-lg p-1">
                    <button
                      onClick={() => setShowRevenueChart(true)}
                      className={`px-3 py-1 rounded text-sm font-medium transition-colors ${
                        showRevenueChart
                          ? 'bg-white text-gray-900 shadow-sm'
                          : 'text-gray-600 hover:text-gray-900'
                      }`}
                    >
                      <svg className="w-4 h-4 inline mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                      </svg>
                      Chart
                    </button>
                    <button
                      onClick={() => setShowRevenueChart(false)}
                      className={`px-3 py-1 rounded text-sm font-medium transition-colors ${
                        !showRevenueChart
                          ? 'bg-white text-gray-900 shadow-sm'
                          : 'text-gray-600 hover:text-gray-900'
                      }`}
                    >
                      <svg className="w-4 h-4 inline mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 10h18M3 14h18m-9-4v8m-7 0h14a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
                      </svg>
                      Details
                    </button>
                  </div>
                </div>
              </div>

              {/* Chart View */}
              {showRevenueChart ? (
                <ResponsiveContainer width="100%" height={400}>
                  <ComposedChart data={revenueProjections}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="month" />
                    <YAxis tickFormatter={(value) => formatNumber(value)} />
                    <Tooltip formatter={(value: number) => `¥${value.toLocaleString()}`} />
                    <Legend />
                    {/* Stacked Bars for Cohort Revenue */}
                    <Bar dataKey="c0Revenue" stackId="revenue" fill="#ef444480" name="C0 (新用户)" />
                    <Bar dataKey="c1Revenue" stackId="revenue" fill="#f9731680" name="C1 (1月龄)" />
                    <Bar dataKey="c2Revenue" stackId="revenue" fill="#eab30880" name="C2 (2月龄)" />
                    <Bar dataKey="c3Revenue" stackId="revenue" fill="#10b98180" name="C3 (3月龄)" />
                    <Bar dataKey="c4Revenue" stackId="revenue" fill="#06b6d480" name="C4 (4月龄)" />
                    <Bar dataKey="c5Revenue" stackId="revenue" fill="#3b82f680" name="C5 (5月龄)" />
                    <Bar dataKey="c6PlusRevenue" stackId="revenue" fill="#8b5cf680" name="C6+ (成熟)" />
                    {/* Line for Total MRR */}
                    <Line
                      type="monotone"
                      dataKey="mrr"
                      stroke="#10b981"
                      strokeWidth={3}
                      name="Total MRR"
                      dot={false}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              ) : (
                /* Details View with Month-specific Data */
                <div>
                  {/* Summary for Selected Month */}
                  <div className="mb-6 p-4 bg-blue-50 rounded-lg">
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                      <div>
                        <p className="text-sm text-gray-600">Total MRR</p>
                        <p className="text-xl font-bold text-gray-900">
                          ¥{revenueProjections.find(p => p.month === selectedRevenueMonth)?.mrr.toLocaleString() || 0}
                        </p>
                      </div>
                      <div>
                        <p className="text-sm text-gray-600">Paying Users</p>
                        <p className="text-xl font-bold text-gray-900">
                          {revenueProjections.find(p => p.month === selectedRevenueMonth)?.payingUsers.toLocaleString() || 0}
                        </p>
                      </div>
                      <div>
                        <p className="text-sm text-gray-600">ARPU</p>
                        <p className="text-xl font-bold text-gray-900">
                          ¥{revenueProjections.find(p => p.month === selectedRevenueMonth)?.arpu || 0}
                        </p>
                      </div>
                      <div>
                        <p className="text-sm text-gray-600">Growth Rate</p>
                        <p className="text-xl font-bold text-gray-900">
                          {revenueProjections.find(p => p.month === selectedRevenueMonth)?.growth.toFixed(1) || 0}%
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Cohort Revenue Details for Selected Month */}
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="border-b">
                          <th className="text-left p-2">Cohort</th>
                          <th className="text-right p-2">Users</th>
                          <th className="text-right p-2">Conv. Rate</th>
                          <th className="text-right p-2">ARPU</th>
                          <th className="text-right p-2">Revenue</th>
                          <th className="text-right p-2">% of Total</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(() => {
                          const selectedMonthData = revenueProjections.find(p => p.month === selectedRevenueMonth);
                          const selectedCohortDist = calculatedCohortDistributions.find(d => d.month === selectedRevenueMonth - 1) || calculatedCohortDistributions[0];
                          const totalRevenue = selectedMonthData?.mrr || 0;

                          return calculateCohortRevenue(selectedCohortDist, revenueModelParams).map((row, index) => (
                            <tr key={index} className="border-b hover:bg-gray-50">
                              <td className="p-2 font-medium">{row.cohort}</td>
                              <td className="text-right p-2">{row.users.toLocaleString()}</td>
                              <td className="text-right p-2">{row.conversionRate.toFixed(1)}%</td>
                              <td className="text-right p-2">¥{row.arpu}</td>
                              <td className="text-right p-2 font-semibold">¥{row.revenue.toLocaleString()}</td>
                              <td className="text-right p-2">
                                {totalRevenue > 0 ? ((row.revenue / totalRevenue) * 100).toFixed(1) : 0}%
                              </td>
                            </tr>
                          ));
                        })()}
                      </tbody>
                      <tfoot>
                        <tr className="font-bold bg-gray-50">
                          <td className="p-2">Total</td>
                          <td className="text-right p-2">
                            {(calculatedCohortDistributions.find(d => d.month === selectedRevenueMonth - 1)?.totalUsers || 0).toLocaleString()}
                          </td>
                          <td className="text-right p-2">-</td>
                          <td className="text-right p-2">
                            ¥{revenueProjections.find(p => p.month === selectedRevenueMonth)?.arpu || 0}
                          </td>
                          <td className="text-right p-2">
                            ¥{revenueProjections.find(p => p.month === selectedRevenueMonth)?.mrr.toLocaleString() || 0}
                          </td>
                          <td className="text-right p-2">100%</td>
                        </tr>
                      </tfoot>
                    </table>
                  </div>
                </div>
              )}
            </div>
          </Card>
        </PageSection>
      )}

      {/* Cost Analysis Section */}
      {costProjections.length > 0 && (
        <PageSection title="Cost Analysis">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Cost Breakdown Chart */}
            <Card>
              <h3 className="text-lg font-semibold mb-4">Monthly Cost Breakdown</h3>
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={costProjections.slice(0, 12)}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="month" />
                  <YAxis tickFormatter={(value) => formatNumber(value)} />
                  <Tooltip formatter={(value: number) => `¥${value.toLocaleString()}`} />
                  <Legend />
                  <Bar dataKey="breakdown.marketing" stackId="cost" fill="#ef4444" name="Marketing" />
                  <Bar dataKey="breakdown.operation" stackId="cost" fill="#3b82f6" name="Operation" />
                  <Bar dataKey="breakdown.service" stackId="cost" fill="#10b981" name="Service" />
                  <Bar dataKey="breakdown.server" stackId="cost" fill="#8b5cf6" name="Server" />
                </BarChart>
              </ResponsiveContainer>
            </Card>

            {/* Runway Projection */}
            <Card>
              <h3 className="text-lg font-semibold mb-4">Cash Flow & Runway</h3>
              <ResponsiveContainer width="100%" height={300}>
                <ComposedChart data={costProjections.map((cost, index) => {
                  const revenue = revenueProjections[index] || { mrr: 0 };
                  const netCashFlow = revenue.mrr - cost.costs;
                  const cumulativeCashFlow = costProjections.slice(0, index + 1).reduce((acc, c, i) => {
                    const r = revenueProjections[i]?.mrr || 0;
                    return acc + (r - c.costs);
                  }, costModelParams.initialFund);

                  return {
                    month: cost.month,
                    costs: -cost.costs,
                    revenue: revenue.mrr,
                    netCashFlow,
                    balance: cumulativeCashFlow
                  };
                })}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="month" />
                  <YAxis yAxisId="left" tickFormatter={(value) => formatNumber(value)} />
                  <YAxis yAxisId="right" orientation="right" tickFormatter={(value) => formatNumber(value)} />
                  <Tooltip formatter={(value: number) => `¥${value.toLocaleString()}`} />
                  <Legend />
                  <Bar yAxisId="left" dataKey="costs" fill="#ef444480" name="Costs" />
                  <Bar yAxisId="left" dataKey="revenue" fill="#10b98180" name="Revenue" />
                  <Line yAxisId="right" type="monotone" dataKey="balance" stroke="#8b5cf6" strokeWidth={2} name="Balance" dot={false} />
                </ComposedChart>
              </ResponsiveContainer>

              {/* Runway Summary */}
              <div className="mt-4 grid grid-cols-3 gap-4 text-center">
                <div className="p-3 bg-gray-50 rounded-lg">
                  <p className="text-xs text-gray-600">Runway</p>
                  <p className={cn(
                    "text-xl font-bold",
                    runwayMetrics.runwayMonths > 18 ? "text-green-600" :
                    runwayMetrics.runwayMonths > 12 ? "text-yellow-600" : "text-red-600"
                  )}>
                    {runwayMetrics.runwayMonths} months
                  </p>
                </div>
                <div className="p-3 bg-gray-50 rounded-lg">
                  <p className="text-xs text-gray-600">Break-even</p>
                  <p className="text-xl font-bold text-blue-600">
                    {runwayMetrics.breakEvenMonth ? `Month ${runwayMetrics.breakEvenMonth}` : 'Not yet'}
                  </p>
                </div>
                <div className="p-3 bg-gray-50 rounded-lg">
                  <p className="text-xs text-gray-600">Final Balance</p>
                  <p className={cn(
                    "text-xl font-bold",
                    runwayMetrics.finalBalance > 0 ? "text-green-600" : "text-red-600"
                  )}>
                    ¥{formatNumber(Math.abs(runwayMetrics.finalBalance))}
                  </p>
                </div>
              </div>
            </Card>
          </div>

          {/* Cost Efficiency Metrics */}
          <Card className="mt-6">
            <h3 className="text-lg font-semibold mb-4">Cost Efficiency Analysis</h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="p-4 bg-gray-50 rounded-lg">
                <p className="text-sm text-gray-600">Cost per User</p>
                <p className="text-2xl font-bold text-gray-900">
                  ¥{calculatedPredictions.length > 0 && calculatedPredictions[calculatedPredictions.length - 1].totalUsers > 0
                    ? Math.round(integratedMetrics.monthlyBurn / calculatedPredictions[calculatedPredictions.length - 1].totalUsers)
                    : 0}
                </p>
                <p className="text-xs text-gray-500 mt-1">Monthly average</p>
              </div>
              <div className="p-4 bg-gray-50 rounded-lg">
                <p className="text-sm text-gray-600">Cost per Paying User</p>
                <p className="text-2xl font-bold text-gray-900">
                  ¥{revenueMetrics.payingUsers > 0
                    ? Math.round(integratedMetrics.monthlyBurn / revenueMetrics.payingUsers)
                    : 0}
                </p>
                <p className="text-xs text-gray-500 mt-1">Monthly average</p>
              </div>
              <div className="p-4 bg-gray-50 rounded-lg">
                <p className="text-sm text-gray-600">Marketing Efficiency</p>
                <p className="text-2xl font-bold text-gray-900">
                  {costProjections.length > 0
                    ? ((userModelParams.budget / costProjections[costProjections.length - 1].costs) * 100).toFixed(0)
                    : 0}%
                </p>
                <p className="text-xs text-gray-500 mt-1">Of total costs</p>
              </div>
              <div className="p-4 bg-gray-50 rounded-lg">
                <p className="text-sm text-gray-600">Burn Multiple</p>
                <p className="text-2xl font-bold text-gray-900">
                  {revenueMetrics.mrr > 0
                    ? (integratedMetrics.monthlyBurn / revenueMetrics.mrr).toFixed(1)
                    : '∞'}x
                </p>
                <p className="text-xs text-gray-500 mt-1">Cost vs Revenue</p>
              </div>
            </div>
          </Card>
        </PageSection>
      )}

      {/* Settings Section */}
      <PageSection title="Configuration">
        <Card>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Prediction Interval</label>
              <select className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500">
                <option>Daily</option>
                <option>Weekly</option>
                <option>Monthly</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Data Source</label>
              <select className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500">
                <option>Not Connected</option>
              </select>
            </div>
            <div className="flex items-center space-x-2">
              <input type="checkbox" id="autoRefresh" className="rounded" />
              <label htmlFor="autoRefresh" className="text-sm text-gray-700">Enable automatic updates</label>
            </div>
          </div>
        </Card>
      </PageSection>

      {/* Debug Mode Section - Always at bottom when enabled */}
      {debugMode && (
        <PageSection title="Debug Table - Calculation Comparison">
          <Card>
            <div className="mb-4 p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
              <p className="text-sm text-yellow-800">
                <strong>Debug Mode:</strong> Showing detailed calculations with 2 decimal precision.
                Comparing User Model vs Cohort Model calculations.
              </p>
            </div>
            <DebugTable
              predictions={calculatedPredictions}
              cohortDistributions={calculatedCohortDistributions}
              churnRates={cohortModelParams.mode === 'cohort-driven' ? cohortModelParams.churnRates : cohortModelParams.churnWeights}
            />
          </Card>
        </PageSection>
      )}

      {/* User Model Overlay */}
      <UserModelOverlay
        isOpen={selectedModel === 'user-model'}
        onClose={() => setSelectedModel(null)}
        onSave={() => {
          // Parameters are automatically saved to store by the overlay
          setRefreshing(true);
          setTimeout(() => setRefreshing(false), 500);
        }}
      />

      {/* Cohort Model Overlay */}
      <CohortModelOverlay
        isOpen={selectedModel === 'cohort-model'}
        onClose={() => setSelectedModel(null)}
        onSave={() => {
          // Parameters are automatically saved to store by the overlay
          setRefreshing(true);
          setTimeout(() => setRefreshing(false), 500);
        }}
      />

      {/* Revenue Model Overlay */}
      <RevenueModelOverlay
        isOpen={selectedModel === 'revenue-model'}
        onClose={() => setSelectedModel(null)}
        onSave={() => {
          setRefreshing(true);
          setTimeout(() => setRefreshing(false), 500);
        }}
      />

      {/* Cost Model Overlay */}
      <CostModelOverlay
        isOpen={selectedModel === 'cost-model'}
        onClose={() => setSelectedModel(null)}
        onSave={() => {
          setRefreshing(true);
          setTimeout(() => setRefreshing(false), 500);
        }}
      />
    </PageLayout>
  );
};