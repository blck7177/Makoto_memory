import React, { useState } from 'react';
import { X } from 'lucide-react';
import { useModelStore } from '../stores/modelStore';
import type { RevenueModelParameters } from '../stores/modelStore';

interface RevenueModelOverlayProps {
  isOpen: boolean;
  onClose: () => void;
  onSave: () => void;
}

export const RevenueModelOverlay: React.FC<RevenueModelOverlayProps> = ({
  isOpen,
  onClose,
  onSave,
}) => {
  const { revenueModelParams, setRevenueModelParams, resetRevenueModelParams } = useModelStore();

  // Default params if not initialized
  const defaultParams: RevenueModelParameters = {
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

  const [localParams, setLocalParams] = useState<RevenueModelParameters>(
    revenueModelParams || defaultParams
  );
  const [activeTab, setActiveTab] = useState('conversion');
  const [selectedCohort, setSelectedCohort] = useState(0);

  React.useEffect(() => {
    if (isOpen && revenueModelParams) {
      setLocalParams(revenueModelParams);
    }
  }, [isOpen, revenueModelParams]);

  if (!isOpen) return null;

  const handleSave = () => {
    setRevenueModelParams(localParams);
    onSave();
    onClose();
  };

  const handleReset = () => {
    resetRevenueModelParams();
    setLocalParams(defaultParams);
  };

  const updateConversionRate = (index: number, value: number) => {
    setLocalParams(prev => ({
      ...prev,
      conversionRates: prev.conversionRates.map((r, i) => i === index ? value : r)
    }));
  };

  const updateTierPrice = (tier: keyof typeof localParams.tierPrices, value: number) => {
    setLocalParams(prev => ({
      ...prev,
      tierPrices: { ...prev.tierPrices, [tier]: value }
    }));
  };

  const updateDistribution = (
    type: 'tier' | 'cycle',
    cohortIndex: number,
    itemIndex: number,
    value: number
  ) => {
    setLocalParams(prev => {
      const key = type === 'tier' ? 'tierDistribution' : 'cycleDistribution';
      const newDist = [...prev[key]];
      const row = [...newDist[cohortIndex]];

      row[itemIndex] = value;
      const sum = row.reduce((a, b) => a + b, 0);
      if (sum > 0) {
        newDist[cohortIndex] = row.map(v => v / sum);
      }

      return { ...prev, [key]: newDist };
    });
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-lg w-full max-w-5xl max-h-[90vh] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex justify-between items-center p-6 border-b">
          <h2 className="text-2xl font-bold">Revenue Model Configuration</h2>
          <button
            onClick={onClose}
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6">
          {/* Formula Display */}
          <div className="bg-gradient-to-r from-blue-50 to-indigo-50 p-6 rounded-lg mb-6">
            <h3 className="text-lg font-semibold mb-4">核心公式 Core Formulas</h3>
            <div className="space-y-3 font-mono text-sm">
              <div className="p-3 bg-white rounded border border-blue-200">
                <strong>MRR(t)</strong> = Σ[i=0 to 6+] C<sub>i</sub>(t-1) × ConvRate[i] × ARPU[i]
              </div>
              <div className="p-3 bg-white rounded border border-blue-200">
                <strong>ARPU[cohort]</strong> = Σ(TierPrice × TierDist × CycleDist × Discount)
              </div>
              <div className="p-3 bg-white rounded border border-blue-200">
                <strong>Revenue Recognition:</strong> t月收入基于t-1月用户分布
              </div>
            </div>
          </div>

          {/* Tabs */}
          <div className="border-b border-gray-200 mb-6">
            <div className="flex space-x-8">
              {['conversion', 'pricing', 'tier', 'cycle'].map((tab) => (
                <button
                  key={tab}
                  onClick={() => setActiveTab(tab)}
                  className={`pb-3 font-medium text-sm border-b-2 transition-colors ${
                    activeTab === tab
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700'
                  }`}
                >
                  {tab === 'conversion' && '转化率 Conversion'}
                  {tab === 'pricing' && '定价 Pricing'}
                  {tab === 'tier' && '层级分布 Tier Mix'}
                  {tab === 'cycle' && '支付周期 Payment Cycle'}
                </button>
              ))}
            </div>
          </div>

          {/* Tab Content */}
          <div className="space-y-6">
            {activeTab === 'conversion' && (
              <div>
                <h4 className="text-lg font-semibold mb-4">Cohort付费转化率</h4>
                <div className="space-y-4">
                  {(localParams.conversionRates || []).map((rate, index) => (
                    <div key={index} className="flex items-center space-x-4">
                      <label className="w-20 font-medium">
                        {index === 6 ? 'C6+' : `C${index}`}
                      </label>
                      <input
                        type="range"
                        value={rate * 100}
                        onChange={(e) => updateConversionRate(index, Number(e.target.value) / 100)}
                        min={0}
                        max={30}
                        step={0.5}
                        className="flex-1"
                      />
                      <span className="w-16 text-right font-mono">
                        {(rate * 100).toFixed(1)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {activeTab === 'pricing' && (
              <div className="space-y-6">
                <div>
                  <h4 className="text-lg font-semibold mb-4">层级定价 (¥/月)</h4>
                  <div className="grid grid-cols-3 gap-6">
                    <div>
                      <label className="block text-sm font-medium mb-2">Basic</label>
                      <input
                        type="number"
                        value={localParams.tierPrices.basic}
                        onChange={(e) => updateTierPrice('basic', Number(e.target.value))}
                        className="w-full px-3 py-2 border rounded-lg"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium mb-2">Standard</label>
                      <input
                        type="number"
                        value={localParams.tierPrices.standard}
                        onChange={(e) => updateTierPrice('standard', Number(e.target.value))}
                        className="w-full px-3 py-2 border rounded-lg"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium mb-2">Premium</label>
                      <input
                        type="number"
                        value={localParams.tierPrices.premium}
                        onChange={(e) => updateTierPrice('premium', Number(e.target.value))}
                        className="w-full px-3 py-2 border rounded-lg"
                      />
                    </div>
                  </div>
                </div>

                <div>
                  <h4 className="text-lg font-semibold mb-4">周期折扣</h4>
                  <div className="grid grid-cols-2 gap-6">
                    <div>
                      <label className="block text-sm font-medium mb-2">
                        季付折扣: {((1 - localParams.cycleDiscounts.quarterly) * 100).toFixed(0)}%
                      </label>
                      <input
                        type="range"
                        value={(1 - localParams.cycleDiscounts.quarterly) * 100}
                        onChange={(e) => setLocalParams(prev => ({
                          ...prev,
                          cycleDiscounts: {
                            ...prev.cycleDiscounts,
                            quarterly: 1 - Number(e.target.value) / 100
                          }
                        }))}
                        min={0}
                        max={30}
                        className="w-full"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium mb-2">
                        年付折扣: {((1 - localParams.cycleDiscounts.annual) * 100).toFixed(0)}%
                      </label>
                      <input
                        type="range"
                        value={(1 - localParams.cycleDiscounts.annual) * 100}
                        onChange={(e) => setLocalParams(prev => ({
                          ...prev,
                          cycleDiscounts: {
                            ...prev.cycleDiscounts,
                            annual: 1 - Number(e.target.value) / 100
                          }
                        }))}
                        min={0}
                        max={40}
                        className="w-full"
                      />
                    </div>
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'tier' && (
              <div>
                <h4 className="text-lg font-semibold mb-4">层级分布 (Basic/Standard/Premium)</h4>
                <div className="mb-4 flex space-x-2">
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
                    <div key={tier} className="flex items-center space-x-4">
                      <label className="w-24 font-medium">{tier}</label>
                      <input
                        type="range"
                        value={(localParams.tierDistribution?.[selectedCohort]?.[index] || 0) * 100}
                        onChange={(e) => updateDistribution('tier', selectedCohort, index, Number(e.target.value) / 100)}
                        min={0}
                        max={100}
                        className="flex-1"
                      />
                      <span className="w-16 text-right font-mono">
                        {((localParams.tierDistribution?.[selectedCohort]?.[index] || 0) * 100).toFixed(0)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {activeTab === 'cycle' && (
              <div>
                <h4 className="text-lg font-semibold mb-4">支付周期分布 (月付/季付/年付)</h4>
                <div className="mb-4 flex space-x-2">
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
                    <div key={cycle} className="flex items-center space-x-4">
                      <label className="w-24 font-medium">{cycle}</label>
                      <input
                        type="range"
                        value={(localParams.cycleDistribution?.[selectedCohort]?.[index] || 0) * 100}
                        onChange={(e) => updateDistribution('cycle', selectedCohort, index, Number(e.target.value) / 100)}
                        min={0}
                        max={100}
                        className="flex-1"
                      />
                      <span className="w-16 text-right font-mono">
                        {((localParams.cycleDistribution?.[selectedCohort]?.[index] || 0) * 100).toFixed(0)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="flex justify-between items-center p-6 border-t bg-gray-50">
          <button
            onClick={handleReset}
            className="px-6 py-2 text-gray-600 hover:text-gray-800 transition-colors"
          >
            Reset to Defaults
          </button>
          <div className="flex space-x-3">
            <button
              onClick={onClose}
              className="px-6 py-2 bg-gray-200 text-gray-800 rounded-lg hover:bg-gray-300 transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={handleSave}
              className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
            >
              Save Changes
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};