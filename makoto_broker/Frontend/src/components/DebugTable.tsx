import React from 'react';
import type { PredictionData, CohortDistribution } from '../stores/modelStore';

interface DebugTableProps {
  predictions: PredictionData[];
  cohortDistributions: CohortDistribution[];
  churnRates: number[];
}

export function DebugTable({ predictions, cohortDistributions, churnRates }: DebugTableProps) {
  // Format number to 2 decimal places
  const fmt = (n: number): string => n.toFixed(2);

  // Format percentage to 2 decimal places
  const fmtPct = (n: number): string => (n * 100).toFixed(2) + '%';

  return (
    <div className="overflow-x-auto">
      <table className="min-w-full text-xs font-mono">
        <thead>
          <tr className="border-b-2 border-gray-300">
            <th rowSpan={2} className="px-2 py-1 text-left">Month</th>
            <th colSpan={5} className="px-2 py-1 text-center border-l-2 border-gray-300 bg-blue-50">
              User Model
            </th>
            <th colSpan={11} className="px-2 py-1 text-center border-l-2 border-gray-300 bg-green-50">
              Cohort Model
            </th>
            <th rowSpan={2} className="px-2 py-1 text-center border-l-2 border-gray-300">
              Diff%
            </th>
          </tr>
          <tr className="border-b border-gray-200">
            {/* User Model columns */}
            <th className="px-1 py-1 text-right border-l-2 border-gray-300 bg-blue-50">Total</th>
            <th className="px-1 py-1 text-right bg-blue-50">New</th>
            <th className="px-1 py-1 text-right bg-blue-50">Paid</th>
            <th className="px-1 py-1 text-right bg-blue-50">Viral</th>
            <th className="px-1 py-1 text-right bg-blue-50">Churned</th>

            {/* Cohort Model columns */}
            <th className="px-1 py-1 text-right border-l-2 border-gray-300 bg-green-50">C0</th>
            <th className="px-1 py-1 text-right bg-green-50">C1</th>
            <th className="px-1 py-1 text-right bg-green-50">C2</th>
            <th className="px-1 py-1 text-right bg-green-50">C3</th>
            <th className="px-1 py-1 text-right bg-green-50">C4</th>
            <th className="px-1 py-1 text-right bg-green-50">C5</th>
            <th className="px-1 py-1 text-right bg-green-50">C6+</th>
            <th className="px-1 py-1 text-right bg-green-50">Total</th>
            <th className="px-1 py-1 text-right bg-green-50">Churned</th>
            <th className="px-1 py-1 text-right bg-green-50">Weighted%</th>
            <th className="px-1 py-1 text-right bg-green-50">Valid?</th>
          </tr>
        </thead>
        <tbody>
          {predictions.map((pred, idx) => {
            const cohort = cohortDistributions[idx];
            const diff = cohort ? ((cohort.totalUsers - pred.totalUsers) / pred.totalUsers * 100) : 0;

            // Calculate cohort churned for display
            const cohortChurned = idx === 0 ? 0 :
              (predictions[idx - 1]?.totalUsers || 0) + pred.newUsers - (cohort?.totalUsers || 0);

            return (
              <tr key={pred.month} className={idx % 2 === 0 ? 'bg-gray-50' : 'bg-white'}>
                <td className="px-2 py-1 font-bold">{pred.month}</td>

                {/* User Model data */}
                <td className="px-1 py-1 text-right border-l-2 border-gray-300">{fmt(pred.totalUsers)}</td>
                <td className="px-1 py-1 text-right">{fmt(pred.newUsers)}</td>
                <td className="px-1 py-1 text-right">{fmt(pred.paidUsers)}</td>
                <td className="px-1 py-1 text-right">{fmt(pred.viralUsers)}</td>
                <td className="px-1 py-1 text-right text-red-600">{fmt(pred.churnedUsers)}</td>

                {/* Cohort Model data */}
                <td className="px-1 py-1 text-right border-l-2 border-gray-300">
                  {cohort ? fmt(cohort.C0) : '-'}
                </td>
                <td className="px-1 py-1 text-right">{cohort ? fmt(cohort.C1) : '-'}</td>
                <td className="px-1 py-1 text-right">{cohort ? fmt(cohort.C2) : '-'}</td>
                <td className="px-1 py-1 text-right">{cohort ? fmt(cohort.C3) : '-'}</td>
                <td className="px-1 py-1 text-right">{cohort ? fmt(cohort.C4) : '-'}</td>
                <td className="px-1 py-1 text-right">{cohort ? fmt(cohort.C5) : '-'}</td>
                <td className="px-1 py-1 text-right">{cohort ? fmt(cohort.C6Plus) : '-'}</td>
                <td className="px-1 py-1 text-right font-semibold">
                  {cohort ? fmt(cohort.totalUsers) : '-'}
                </td>
                <td className="px-1 py-1 text-right text-red-600">
                  {cohort ? fmt(cohortChurned) : '-'}
                </td>
                <td className="px-1 py-1 text-right">
                  {cohort ? fmtPct(cohort.weightedChurn) : '-'}
                </td>
                <td className="px-1 py-1 text-center">
                  {cohort ? (cohort.validation.isValid ? '✓' : '✗') : '-'}
                </td>

                {/* Difference */}
                <td className={`px-1 py-1 text-right border-l-2 border-gray-300 font-semibold ${
                  Math.abs(diff) > 0.1 ? 'text-red-600' : 'text-green-600'
                }`}>
                  {cohort ? (diff > 0 ? '+' : '') + diff.toFixed(2) + '%' : '-'}
                </td>
              </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr className="border-t-2 border-gray-300 bg-gray-100">
            <td colSpan={18} className="px-2 py-2">
              <div className="flex justify-between items-center">
                <div>
                  <strong>{churnRates[0] <= 1 ? 'Weights' : 'Rates'}:</strong>{' '}
                  {churnRates.map((r, i) => (
                    <span key={i} className="ml-2">
                      {r <= 1 ? 'w' : 'r'}{i}={fmtPct(r)}
                    </span>
                  ))}
                </div>
                <div>
                  <strong>Final Month {predictions.length}:</strong>{' '}
                  User Total = {predictions[predictions.length - 1] && fmt(predictions[predictions.length - 1].totalUsers)},{' '}
                  Cohort Total = {cohortDistributions[cohortDistributions.length - 1] && fmt(cohortDistributions[cohortDistributions.length - 1].totalUsers)}
                </div>
              </div>
            </td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}