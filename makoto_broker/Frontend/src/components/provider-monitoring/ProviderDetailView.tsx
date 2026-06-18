import React, { useEffect, useState } from 'react';
import {
  ArrowLeft,
  Server,
  Activity,
  Clock,
  AlertTriangle,
  CheckCircle,
  XCircle,
  TrendingUp,
  TrendingDown,
  Minus,
  Cpu,
  HardDrive,
  Zap,
  BarChart3,
  RefreshCw,
} from 'lucide-react';
import { useProviderMonitoringStore } from '../../stores/providerMonitoringStore';
import { providerMonitoringApi } from '../../services/providerMonitoringApi';
import { useNavigation } from '../../contexts/NavigationContext';
import {
  PageLayout,
  PageHeader,
  Card,
  PageSection,
  StatusBadge,
  InfoItem,
} from '../common';
import { cn } from '../../utils/helpers';
import type { ProviderContainer } from '../../types/providerMonitoring';

// Container detail card
const ContainerCard: React.FC<{ container: ProviderContainer }> = ({ container }) => {
  const getStatusIcon = () => {
    switch (container.status) {
      case 'idle':
        return <Minus className="w-5 h-5 text-gray-400" />;
      case 'working':
        return <Activity className="w-5 h-5 text-blue-500" />;
      case 'overloaded':
        return <AlertTriangle className="w-5 h-5 text-orange-500" />;
      case 'error':
        return <XCircle className="w-5 h-5 text-red-500" />;
      case 'offline':
        return <XCircle className="w-5 h-5 text-gray-500" />;
      default:
        return <CheckCircle className="w-5 h-5 text-green-500" />;
    }
  };

  const capacityColor =
    container.capacity > 0.8 ? 'red' :
    container.capacity > 0.6 ? 'orange' :
    container.capacity > 0.4 ? 'yellow' :
    'green';

  return (
    <Card className="hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center space-x-3">
          <div className={cn(
            "w-10 h-10 rounded-lg flex items-center justify-center",
            container.status === 'working' ? "bg-blue-50" :
            container.status === 'idle' ? "bg-gray-50" :
            container.status === 'overloaded' ? "bg-orange-50" :
            container.status === 'error' ? "bg-red-50" :
            "bg-gray-50"
          )}>
            <Server className="w-5 h-5" />
          </div>
          <div>
            <h4 className="font-semibold text-gray-900">{container.container_name}</h4>
            <p className="text-xs text-gray-500">
              {container.container_type} • {container.model_name || 'N/A'}
            </p>
          </div>
        </div>
        {getStatusIcon()}
      </div>

      {/* Performance metrics */}
      <div className="grid grid-cols-2 gap-3 mb-4">
        <div className="bg-gray-50 rounded-lg p-2">
          <p className="text-xs text-gray-500 mb-1">Total Requests</p>
          <p className="text-sm font-semibold text-blue-600">
            {container.metrics.request_count.toLocaleString()}
          </p>
        </div>
        <div className="bg-gray-50 rounded-lg p-2">
          <p className="text-xs text-gray-500 mb-1">Total Errors</p>
          <p className="text-sm font-semibold text-red-600">
            {container.metrics.error_count.toLocaleString()}
          </p>
        </div>
        <div className="bg-gray-50 rounded-lg p-2">
          <p className="text-xs text-gray-500 mb-1">Success Rate</p>
          <p className="text-sm font-semibold">
            {(container.metrics.success_rate * 100).toFixed(1)}%
          </p>
        </div>
        <div className="bg-gray-50 rounded-lg p-2">
          <p className="text-xs text-gray-500 mb-1">Avg Latency</p>
          <p className="text-sm font-semibold">
            {container.metrics.avg_latency.toFixed(0)} ms
          </p>
        </div>
      </div>

      {/* Resource usage */}
      <div className="space-y-3">
        <div>
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs text-gray-500 flex items-center">
              <Cpu className="w-3 h-3 mr-1" /> CPU
            </span>
            <span className="text-xs font-medium">{container.resources.cpu_percent.toFixed(1)}%</span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-1.5">
            <div
              className={cn(
                "h-1.5 rounded-full",
                container.resources.cpu_percent > 80 ? "bg-red-500" :
                container.resources.cpu_percent > 60 ? "bg-yellow-500" :
                "bg-green-500"
              )}
              style={{ width: `${container.resources.cpu_percent}%` }}
            />
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs text-gray-500 flex items-center">
              <HardDrive className="w-3 h-3 mr-1" /> Memory
            </span>
            <span className="text-xs font-medium">
              {providerMonitoringApi.formatBytes(container.resources.memory_mb * 1024 * 1024)}
            </span>
          </div>
        </div>

        {container.resources.gpu_percent !== null && (
          <div>
            <div className="flex items-center justify-between mb-1">
              <span className="text-xs text-gray-500">GPU</span>
              <span className="text-xs font-medium">{container.resources.gpu_percent.toFixed(1)}%</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-1.5">
              <div
                className={cn(
                  "h-1.5 rounded-full",
                  container.resources.gpu_percent > 80 ? "bg-red-500" :
                  container.resources.gpu_percent > 60 ? "bg-yellow-500" :
                  "bg-green-500"
                )}
                style={{ width: `${container.resources.gpu_percent}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {/* Queue and capacity */}
      <div className="mt-4 pt-4 border-t border-gray-100">
        <div className="grid grid-cols-3 gap-2 text-center">
          <div>
            <p className="text-xs text-gray-500">Queue</p>
            <p className="text-sm font-semibold">{container.queue_size}</p>
          </div>
          <div>
            <p className="text-xs text-gray-500">Active</p>
            <p className="text-sm font-semibold">{container.active_requests}</p>
          </div>
          <div>
            <p className="text-xs text-gray-500">Capacity</p>
            <p className={cn(
              "text-sm font-semibold",
              capacityColor === 'green' ? "text-green-600" :
              capacityColor === 'yellow' ? "text-yellow-600" :
              capacityColor === 'orange' ? "text-orange-600" :
              "text-red-600"
            )}>
              {(container.capacity * 100).toFixed(0)}%
            </p>
          </div>
        </div>
      </div>
    </Card>
  );
};

export const ProviderDetailView: React.FC = () => {
  const { navigateTo } = useNavigation();
  const {
    selectedProviderId,
    selectedProviderDetails,
    loading,
    errors,
    loadProviderDetails,
    selectProvider,
    loadTimeSeriesMetrics,
  } = useProviderMonitoringStore();

  const [selectedMetric, setSelectedMetric] = useState<'requests' | 'errors' | 'latency' | 'cpu' | 'memory'>('requests');
  const [timeRange, setTimeRange] = useState<'1h' | '6h' | '24h' | '7d'>('1h');

  useEffect(() => {
    if (selectedProviderId) {
      loadProviderDetails(selectedProviderId);
      // Load time series data
      loadTimeSeriesMetrics({
        provider_id: selectedProviderId,
        metric_name: selectedMetric,
        time_range: timeRange,
      });
    }
  }, [selectedProviderId, selectedMetric, timeRange]);

  const handleBack = () => {
    selectProvider(null);
    navigateTo('provider-dashboard');
  };

  const handleRefresh = async () => {
    if (selectedProviderId) {
      await loadProviderDetails(selectedProviderId);
    }
  };

  if (!selectedProviderId || !selectedProviderDetails) {
    return (
      <PageLayout>
        <div className="flex items-center justify-center h-64">
          <div className="text-center">
            <Server className="w-12 h-12 text-gray-400 mx-auto mb-4" />
            <p className="text-gray-500">No provider selected</p>
            <button
              onClick={handleBack}
              className="mt-4 px-4 py-2 text-primary-600 hover:bg-primary-50 rounded-lg transition-colors"
            >
              Back to Dashboard
            </button>
          </div>
        </div>
      </PageLayout>
    );
  }

  const { provider } = selectedProviderDetails;
  const healthColor = providerMonitoringApi.getHealthScoreColor(provider.health_score);
  const trendIcon = selectedProviderDetails.performance_trend === 'improving' ? TrendingUp :
                     selectedProviderDetails.performance_trend === 'degrading' ? TrendingDown : Minus;

  return (
    <PageLayout>
      <PageHeader
        title={provider.provider_name}
        subtitle={`Provider ID: ${provider.provider_id}`}
        icon={Server}
        iconGradient="from-purple-500 to-indigo-600"
        lastUpdate={new Date(provider.last_seen).toLocaleString()}
        actions={
          <div className="flex items-center space-x-3">
            <button
              onClick={handleBack}
              className="flex items-center space-x-2 px-4 py-2 text-gray-600 hover:text-gray-900 transition-colors"
            >
              <ArrowLeft className="w-4 h-4" />
              <span>Back</span>
            </button>
            <button
              onClick={handleRefresh}
              disabled={loading.providerDetails}
              className="flex items-center space-x-2 px-4 py-2 bg-white border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 disabled:opacity-50 transition-colors"
            >
              <RefreshCw className={cn("w-4 h-4", loading.providerDetails && "animate-spin")} />
              <span>Refresh</span>
            </button>
          </div>
        }
      />

      {/* Error display */}
      {errors.providerDetails && (
        <Card className="bg-red-50 border-red-200">
          <p className="text-red-700">{errors.providerDetails}</p>
        </Card>
      )}

      {/* Provider Overview */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main Info Card */}
        <Card className="lg:col-span-2">
          <h3 className="font-semibold text-gray-900 mb-4">Provider Information</h3>

          <div className="grid grid-cols-2 gap-4">
            <InfoItem label="Status" value={
              <StatusBadge status={provider.status as any} size="sm" />
            } />
            <InfoItem label="Connection" value={
              `${provider.internal_ip}:${provider.port}`
            } />
            <InfoItem label="Health Score" value={
              <div className="flex items-center space-x-2">
                <span className={cn(
                  "font-semibold",
                  healthColor === 'green' ? "text-green-600" :
                  healthColor === 'yellow' ? "text-yellow-600" :
                  healthColor === 'orange' ? "text-orange-600" :
                  "text-red-600"
                )}>
                  {provider.health_score.toFixed(0)}%
                </span>
                <div className="w-24 bg-gray-200 rounded-full h-2">
                  <div
                    className={cn(
                      "h-2 rounded-full",
                      healthColor === 'green' ? "bg-green-500" :
                      healthColor === 'yellow' ? "bg-yellow-500" :
                      healthColor === 'orange' ? "bg-orange-500" :
                      "bg-red-500"
                    )}
                    style={{ width: `${provider.health_score}%` }}
                  />
                </div>
              </div>
            } />
            <InfoItem label="Performance Trend" value={
              <div className="flex items-center space-x-1">
                {React.createElement(trendIcon, {
                  className: cn(
                    "w-4 h-4",
                    selectedProviderDetails.performance_trend === 'improving' ? "text-green-500" :
                    selectedProviderDetails.performance_trend === 'degrading' ? "text-red-500" :
                    "text-gray-500"
                  )
                })}
                <span className="capitalize">{selectedProviderDetails.performance_trend}</span>
              </div>
            } />
          </div>

          {/* Capabilities */}
          <div className="mt-6">
            <h4 className="text-sm font-medium text-gray-700 mb-2">Capabilities</h4>
            <div className="flex flex-wrap gap-2">
              {Object.entries(provider.capabilities).map(([key, value]) => {
                if (value === true) {
                  return (
                    <span key={key} className="px-3 py-1 bg-blue-100 text-blue-700 text-xs rounded-full">
                      {key.toUpperCase()}
                    </span>
                  );
                }
                return null;
              })}
            </div>
          </div>

          {/* Models */}
          {provider.models && Object.keys(provider.models).length > 0 && (
            <div className="mt-6">
              <h4 className="text-sm font-medium text-gray-700 mb-2">Available Models</h4>
              <div className="space-y-2">
                {Object.entries(provider.models).map(([type, models]) => {
                  if (models && models.length > 0) {
                    return (
                      <div key={type} className="text-sm">
                        <span className="font-medium text-gray-600">{type.toUpperCase()}:</span>{' '}
                        <span className="text-gray-500">{models.join(', ')}</span>
                      </div>
                    );
                  }
                  return null;
                })}
              </div>
            </div>
          )}
        </Card>

        {/* Metrics Card */}
        <Card>
          <h3 className="font-semibold text-gray-900 mb-4">Performance Metrics</h3>

          <div className="space-y-4">
            <div>
              <p className="text-sm text-gray-500 mb-1">Uptime</p>
              <p className="text-xl font-semibold">
                {selectedProviderDetails.uptime_percentage.toFixed(1)}%
              </p>
            </div>

            <div>
              <p className="text-sm text-gray-500 mb-1">MTTR</p>
              <p className="text-lg font-semibold">
                {selectedProviderDetails.mttr.toFixed(0)} min
              </p>
              <p className="text-xs text-gray-400">Mean Time to Recovery</p>
            </div>

            <div>
              <p className="text-sm text-gray-500 mb-1">MTBF</p>
              <p className="text-lg font-semibold">
                {selectedProviderDetails.mtbf.toFixed(0)} hours
              </p>
              <p className="text-xs text-gray-400">Mean Time Between Failures</p>
            </div>

            <div className="pt-4 border-t border-gray-100">
              <p className="text-sm text-gray-500 mb-1">Total Requests (All-Time)</p>
              <p className="text-2xl font-bold text-blue-600">
                {provider.metrics.cumulative_total_requests.toLocaleString()}
              </p>
              <p className="text-xs text-gray-400 mt-1">
                Recent: {provider.metrics.total_requests.toLocaleString()}
              </p>
            </div>

            <div>
              <p className="text-sm text-gray-500 mb-1">Total Errors (All-Time)</p>
              <p className="text-lg font-semibold text-red-600">
                {provider.metrics.cumulative_total_errors.toLocaleString()}
              </p>
              <p className="text-xs text-gray-400 mt-1">
                Recent: {provider.metrics.total_errors.toLocaleString()}
              </p>
            </div>

            <div className="pt-4 border-t border-gray-100">
              <p className="text-sm text-gray-500 mb-1">Average Latency</p>
              <p className="text-lg font-semibold text-indigo-600">
                {provider.metrics.all_time_avg_latency.toFixed(1)} ms
              </p>
              <p className="text-xs text-gray-400 mt-1">
                Recent: {provider.metrics.avg_latency.toFixed(1)} ms
              </p>
            </div>
          </div>
        </Card>
      </div>

      {/* Containers Section */}
      <PageSection
        title={`Containers (${provider.containers.length})`}
        icon={Server}
      >
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {provider.containers.map((container) => (
            <ContainerCard key={container.container_id} container={container} />
          ))}
          {provider.containers.length === 0 && (
            <div className="col-span-full text-center py-8 text-gray-500">
              No containers found for this provider
            </div>
          )}
        </div>
      </PageSection>

      {/* Recommendations */}
      {selectedProviderDetails.recommendations && selectedProviderDetails.recommendations.length > 0 && (
        <PageSection
          title="Recommendations"
          icon={AlertTriangle}
        >
          <div className="space-y-2">
            {selectedProviderDetails.recommendations.map((rec, index) => (
              <div key={index} className="flex items-start space-x-3 p-3 bg-blue-50 rounded-lg">
                <AlertTriangle className="w-5 h-5 text-blue-500 mt-0.5" />
                <p className="text-sm text-gray-700">{rec}</p>
              </div>
            ))}
          </div>
        </PageSection>
      )}
    </PageLayout>
  );
};