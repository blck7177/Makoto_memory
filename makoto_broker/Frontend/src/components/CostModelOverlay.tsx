import React, { useState, useEffect, useMemo } from 'react';
import { X, Plus, Trash2, Save, RefreshCw, DollarSign, Server, Activity, Coins, TrendingUp } from 'lucide-react';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from 'recharts';
import { useModelStore } from '../stores/modelStore';
import { getCohortLabel, getCohortColor } from '../utils/cohortCalculations';
import { calculateServiceCost, calculateTotalMonthlyCosts, getServerCostSummary } from '../utils/costCalculations';
import { cn } from '../utils/helpers';
import type { CostModelParameters } from '../stores/modelStore';

interface CostModelOverlayProps {
  isOpen: boolean;
  onClose: () => void;
  onSave?: () => void;
}

const TIER_LABELS = ['Free', 'Basic', 'Standard', 'Premium'];
const TIER_COLORS = ['#6b7280', '#3b82f6', '#10b981', '#8b5cf6'];

export const CostModelOverlay: React.FC<CostModelOverlayProps> = ({ isOpen, onClose, onSave }) => {
  const {
    costModelParams,
    setCostModelParams,
    resetCostModelParams,
    userModelParams,
    cohortDistributions,
    revenueModelParams
  } = useModelStore();

  // Ensure we have valid default params
  const defaultParams: CostModelParameters = {
    operationCost: { salaries: 0, office: 0, infrastructure: 0, other: 0 },
    serviceUsage: {
      conversations: Array(7).fill(null).map(() => [0, 0, 0, 0]), // Free, Basic, Standard, Premium
      tools: Array(7).fill(null).map(() => [0, 0, 0, 0]),
      services: Array(7).fill(null).map(() => [0, 0, 0, 0])
    },
    tokenCosts: {
      conversationTokens: { avgInputTokens: 150, avgOutputTokens: 500, inputPricePerK: 0.007, outputPricePerK: 0.014 },
      toolTokens: { avgInputTokens: 100, avgOutputTokens: 300, inputPricePerK: 0.007, outputPricePerK: 0.014 },
      serviceTokens: { avgInputTokens: 200, avgOutputTokens: 800, inputPricePerK: 0.007, outputPricePerK: 0.014 },
      memoryTokens: { avgInputTokens: 2000, avgOutputTokens: 100, inputPricePerK: 0.007, outputPricePerK: 0.014, groupSize: 10 }
    },
    serverConfigs: [],
    initialFund: 5000000
  };

  const [localParams, setLocalParams] = useState<CostModelParameters>(
    costModelParams && costModelParams.operationCost ? costModelParams : defaultParams
  );
  const [activeTab, setActiveTab] = useState<'operation' | 'usage' | 'tokens' | 'servers' | 'funding'>('operation');
  const [selectedCohort, setSelectedCohort] = useState(0);
  const [selectedTier, setSelectedTier] = useState(0);
  const [usagePreset, setUsagePreset] = useState<'low' | 'medium' | 'high' | 'custom'>('custom');

  useEffect(() => {
    if (costModelParams && costModelParams.operationCost) {
      // Ensure serviceUsage arrays have 4 elements (Free, Basic, Standard, Premium)
      const params = { ...costModelParams };
      if (params.serviceUsage) {
        // Check if we need to expand from 3-tier to 4-tier
        ['conversations', 'tools', 'services'].forEach(type => {
          const usage = params.serviceUsage[type as keyof typeof params.serviceUsage];
          if (usage && Array.isArray(usage)) {
            params.serviceUsage[type as keyof typeof params.serviceUsage] = usage.map(cohortArray => {
              if (Array.isArray(cohortArray) && cohortArray.length === 3) {
                // Expand from 3 tiers to 4 tiers (add Free tier at index 0)
                return [0, ...cohortArray];
              } else if (Array.isArray(cohortArray) && cohortArray.length === 4) {
                return cohortArray;
              } else {
                // Default to 4 zeros
                return [0, 0, 0, 0];
              }
            });
          }
        });
      }
      // Ensure memoryTokens has all required properties
      if (!params.tokenCosts) {
        params.tokenCosts = defaultParams.tokenCosts;
      } else if (!params.tokenCosts.memoryTokens ||
                 typeof params.tokenCosts.memoryTokens.inputPricePerK !== 'number' ||
                 typeof params.tokenCosts.memoryTokens.outputPricePerK !== 'number') {
        params.tokenCosts.memoryTokens = defaultParams.tokenCosts.memoryTokens;
      }
      setLocalParams(params);
    } else {
      setLocalParams(defaultParams);
    }
  }, [costModelParams, isOpen]);

  // Calculate estimated monthly service cost
  const estimatedServiceCost = useMemo(() => {
    if (cohortDistributions.length === 0) return 0;

    const lastCohortDist = cohortDistributions[cohortDistributions.length - 1];
    return calculateServiceCost(
      lastCohortDist,
      revenueModelParams?.tierDistribution || [],
      localParams.serviceUsage,
      localParams.tokenCosts,
      revenueModelParams?.conversionRates || []
    );
  }, [localParams, cohortDistributions, revenueModelParams]);

  // Calculate total monthly costs
  const totalMonthlyCosts = useMemo(() => {
    return calculateTotalMonthlyCosts(
      userModelParams.budget,
      localParams.operationCost,
      localParams.serverConfigs,
      estimatedServiceCost
    );
  }, [userModelParams.budget, localParams, estimatedServiceCost]);

  // Server summary
  const serverSummary = useMemo(() => {
    return getServerCostSummary(localParams.serverConfigs);
  }, [localParams.serverConfigs]);

  // Cost breakdown for pie chart
  const costBreakdownData = useMemo(() => {
    const operationTotal = localParams.operationCost
      ? Object.values(localParams.operationCost).reduce((a, b) => a + b, 0)
      : 0;

    return [
      { name: 'Marketing', value: userModelParams.budget || 0, color: '#ef4444' },
      { name: 'Operation', value: operationTotal, color: '#3b82f6' },
      { name: 'Service', value: estimatedServiceCost, color: '#10b981' },
      { name: 'Server', value: serverSummary.totalMonthlyCost, color: '#8b5cf6' }
    ].filter(item => item.value > 0);
  }, [userModelParams.budget, localParams, estimatedServiceCost, serverSummary]);

  if (!isOpen) return null;

  const handleOperationCostChange = (key: keyof typeof localParams.operationCost, value: number) => {
    setLocalParams(prev => ({
      ...prev,
      operationCost: { ...prev.operationCost, [key]: value }
    }));
  };

  const handleUsageChange = (type: 'conversations' | 'tools' | 'services', value: number) => {
    const currentUsage = localParams.serviceUsage[type];
    const newUsage = currentUsage ? [...currentUsage] : Array(7).fill(null).map(() => [0, 0, 0, 0]);

    // Ensure the cohort array exists and has 4 elements
    if (!newUsage[selectedCohort] || !Array.isArray(newUsage[selectedCohort])) {
      newUsage[selectedCohort] = [0, 0, 0, 0];
    } else if (newUsage[selectedCohort].length < 4) {
      // Expand to 4 elements if needed
      while (newUsage[selectedCohort].length < 4) {
        newUsage[selectedCohort].push(0);
      }
    }

    newUsage[selectedCohort] = [...newUsage[selectedCohort]];
    newUsage[selectedCohort][selectedTier] = value;

    setLocalParams(prev => ({
      ...prev,
      serviceUsage: { ...prev.serviceUsage, [type]: newUsage }
    }));
    setUsagePreset('custom');
  };

  const applyUsagePreset = (preset: 'low' | 'medium' | 'high') => {
    const presets = {
      low: {
        // Free (limited to 20/day), Basic, Standard, Premium
        conversations: [[0.2, 0.2, 0.5, 1.0], [0.5, 0.5, 1.0, 2.0], [1.0, 1.0, 1.5, 2.5], [1.2, 1.2, 1.8, 3.0], [1.5, 1.5, 2.0, 3.5], [1.5, 1.5, 2.2, 4.0], [1.8, 1.8, 2.5, 5.0]],
        tools: [[0, 0, 0.2, 0.5], [0, 0, 0.5, 1.0], [0, 0, 0.8, 1.5], [0, 0, 1.0, 2.0], [0, 0, 1.2, 2.5], [0, 0, 1.5, 3.0], [0, 0, 2.0, 4.0]], // Free & Basic have no tools
        services: [[0, 0, 0, 0.2], [0, 0, 0, 0.4], [0, 0, 0, 0.6], [0, 0, 0, 0.8], [0, 0, 0, 1.0], [0, 0, 0, 1.2], [0, 0, 0, 1.5]] // Only Premium has services
      },
      medium: {
        conversations: [[0.5, 0.5, 1.0, 2.0], [1.0, 1.0, 2.0, 4.0], [2.0, 2.0, 3.0, 5.0], [2.5, 2.5, 3.5, 6.0], [3.0, 3.0, 4.0, 7.0], [3.0, 3.0, 4.5, 8.0], [3.5, 3.5, 5.0, 10.0]],
        tools: [[0, 0, 0.5, 1.0], [0, 0, 1.0, 2.0], [0, 0, 1.5, 3.0], [0, 0, 2.0, 4.0], [0, 0, 2.5, 5.0], [0, 0, 3.0, 6.0], [0, 0, 4.0, 8.0]], // Free & Basic have no tools
        services: [[0, 0, 0, 0.5], [0, 0, 0, 0.8], [0, 0, 0, 1.2], [0, 0, 0, 1.5], [0, 0, 0, 2.0], [0, 0, 0, 2.5], [0, 0, 0, 3.0]] // Only Premium has services
      },
      high: {
        conversations: [[1.0, 1.0, 2.0, 4.0], [2.0, 2.0, 4.0, 8.0], [4.0, 4.0, 6.0, 10.0], [5.0, 5.0, 7.0, 12.0], [6.0, 6.0, 8.0, 14.0], [6.0, 6.0, 9.0, 16.0], [7.0, 7.0, 10.0, 20.0]],
        tools: [[0, 0, 1.0, 2.0], [0, 0, 2.0, 4.0], [0, 0, 3.0, 6.0], [0, 0, 4.0, 8.0], [0, 0, 5.0, 10.0], [0, 0, 6.0, 12.0], [0, 0, 8.0, 16.0]], // Free & Basic have no tools
        services: [[0, 0, 0, 1.0], [0, 0, 0, 1.6], [0, 0, 0, 2.4], [0, 0, 0, 3.0], [0, 0, 0, 4.0], [0, 0, 0, 5.0], [0, 0, 0, 6.0]] // Only Premium has services
      }
    };

    setLocalParams(prev => ({
      ...prev,
      serviceUsage: presets[preset]
    }));
    setUsagePreset(preset);
  };

  const handleTokenCostChange = (
    type: 'conversationTokens' | 'toolTokens' | 'serviceTokens',
    field: 'avgInputTokens' | 'avgOutputTokens' | 'inputPricePerK' | 'outputPricePerK',
    value: number
  ) => {
    setLocalParams(prev => ({
      ...prev,
      tokenCosts: {
        ...prev.tokenCosts,
        [type]: { ...prev.tokenCosts[type], [field]: value }
      }
    }));
  };

  const addServerConfig = () => {
    const newServer = {
      id: `server-${Date.now()}`,
      name: 'New Server',
      cpu: 8,
      ram: 32,
      gpu: 0,
      count: 1,
      pricePerMonth: 1000
    };
    setLocalParams(prev => ({
      ...prev,
      serverConfigs: [...prev.serverConfigs, newServer]
    }));
  };

  const updateServerConfig = (id: string, field: string, value: string | number) => {
    setLocalParams(prev => ({
      ...prev,
      serverConfigs: prev.serverConfigs.map(server =>
        server.id === id ? { ...server, [field]: field === 'name' ? value : Number(value) } : server
      )
    }));
  };

  const removeServerConfig = (id: string) => {
    setLocalParams(prev => ({
      ...prev,
      serverConfigs: prev.serverConfigs.filter(server => server.id !== id)
    }));
  };

  const handleSave = () => {
    setCostModelParams(localParams);
    if (onSave) onSave();
    onClose();
  };

  const handleReset = () => {
    resetCostModelParams();
    setLocalParams(costModelParams);
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto">
      <div className="flex items-center justify-center min-h-screen px-4 pt-4 pb-20 text-center sm:block sm:p-0">
        <div className="fixed inset-0 transition-opacity" aria-hidden="true">
          <div className="absolute inset-0 bg-gray-500 opacity-75" onClick={onClose}></div>
        </div>

        <div className="inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-6xl sm:w-full">
          {/* Header */}
          <div className="bg-white px-4 pt-5 pb-4 sm:p-6 sm:pb-4">
            <div className="flex items-center justify-between mb-6">
              <div>
                <h3 className="text-2xl font-bold text-gray-900">Cost Model Configuration</h3>
                <p className="text-sm text-gray-500 mt-1">Configure all cost parameters and projections</p>
              </div>
              <button onClick={onClose} className="rounded-md text-gray-400 hover:text-gray-500 focus:outline-none">
                <X className="h-6 w-6" />
              </button>
            </div>

            {/* Cost Summary */}
            <div className="mb-6 p-4 bg-gradient-to-r from-gray-50 to-white rounded-lg">
              {/* 数据来源说明 */}
              <div className="mb-4 p-3 bg-yellow-50 border border-yellow-200 rounded-lg">
                <div className="flex items-start space-x-2">
                  <span className="text-yellow-600">ℹ️</span>
                  <div className="text-sm text-yellow-800">
                    <p className="font-semibold mb-1">Service Cost 计算基础：</p>
                    <p>• 用户数：{cohortDistributions.length > 0
                      ? cohortDistributions[cohortDistributions.length - 1].totalUsers.toLocaleString()
                      : '0'} 人（来自User Model第{cohortDistributions.length}个月预测）</p>
                    <p>• 用户分布：来自Cohort Model的实际分布</p>
                    <p>• 使用量：基于下方Service Usage配置</p>
                    <p>• Token价格：¥{localParams.tokenCosts.conversationTokens.inputPricePerK}/1K input, ¥{localParams.tokenCosts.conversationTokens.outputPricePerK}/1K output</p>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                <div>
                  <p className="text-sm text-gray-600">Total Monthly Cost</p>
                  <p className="text-xl font-bold text-gray-900">¥{totalMonthlyCosts.total.toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-sm text-gray-600">Marketing</p>
                  <p className="text-lg font-bold text-red-600">¥{totalMonthlyCosts.breakdown.marketing.toLocaleString()}</p>
                  <small className="text-xs text-gray-500">来自User Model</small>
                </div>
                <div>
                  <p className="text-sm text-gray-600">Operation</p>
                  <p className="text-lg font-bold text-blue-600">¥{totalMonthlyCosts.breakdown.operation.toLocaleString()}</p>
                  <small className="text-xs text-gray-500">固定成本</small>
                </div>
                <div>
                  <p className="text-sm text-gray-600">Service</p>
                  <p className="text-lg font-bold text-green-600">¥{Math.round(totalMonthlyCosts.breakdown.service).toLocaleString()}</p>
                  <small className="text-xs text-gray-500">基于使用量</small>
                </div>
                <div>
                  <p className="text-sm text-gray-600">Server</p>
                  <p className="text-lg font-bold text-purple-600">¥{totalMonthlyCosts.breakdown.server.toLocaleString()}</p>
                  <small className="text-xs text-gray-500">服务器成本</small>
                </div>
              </div>

              {/* Cost Breakdown Pie Chart */}
              <div className="mt-4">
                <ResponsiveContainer width="100%" height={200}>
                  <PieChart>
                    <Pie
                      data={costBreakdownData}
                      cx="50%"
                      cy="50%"
                      innerRadius={40}
                      outerRadius={80}
                      paddingAngle={2}
                      dataKey="value"
                    >
                      {costBreakdownData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(value: number) => `¥${value.toLocaleString()}`} />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Tabs */}
            <div className="border-b border-gray-200 mb-6">
              <div className="flex space-x-8">
                {[
                  { key: 'operation', label: 'Operation', icon: DollarSign },
                  { key: 'usage', label: 'Service Usage', icon: Activity },
                  { key: 'tokens', label: 'Token Costs', icon: Coins },
                  { key: 'servers', label: 'Servers', icon: Server },
                  { key: 'funding', label: 'Funding', icon: TrendingUp }
                ].map(tab => (
                  <button
                    key={tab.key}
                    onClick={() => setActiveTab(tab.key as any)}
                    className={cn(
                      "pb-3 px-1 font-medium text-sm border-b-2 transition-colors flex items-center space-x-2",
                      activeTab === tab.key
                        ? "border-blue-500 text-blue-600"
                        : "border-transparent text-gray-500 hover:text-gray-700"
                    )}
                  >
                    <tab.icon className="w-4 h-4" />
                    <span>{tab.label}</span>
                  </button>
                ))}
              </div>
            </div>

            {/* Tab Content */}
            <div className="space-y-6 max-h-[500px] overflow-y-auto">
              {/* Operation Costs Tab */}
              {activeTab === 'operation' && (
                <div className="space-y-4">
                  <h4 className="text-lg font-semibold">Fixed Operation Costs (Monthly)</h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {localParams.operationCost && Object.entries(localParams.operationCost).map(([key, value]) => (
                      <div key={key}>
                        <label className="block text-sm font-medium text-gray-700 mb-1 capitalize">
                          {key} (¥/month)
                        </label>
                        <input
                          type="number"
                          value={value || 0}
                          onChange={(e) => handleOperationCostChange(key as keyof typeof localParams.operationCost, Number(e.target.value))}
                          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                        />
                      </div>
                    ))}
                  </div>
                  <div className="mt-4 p-4 bg-blue-50 rounded-lg">
                    <p className="text-sm text-blue-800">
                      <strong>Note:</strong> Marketing cost (¥{userModelParams.budget.toLocaleString()}/month) is automatically inherited from the User Model.
                    </p>
                  </div>
                </div>
              )}

              {/* Service Usage Tab */}
              {activeTab === 'usage' && (
                <div className="space-y-4">
                  {/* 数据说明 */}
                  <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg">
                    <p className="text-sm text-blue-800">
                      <strong>📊 当前计算基础：</strong>
                      {cohortDistributions.length > 0 ? (
                        <>
                          总用户 <span className="font-bold text-blue-900">{cohortDistributions[cohortDistributions.length - 1].totalUsers.toLocaleString()}</span> 人
                          （第{cohortDistributions.length}个月），
                          分布：
                          C0({Math.round(cohortDistributions[cohortDistributions.length - 1].C0).toLocaleString()}),
                          C1({Math.round(cohortDistributions[cohortDistributions.length - 1].C1).toLocaleString()}),
                          C2({Math.round(cohortDistributions[cohortDistributions.length - 1].C2).toLocaleString()}),
                          C3({Math.round(cohortDistributions[cohortDistributions.length - 1].C3).toLocaleString()}),
                          C4({Math.round(cohortDistributions[cohortDistributions.length - 1].C4).toLocaleString()}),
                          C5({Math.round(cohortDistributions[cohortDistributions.length - 1].C5).toLocaleString()}),
                          C6+({Math.round(cohortDistributions[cohortDistributions.length - 1].C6Plus).toLocaleString()})
                        </>
                      ) : '暂无用户数据'}
                    </p>
                  </div>

                  <div className="flex justify-between items-center">
                    <h4 className="text-lg font-semibold">Service Usage Patterns (per user per day)</h4>
                    <div className="flex space-x-2">
                      {['low', 'medium', 'high'].map(preset => (
                        <button
                          key={preset}
                          onClick={() => applyUsagePreset(preset as any)}
                          className={cn(
                            "px-3 py-1 text-sm rounded-lg capitalize",
                            usagePreset === preset
                              ? "bg-blue-600 text-white"
                              : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                          )}
                        >
                          {preset}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Cohort and Tier Selectors */}
                  <div className="flex space-x-4">
                    <div className="flex-1">
                      <label className="block text-sm font-medium text-gray-700 mb-2">Select Cohort</label>
                      <div className="flex space-x-2">
                        {[0, 1, 2, 3, 4, 5, 6].map(i => (
                          <button
                            key={i}
                            onClick={() => setSelectedCohort(i)}
                            className={cn(
                              "px-3 py-1 rounded-lg text-sm",
                              selectedCohort === i
                                ? "bg-blue-600 text-white"
                                : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                            )}
                            style={selectedCohort === i ? { backgroundColor: getCohortColor(i) } : {}}
                          >
                            {getCohortLabel(i)}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="flex-1">
                      <label className="block text-sm font-medium text-gray-700 mb-2">Select Tier</label>
                      <div className="flex space-x-2">
                        {TIER_LABELS.map((tier, i) => (
                          <button
                            key={i}
                            onClick={() => setSelectedTier(i)}
                            className={cn(
                              "px-3 py-1 rounded-lg text-sm",
                              selectedTier === i
                                ? "text-white"
                                : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                            )}
                            style={selectedTier === i ? { backgroundColor: TIER_COLORS[i] } : {}}
                          >
                            {tier}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Tier Restrictions Notice */}
                  <div className="p-3 bg-blue-50 rounded-lg border border-blue-200 mb-4">
                    <h5 className="font-medium text-blue-900 mb-2">Tier Feature Restrictions</h5>
                    <div className="space-y-1 text-sm text-blue-800">
                      <div>• <strong>Free (¥0):</strong> 20 conversations/day limit, no tools, no services</div>
                      <div>• <strong>Basic (¥29):</strong> Unlimited conversations, no tools, no services</div>
                      <div>• <strong>Standard (¥99):</strong> Unlimited conversations, tools enabled, no services</div>
                      <div>• <strong>Premium (¥299):</strong> Unlimited everything</div>
                    </div>
                  </div>

                  {/* Usage Sliders */}
                  <div className="space-y-4 p-4 bg-gray-50 rounded-lg">
                    <h5 className="font-medium">
                      {getCohortLabel(selectedCohort)} - {TIER_LABELS[selectedTier]} Usage
                    </h5>

                    {['conversations', 'tools', 'services'].map(type => {
                      // Check if this feature is disabled for the selected tier
                      const isDisabled =
                        (type === 'tools' && selectedTier <= 1) || // Free & Basic have no tools
                        (type === 'services' && selectedTier < 3); // Only Premium has services

                      // Check if Free tier conversation limit applies
                      const isFreeLimit = selectedTier === 0 && type === 'conversations';

                      return (
                        <div key={type} className={isDisabled ? 'opacity-50' : ''}>
                          <label className="flex items-center justify-between mb-2">
                            <span className="text-sm font-medium text-gray-700 capitalize">
                              {type}/day
                              {isDisabled && <span className="text-xs text-red-600 ml-2">(Not available for this tier)</span>}
                              {isFreeLimit && <span className="text-xs text-orange-600 ml-2">(Limited to 20/day)</span>}
                            </span>
                            <span className="text-sm font-bold text-gray-900">
                              {isDisabled ? '0' : (localParams.serviceUsage[type as keyof typeof localParams.serviceUsage]?.[selectedCohort]?.[selectedTier] || 0).toFixed(1)}
                            </span>
                          </label>
                          <input
                            type="range"
                            min="0"
                            max={isFreeLimit ? 20 : type === 'conversations' ? 50 : type === 'tools' ? 10 : 5}
                            step="0.1"
                            value={isDisabled ? 0 : (localParams.serviceUsage[type as keyof typeof localParams.serviceUsage]?.[selectedCohort]?.[selectedTier] || 0)}
                            onChange={(e) => !isDisabled && handleUsageChange(type as any, Math.min(Number(e.target.value), isFreeLimit ? 20 : 999))}
                            className="w-full"
                            disabled={isDisabled}
                          />
                        </div>
                      );
                    })}
                  </div>

                  {/* Usage Matrix Heatmap Preview */}
                  <div className="mt-4">
                    <h5 className="font-medium mb-2">Conversation Usage Heatmap</h5>
                    <div className="grid grid-cols-5 gap-1 text-xs">
                      <div></div>
                      {TIER_LABELS.map(tier => (
                        <div key={tier} className="text-center font-medium">{tier}</div>
                      ))}
                      {[0, 1, 2, 3, 4, 5, 6].map(cohort => (
                        <React.Fragment key={cohort}>
                          <div className="font-medium">{getCohortLabel(cohort)}</div>
                          {[0, 1, 2, 3].map(tier => {
                            const value = localParams.serviceUsage.conversations?.[cohort]?.[tier] || 0;
                            const intensity = Math.min(value / 10, 1);
                            return (
                              <div
                                key={tier}
                                className="p-2 text-center rounded"
                                style={{
                                  backgroundColor: `rgba(59, 130, 246, ${intensity})`,
                                  color: intensity > 0.5 ? 'white' : 'black'
                                }}
                              >
                                {value.toFixed(1)}
                              </div>
                            );
                          })}
                        </React.Fragment>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* Token Costs Tab */}
              {activeTab === 'tokens' && (
                <div className="space-y-4">
                  <h4 className="text-lg font-semibold">LLM Token Costs Configuration</h4>

                  {/* Unified Price Configuration */}
                  <div className="p-4 bg-blue-50 rounded-lg">
                    <h5 className="font-medium mb-3">统一价格设置 Unified Pricing</h5>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Input Price (¥/1K tokens)</label>
                        <input
                          type="number"
                          step="0.01"
                          value={localParams.tokenCosts.conversationTokens.inputPricePerK}
                          onChange={(e) => {
                            const price = Number(e.target.value);
                            setLocalParams(prev => ({
                              ...prev,
                              tokenCosts: {
                                conversationTokens: { ...prev.tokenCosts.conversationTokens, inputPricePerK: price },
                                toolTokens: { ...prev.tokenCosts.toolTokens, inputPricePerK: price },
                                serviceTokens: { ...prev.tokenCosts.serviceTokens, inputPricePerK: price },
                                memoryTokens: {
                                  avgInputTokens: prev.tokenCosts.memoryTokens?.avgInputTokens || 2000,
                                  avgOutputTokens: prev.tokenCosts.memoryTokens?.avgOutputTokens || 100,
                                  inputPricePerK: price,
                                  outputPricePerK: prev.tokenCosts.memoryTokens?.outputPricePerK || 0.014,
                                  groupSize: prev.tokenCosts.memoryTokens?.groupSize || 10
                                }
                              }
                            }));
                          }}
                          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                        />
                      </div>
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">Output Price (¥/1K tokens)</label>
                        <input
                          type="number"
                          step="0.01"
                          value={localParams.tokenCosts.conversationTokens.outputPricePerK}
                          onChange={(e) => {
                            const price = Number(e.target.value);
                            setLocalParams(prev => ({
                              ...prev,
                              tokenCosts: {
                                conversationTokens: { ...prev.tokenCosts.conversationTokens, outputPricePerK: price },
                                toolTokens: { ...prev.tokenCosts.toolTokens, outputPricePerK: price },
                                serviceTokens: { ...prev.tokenCosts.serviceTokens, outputPricePerK: price },
                                memoryTokens: {
                                  avgInputTokens: prev.tokenCosts.memoryTokens?.avgInputTokens || 2000,
                                  avgOutputTokens: prev.tokenCosts.memoryTokens?.avgOutputTokens || 100,
                                  inputPricePerK: prev.tokenCosts.memoryTokens?.inputPricePerK || 0.007,
                                  outputPricePerK: price,
                                  groupSize: prev.tokenCosts.memoryTokens?.groupSize || 10
                                }
                              }
                            }));
                          }}
                          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                        />
                      </div>
                    </div>
                  </div>

                  {/* Token Usage Configuration */}
                  <div className="space-y-3">
                    <h5 className="font-medium">Token 使用量配置 Token Usage</h5>
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                      {/* Conversation Tokens */}
                      <div className="p-4 bg-gray-50 rounded-lg">
                        <h6 className="font-medium text-sm mb-3">Conversation Tokens</h6>
                        <div className="space-y-3">
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">Avg Input Tokens</label>
                            <input
                              type="number"
                              value={localParams.tokenCosts.conversationTokens.avgInputTokens}
                              onChange={(e) => handleTokenCostChange('conversationTokens', 'avgInputTokens', Number(e.target.value))}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">Avg Output Tokens</label>
                            <input
                              type="number"
                              value={localParams.tokenCosts.conversationTokens.avgOutputTokens}
                              onChange={(e) => handleTokenCostChange('conversationTokens', 'avgOutputTokens', Number(e.target.value))}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                        </div>
                      </div>

                      {/* Tool Tokens */}
                      <div className="p-4 bg-gray-50 rounded-lg">
                        <h6 className="font-medium text-sm mb-3">Tool Tokens</h6>
                        <div className="space-y-3">
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">Avg Input Tokens</label>
                            <input
                              type="number"
                              value={localParams.tokenCosts.toolTokens.avgInputTokens}
                              onChange={(e) => handleTokenCostChange('toolTokens', 'avgInputTokens', Number(e.target.value))}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">Avg Output Tokens</label>
                            <input
                              type="number"
                              value={localParams.tokenCosts.toolTokens.avgOutputTokens}
                              onChange={(e) => handleTokenCostChange('toolTokens', 'avgOutputTokens', Number(e.target.value))}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                        </div>
                      </div>

                      {/* Service Tokens */}
                      <div className="p-4 bg-gray-50 rounded-lg">
                        <h6 className="font-medium text-sm mb-3">Service Tokens</h6>
                        <div className="space-y-3">
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">Avg Input Tokens</label>
                            <input
                              type="number"
                              value={localParams.tokenCosts.serviceTokens.avgInputTokens}
                              onChange={(e) => handleTokenCostChange('serviceTokens', 'avgInputTokens', Number(e.target.value))}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">Avg Output Tokens</label>
                            <input
                              type="number"
                              value={localParams.tokenCosts.serviceTokens.avgOutputTokens}
                              onChange={(e) => handleTokenCostChange('serviceTokens', 'avgOutputTokens', Number(e.target.value))}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                        </div>
                      </div>

                      {/* Memory Tokens */}
                      <div className="p-4 bg-purple-50 rounded-lg border border-purple-200">
                        <h6 className="font-medium text-sm mb-3 text-purple-900">
                          Memory Tokens
                          <span className="text-xs font-normal text-purple-600 ml-2">
                            (每{localParams.tokenCosts.memoryTokens?.groupSize || 10}条对话触发)
                          </span>
                        </h6>
                        <div className="space-y-3">
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">Avg Input Tokens</label>
                            <input
                              type="number"
                              value={localParams.tokenCosts.memoryTokens?.avgInputTokens || 2000}
                              onChange={(e) => setLocalParams(prev => ({
                                ...prev,
                                tokenCosts: {
                                  ...prev.tokenCosts,
                                  memoryTokens: {
                                    ...prev.tokenCosts.memoryTokens,
                                    avgInputTokens: Number(e.target.value)
                                  }
                                }
                              }))}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">Avg Output Tokens</label>
                            <input
                              type="number"
                              value={localParams.tokenCosts.memoryTokens?.avgOutputTokens || 100}
                              onChange={(e) => setLocalParams(prev => ({
                                ...prev,
                                tokenCosts: {
                                  ...prev.tokenCosts,
                                  memoryTokens: {
                                    ...prev.tokenCosts.memoryTokens,
                                    avgOutputTokens: Number(e.target.value)
                                  }
                                }
                              }))}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">Group Size (对话数)</label>
                            <input
                              type="number"
                              value={localParams.tokenCosts.memoryTokens?.groupSize || 10}
                              onChange={(e) => setLocalParams(prev => ({
                                ...prev,
                                tokenCosts: {
                                  ...prev.tokenCosts,
                                  memoryTokens: {
                                    ...prev.tokenCosts.memoryTokens,
                                    groupSize: Number(e.target.value)
                                  }
                                }
                              }))}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                              min="1"
                            />
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Cost Summary */}
                  <div className="p-4 bg-green-50 rounded-lg">
                    <h5 className="font-medium mb-2">成本预估 Cost Estimation</h5>
                    <div className="grid grid-cols-4 gap-4 text-sm">
                      <div>
                        <p className="text-gray-600">Per Conversation</p>
                        <p className="font-bold text-green-700">
                          ¥{((localParams.tokenCosts.conversationTokens.avgInputTokens * localParams.tokenCosts.conversationTokens.inputPricePerK +
                             localParams.tokenCosts.conversationTokens.avgOutputTokens * localParams.tokenCosts.conversationTokens.outputPricePerK) / 1000).toFixed(3)}
                        </p>
                      </div>
                      <div>
                        <p className="text-gray-600">Per Tool Call</p>
                        <p className="font-bold text-green-700">
                          ¥{((localParams.tokenCosts.toolTokens.avgInputTokens * localParams.tokenCosts.toolTokens.inputPricePerK +
                             localParams.tokenCosts.toolTokens.avgOutputTokens * localParams.tokenCosts.toolTokens.outputPricePerK) / 1000).toFixed(3)}
                        </p>
                      </div>
                      <div>
                        <p className="text-gray-600">Per Service Call</p>
                        <p className="font-bold text-green-700">
                          ¥{((localParams.tokenCosts.serviceTokens.avgInputTokens * localParams.tokenCosts.serviceTokens.inputPricePerK +
                             localParams.tokenCosts.serviceTokens.avgOutputTokens * localParams.tokenCosts.serviceTokens.outputPricePerK) / 1000).toFixed(3)}
                        </p>
                      </div>
                      <div>
                        <p className="text-gray-600">Per Memory Group ({localParams.tokenCosts.memoryTokens?.groupSize || 10} conv)</p>
                        <p className="font-bold text-purple-700">
                          ¥{(() => {
                            const memTokens = localParams.tokenCosts.memoryTokens;
                            if (!memTokens ||
                                typeof memTokens.avgInputTokens !== 'number' ||
                                typeof memTokens.avgOutputTokens !== 'number' ||
                                typeof memTokens.inputPricePerK !== 'number' ||
                                typeof memTokens.outputPricePerK !== 'number') {
                              return '0.000';
                            }
                            const cost = (memTokens.avgInputTokens * memTokens.inputPricePerK +
                                         memTokens.avgOutputTokens * memTokens.outputPricePerK) / 1000;
                            return isNaN(cost) ? '0.000' : cost.toFixed(3);
                          })()}
                        </p>
                      </div>
                    </div>
                  </div>

                  <div className="mt-4 p-4 bg-yellow-50 rounded-lg">
                    <p className="text-sm text-yellow-800">
                      <strong>Note:</strong> Token costs are in RMB (¥). 所有价格均为人民币。
                    </p>
                  </div>
                </div>
              )}

              {/* Servers Tab */}
              {activeTab === 'servers' && (
                <div className="space-y-4">
                  <div className="flex justify-between items-center">
                    <h4 className="text-lg font-semibold">Server Configurations</h4>
                    <button
                      onClick={addServerConfig}
                      className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 flex items-center space-x-2"
                    >
                      <Plus className="w-4 h-4" />
                      <span>Add Server</span>
                    </button>
                  </div>

                  <div className="space-y-3">
                    {localParams.serverConfigs.map(server => (
                      <div key={server.id} className="p-4 bg-gray-50 rounded-lg">
                        <div className="flex justify-between items-start mb-3">
                          <input
                            type="text"
                            value={server.name}
                            onChange={(e) => updateServerConfig(server.id, 'name', e.target.value)}
                            className="text-lg font-medium bg-transparent border-b border-gray-300 focus:outline-none focus:border-blue-500"
                          />
                          <button
                            onClick={() => removeServerConfig(server.id)}
                            className="text-red-600 hover:text-red-800"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">CPU Cores</label>
                            <input
                              type="number"
                              value={server.cpu}
                              onChange={(e) => updateServerConfig(server.id, 'cpu', e.target.value)}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">RAM (GB)</label>
                            <input
                              type="number"
                              value={server.ram}
                              onChange={(e) => updateServerConfig(server.id, 'ram', e.target.value)}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">GPU Units</label>
                            <input
                              type="number"
                              value={server.gpu}
                              onChange={(e) => updateServerConfig(server.id, 'gpu', e.target.value)}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">Count</label>
                            <input
                              type="number"
                              value={server.count}
                              onChange={(e) => updateServerConfig(server.id, 'count', e.target.value)}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                          <div>
                            <label className="block text-xs text-gray-600 mb-1">¥/Month</label>
                            <input
                              type="number"
                              value={server.pricePerMonth}
                              onChange={(e) => updateServerConfig(server.id, 'pricePerMonth', e.target.value)}
                              className="w-full px-2 py-1 text-sm border border-gray-300 rounded"
                            />
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Server Summary */}
                  <div className="mt-4 p-4 bg-blue-50 rounded-lg">
                    <h5 className="font-medium mb-2">Server Infrastructure Summary</h5>
                    <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-sm">
                      <div>
                        <p className="text-gray-600">Total Cores</p>
                        <p className="font-bold">{serverSummary.totalCores}</p>
                      </div>
                      <div>
                        <p className="text-gray-600">Total RAM</p>
                        <p className="font-bold">{serverSummary.totalRAM} GB</p>
                      </div>
                      <div>
                        <p className="text-gray-600">Total GPUs</p>
                        <p className="font-bold">{serverSummary.totalGPU}</p>
                      </div>
                      <div>
                        <p className="text-gray-600">Server Count</p>
                        <p className="font-bold">{serverSummary.totalServers}</p>
                      </div>
                      <div>
                        <p className="text-gray-600">Monthly Cost</p>
                        <p className="font-bold text-purple-600">¥{serverSummary.totalMonthlyCost.toLocaleString()}</p>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* Funding Tab */}
              {activeTab === 'funding' && (
                <div className="space-y-4">
                  <h4 className="text-lg font-semibold">Initial Funding Configuration</h4>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Initial Fund (¥)
                    </label>
                    <input
                      type="number"
                      value={localParams.initialFund}
                      onChange={(e) => setLocalParams(prev => ({ ...prev, initialFund: Number(e.target.value) }))}
                      className="w-full px-4 py-3 text-lg border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                    />
                  </div>

                  {/* Runway Calculation */}
                  <div className="mt-4 p-4 bg-gradient-to-r from-blue-50 to-indigo-50 rounded-lg">
                    <h5 className="font-medium mb-3">Runway Estimation</h5>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <p className="text-sm text-gray-600">Initial Fund</p>
                        <p className="text-xl font-bold text-gray-900">¥{localParams.initialFund.toLocaleString()}</p>
                      </div>
                      <div>
                        <p className="text-sm text-gray-600">Monthly Burn</p>
                        <p className="text-xl font-bold text-red-600">¥{totalMonthlyCosts.total.toLocaleString()}</p>
                      </div>
                      <div>
                        <p className="text-sm text-gray-600">Estimated Runway</p>
                        <p className="text-xl font-bold text-blue-600">
                          {Math.floor(localParams.initialFund / totalMonthlyCosts.total)} months
                        </p>
                      </div>
                      <div>
                        <p className="text-sm text-gray-600">Burn Multiple</p>
                        <p className="text-xl font-bold text-purple-600">
                          {(localParams.initialFund / totalMonthlyCosts.total / 12).toFixed(1)}x yearly
                        </p>
                      </div>
                    </div>
                  </div>

                  <div className="mt-4 p-4 bg-yellow-50 rounded-lg">
                    <p className="text-sm text-yellow-800">
                      <strong>Note:</strong> This is a simplified runway calculation. Actual runway will depend on revenue growth and dynamic cost changes.
                    </p>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Footer */}
          <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:flex sm:flex-row-reverse">
            <button
              onClick={handleSave}
              className="w-full inline-flex justify-center rounded-md border border-transparent shadow-sm px-4 py-2 bg-blue-600 text-base font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 sm:ml-3 sm:w-auto sm:text-sm"
            >
              <Save className="w-4 h-4 mr-2" />
              Save Configuration
            </button>
            <button
              onClick={handleReset}
              className="mt-3 w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 sm:mt-0 sm:ml-3 sm:w-auto sm:text-sm"
            >
              <RefreshCw className="w-4 h-4 mr-2" />
              Reset to Defaults
            </button>
            <button
              onClick={onClose}
              className="mt-3 w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 sm:mt-0 sm:w-auto sm:text-sm"
            >
              Cancel
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};