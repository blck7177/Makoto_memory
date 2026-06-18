import React, { useState, useEffect, useMemo } from 'react';
import {
  Users, TrendingUp, DollarSign, AlertCircle, Activity,
  Calculator, Zap, Info, Download, RefreshCw
} from 'lucide-react';
import {
  LineChart, Line, AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  ComposedChart
} from 'recharts';
import { PageLayout, PageHeader, PageSection, Card } from './common';
import { cn } from '../utils/helpers';

interface ModelParameters {
  budget: number;           // Monthly marketing budget (元/月)
  cacBase: number;          // Base customer acquisition cost (元/用户)
  viralK: number;          // Viral coefficient
  churnRate: number;       // Monthly churn rate (percentage)
  tam: number;             // Total addressable market
  timeHorizon: number;     // Prediction time horizon (months)
  delta: number;           // Market saturation impact coefficient (δ)
  // Advanced viral parameters (optional, calculated from viralK if not set)
  reach?: number;          // Number of people each user can reach
  conversionRate?: number; // Conversion rate of reached people
}

interface PredictionData {
  month: number;
  totalUsers: number;
  newUsers: number;
  paidUsers: number;
  viralUsers: number;
  churnedUsers: number;
  cac: number;
  saturation: number;
}

interface SteadyStateMetrics {
  steadyStateUsers: number;
  steadyStateNewUsers: number;
  monthsToSteadyState: number;
}

export const UserModel: React.FC = () => {
  const [activeTab, setActiveTab] = useState('parameters');
  const [showPreciseValues, setShowPreciseValues] = useState(false);
  const [advancedViralMode, setAdvancedViralMode] = useState(false);
  const [parameters, setParameters] = useState<ModelParameters>({
    budget: 100000,  // Changed from 500000 to 100000 to match your testing
    cacBase: 30,      // Changed from 50 to 30 to match your testing
    viralK: 0.5,
    churnRate: 5,
    tam: 10000000,
    timeHorizon: 24,
    delta: 0.5,       // Default market saturation impact
    reach: 50,        // Default reach per user
    conversionRate: 0.01  // Default 1% conversion rate
  });

  const [scenario, setScenario] = useState<'custom' | 'aggressive' | 'moderate' | 'conservative'>('custom');

  // Calculate predictions based on parameters
  const predictions = useMemo(() => {
    const data: PredictionData[] = [];
    let totalUsers = 0;
    let previousNewUsers = 0;

    // Debug logging commented out - uncomment if needed for troubleshooting
    // console.log('=== Model Parameters ===', {
    //   budget: parameters.budget,
    //   cacBase: parameters.cacBase,
    //   viralK: parameters.viralK,
    //   churnRate: parameters.churnRate,
    //   tam: parameters.tam
    // });

    for (let month = 1; month <= parameters.timeHorizon; month++) {
      // Calculate saturation and dynamic CAC
      const saturation = totalUsers / parameters.tam;
      const dynamicCac = parameters.cacBase * (1 + parameters.delta * saturation);

      // Calculate new users
      const paidUsers = parameters.budget / dynamicCac;
      const viralUsers = parameters.viralK * previousNewUsers;
      const newUsers = paidUsers + viralUsers;

      // Debug logging commented out - uncomment if needed for troubleshooting
      // if (month <= 3) {
      //   console.log(`Month ${month} Debug:`, {
      //     previousNewUsers,
      //     viralK: parameters.viralK,
      //     viralCalculation: `${parameters.viralK} * ${previousNewUsers} = ${viralUsers}`,
      //     paidUsers,
      //     viralUsers,
      //     newUsers,
      //     dynamicCac,
      //     budgetUsed: parameters.budget
      //   });
      // }

      // Calculate churn
      const churnedUsers = totalUsers * (parameters.churnRate / 100);

      // Update total users
      totalUsers = totalUsers + newUsers - churnedUsers;

      data.push({
        month,
        totalUsers: totalUsers,  // Keep full precision
        newUsers: newUsers,      // Keep full precision
        paidUsers: paidUsers,    // Keep full precision
        viralUsers: viralUsers,  // Keep full precision
        churnedUsers: churnedUsers,  // Keep full precision
        cac: dynamicCac,        // Keep full precision
        saturation: saturation * 100
      });

      previousNewUsers = newUsers;
    }

    return data;
  }, [parameters]);

  // Calculate steady state metrics
  const steadyStateMetrics = useMemo((): SteadyStateMetrics => {
    const { budget, cacBase, viralK, churnRate } = parameters;
    const churnRateDecimal = churnRate / 100;

    // Steady state new users per month
    const steadyStateNewUsers = (budget / cacBase) / (1 - viralK);

    // Steady state total users
    const steadyStateUsers = steadyStateNewUsers / churnRateDecimal;

    // Estimate months to reach 90% of steady state
    const monthsToSteadyState = Math.ceil(-Math.log(0.1) / churnRateDecimal);

    return {
      steadyStateUsers: Math.round(steadyStateUsers),
      steadyStateNewUsers: Math.round(steadyStateNewUsers),
      monthsToSteadyState
    };
  }, [parameters]);

  // Apply scenario presets
  const applyScenario = (scenarioType: 'aggressive' | 'moderate' | 'conservative') => {
    const scenarios = {
      aggressive: {
        budget: 1000000,
        cacBase: 60,
        viralK: 0.7,
        churnRate: 4,
        tam: 10000000,
        timeHorizon: 24,
        delta: 0.3,  // Lower delta for aggressive growth
        reach: 70,
        conversionRate: 0.01
      },
      moderate: {
        budget: 100000,
        cacBase: 30,
        viralK: 0.5,
        churnRate: 5,
        tam: 10000000,
        timeHorizon: 24,
        delta: 0.5,
        reach: 50,
        conversionRate: 0.01
      },
      conservative: {
        budget: 200000,
        cacBase: 40,
        viralK: 0.3,
        churnRate: 6,
        tam: 10000000,
        timeHorizon: 24,
        delta: 0.7,  // Higher delta for conservative scenario
        reach: 30,
        conversionRate: 0.01
      }
    };

    setParameters(scenarios[scenarioType]);
    setScenario(scenarioType);
  };

  const handleParameterChange = (key: keyof ModelParameters, value: number) => {
    setParameters(prev => ({ ...prev, [key]: value }));
    setScenario('custom');
  };

  const tabs = [
    { key: 'parameters', label: 'Parameters', icon: Calculator },
    { key: 'predictions', label: 'Predictions', icon: TrendingUp },
    { key: 'analysis', label: 'Analysis', icon: Activity },
  ];

  const formatNumber = (num: number, precision: number = 0) => {
    // Round to specified precision first
    const rounded = Math.round(num);
    if (rounded >= 1000000) return `${(rounded / 1000000).toFixed(1)}M`;
    if (rounded >= 1000) return `${(rounded / 1000).toFixed(precision)}K`;
    return rounded.toString();
  };

  const formatCurrency = (num: number) => {
    return `¥${formatNumber(num)}`;
  };

  return (
    <PageLayout>
      <PageHeader
        title="User Growth Model"
        subtitle="Predict user acquisition and growth dynamics"
        icon={Users}
        iconGradient="from-blue-500 to-cyan-600"
        tabs={tabs}
        activeTab={activeTab}
        onTabChange={setActiveTab}
      />

      {/* Parameters Tab */}
      {activeTab === 'parameters' && (
        <>
          {/* Scenario Presets */}
          <PageSection title="Growth Scenarios">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              <Card
                className={cn(
                  "cursor-pointer transition-all",
                  scenario === 'aggressive' && "ring-2 ring-primary-500"
                )}
                onClick={() => applyScenario('aggressive')}
              >
                <h4 className="font-semibold text-gray-900 mb-2">Aggressive Growth</h4>
                <p className="text-sm text-gray-600">High budget, high viral coefficient</p>
                <div className="mt-3 space-y-1 text-xs text-gray-500">
                  <p>Budget: ¥1M/month</p>
                  <p>K: 0.7, CAC: ¥60</p>
                </div>
              </Card>

              <Card
                className={cn(
                  "cursor-pointer transition-all",
                  scenario === 'moderate' && "ring-2 ring-primary-500"
                )}
                onClick={() => applyScenario('moderate')}
              >
                <h4 className="font-semibold text-gray-900 mb-2">Moderate Growth</h4>
                <p className="text-sm text-gray-600">Balanced approach</p>
                <div className="mt-3 space-y-1 text-xs text-gray-500">
                  <p>Budget: ¥100K/month</p>
                  <p>K: 0.5, CAC: ¥30</p>
                </div>
              </Card>

              <Card
                className={cn(
                  "cursor-pointer transition-all",
                  scenario === 'conservative' && "ring-2 ring-primary-500"
                )}
                onClick={() => applyScenario('conservative')}
              >
                <h4 className="font-semibold text-gray-900 mb-2">Conservative Growth</h4>
                <p className="text-sm text-gray-600">Low budget, low risk</p>
                <div className="mt-3 space-y-1 text-xs text-gray-500">
                  <p>Budget: ¥200K/month</p>
                  <p>K: 0.3, CAC: ¥40</p>
                </div>
              </Card>

              <Card
                className={cn(
                  "cursor-pointer transition-all",
                  scenario === 'custom' && "ring-2 ring-primary-500"
                )}
              >
                <h4 className="font-semibold text-gray-900 mb-2">Custom Parameters</h4>
                <p className="text-sm text-gray-600">Fine-tune all values</p>
                <div className="mt-3 space-y-1 text-xs text-gray-500">
                  <p>Adjust below</p>
                </div>
              </Card>
            </div>
          </PageSection>

          {/* Parameter Controls */}
          <PageSection title="Model Parameters">
            <Card>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {/* Marketing Budget */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">Marketing Budget</span>
                    <span className="text-sm font-semibold text-gray-900">{formatCurrency(parameters.budget)}/month</span>
                  </label>
                  <input
                    type="range"
                    min="10000"
                    max="2000000"
                    step="10000"
                    value={parameters.budget}
                    onChange={(e) => handleParameterChange('budget', Number(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>¥10K</span>
                    <span>¥2M</span>
                  </div>
                </div>

                {/* CAC Base */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">Base CAC</span>
                    <span className="text-sm font-semibold text-gray-900">¥{parameters.cacBase}/user</span>
                  </label>
                  <input
                    type="range"
                    min="10"
                    max="200"
                    step="5"
                    value={parameters.cacBase}
                    onChange={(e) => handleParameterChange('cacBase', Number(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>¥10</span>
                    <span>¥200</span>
                  </div>
                </div>

                {/* Viral Coefficient K */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">
                      Viral Coefficient (K)
                      <Info className="inline w-3 h-3 ml-1 text-gray-400" />
                    </span>
                    <span className="text-sm font-semibold text-gray-900">{parameters.viralK}</span>
                  </label>
                  <input
                    type="range"
                    min="0"
                    max="0.99"
                    step="0.01"
                    value={parameters.viralK}
                    onChange={(e) => handleParameterChange('viralK', Number(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>0</span>
                    <span>0.99</span>
                  </div>
                  {parameters.viralK > 0.7 && (
                    <p className="text-xs text-yellow-600 mt-1 flex items-center">
                      <AlertCircle className="w-3 h-3 mr-1" />
                      High K value may be unrealistic
                    </p>
                  )}
                </div>

                {/* Churn Rate */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">Monthly Churn Rate</span>
                    <span className="text-sm font-semibold text-gray-900">{parameters.churnRate}%</span>
                  </label>
                  <input
                    type="range"
                    min="1"
                    max="20"
                    step="0.5"
                    value={parameters.churnRate}
                    onChange={(e) => handleParameterChange('churnRate', Number(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>1%</span>
                    <span>20%</span>
                  </div>
                </div>

                {/* TAM */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">Total Addressable Market</span>
                    <span className="text-sm font-semibold text-gray-900">{formatNumber(parameters.tam)} users</span>
                  </label>
                  <input
                    type="range"
                    min="100000"
                    max="50000000"
                    step="100000"
                    value={parameters.tam}
                    onChange={(e) => handleParameterChange('tam', Number(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>100K</span>
                    <span>50M</span>
                  </div>
                </div>

                {/* Time Horizon */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">Prediction Horizon</span>
                    <span className="text-sm font-semibold text-gray-900">{parameters.timeHorizon} months</span>
                  </label>
                  <input
                    type="range"
                    min="6"
                    max="60"
                    step="6"
                    value={parameters.timeHorizon}
                    onChange={(e) => handleParameterChange('timeHorizon', Number(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>6</span>
                    <span>60</span>
                  </div>
                </div>

                {/* Delta - Market Saturation Impact */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">
                      Market Saturation Impact (δ)
                      <Info className="inline w-3 h-3 ml-1 text-gray-400" />
                    </span>
                    <span className="text-sm font-semibold text-gray-900">{parameters.delta}</span>
                  </label>
                  <input
                    type="range"
                    min="0"
                    max="2"
                    step="0.1"
                    value={parameters.delta}
                    onChange={(e) => handleParameterChange('delta', Number(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>0 (no impact)</span>
                    <span>2 (high impact)</span>
                  </div>
                  <p className="text-xs text-gray-500 mt-1">
                    Controls how much CAC increases with market saturation
                  </p>
                </div>
              </div>
            </Card>
          </PageSection>

          {/* Advanced Viral Parameters */}
          <PageSection title="Advanced Viral Parameters">
            <Card>
              <div className="mb-4">
                <div className="flex items-center justify-between">
                  <label className="flex items-center space-x-2">
                    <input
                      type="checkbox"
                      checked={advancedViralMode}
                      onChange={(e) => {
                        setAdvancedViralMode(e.target.checked);
                        if (!e.target.checked) {
                          // Calculate K from reach and conversion when switching back
                          const newK = (parameters.reach || 50) * (parameters.conversionRate || 0.01);
                          handleParameterChange('viralK', newK);
                        }
                      }}
                      className="rounded"
                    />
                    <span className="text-sm font-medium text-gray-700">
                      Use Advanced Viral Settings (Reach × Conversion Rate)
                    </span>
                  </label>
                  {advancedViralMode && (
                    <span className="text-sm text-gray-500">
                      K = {((parameters.reach || 50) * (parameters.conversionRate || 0.01)).toFixed(3)}
                    </span>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {advancedViralMode ? (
                  <>
                    {/* Reach */}
                    <div>
                      <label className="flex items-center justify-between mb-2">
                        <span className="text-sm font-medium text-gray-700">Reach per User</span>
                        <span className="text-sm font-semibold text-gray-900">{parameters.reach} people</span>
                      </label>
                      <input
                        type="range"
                        min="10"
                        max="200"
                        step="5"
                        value={parameters.reach}
                        onChange={(e) => {
                          const newReach = Number(e.target.value);
                          handleParameterChange('reach', newReach);
                          handleParameterChange('viralK', newReach * (parameters.conversionRate || 0.01));
                        }}
                        className="w-full"
                      />
                      <div className="flex justify-between text-xs text-gray-500 mt-1">
                        <span>10</span>
                        <span>200</span>
                      </div>
                    </div>

                    {/* Conversion Rate */}
                    <div>
                      <label className="flex items-center justify-between mb-2">
                        <span className="text-sm font-medium text-gray-700">Conversion Rate</span>
                        <span className="text-sm font-semibold text-gray-900">{((parameters.conversionRate || 0.01) * 100).toFixed(1)}%</span>
                      </label>
                      <input
                        type="range"
                        min="0.001"
                        max="0.05"
                        step="0.001"
                        value={parameters.conversionRate}
                        onChange={(e) => {
                          const newRate = Number(e.target.value);
                          handleParameterChange('conversionRate', newRate);
                          handleParameterChange('viralK', (parameters.reach || 50) * newRate);
                        }}
                        className="w-full"
                      />
                      <div className="flex justify-between text-xs text-gray-500 mt-1">
                        <span>0.1%</span>
                        <span>5%</span>
                      </div>
                    </div>
                  </>
                ) : (
                  <div className="col-span-2">
                    <p className="text-sm text-gray-500 text-center py-4">
                      Enable advanced mode to separately control reach and conversion rate
                    </p>
                  </div>
                )}
              </div>
            </Card>
          </PageSection>

          {/* Live Calculations */}
          <PageSection title="Live Calculations">
            <Card>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="bg-blue-50 rounded-lg p-4">
                  <h4 className="text-sm font-medium text-blue-900 mb-2">Monthly Paid Acquisition</h4>
                  <p className="text-2xl font-bold text-blue-700">
                    {formatNumber(Math.round(parameters.budget / parameters.cacBase))} users
                  </p>
                  <p className="text-xs text-blue-600 mt-1">
                    = {formatCurrency(parameters.budget)} / ¥{parameters.cacBase}
                  </p>
                </div>

                <div className="bg-green-50 rounded-lg p-4">
                  <h4 className="text-sm font-medium text-green-900 mb-2">Viral Multiplier</h4>
                  <p className="text-2xl font-bold text-green-700">
                    {(1 / (1 - parameters.viralK)).toFixed(2)}x
                  </p>
                  <p className="text-xs text-green-600 mt-1">
                    Each paid user brings {((1 / (1 - parameters.viralK)) - 1).toFixed(2)} additional users
                  </p>
                </div>

                <div className="bg-purple-50 rounded-lg p-4">
                  <h4 className="text-sm font-medium text-purple-900 mb-2">Steady State Users</h4>
                  <p className="text-2xl font-bold text-purple-700">
                    {formatNumber(steadyStateMetrics.steadyStateUsers)}
                  </p>
                  <p className="text-xs text-purple-600 mt-1">
                    Reached in ~{steadyStateMetrics.monthsToSteadyState} months
                  </p>
                </div>
              </div>
            </Card>
          </PageSection>
        </>
      )}

      {/* Predictions Tab */}
      {activeTab === 'predictions' && (
        <>
          {/* Key Metrics */}
          <PageSection title="Growth Metrics">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              <Card padding="sm">
                <div className="flex items-center justify-between mb-2">
                  <div className="w-10 h-10 bg-gradient-to-br from-blue-500 to-blue-600 rounded-lg flex items-center justify-center">
                    <Users className="w-5 h-5 text-white" />
                  </div>
                </div>
                <p className="text-2xl font-bold text-gray-900">
                  {formatNumber(predictions[predictions.length - 1]?.totalUsers || 0)}
                </p>
                <p className="text-sm text-gray-500">Total Users (Month {parameters.timeHorizon})</p>
              </Card>

              <Card padding="sm">
                <div className="flex items-center justify-between mb-2">
                  <div className="w-10 h-10 bg-gradient-to-br from-green-500 to-green-600 rounded-lg flex items-center justify-center">
                    <TrendingUp className="w-5 h-5 text-white" />
                  </div>
                </div>
                <p className="text-2xl font-bold text-gray-900">
                  {formatNumber(predictions[predictions.length - 1]?.newUsers || 0)}
                </p>
                <p className="text-sm text-gray-500">Monthly New Users</p>
              </Card>

              <Card padding="sm">
                <div className="flex items-center justify-between mb-2">
                  <div className="w-10 h-10 bg-gradient-to-br from-purple-500 to-purple-600 rounded-lg flex items-center justify-center">
                    <DollarSign className="w-5 h-5 text-white" />
                  </div>
                </div>
                <p className="text-2xl font-bold text-gray-900">
                  ¥{predictions[predictions.length - 1]?.cac || 0}
                </p>
                <p className="text-sm text-gray-500">Current CAC</p>
              </Card>

              <Card padding="sm">
                <div className="flex items-center justify-between mb-2">
                  <div className="w-10 h-10 bg-gradient-to-br from-orange-500 to-orange-600 rounded-lg flex items-center justify-center">
                    <Activity className="w-5 h-5 text-white" />
                  </div>
                </div>
                <p className="text-2xl font-bold text-gray-900">
                  {predictions[predictions.length - 1]?.saturation.toFixed(1) || 0}%
                </p>
                <p className="text-sm text-gray-500">Market Saturation</p>
              </Card>
            </div>
          </PageSection>

          {/* User Growth Chart */}
          <PageSection title="User Growth Projection">
            <Card>
              <ResponsiveContainer width="100%" height={400}>
                <LineChart data={predictions}>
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
            </Card>
          </PageSection>

          {/* Acquisition Source Breakdown */}
          <PageSection title="User Acquisition Sources">
            <Card>
              <ResponsiveContainer width="100%" height={300}>
                <AreaChart data={predictions}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                  <XAxis dataKey="month" />
                  <YAxis tickFormatter={(value) => formatNumber(value)} />
                  <Tooltip
                    formatter={(value: number) => formatNumber(value)}
                    contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }}
                  />
                  <Legend />
                  <Area
                    type="monotone"
                    dataKey="paidUsers"
                    stackId="1"
                    stroke="#3b82f6"
                    fill="#93c5fd"
                    name="Paid Users"
                  />
                  <Area
                    type="monotone"
                    dataKey="viralUsers"
                    stackId="1"
                    stroke="#10b981"
                    fill="#86efac"
                    name="Viral Users"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </Card>
          </PageSection>
        </>
      )}

      {/* Analysis Tab */}
      {activeTab === 'analysis' && (
        <>
          {/* CAC Evolution */}
          <PageSection title="Customer Acquisition Cost Evolution">
            <Card>
              <ResponsiveContainer width="100%" height={300}>
                <ComposedChart data={predictions}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                  <XAxis dataKey="month" />
                  <YAxis yAxisId="left" label={{ value: 'CAC (¥)', angle: -90, position: 'insideLeft' }} />
                  <YAxis yAxisId="right" orientation="right" label={{ value: 'Saturation (%)', angle: 90, position: 'insideRight' }} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }}
                  />
                  <Legend />
                  <Bar yAxisId="left" dataKey="cac" fill="#3b82f6" name="CAC (¥)" />
                  <Line yAxisId="right" type="monotone" dataKey="saturation" stroke="#f59e0b" strokeWidth={2} name="Market Saturation (%)" dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </Card>
          </PageSection>

          {/* Steady State Analysis */}
          <PageSection title="Steady State Analysis">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <Card>
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Key Equations</h3>
                <div className="space-y-3 font-mono text-sm">
                  <div className="bg-gray-50 p-3 rounded-lg">
                    <p className="text-gray-600 mb-1">New Users:</p>
                    <p className="text-gray-900">Δusers = Δpaid + Δviral</p>
                    <p className="text-gray-900">= {formatNumber(Math.round(parameters.budget / parameters.cacBase))} + {parameters.viralK} × prev_new_users</p>
                  </div>
                  <div className="bg-gray-50 p-3 rounded-lg">
                    <p className="text-gray-600 mb-1">Viral Multiplier:</p>
                    <p className="text-gray-900">Total Impact = paid × 1/(1-K)</p>
                    <p className="text-gray-900">= paid × {(1 / (1 - parameters.viralK)).toFixed(2)}</p>
                  </div>
                  <div className="bg-gray-50 p-3 rounded-lg">
                    <p className="text-gray-600 mb-1">Steady State:</p>
                    <p className="text-gray-900">Users_ss = Δ_ss / churn_rate</p>
                    <p className="text-gray-900">= {formatNumber(steadyStateMetrics.steadyStateNewUsers)} / {parameters.churnRate}%</p>
                    <p className="text-gray-900">= {formatNumber(steadyStateMetrics.steadyStateUsers)} users</p>
                  </div>
                </div>
              </Card>

              <Card>
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Model Insights</h3>
                <div className="space-y-3">
                  {parameters.viralK >= 1 && (
                    <div className="bg-red-50 border border-red-200 rounded-lg p-3">
                      <div className="flex items-center space-x-2">
                        <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0" />
                        <div>
                          <p className="text-sm font-medium text-red-800">Model Divergence Warning</p>
                          <p className="text-xs text-red-600 mt-1">K ≥ 1 causes infinite growth. Model will not converge.</p>
                        </div>
                      </div>
                    </div>
                  )}

                  {parameters.viralK > 0.7 && parameters.viralK < 1 && (
                    <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-3">
                      <div className="flex items-center space-x-2">
                        <AlertCircle className="w-5 h-5 text-yellow-600 flex-shrink-0" />
                        <div>
                          <p className="text-sm font-medium text-yellow-800">High Viral Coefficient</p>
                          <p className="text-xs text-yellow-600 mt-1">K &gt; 0.7 is rare. Verify assumptions.</p>
                        </div>
                      </div>
                    </div>
                  )}

                  <div className="bg-blue-50 border border-blue-200 rounded-lg p-3">
                    <div className="flex items-center space-x-2">
                      <Info className="w-5 h-5 text-blue-600 flex-shrink-0" />
                      <div>
                        <p className="text-sm font-medium text-blue-800">Growth Efficiency</p>
                        <p className="text-xs text-blue-600 mt-1">
                          Each ¥1 spent acquires {(1 / parameters.cacBase / (1 - parameters.viralK)).toFixed(4)} users total
                        </p>
                      </div>
                    </div>
                  </div>

                  <div className="bg-green-50 border border-green-200 rounded-lg p-3">
                    <div className="flex items-center space-x-2">
                      <Zap className="w-5 h-5 text-green-600 flex-shrink-0" />
                      <div>
                        <p className="text-sm font-medium text-green-800">Time to Steady State</p>
                        <p className="text-xs text-green-600 mt-1">
                          Model reaches 90% of steady state in ~{steadyStateMetrics.monthsToSteadyState} months
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              </Card>
            </div>
          </PageSection>

          {/* Data Table */}
          <PageSection title="Detailed Projections">
            <Card>
              <div className="flex justify-between items-center mb-4">
                <h4 className="text-sm font-medium text-gray-700">First 12 Months</h4>
                <button
                  onClick={() => setShowPreciseValues(!showPreciseValues)}
                  className="px-3 py-1 text-sm bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors"
                >
                  {showPreciseValues ? 'Show Rounded' : 'Show Precise Values'}
                </button>
              </div>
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
                    {predictions.slice(0, 12).map((row, index) => (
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
            </Card>
          </PageSection>
        </>
      )}
    </PageLayout>
  );
};