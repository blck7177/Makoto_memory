import React, { useEffect, useState } from 'react';
import {
  Activity,
  TrendingUp,
  AlertCircle,
  Clock,
  RefreshCw,
  Maximize2,
  Download,
} from 'lucide-react';
import { cn } from '../utils/helpers';
import { useTrafficStore } from '../stores/trafficStore';
import { trafficApi } from '../services/api';
import { analyzeTrafficData } from '../utils/trafficAnalysis';
import { TrafficStatsCards } from './traffic/TrafficStatsCards';
import { TrafficRealtimeTable } from './traffic/TrafficRealtimeTable';
import { TrafficCharts } from './traffic/TrafficCharts';
import { TrafficEndpointAnalysis } from './traffic/TrafficEndpointAnalysis';
import { TrafficSlowQueries } from './traffic/TrafficSlowQueries';
import { PageLayout, PageHeader, PageSection, Card } from './common';

export const TrafficMonitorDashboard: React.FC = () => {
  const {
    rawMetrics,
    analyzedData,
    isLoading,
    error,
    timeRange,
    lastUpdate,
    setRawMetrics,
    setAnalyzedData,
    setLoading,
    setError,
    setTimeRange,
  } = useTrafficStore();

  const [activeTab, setActiveTab] = useState<'overview' | 'realtime' | 'analysis' | 'slow'>('overview');
  const [isFullscreen, setIsFullscreen] = useState(false);

  // Load data on mount and when time range changes
  useEffect(() => {
    loadData();
  }, [timeRange]);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);
      
      // Fetch raw metrics from API
      const metrics = await trafficApi.getRawMetrics(timeRange);
      setRawMetrics(metrics);
      
      // Analyze the data on frontend
      const analyzed = analyzeTrafficData(metrics);
      setAnalyzedData(analyzed);
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load traffic data');
    } finally {
      setLoading(false);
    }
  };

  const handleExportData = () => {
    if (!analyzedData) return;

    const exportData = {
      timeRange: {
        hours: timeRange,
        from: new Date(Date.now() - timeRange * 60 * 60 * 1000).toISOString(),
        to: new Date().toISOString(),
      },
      summary: {
        totalRequests: analyzedData.totalRequests,
        avgResponseTime: analyzedData.avgResponseTime,
        errorRate: analyzedData.errorRate,
        p95ResponseTime: analyzedData.p95ResponseTime,
        p99ResponseTime: analyzedData.p99ResponseTime,
      },
      rawMetrics: rawMetrics,
      exported_at: new Date().toISOString(),
    };

    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `traffic-metrics-${new Date().toISOString()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const toggleFullscreen = () => {
    if (!isFullscreen) {
      document.documentElement.requestFullscreen();
    } else {
      document.exitFullscreen();
    }
    setIsFullscreen(!isFullscreen);
  };

  const timeRangeOptions = [
    { value: 1, label: '1 Hour' },
    { value: 6, label: '6 Hours' },
    { value: 24, label: '24 Hours' },
    { value: 168, label: '7 Days' },
  ];

  const tabs = [
    { key: 'overview', label: 'Overview', icon: Activity },
    { key: 'realtime', label: 'Raw Data', icon: Clock },
    { key: 'analysis', label: 'Analysis', icon: TrendingUp },
    { key: 'slow', label: 'Slow Queries', icon: AlertCircle },
  ];

  const formatLastUpdate = () => {
    if (!lastUpdate) return 'Never';
    const now = new Date();
    const diff = now.getTime() - lastUpdate.getTime();
    const seconds = Math.floor(diff / 1000);
    const minutes = Math.floor(seconds / 60);
    if (minutes < 1) return `${seconds}s ago`;
    if (minutes < 60) return `${minutes}m ago`;
    return lastUpdate.toLocaleTimeString();
  };

  const headerActions = (
    <>
      {/* Time Range Selector */}
      <select
        value={timeRange}
        onChange={(e) => setTimeRange(Number(e.target.value))}
        className="px-4 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
      >
        {timeRangeOptions.map(option => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>

      {/* Refresh Button */}
      <button
        onClick={loadData}
        disabled={isLoading}
        className={cn(
          "flex items-center space-x-2 px-4 py-2 rounded-lg font-medium transition-colors",
          isLoading
            ? "bg-gray-200 text-gray-400 cursor-not-allowed"
            : "bg-primary-600 text-white hover:bg-primary-700"
        )}
      >
        <RefreshCw className={cn("w-4 h-4", isLoading && "animate-spin")} />
        <span>{isLoading ? 'Loading...' : 'Refresh'}</span>
      </button>

      {/* Export Data */}
      <button
        onClick={handleExportData}
        disabled={!analyzedData}
        className="p-2 bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors disabled:opacity-50"
        title="Export data"
      >
        <Download className="w-5 h-5 text-gray-600" />
      </button>

      {/* Fullscreen */}
      <button
        onClick={toggleFullscreen}
        className="p-2 bg-gray-50 hover:bg-gray-100 rounded-lg transition-colors"
        title="Toggle fullscreen"
      >
        <Maximize2 className="w-5 h-5 text-gray-600" />
      </button>
    </>
  );

  return (
    <PageLayout>
      {/* Header */}
      <PageHeader
        title="Traffic Monitor"
        subtitle="API performance and usage metrics"
        icon={Activity}
        lastUpdate={formatLastUpdate()}
        dataCount={`${analyzedData?.totalRequests || 0} requests`}
        actions={headerActions}
        tabs={tabs}
        activeTab={activeTab}
        onTabChange={(tab) => setActiveTab(tab as any)}
      />

      {/* Error Display */}
      {error && (
        <Card className="bg-red-50 border-red-200">
          <div className="flex items-center space-x-2">
            <AlertCircle className="w-5 h-5 text-red-600" />
            <span className="text-red-700">{error}</span>
          </div>
        </Card>
      )}

      {/* Tab Content */}
      {activeTab === 'overview' && (
        <PageSection>
          <TrafficStatsCards analyzedData={analyzedData} isLoading={isLoading} timeRange={timeRange} />
          <TrafficCharts analyzedData={analyzedData} />
        </PageSection>
      )}

      {activeTab === 'realtime' && (
        <PageSection>
          <TrafficRealtimeTable metrics={rawMetrics} />
        </PageSection>
      )}

      {activeTab === 'analysis' && (
        <PageSection>
          <TrafficEndpointAnalysis
            analyzedData={analyzedData}
            timeRange={timeRange}
          />
        </PageSection>
      )}

      {activeTab === 'slow' && (
        <PageSection>
          <TrafficSlowQueries
            slowQueries={analyzedData?.slowQueries || []}
            onRefresh={loadData}
            isLoading={isLoading}
          />
        </PageSection>
      )}
    </PageLayout>
  );
};