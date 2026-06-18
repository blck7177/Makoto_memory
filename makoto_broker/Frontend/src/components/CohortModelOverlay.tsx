import React, { useState, useEffect, useMemo } from 'react';
import { X, Info, AlertCircle, Save, Lock, Unlock, ToggleLeft, ToggleRight } from 'lucide-react';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, LineChart, Line, XAxis, YAxis, CartesianGrid } from 'recharts';
import { useModelStore } from '../stores/modelStore';
import {
  validateWeights,
  normalizeWeights,
  formatChurnRate,
  getCohortColor,
  getCohortLabel
} from '../utils/cohortCalculations';
import { cn } from '../utils/helpers';

interface CohortModelOverlayProps {
  isOpen: boolean;
  onClose: () => void;
  onSave?: () => void;
}

export const CohortModelOverlay: React.FC<CohortModelOverlayProps> = ({ isOpen, onClose, onSave }) => {
  const { cohortModelParams, setCohortModelParams, userModelParams, setUserModelParams, predictions } = useModelStore();
  const [localParams, setLocalParams] = useState(cohortModelParams);
  const [localWeights, setLocalWeights] = useState(cohortModelParams.churnWeights);
  const [localRates, setLocalRates] = useState(cohortModelParams.churnRates || [0.10, 0.08, 0.06, 0.05, 0.04, 0.03, 0.02]);
  const [lockedIndices, setLockedIndices] = useState<Set<number>>(new Set());

  useEffect(() => {
    setLocalParams(cohortModelParams);
    setLocalWeights(cohortModelParams.churnWeights);
    setLocalRates(cohortModelParams.churnRates || [0.10, 0.08, 0.06, 0.05, 0.04, 0.03, 0.02]);
  }, [cohortModelParams]);

  // 计算权重总和
  const weightSum = useMemo(() => {
    return localWeights.reduce((sum, w) => sum + w, 0);
  }, [localWeights]);

  // 计算实际流失率（用于cohort-driven模式）
  const effectiveChurnRate = useMemo(() => {
    if (localParams.mode !== 'cohort-driven') return userModelParams.churnRate;

    // 简单估算：基于默认分布计算加权平均
    // 实际应该基于稳态分布，这里简化处理
    const weights = [0.15, 0.15, 0.15, 0.15, 0.15, 0.15, 0.10]; // 粗略估计各cohort占比
    let weightedSum = 0;
    for (let i = 0; i < 7; i++) {
      weightedSum += localRates[i] * weights[i];
    }
    return weightedSum * 100; // 转换为百分比
  }, [localParams.mode, localRates, userModelParams.churnRate]);

  // 准备可视化数据
  const visualData = useMemo(() => {
    if (localParams.mode === 'user-driven') {
      // 权重分布饼图数据
      return localWeights.map((weight, index) => ({
        name: getCohortLabel(index),
        value: weight * 100,
        color: getCohortColor(index)
      }));
    } else {
      // 流失率曲线数据
      return localRates.map((rate, index) => ({
        cohort: getCohortLabel(index),
        rate: rate * 100,
        color: getCohortColor(index)
      }));
    }
  }, [localParams.mode, localWeights, localRates]);

  if (!isOpen) return null;

  const handleModeSwitch = () => {
    const newMode = localParams.mode === 'user-driven' ? 'cohort-driven' : 'user-driven';
    setLocalParams({ ...localParams, mode: newMode });
  };

  const handleWeightChange = (index: number, value: number) => {
    const newWeights = [...localWeights];
    const oldValue = newWeights[index];
    const delta = value - oldValue;

    newWeights[index] = value;

    // 如果有锁定的权重，只调整未锁定的
    if (lockedIndices.size > 0 && !lockedIndices.has(index)) {
      let unlockedSum = 0;
      const unlockedIndices: number[] = [];

      for (let i = 0; i < newWeights.length; i++) {
        if (i !== index && !lockedIndices.has(i)) {
          unlockedSum += newWeights[i];
          unlockedIndices.push(i);
        }
      }

      if (unlockedSum > 0 && unlockedIndices.length > 0) {
        for (const i of unlockedIndices) {
          const proportion = newWeights[i] / unlockedSum;
          newWeights[i] = Math.max(0, newWeights[i] - delta * proportion);
        }
      }
    }

    setLocalWeights(newWeights);
  };

  const handleRateChange = (index: number, value: number) => {
    const newRates = [...localRates];
    newRates[index] = value;
    setLocalRates(newRates);
  };

  const handleNormalize = () => {
    setLocalWeights(normalizeWeights(localWeights));
  };

  const toggleLock = (index: number) => {
    const newLocked = new Set(lockedIndices);
    if (newLocked.has(index)) {
      newLocked.delete(index);
    } else {
      newLocked.add(index);
    }
    setLockedIndices(newLocked);
  };

  const handleReset = () => {
    if (localParams.mode === 'user-driven') {
      setLocalWeights([0.30, 0.25, 0.20, 0.10, 0.08, 0.05, 0.02]);
    } else {
      setLocalRates([0.10, 0.08, 0.06, 0.05, 0.04, 0.03, 0.02]);
    }
    setLockedIndices(new Set());
  };

  const handleSave = () => {
    const normalizedWeights = normalizeWeights(localWeights);

    // 更新 Cohort Model 参数
    setCohortModelParams({
      ...localParams,
      churnWeights: normalizedWeights,
      churnRates: localRates
    });

    // 如果是 cohort-driven 模式，同步更新 User Model
    if (localParams.mode === 'cohort-driven') {
      setUserModelParams({
        ...userModelParams,
        churnRateMode: 'from-cohort'
      });
    } else {
      setUserModelParams({
        ...userModelParams,
        churnRateMode: 'fixed'
      });
    }

    if (onSave) onSave();
    onClose();
  };

  const isWeightValid = Math.abs(weightSum - 1.0) < 0.01;

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto">
      <div className="flex items-center justify-center min-h-screen px-4 pt-4 pb-20 text-center sm:block sm:p-0">
        <div className="fixed inset-0 transition-opacity" aria-hidden="true">
          <div className="absolute inset-0 bg-gray-500 opacity-75" onClick={onClose}></div>
        </div>

        <div className="inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-5xl sm:w-full">
          <div className="bg-white px-4 pt-5 pb-4 sm:p-6 sm:pb-4">
            <div className="flex items-center justify-between mb-6">
              <div>
                <h3 className="text-2xl font-bold text-gray-900">Cohort 流失模型配置</h3>
                <p className="text-sm text-gray-500 mt-1">
                  {localParams.mode === 'user-driven'
                    ? '配置各cohort的流失量分配权重（总和=100%）'
                    : '设置各cohort的独立流失率'}
                </p>
              </div>
              <button
                onClick={onClose}
                className="rounded-md text-gray-400 hover:text-gray-500 focus:outline-none"
              >
                <X className="h-6 w-6" />
              </button>
            </div>

            {/* 模式切换 */}
            <div className="mb-6 p-4 bg-gradient-to-r from-blue-50 to-indigo-50 rounded-lg">
              <div className="flex items-center justify-between">
                <div>
                  <h4 className="text-sm font-medium text-gray-700">计算模式</h4>
                  <p className="text-xs text-gray-500 mt-1">
                    {localParams.mode === 'user-driven'
                      ? 'User Model 设定总流失率，Cohort Model 分配权重'
                      : 'Cohort Model 设定各流失率，计算总体流失'}
                  </p>
                </div>
                <button
                  onClick={handleModeSwitch}
                  className={cn(
                    "relative inline-flex h-8 w-16 items-center rounded-full transition-colors",
                    localParams.mode === 'user-driven'
                      ? "bg-gray-300"
                      : "bg-primary-600"
                  )}
                >
                  <span className="sr-only">切换模式</span>
                  <span
                    className={cn(
                      "inline-block h-6 w-6 transform rounded-full bg-white transition-transform",
                      localParams.mode === 'user-driven'
                        ? "translate-x-1"
                        : "translate-x-9"
                    )}
                  />
                </button>
                <div className="text-sm font-medium text-gray-700">
                  {localParams.mode === 'user-driven' ? 'User-Driven' : 'Cohort-Driven'}
                </div>
              </div>

              {/* 模式信息 */}
              <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <p className="text-sm text-gray-600">
                    {localParams.mode === 'user-driven' ? 'User Model 流失率' : '估算总流失率'}
                  </p>
                  <p className="text-lg font-bold text-gray-900">
                    {effectiveChurnRate.toFixed(1)}%
                  </p>
                </div>
                <div>
                  <p className="text-sm text-gray-600">
                    {localParams.mode === 'user-driven' ? '权重总和' : '最高流失率'}
                  </p>
                  <p className={cn(
                    "text-lg font-bold",
                    localParams.mode === 'user-driven'
                      ? (isWeightValid ? "text-green-600" : "text-red-600")
                      : "text-gray-900"
                  )}>
                    {localParams.mode === 'user-driven'
                      ? `${(weightSum * 100).toFixed(1)}%`
                      : `${(Math.max(...localRates) * 100).toFixed(1)}%`}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-gray-600">分配模式</p>
                  <p className="text-lg font-bold text-gray-900">
                    {localParams.mode === 'user-driven' ? '权重分配' : '独立流失'}
                  </p>
                </div>
              </div>
            </div>

            {/* 可视化 */}
            <div className="mb-6 bg-gray-50 rounded-lg p-4">
              <h4 className="text-sm font-medium text-gray-700 mb-3">
                {localParams.mode === 'user-driven' ? '权重分布' : '流失率曲线'}
              </h4>
              <ResponsiveContainer width="100%" height={250}>
                {localParams.mode === 'user-driven' ? (
                  <PieChart>
                    <Pie
                      data={visualData}
                      cx="50%"
                      cy="50%"
                      labelLine={false}
                      label={(entry: any) => `${entry.name}: ${entry.value.toFixed(0)}%`}
                      outerRadius={80}
                      fill="#8884d8"
                      dataKey="value"
                    >
                      {visualData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(value: number) => `${value.toFixed(1)}%`} />
                  </PieChart>
                ) : (
                  <LineChart data={visualData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                    <XAxis dataKey="cohort" angle={-45} textAnchor="end" height={60} />
                    <YAxis label={{ value: '流失率 (%)', angle: -90, position: 'insideLeft' }} />
                    <Tooltip formatter={(value: number) => `${value.toFixed(1)}%`} />
                    <Line
                      type="monotone"
                      dataKey="rate"
                      stroke="#3b82f6"
                      strokeWidth={2}
                      dot={{ fill: '#3b82f6', r: 4 }}
                    />
                  </LineChart>
                )}
              </ResponsiveContainer>
            </div>

            {/* 参数控制 */}
            <div className="space-y-4">
              <div className="flex items-center justify-between mb-4">
                <h4 className="text-sm font-medium text-gray-700">
                  {localParams.mode === 'user-driven' ? '权重配置' : '流失率配置'}
                </h4>
                <div className="flex items-center space-x-2">
                  {localParams.mode === 'user-driven' && (
                    <button
                      onClick={handleNormalize}
                      disabled={isWeightValid}
                      className={cn(
                        "px-3 py-1 text-sm rounded-lg transition-colors",
                        isWeightValid
                          ? "bg-gray-100 text-gray-400 cursor-not-allowed"
                          : "bg-primary-100 text-primary-700 hover:bg-primary-200"
                      )}
                    >
                      归一化到100%
                    </button>
                  )}
                  <button
                    onClick={handleReset}
                    className="px-3 py-1 text-sm bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors"
                  >
                    恢复默认
                  </button>
                </div>
              </div>

              {/* 滑块控制 */}
              <div className="space-y-3">
                {(localParams.mode === 'user-driven' ? localWeights : localRates).map((value, index) => (
                  <div key={index} className="flex items-center space-x-3">
                    {localParams.mode === 'user-driven' && (
                      <button
                        onClick={() => toggleLock(index)}
                        className={cn(
                          "p-1 rounded transition-colors",
                          lockedIndices.has(index)
                            ? "text-red-600 bg-red-50 hover:bg-red-100"
                            : "text-gray-400 hover:text-gray-600 hover:bg-gray-50"
                        )}
                        title={lockedIndices.has(index) ? "解锁" : "锁定"}
                      >
                        {lockedIndices.has(index) ? (
                          <Lock className="w-4 h-4" />
                        ) : (
                          <Unlock className="w-4 h-4" />
                        )}
                      </button>
                    )}

                    <div
                      className="w-3 h-3 rounded-full"
                      style={{ backgroundColor: getCohortColor(index) }}
                    />

                    <span className="text-sm font-medium text-gray-700 w-32">
                      {getCohortLabel(index)}
                    </span>

                    <input
                      type="range"
                      min="0"
                      max={localParams.mode === 'user-driven' ? "1" : "0.3"}
                      step="0.01"
                      value={value}
                      onChange={(e) =>
                        localParams.mode === 'user-driven'
                          ? handleWeightChange(index, Number(e.target.value))
                          : handleRateChange(index, Number(e.target.value))
                      }
                      disabled={localParams.mode === 'user-driven' && lockedIndices.has(index)}
                      className={cn(
                        "flex-1",
                        localParams.mode === 'user-driven' && lockedIndices.has(index) && "opacity-50"
                      )}
                    />

                    <input
                      type="number"
                      value={(value * 100).toFixed(0)}
                      onChange={(e) => {
                        const newValue = Number(e.target.value) / 100;
                        localParams.mode === 'user-driven'
                          ? handleWeightChange(index, newValue)
                          : handleRateChange(index, newValue);
                      }}
                      disabled={localParams.mode === 'user-driven' && lockedIndices.has(index)}
                      className={cn(
                        "w-16 px-2 py-1 text-sm text-right border border-gray-300 rounded",
                        localParams.mode === 'user-driven' && lockedIndices.has(index) && "bg-gray-50"
                      )}
                      min="0"
                      max={localParams.mode === 'user-driven' ? "100" : "30"}
                      step="1"
                    />
                    <span className="text-sm text-gray-500">%</span>
                  </div>
                ))}
              </div>

              {/* 警告信息 */}
              {localParams.mode === 'user-driven' && !isWeightValid && (
                <div className="mt-4 p-3 bg-yellow-50 border border-yellow-200 rounded-lg flex items-start space-x-2">
                  <AlertCircle className="w-5 h-5 text-yellow-600 flex-shrink-0 mt-0.5" />
                  <div>
                    <p className="text-sm font-medium text-yellow-800">权重总和不等于100%</p>
                    <p className="text-xs text-yellow-700 mt-1">
                      当前总和: {(weightSum * 100).toFixed(1)}%。点击"归一化到100%"按钮自动调整。
                    </p>
                  </div>
                </div>
              )}

              {/* 说明信息 */}
              <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg">
                <div className="flex items-start space-x-2">
                  <Info className="w-5 h-5 text-blue-600 flex-shrink-0 mt-0.5" />
                  <div className="text-xs text-blue-700">
                    <p className="font-medium mb-1">
                      {localParams.mode === 'user-driven' ? '权重分配说明' : '独立流失率说明'}
                    </p>
                    <ul className="list-disc list-inside space-y-1">
                      {localParams.mode === 'user-driven' ? (
                        <>
                          <li>权重决定了总流失量在各cohort间的分配比例</li>
                          <li>锁定某个权重后，调整其他权重时该值保持不变</li>
                          <li>系统会自动处理cohort人数不足的情况</li>
                          <li>总流失量由User Model的流失率（{userModelParams.churnRate}%）决定</li>
                        </>
                      ) : (
                        <>
                          <li>每个cohort有独立的流失率</li>
                          <li>总体流失率由各cohort的流失率和人数分布决定</li>
                          <li>User Model将显示计算得出的有效流失率</li>
                          <li>适合精细化运营分析场景</li>
                        </>
                      )}
                    </ul>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="bg-gray-50 px-4 py-3 sm:px-6 sm:flex sm:flex-row-reverse">
            <button
              onClick={handleSave}
              className="w-full inline-flex justify-center rounded-md border border-transparent shadow-sm px-4 py-2 bg-primary-600 text-base font-medium text-white hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 sm:ml-3 sm:w-auto sm:text-sm"
            >
              <Save className="w-4 h-4 mr-2" />
              保存参数
            </button>
            <button
              onClick={onClose}
              className="mt-3 w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 sm:mt-0 sm:ml-3 sm:w-auto sm:text-sm"
            >
              取消
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};