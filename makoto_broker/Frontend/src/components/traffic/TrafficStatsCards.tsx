import React from 'react';
import {
  Activity,
  Clock,
  AlertCircle,
  Users,
  Database,
  TrendingUp,
  TrendingDown,
  Minus,
} from 'lucide-react';
import { cn } from '../../utils/helpers';
import type { AnalyzedTrafficData } from '../../utils/trafficAnalysis';
import { formatBytes, formatNumber } from '../../utils/trafficAnalysis';

interface TrafficStatsCardsProps {
  analyzedData: AnalyzedTrafficData | null;
  isLoading: boolean;
  timeRange?: number;
}

export const TrafficStatsCards: React.FC<TrafficStatsCardsProps> = ({ analyzedData, isLoading, timeRange = 24 }) => {
  const getTimeRangeText = () => {
    if (timeRange === 1) return 'Past hour';
    if (timeRange < 24) return `Past ${timeRange} hours`;
    if (timeRange === 24) return 'Past 24 hours';
    if (timeRange === 168) return 'Past 7 days';
    return `Past ${timeRange} hours`;
  };
  const cards = [
    {
      title: 'Total Requests',
      value: analyzedData?.totalRequests || 0,
      format: formatNumber,
      icon: Activity,
      color: 'from-blue-500 to-blue-600',
      bgColor: 'bg-blue-50',
    },
    {
      title: 'Avg Response Time',
      value: analyzedData?.avgResponseTime || 0,
      format: (v: number) => `${v.toFixed(1)} ms`,
      icon: Clock,
      color: 'from-purple-500 to-purple-600',
      bgColor: 'bg-purple-50',
      subtext: analyzedData ? `P95: ${analyzedData.p95ResponseTime.toFixed(1)} ms` : undefined,
    },
    {
      title: 'Error Rate',
      value: analyzedData?.errorRate || 0,
      format: (v: number) => `${v.toFixed(2)}%`,
      icon: AlertCircle,
      color: (analyzedData?.errorRate || 0) > 5 ? 'from-red-500 to-red-600' : 'from-green-500 to-green-600',
      bgColor: (analyzedData?.errorRate || 0) > 5 ? 'bg-red-50' : 'bg-green-50',
      subtext: analyzedData ? `${analyzedData.errorCount} errors` : undefined,
    },
    {
      title: 'Unique Users',
      value: analyzedData?.activeUsers.size || 0,
      format: (v: number) => v.toString(),
      icon: Users,
      color: 'from-indigo-500 to-indigo-600',
      bgColor: 'bg-indigo-50',
      subtext: analyzedData?.activeAgents.size ? `${analyzedData.activeAgents.size} agents • ${getTimeRangeText()}` : getTimeRangeText(),
    },
    {
      title: 'Data Transfer',
      value: (analyzedData?.totalResponseBytes || 0) + (analyzedData?.totalRequestBytes || 0),
      format: formatBytes,
      icon: Database,
      color: 'from-teal-500 to-teal-600',
      bgColor: 'bg-teal-50',
      subtext: analyzedData ? `↓ ${formatBytes(analyzedData.totalRequestBytes)} ↑ ${formatBytes(analyzedData.totalResponseBytes)}` : undefined,
    },
  ];

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-4">
        {cards.map((_, index) => (
          <div key={index} className="bg-white rounded-xl shadow-soft p-6 animate-pulse">
            <div className="flex items-center justify-between mb-4">
              <div className="w-10 h-10 bg-gray-200 rounded-lg"></div>
              <div className="w-16 h-4 bg-gray-200 rounded"></div>
            </div>
            <div className="w-24 h-6 bg-gray-200 rounded mb-2"></div>
            <div className="w-20 h-4 bg-gray-200 rounded"></div>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-4">
      {cards.map((card, index) => {
        const Icon = card.icon;
        return (
          <div key={index} className="bg-white rounded-xl shadow-soft p-6 hover:shadow-lg transition-shadow">
            <div className="flex items-center justify-between mb-4">
              <div className={cn("w-10 h-10 rounded-lg flex items-center justify-center", card.bgColor)}>
                <div className={cn("w-full h-full rounded-lg bg-gradient-to-br flex items-center justify-center", card.color)}>
                  <Icon className="w-5 h-5 text-white" />
                </div>
              </div>
            </div>
            <div className="space-y-1">
              <p className="text-sm text-gray-500">{card.title}</p>
              <p className="text-2xl font-bold text-gray-900">
                {card.format(card.value)}
              </p>
              {card.subtext && (
                <p className="text-xs text-gray-400">{card.subtext}</p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
};