import React, { useState, useMemo } from 'react';
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell } from 'recharts';
import { TrendingUp, DollarSign, Users, Percent, Calendar, Package } from 'lucide-react';
import { Card } from './common';

interface CohortData {
  monthlyDistributions: Array<{
    C0: number;
    C1: number;
    C2: number;
    C3: number;
    C4: number;
    C5: number;
    C6Plus: number;
    totalUsers: number;
  }>;
}

interface RevenueParams {
  conversionRates: number[];
  tierPrices: { basic: number; standard: number; premium: number };
  tierDistribution: number[][];
  cycleDistribution: number[][];
  cycleDiscounts: { monthly: number; quarterly: number; annual: number };
}

const DEFAULT_PARAMS: RevenueParams = {
  conversionRates: [0.02, 0.05, 0.08, 0.10, 0.11, 0.12, 0.15],
  tierPrices: { basic: 29, standard: 99, premium: 299 },
  tierDistribution: [
    [0.80, 0.18, 0.02],
    [0.75, 0.22, 0.03],
    [0.70, 0.25, 0.05],
    [0.65, 0.28, 0.07],
    [0.60, 0.30, 0.10],
    [0.55, 0.33, 0.12],
    [0.50, 0.35, 0.15],
  ],
  cycleDistribution: [
    [0.90, 0.08, 0.02],
    [0.85, 0.12, 0.03],
    [0.75, 0.18, 0.07],
    [0.65, 0.22, 0.13],
    [0.55, 0.25, 0.20],
    [0.45, 0.28, 0.27],
    [0.35, 0.30, 0.35],
  ],
  cycleDiscounts: { monthly: 1.0, quarterly: 0.9, annual: 0.8 },
};

export default function RevenueModel({ cohortData }: { cohortData?: CohortData }) {
  const [params, setParams] = useState<RevenueParams>(DEFAULT_PARAMS);
  const [selectedCohort, setSelectedCohort] = useState(0);
  const [activeTab, setActiveTab] = useState('conversion');

  const calculateARPU = (cohortIndex: number): number => {
    const { tierPrices, tierDistribution, cycleDistribution, cycleDiscounts } = params;
    const tierDist = tierDistribution[cohortIndex];
    const cycleDist = cycleDistribution[cohortIndex];

    let arpu = 0;
    const tiers = ['basic', 'standard', 'premium'] as const;
    const cycles = ['monthly', 'quarterly', 'annual'] as const;

    tiers.forEach((tier, ti) => {
      cycles.forEach((cycle, ci) => {
        arpu += tierPrices[tier] * tierDist[ti] * cycleDist[ci] * cycleDiscounts[cycle];
      });
    });

    return arpu;
  };

  const calculateMRR = (cohortVector: number[]): number => {
    return cohortVector.reduce((total, users, index) => {
      return total + users * params.conversionRates[index] * calculateARPU(index);
    }, 0);
  };

  const projectionData = useMemo(() => {
    if (!cohortData || !cohortData.monthlyDistributions.length) return [];

    const data = [];

    for (let month = 1; month <= 36; month++) {
      if (month === 1) {
        // t=1时收入为0
        data.push({ month, mrr: 0, users: 0, arpu: 0 });
        continue;
      }

      // 使用t-1期的cohort分布计算t期收入
      const cohortIndex = Math.min(month - 2, cohortData.monthlyDistributions.length - 1);
      if (cohortIndex < 0) {
        data.push({ month, mrr: 0, users: 0, arpu: 0 });
        continue;
      }

      const dist = cohortData.monthlyDistributions[cohortIndex];
      const cohortVector = [dist.C0, dist.C1, dist.C2, dist.C3, dist.C4, dist.C5, dist.C6Plus];

      const mrr = calculateMRR(cohortVector);
      const payingUsers = cohortVector.reduce(
        (sum, users, i) => sum + users * params.conversionRates[i],
        0
      );
      const arpu = payingUsers > 0 ? mrr / payingUsers : 0;

      data.push({
        month,
        mrr: Math.round(mrr),
        users: Math.round(payingUsers),
        arpu: Math.round(arpu * 100) / 100
      });
    }

    return data;
  }, [cohortData, params]);

  const cohortRevenueData = useMemo(() => {
    if (!cohortData || !cohortData.monthlyDistributions.length) return [];

    // 使用最后一个月的cohort分布
    const lastDist = cohortData.monthlyDistributions[cohortData.monthlyDistributions.length - 1];
    const cohortVector = [lastDist.C0, lastDist.C1, lastDist.C2, lastDist.C3, lastDist.C4, lastDist.C5, lastDist.C6Plus];

    return cohortVector.map((users, index) => ({
      cohort: index === 6 ? 'C6+' : `C${index}`,
      users,
      conversionRate: params.conversionRates[index] * 100,
      arpu: Math.round(calculateARPU(index) * 100) / 100,
      revenue: Math.round(users * params.conversionRates[index] * calculateARPU(index)),
    }));
  }, [cohortData, params]);

  const metrics = useMemo(() => {
    const currentMonth = projectionData[projectionData.length - 1] || { mrr: 0, users: 0, arpu: 0 };
    const lastMonth = projectionData[projectionData.length - 2] || { mrr: 0, users: 0, arpu: 0 };

    const growth = lastMonth.mrr > 0 ? ((currentMonth.mrr - lastMonth.mrr) / lastMonth.mrr) * 100 : 0;
    const lastDist = cohortData?.monthlyDistributions?.[cohortData.monthlyDistributions.length - 1];
    const totalUsers = lastDist?.totalUsers || 0;
    const conversionRate = totalUsers > 0 ? (currentMonth.users / totalUsers) * 100 : 0;

    return {
      mrr: currentMonth.mrr,
      growth: Math.round(growth * 10) / 10,
      arpu: currentMonth.arpu,
      payingUsers: currentMonth.users,
      conversionRate: Math.round(conversionRate * 10) / 10,
      ltv: params.conversionRates[6] > 0 ? Math.round(currentMonth.arpu / 0.05 * 10) / 10 : 0,
    };
  }, [projectionData, cohortData, params]);

  const handleConversionRateChange = (index: number, value: number) => {
    setParams(prev => ({
      ...prev,
      conversionRates: prev.conversionRates.map((rate, i) => i === index ? value : rate),
    }));
  };

  const handleTierPriceChange = (tier: keyof typeof params.tierPrices, value: number) => {
    setParams(prev => ({
      ...prev,
      tierPrices: { ...prev.tierPrices, [tier]: value },
    }));
  };

  const handleDistributionChange = (
    type: 'tier' | 'cycle',
    cohortIndex: number,
    itemIndex: number,
    value: number
  ) => {
    setParams(prev => {
      const key = type === 'tier' ? 'tierDistribution' : 'cycleDistribution';
      const newDistribution = [...prev[key]];
      const row = [...newDistribution[cohortIndex]];

      row[itemIndex] = value;
      const sum = row.reduce((a, b) => a + b, 0);
      if (sum > 0) {
        newDistribution[cohortIndex] = row.map(v => v / sum);
      }

      return { ...prev, [key]: newDistribution };
    });
  };

  const COHORT_COLORS = ['#8b5cf6', '#3b82f6', '#06b6d4', '#10b981', '#eab308', '#f97316', '#ef4444'];

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-bold">Revenue Model</h2>
        <button
          onClick={() => setParams(DEFAULT_PARAMS)}
          className="px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
        >
          Reset to Defaults
        </button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <Card className="p-4">
          <div className="flex items-center space-x-2 mb-2">
            <DollarSign className="h-4 w-4 text-gray-500" />
            <span className="text-sm text-gray-500">MRR</span>
          </div>
          <div className="text-2xl font-bold">¥{metrics.mrr.toLocaleString()}</div>
          <div className="text-xs text-green-600">+{metrics.growth}%</div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center space-x-2 mb-2">
            <TrendingUp className="h-4 w-4 text-gray-500" />
            <span className="text-sm text-gray-500">ARPU</span>
          </div>
          <div className="text-2xl font-bold">¥{metrics.arpu}</div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center space-x-2 mb-2">
            <Users className="h-4 w-4 text-gray-500" />
            <span className="text-sm text-gray-500">Paying Users</span>
          </div>
          <div className="text-2xl font-bold">{metrics.payingUsers.toLocaleString()}</div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center space-x-2 mb-2">
            <Percent className="h-4 w-4 text-gray-500" />
            <span className="text-sm text-gray-500">Conversion</span>
          </div>
          <div className="text-2xl font-bold">{metrics.conversionRate}%</div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center space-x-2 mb-2">
            <Calendar className="h-4 w-4 text-gray-500" />
            <span className="text-sm text-gray-500">LTV</span>
          </div>
          <div className="text-2xl font-bold">¥{metrics.ltv}</div>
        </Card>

        <Card className="p-4">
          <div className="flex items-center space-x-2 mb-2">
            <Package className="h-4 w-4 text-gray-500" />
            <span className="text-sm text-gray-500">Annual Run Rate</span>
          </div>
          <div className="text-2xl font-bold">¥{(metrics.mrr * 12).toLocaleString()}</div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-6">
          <h3 className="text-lg font-semibold mb-4">MRR Projection</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={projectionData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="month" />
              <YAxis />
              <Tooltip formatter={(value: number) => `¥${value.toLocaleString()}`} />
              <Legend />
              <Line
                type="monotone"
                dataKey="mrr"
                stroke="#8b5cf6"
                strokeWidth={2}
                name="MRR"
              />
            </LineChart>
          </ResponsiveContainer>
        </Card>

        <Card className="p-6">
          <h3 className="text-lg font-semibold mb-4">Revenue by Cohort</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={cohortRevenueData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="cohort" />
              <YAxis />
              <Tooltip formatter={(value: number) => `¥${value.toLocaleString()}`} />
              <Legend />
              <Bar dataKey="revenue" name="Revenue">
                {cohortRevenueData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={COHORT_COLORS[index]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <div className="bg-white rounded-lg border border-gray-200">
        <div className="border-b border-gray-200">
          <div className="flex">
            {['conversion', 'pricing', 'tier', 'cycle'].map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={`px-6 py-3 font-medium text-sm border-b-2 transition-colors ${
                  activeTab === tab
                    ? 'border-blue-500 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
              >
                {tab === 'conversion' && 'Conversion Rates'}
                {tab === 'pricing' && 'Pricing'}
                {tab === 'tier' && 'Tier Distribution'}
                {tab === 'cycle' && 'Payment Cycles'}
              </button>
            ))}
          </div>
        </div>

        <div className="p-6">
          {activeTab === 'conversion' && (
            <Card className="p-6">
              <h3 className="text-lg font-semibold mb-4">Conversion Rates by Cohort</h3>
              <div className="space-y-4">
                {params.conversionRates.map((rate, index) => (
                  <div key={index} className="space-y-2">
                    <div className="flex justify-between">
                      <label className="font-medium">
                        {index === 6 ? 'C6+' : `C${index}`} ({(rate * 100).toFixed(0)}%)
                      </label>
                      <span className="text-sm text-gray-500">
                        {cohortRevenueData[index]?.users || 0} users
                      </span>
                    </div>
                    <input
                      type="range"
                      value={rate * 100}
                      onChange={(e) => handleConversionRateChange(index, Number(e.target.value) / 100)}
                      max={30}
                      step={0.5}
                      className="w-full"
                    />
                  </div>
                ))}
              </div>
            </Card>
          )}

          {activeTab === 'pricing' && (
            <Card className="p-6">
              <h3 className="text-lg font-semibold mb-4">Tier Pricing</h3>
              <div className="grid grid-cols-3 gap-4 mb-6">
                <div className="space-y-2">
                  <label className="block text-sm font-medium">Basic (¥/month)</label>
                  <input
                    type="number"
                    value={params.tierPrices.basic}
                    onChange={(e) => handleTierPriceChange('basic', Number(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                  />
                </div>
                <div className="space-y-2">
                  <label className="block text-sm font-medium">Standard (¥/month)</label>
                  <input
                    type="number"
                    value={params.tierPrices.standard}
                    onChange={(e) => handleTierPriceChange('standard', Number(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                  />
                </div>
                <div className="space-y-2">
                  <label className="block text-sm font-medium">Premium (¥/month)</label>
                  <input
                    type="number"
                    value={params.tierPrices.premium}
                    onChange={(e) => handleTierPriceChange('premium', Number(e.target.value))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="block text-sm font-medium">
                    Quarterly Discount: {((1 - params.cycleDiscounts.quarterly) * 100).toFixed(0)}% off
                  </label>
                  <input
                    type="range"
                    value={(1 - params.cycleDiscounts.quarterly) * 100}
                    onChange={(e) => setParams(prev => ({
                      ...prev,
                      cycleDiscounts: { ...prev.cycleDiscounts, quarterly: 1 - Number(e.target.value) / 100 }
                    }))}
                    max={30}
                    step={1}
                    className="w-full"
                  />
                </div>
                <div className="space-y-2">
                  <label className="block text-sm font-medium">
                    Annual Discount: {((1 - params.cycleDiscounts.annual) * 100).toFixed(0)}% off
                  </label>
                  <input
                    type="range"
                    value={(1 - params.cycleDiscounts.annual) * 100}
                    onChange={(e) => setParams(prev => ({
                      ...prev,
                      cycleDiscounts: { ...prev.cycleDiscounts, annual: 1 - Number(e.target.value) / 100 }
                    }))}
                    max={40}
                    step={1}
                    className="w-full"
                  />
                </div>
              </div>
            </Card>
          )}

          {activeTab === 'tier' && (
            <Card className="p-6">
              <h3 className="text-lg font-semibold mb-4">Tier Distribution by Cohort</h3>
              <div className="space-y-4">
                <div className="flex gap-2 mb-4">
                  {[0, 1, 2, 3, 4, 5, 6].map(i => (
                    <button
                      key={i}
                      onClick={() => setSelectedCohort(i)}
                      className={`px-3 py-1 rounded ${
                        selectedCohort === i
                          ? 'bg-blue-500 text-white'
                          : 'bg-gray-100 hover:bg-gray-200'
                      }`}
                    >
                      {i === 6 ? 'C6+' : `C${i}`}
                    </button>
                  ))}
                </div>
                <div className="space-y-4">
                  {['Basic', 'Standard', 'Premium'].map((tier, index) => (
                    <div key={tier} className="space-y-2">
                      <div className="flex justify-between">
                        <label className="font-medium">{tier}</label>
                        <span className="text-sm text-gray-500">
                          {(params.tierDistribution[selectedCohort][index] * 100).toFixed(0)}%
                        </span>
                      </div>
                      <input
                        type="range"
                        value={params.tierDistribution[selectedCohort][index] * 100}
                        onChange={(e) => handleDistributionChange('tier', selectedCohort, index, Number(e.target.value) / 100)}
                        max={100}
                        step={1}
                        className="w-full"
                      />
                    </div>
                  ))}
                </div>
              </div>
            </Card>
          )}

          {activeTab === 'cycle' && (
            <Card className="p-6">
              <h3 className="text-lg font-semibold mb-4">Payment Cycle Distribution by Cohort</h3>
              <div className="space-y-4">
                <div className="flex gap-2 mb-4">
                  {[0, 1, 2, 3, 4, 5, 6].map(i => (
                    <button
                      key={i}
                      onClick={() => setSelectedCohort(i)}
                      className={`px-3 py-1 rounded ${
                        selectedCohort === i
                          ? 'bg-blue-500 text-white'
                          : 'bg-gray-100 hover:bg-gray-200'
                      }`}
                    >
                      {i === 6 ? 'C6+' : `C${i}`}
                    </button>
                  ))}
                </div>
                <div className="space-y-4">
                  {['Monthly', 'Quarterly', 'Annual'].map((cycle, index) => (
                    <div key={cycle} className="space-y-2">
                      <div className="flex justify-between">
                        <label className="font-medium">{cycle}</label>
                        <span className="text-sm text-gray-500">
                          {(params.cycleDistribution[selectedCohort][index] * 100).toFixed(0)}%
                        </span>
                      </div>
                      <input
                        type="range"
                        value={params.cycleDistribution[selectedCohort][index] * 100}
                        onChange={(e) => handleDistributionChange('cycle', selectedCohort, index, Number(e.target.value) / 100)}
                        max={100}
                        step={1}
                        className="w-full"
                      />
                    </div>
                  ))}
                </div>
              </div>
            </Card>
          )}
        </div>
      </div>

      <Card className="p-6">
        <h3 className="text-lg font-semibold mb-4">Cohort Revenue Details</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b">
                <th className="text-left p-2">Cohort</th>
                <th className="text-right p-2">Users</th>
                <th className="text-right p-2">Conv. Rate</th>
                <th className="text-right p-2">ARPU</th>
                <th className="text-right p-2">Revenue</th>
              </tr>
            </thead>
            <tbody>
              {cohortRevenueData.map((row, index) => (
                <tr key={index} className="border-b">
                  <td className="p-2 font-medium">{row.cohort}</td>
                  <td className="text-right p-2">{row.users.toLocaleString()}</td>
                  <td className="text-right p-2">{row.conversionRate.toFixed(1)}%</td>
                  <td className="text-right p-2">¥{row.arpu}</td>
                  <td className="text-right p-2 font-semibold">¥{row.revenue.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="font-bold">
                <td className="p-2">Total</td>
                <td className="text-right p-2">{cohortData?.monthlyDistributions?.[cohortData.monthlyDistributions.length - 1]?.totalUsers.toLocaleString() || 0}</td>
                <td className="text-right p-2">{metrics.conversionRate}%</td>
                <td className="text-right p-2">¥{metrics.arpu}</td>
                <td className="text-right p-2">¥{metrics.mrr.toLocaleString()}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      </Card>
    </div>
  );
}