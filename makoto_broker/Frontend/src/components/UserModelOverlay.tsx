import React, { useState, useEffect } from 'react';
import { X, Info, AlertCircle, Save } from 'lucide-react';
import { useModelStore } from '../stores/modelStore';
import { cn } from '../utils/helpers';

interface UserModelOverlayProps {
  isOpen: boolean;
  onClose: () => void;
  onSave?: () => void;
}

export const UserModelOverlay: React.FC<UserModelOverlayProps> = ({ isOpen, onClose, onSave }) => {
  const { userModelParams, setUserModelParams, cohortModelParams, cohortDistributions } = useModelStore();
  const [localParams, setLocalParams] = useState(userModelParams);
  const [advancedViralMode, setAdvancedViralMode] = useState(false);

  useEffect(() => {
    setLocalParams(userModelParams);
  }, [userModelParams]);

  // Calculate effective churn rate from cohort model when in cohort-driven mode
  const calculateEffectiveChurnRate = () => {
    if (cohortModelParams.mode !== 'cohort-driven' || localParams.churnRateMode !== 'from-cohort') {
      return localParams.churnRate;
    }

    // Get the last cohort distribution to see the effective churn rate
    if (cohortDistributions.length > 0) {
      const lastDist = cohortDistributions[cohortDistributions.length - 1];
      return lastDist.weightedChurn * 100; // Convert to percentage
    }

    // Fallback: calculate weighted average from cohort rates
    const rates = cohortModelParams.churnRates;
    const avgRate = rates.reduce((sum, rate) => sum + rate, 0) / rates.length;
    return avgRate * 100;
  };

  if (!isOpen) return null;

  const handleParameterChange = (key: keyof typeof localParams, value: number | string) => {
    setLocalParams(prev => ({ ...prev, [key]: value }));
  };

  const handleSave = () => {
    setUserModelParams(localParams);
    if (onSave) onSave();
    onClose();
  };

  const formatNumber = (num: number) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`;
    if (num >= 1000) return `${(num / 1000).toFixed(0)}K`;
    return num.toString();
  };

  const formatCurrency = (num: number) => {
    return `¥${formatNumber(num)}`;
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto">
      <div className="flex items-center justify-center min-h-screen px-4 pt-4 pb-20 text-center sm:block sm:p-0">
        {/* Background overlay */}
        <div className="fixed inset-0 transition-opacity" aria-hidden="true">
          <div className="absolute inset-0 bg-gray-500 opacity-75" onClick={onClose}></div>
        </div>

        {/* Modal */}
        <div className="inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-4xl sm:w-full">
          {/* Header */}
          <div className="bg-white px-4 pt-5 pb-4 sm:p-6 sm:pb-4">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-2xl font-bold text-gray-900">User Growth Model Parameters</h3>
              <button
                onClick={onClose}
                className="rounded-md text-gray-400 hover:text-gray-500 focus:outline-none"
              >
                <X className="h-6 w-6" />
              </button>
            </div>

            {/* Parameter Controls */}
            <div className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {/* Marketing Budget */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">Marketing Budget</span>
                    <span className="text-sm font-semibold text-gray-900">{formatCurrency(localParams.budget)}/month</span>
                  </label>
                  <input
                    type="range"
                    min="10000"
                    max="2000000"
                    step="10000"
                    value={localParams.budget}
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
                    <span className="text-sm font-semibold text-gray-900">¥{localParams.cacBase}/user</span>
                  </label>
                  <input
                    type="range"
                    min="10"
                    max="200"
                    step="5"
                    value={localParams.cacBase}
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
                    <span className="text-sm font-semibold text-gray-900">{localParams.viralK}</span>
                  </label>
                  <input
                    type="range"
                    min="0"
                    max="0.99"
                    step="0.01"
                    value={localParams.viralK}
                    onChange={(e) => handleParameterChange('viralK', Number(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>0</span>
                    <span>0.99</span>
                  </div>
                </div>

                {/* Churn Rate */}
                <div>
                  <div className="mb-3">
                    <label className="text-sm font-medium text-gray-700 block mb-2">Churn Rate Mode</label>
                    <div className="flex space-x-4">
                      <label className="flex items-center">
                        <input
                          type="radio"
                          name="churnRateMode"
                          value="fixed"
                          checked={localParams.churnRateMode === 'fixed'}
                          onChange={() => handleParameterChange('churnRateMode', 'fixed')}
                          className="mr-2"
                        />
                        <span className="text-sm">Fixed Rate</span>
                      </label>
                      <label className="flex items-center">
                        <input
                          type="radio"
                          name="churnRateMode"
                          value="from-cohort"
                          checked={localParams.churnRateMode === 'from-cohort'}
                          onChange={() => handleParameterChange('churnRateMode', 'from-cohort')}
                          disabled={cohortModelParams.mode !== 'cohort-driven'}
                          className="mr-2"
                        />
                        <span className={cn(
                          "text-sm",
                          cohortModelParams.mode !== 'cohort-driven' && "text-gray-400"
                        )}>
                          From Cohort Model
                        </span>
                      </label>
                    </div>
                    {cohortModelParams.mode !== 'cohort-driven' && localParams.churnRateMode === 'from-cohort' && (
                      <p className="text-xs text-amber-600 mt-1">
                        <AlertCircle className="inline w-3 h-3 mr-1" />
                        Cohort Model must be in "Cohort-Driven" mode
                      </p>
                    )}
                  </div>

                  {localParams.churnRateMode === 'fixed' ? (
                    <>
                      <label className="flex items-center justify-between mb-2">
                        <span className="text-sm font-medium text-gray-700">Monthly Churn Rate</span>
                        <span className="text-sm font-semibold text-gray-900">{localParams.churnRate}%</span>
                      </label>
                      <input
                        type="range"
                        min="1"
                        max="20"
                        step="0.5"
                        value={localParams.churnRate}
                        onChange={(e) => handleParameterChange('churnRate', Number(e.target.value))}
                        className="w-full"
                      />
                      <div className="flex justify-between text-xs text-gray-500 mt-1">
                        <span>1%</span>
                        <span>20%</span>
                      </div>
                    </>
                  ) : (
                    <div className="bg-blue-50 p-3 rounded-lg">
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-medium text-blue-900">Effective Churn Rate (from Cohort)</span>
                        <span className="text-sm font-semibold text-blue-900">
                          {calculateEffectiveChurnRate().toFixed(2)}%
                        </span>
                      </div>
                      <p className="text-xs text-blue-700 mt-1">
                        Calculated as weighted average from cohort-specific rates
                      </p>
                    </div>
                  )}
                </div>

                {/* TAM */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">Total Addressable Market</span>
                    <span className="text-sm font-semibold text-gray-900">{formatNumber(localParams.tam)} users</span>
                  </label>
                  <input
                    type="range"
                    min="100000"
                    max="50000000"
                    step="100000"
                    value={localParams.tam}
                    onChange={(e) => handleParameterChange('tam', Number(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>100K</span>
                    <span>50M</span>
                  </div>
                </div>

                {/* Market Saturation Impact */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">
                      Market Saturation Impact (δ)
                      <Info className="inline w-3 h-3 ml-1 text-gray-400" />
                    </span>
                    <span className="text-sm font-semibold text-gray-900">{localParams.delta}</span>
                  </label>
                  <input
                    type="range"
                    min="0"
                    max="2"
                    step="0.1"
                    value={localParams.delta}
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

                {/* Time Horizon */}
                <div>
                  <label className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium text-gray-700">Prediction Horizon</span>
                    <span className="text-sm font-semibold text-gray-900">{localParams.timeHorizon} months</span>
                  </label>
                  <input
                    type="range"
                    min="6"
                    max="60"
                    step="6"
                    value={localParams.timeHorizon}
                    onChange={(e) => handleParameterChange('timeHorizon', Number(e.target.value))}
                    className="w-full"
                  />
                  <div className="flex justify-between text-xs text-gray-500 mt-1">
                    <span>6</span>
                    <span>60</span>
                  </div>
                </div>
              </div>

              {/* Advanced Viral Parameters */}
              <div className="border-t pt-4">
                <div className="mb-4">
                  <div className="flex items-center justify-between">
                    <label className="flex items-center space-x-2">
                      <input
                        type="checkbox"
                        checked={advancedViralMode}
                        onChange={(e) => {
                          setAdvancedViralMode(e.target.checked);
                          if (!e.target.checked) {
                            const newK = (localParams.reach || 50) * (localParams.conversionRate || 0.01);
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
                        K = {((localParams.reach || 50) * (localParams.conversionRate || 0.01)).toFixed(3)}
                      </span>
                    )}
                  </div>
                </div>

                {advancedViralMode && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <div>
                      <label className="flex items-center justify-between mb-2">
                        <span className="text-sm font-medium text-gray-700">Reach per User</span>
                        <span className="text-sm font-semibold text-gray-900">{localParams.reach} people</span>
                      </label>
                      <input
                        type="range"
                        min="10"
                        max="200"
                        step="5"
                        value={localParams.reach}
                        onChange={(e) => {
                          const newReach = Number(e.target.value);
                          handleParameterChange('reach', newReach);
                          handleParameterChange('viralK', newReach * (localParams.conversionRate || 0.01));
                        }}
                        className="w-full"
                      />
                    </div>

                    <div>
                      <label className="flex items-center justify-between mb-2">
                        <span className="text-sm font-medium text-gray-700">Conversion Rate</span>
                        <span className="text-sm font-semibold text-gray-900">{((localParams.conversionRate || 0.01) * 100).toFixed(1)}%</span>
                      </label>
                      <input
                        type="range"
                        min="0.001"
                        max="0.05"
                        step="0.001"
                        value={localParams.conversionRate}
                        onChange={(e) => {
                          const newRate = Number(e.target.value);
                          handleParameterChange('conversionRate', newRate);
                          handleParameterChange('viralK', (localParams.reach || 50) * newRate);
                        }}
                        className="w-full"
                      />
                    </div>
                  </div>
                )}
              </div>

              {/* Formula Display */}
              <div className="border-t pt-4">
                <h4 className="text-lg font-semibold text-gray-900 mb-3">Live Formula Calculations</h4>
                <div className="space-y-3">
                  <div className="bg-blue-50 p-4 rounded-lg">
                    <p className="text-sm font-medium text-blue-900 mb-2">New Users Total:</p>
                    <div className="font-mono text-sm text-blue-700">
                      <p>Δusers(t) = Δpaid(t) + Δviral(t)</p>
                      <p className="mt-1">= {formatCurrency(localParams.budget)}/{localParams.cacBase} + {localParams.viralK} × Δusers(t-1)</p>
                      <p className="mt-1">= {formatNumber(Math.round(localParams.budget / localParams.cacBase))} + {localParams.viralK} × Δusers(t-1)</p>
                    </div>
                  </div>

                  <div className="bg-green-50 p-4 rounded-lg">
                    <p className="text-sm font-medium text-green-900 mb-2">Dynamic CAC:</p>
                    <div className="font-mono text-sm text-green-700">
                      <p>CAC(t) = CAC_base × (1 + δ × saturation(t))</p>
                      <p className="mt-1">= {localParams.cacBase} × (1 + {localParams.delta} × (total_users/{formatNumber(localParams.tam)}))</p>
                    </div>
                  </div>

                  <div className="bg-purple-50 p-4 rounded-lg">
                    <p className="text-sm font-medium text-purple-900 mb-2">User Growth Update:</p>
                    <div className="font-mono text-sm text-purple-700">
                      {localParams.churnRateMode === 'fixed' ? (
                        <>
                          <p>total_users(t) = total_users(t-1) × (1 - {localParams.churnRate/100}) + Δusers(t)</p>
                          <p className="mt-1">= total_users(t-1) × {(1 - localParams.churnRate/100).toFixed(3)} + Δusers(t)</p>
                        </>
                      ) : (
                        <>
                          <p>total_users(t) = total_users(t-1) - churned(t) + Δusers(t)</p>
                          <p className="mt-1 text-xs">Where churned(t) is calculated from cohort-specific rates</p>
                          <p className="mt-1">Effective rate ≈ {calculateEffectiveChurnRate().toFixed(2)}%</p>
                        </>
                      )}
                    </div>
                  </div>

                  <div className="bg-orange-50 p-4 rounded-lg">
                    <p className="text-sm font-medium text-orange-900 mb-2">Steady State:</p>
                    <div className="font-mono text-sm text-orange-700">
                      {localParams.churnRateMode === 'fixed' ? (
                        <>
                          <p>Users_steady = (budget/CAC_base) / (1 - K) / churn_rate</p>
                          <p className="mt-1">= ({formatNumber(localParams.budget)}/{localParams.cacBase}) / (1 - {localParams.viralK}) / {localParams.churnRate}%</p>
                          <p className="mt-1">≈ {formatNumber(Math.round((localParams.budget / localParams.cacBase) / (1 - localParams.viralK) / (localParams.churnRate / 100)))} users</p>
                        </>
                      ) : (
                        <>
                          <p>Users_steady = (budget/CAC_base) / (1 - K) / effective_churn</p>
                          <p className="mt-1">= ({formatNumber(localParams.budget)}/{localParams.cacBase}) / (1 - {localParams.viralK}) / {calculateEffectiveChurnRate().toFixed(2)}%</p>
                          <p className="mt-1">≈ {formatNumber(Math.round((localParams.budget / localParams.cacBase) / (1 - localParams.viralK) / (calculateEffectiveChurnRate() / 100)))} users</p>
                        </>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Footer */}
          <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:flex sm:flex-row-reverse">
            <button
              onClick={handleSave}
              className="w-full inline-flex justify-center rounded-md border border-transparent shadow-sm px-4 py-2 bg-primary-600 text-base font-medium text-white hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 sm:ml-3 sm:w-auto sm:text-sm"
            >
              <Save className="w-4 h-4 mr-2" />
              Save Parameters
            </button>
            <button
              onClick={onClose}
              className="mt-3 w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 sm:mt-0 sm:ml-3 sm:w-auto sm:text-sm"
            >
              Cancel
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};