import React, { useEffect, useState } from 'react';
import {
  Activity,
  Server,
  AlertTriangle,
  CheckCircle,
  XCircle,
  RefreshCw,
  TrendingUp,
  Cpu,
  HardDrive,
  Zap,
  AlertCircle,
  Eye,
} from 'lucide-react';
import { useProviderMonitoringStore, getFilteredProviders } from '../../stores/providerMonitoringStore';
import { providerMonitoringApi } from '../../services/providerMonitoringApi';
import { useNavigation } from '../../contexts/NavigationContext';
import {
  PageLayout,
  PageHeader,
  Card,
  PageSection,
  StatusBadge,
  StatCard,
  InfoItem
} from '../common';
import { cn } from '../../utils/helpers';
import type { Provider, ProviderAlert } from '../../types/providerMonitoring';

// Alert component
const AlertCard: React.FC<{ alert: ProviderAlert; providerId: string }> = ({ alert, providerId }) => {
  const iconMap = {
    critical: XCircle,
    warning: AlertTriangle,
    info: AlertCircle,
  };

  const Icon = iconMap[alert.severity];

  return (
    <div className={cn(
      "flex items-start space-x-3 p-3 rounded-lg",
      alert.severity === 'critical' ? "bg-red-50 border border-red-200" :
      alert.severity === 'warning' ? "bg-yellow-50 border border-yellow-200" :
      "bg-blue-50 border border-blue-200"
    )}>
      <Icon className={cn(
        "w-5 h-5 mt-0.5",
        alert.severity === 'critical' ? "text-red-500" :
        alert.severity === 'warning' ? "text-yellow-600" :
        "text-blue-500"
      )} />
      <div className="flex-1">
        <p className="text-sm font-medium text-gray-900">{providerId}</p>
        <p className="text-sm text-gray-600 mt-1">{alert.message}</p>
      </div>
    </div>
  );
};

// Provider card component
const ProviderCard: React.FC<{
  provider: Provider;
  onViewDetails: (providerId: string) => void
}> = ({ provider, onViewDetails }) => {
  const healthColor = providerMonitoringApi.getHealthScoreColor(provider.health_score);

  return (
    <Card className="hover:shadow-lg transition-shadow">
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center space-x-3">
          <div className={cn(
            "w-12 h-12 rounded-lg flex items-center justify-center",
            provider.status === 'active' ? "bg-green-50 text-green-600" :
            provider.status === 'inactive' ? "bg-yellow-50 text-yellow-600" :
            provider.status === 'offline' ? "bg-red-50 text-red-600" :
            "bg-orange-50 text-orange-600"
          )}>
            <Cpu className="w-6 h-6" />
          </div>
          <div>
            <h3 className="font-bold text-gray-900">{provider.provider_name}</h3>
            <p className="text-sm text-gray-500">{provider.provider_id}</p>
            {provider.description && (
              <p className="text-xs text-gray-400 mt-1">{provider.description}</p>
            )}
          </div>
        </div>
        <StatusBadge status={provider.status as any} size="sm" />
      </div>

      {/* Health Score */}
      <div className="mb-4">
        <div className="flex items-center justify-between mb-1">
          <span className="text-sm font-medium text-gray-700">Health Score</span>
          <span className={cn(
            "text-sm font-bold",
            healthColor === 'green' ? "text-green-600" :
            healthColor === 'yellow' ? "text-yellow-600" :
            healthColor === 'orange' ? "text-orange-600" :
            "text-red-600"
          )}>
            {provider.health_score.toFixed(0)}%
          </span>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-2">
          <div
            className={cn(
              "h-2 rounded-full transition-all",
              healthColor === 'green' ? "bg-green-500" :
              healthColor === 'yellow' ? "bg-yellow-500" :
              healthColor === 'orange' ? "bg-orange-500" :
              "bg-red-500"
            )}
            style={{ width: `${provider.health_score}%` }}
          />
        </div>
      </div>

      {/* Metrics - Show cumulative totals prominently */}
      <div className="space-y-3">
        <div className="bg-blue-50 p-3 rounded-lg">
          <div className="flex items-center justify-between mb-1">
            <span className="text-sm font-semibold text-blue-900">Total Requests Processed</span>
            <TrendingUp className="w-4 h-4 text-blue-600" />
          </div>
          <p className="text-2xl font-bold text-blue-700">
            {provider.metrics.cumulative_total_requests.toLocaleString()}
          </p>
        </div>

        <div className="bg-indigo-50 p-3 rounded-lg">
          <div className="flex items-center justify-between mb-1">
            <span className="text-sm font-semibold text-indigo-900">All-Time Avg Latency</span>
            <Zap className="w-4 h-4 text-indigo-600" />
          </div>
          <p className="text-xl font-bold text-indigo-700">
            {provider.metrics.all_time_avg_latency.toFixed(1)} ms
          </p>
        </div>

        <InfoItem
          label="Containers"
          value={`${provider.active_containers} / ${provider.container_count}`}
          icon={Server}
        />
        <InfoItem
          label="Success Rate"
          value={`${(provider.metrics.success_rate * 100).toFixed(1)}%`}
          icon={CheckCircle}
        />
        <InfoItem
          label="Requests/s"
          value={provider.metrics.requests_per_second.toFixed(1)}
          icon={TrendingUp}
        />
      </div>

      {/* Resources */}
      <div className="mt-4 pt-4 border-t border-gray-100">
        <div className="grid grid-cols-2 gap-3">
          <div className="text-center">
            <Cpu className="w-4 h-4 mx-auto text-gray-400 mb-1" />
            <p className="text-xs text-gray-500">CPU</p>
            <p className="text-sm font-semibold">{provider.resources.avg_cpu_percent.toFixed(1)}%</p>
          </div>
          <div className="text-center">
            <HardDrive className="w-4 h-4 mx-auto text-gray-400 mb-1" />
            <p className="text-xs text-gray-500">Memory</p>
            <p className="text-sm font-semibold">
              {providerMonitoringApi.formatBytes(provider.resources.total_memory_mb * 1024 * 1024)}
            </p>
          </div>
        </div>
      </div>

      {/* Alerts */}
      {provider.alerts.length > 0 && (
        <div className="mt-4 pt-4 border-t border-gray-100">
          <div className="flex items-center space-x-2 text-sm">
            <AlertTriangle className="w-4 h-4 text-yellow-500" />
            <span className="text-gray-600">{provider.alerts.length} active alert(s)</span>
          </div>
        </div>
      )}

      {/* Actions */}
      <div className="mt-4 pt-4 border-t border-gray-100">
        <button
          onClick={() => onViewDetails(provider.provider_id)}
          className="w-full flex items-center justify-center space-x-2 px-4 py-2 bg-primary-50 text-primary-600 rounded-lg hover:bg-primary-100 transition-colors"
        >
          <Eye className="w-4 h-4" />
          <span>View Details</span>
        </button>
      </div>
    </Card>
  );
};

export const ProviderMonitoringDashboard: React.FC = () => {
  const { navigateTo } = useNavigation();
  const {
    providers,
    summary,
    loading,
    errors,
    providerFilters,
    loadDashboard,
    loadHealthOverview,
    loadRealtimeStats,
    selectProvider,
    setProviderFilters,
    startAutoRefresh,
    stopAutoRefresh,
  } = useProviderMonitoringStore();

  const [autoRefresh, setAutoRefresh] = useState(false);
  const [refreshInterval, setRefreshInterval] = useState(10000); // 10 seconds

  useEffect(() => {
    // Load initial data
    loadDashboard();
    loadHealthOverview();
    loadRealtimeStats();

    // Cleanup
    return () => {
      stopAutoRefresh();
    };
  }, []);

  useEffect(() => {
    if (autoRefresh) {
      startAutoRefresh(refreshInterval);
    } else {
      stopAutoRefresh();
    }
  }, [autoRefresh, refreshInterval]);

  const handleRefresh = async () => {
    await Promise.all([
      loadDashboard(),
      loadHealthOverview(),
      loadRealtimeStats(),
    ]);
  };

  const handleViewDetails = (providerId: string) => {
    selectProvider(providerId);
    // Navigate to detail view
    navigateTo('provider-details');
  };

  const filteredProviders = getFilteredProviders(providers, providerFilters);

  // Get all critical alerts
  const criticalAlerts = providers.flatMap(p =>
    p.alerts.filter(a => a.severity === 'critical').map(a => ({ ...a, providerId: p.provider_id }))
  );

  const warningAlerts = providers.flatMap(p =>
    p.alerts.filter(a => a.severity === 'warning').map(a => ({ ...a, providerId: p.provider_id }))
  );

  return (
    <PageLayout>
      <PageHeader
        title="Provider Monitoring"
        subtitle="Monitor and manage distributed provider services"
        icon={Activity}
        iconGradient="from-purple-500 to-indigo-600"
        lastUpdate={summary ? new Date(summary.generated_at || '').toLocaleString() : undefined}
        dataCount={`${providers.length} providers`}
        actions={
          <div className="flex items-center space-x-4">
            {/* Auto-refresh toggle */}
            <div className="flex items-center space-x-2">
              <label className="text-sm text-gray-600">Auto-refresh</label>
              <input
                type="checkbox"
                checked={autoRefresh}
                onChange={(e) => setAutoRefresh(e.target.checked)}
                className="rounded text-primary-600 focus:ring-primary-500"
              />
            </div>

            {/* Manual refresh button */}
            <button
              onClick={handleRefresh}
              disabled={loading.dashboard}
              className="flex items-center space-x-2 px-4 py-2 bg-white border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 disabled:opacity-50 transition-colors"
            >
              <RefreshCw className={cn("w-4 h-4", loading.dashboard && "animate-spin")} />
              <span>Refresh</span>
            </button>
          </div>
        }
      />

      {/* Error display */}
      {errors.dashboard && (
        <Card className="bg-red-50 border-red-200">
          <div className="flex items-center space-x-3">
            <AlertCircle className="w-5 h-5 text-red-500" />
            <p className="text-red-700">{errors.dashboard}</p>
          </div>
        </Card>
      )}

      {/* Summary Statistics */}
      {summary && (
        <>
          {/* Key Metrics Row */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
            <Card className="bg-gradient-to-br from-blue-50 to-blue-100 border-blue-200">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-blue-700">Total Requests Processed</p>
                  <p className="text-3xl font-bold text-blue-900 mt-2">
                    {providers.reduce((sum, p) => sum + p.metrics.cumulative_total_requests, 0).toLocaleString()}
                  </p>
                </div>
                <TrendingUp className="w-10 h-10 text-blue-500" />
              </div>
            </Card>

            <Card className="bg-gradient-to-br from-indigo-50 to-indigo-100 border-indigo-200">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-indigo-700">System Avg Latency</p>
                  <p className="text-3xl font-bold text-indigo-900 mt-2">
                    {providers.length > 0
                      ? (providers.reduce((sum, p) => sum + p.metrics.all_time_avg_latency, 0) / providers.length).toFixed(1)
                      : '0'} ms
                  </p>
                </div>
                <Zap className="w-10 h-10 text-indigo-500" />
              </div>
            </Card>

            <Card className="bg-gradient-to-br from-green-50 to-green-100 border-green-200">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-green-700">Overall Success Rate</p>
                  <p className="text-3xl font-bold text-green-900 mt-2">
                    {(summary.avg_success_rate * 100).toFixed(1)}%
                  </p>
                </div>
                <CheckCircle className="w-10 h-10 text-green-500" />
              </div>
            </Card>
          </div>

          {/* Status Statistics */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6">
            <StatCard
              title="Total Providers"
              value={summary.total_providers}
              icon={Server}
              iconColor="text-purple-600"
              iconBgColor="bg-purple-50"
            />
            <StatCard
              title="Active Providers"
              value={summary.active_providers}
              icon={CheckCircle}
              iconColor="text-green-600"
              iconBgColor="bg-green-50"
            />
            <StatCard
              title="Total Containers"
              value={summary.total_containers}
              icon={Server}
              iconColor="text-blue-600"
              iconBgColor="bg-blue-50"
            />
            <StatCard
              title="Requests/24h"
              value={summary.total_requests_24h.toLocaleString()}
              icon={TrendingUp}
              iconColor="text-indigo-600"
              iconBgColor="bg-indigo-50"
            />
            <StatCard
              title="System Health"
              value={summary.system_health}
              icon={Activity}
              iconColor={
                summary.system_health === 'healthy' ? "text-green-600" :
                summary.system_health === 'degraded' ? "text-yellow-600" :
                "text-red-600"
              }
              iconBgColor={
                summary.system_health === 'healthy' ? "bg-green-50" :
                summary.system_health === 'degraded' ? "bg-yellow-50" :
                "bg-red-50"
              }
            />
          </div>
        </>
      )}

      {/* Active Alerts Section */}
      {(criticalAlerts.length > 0 || warningAlerts.length > 0) && (
        <PageSection
          title="Active Alerts"
          icon={AlertTriangle}
        >
          <div className="space-y-3">
            {criticalAlerts.map((alert, index) => (
              <AlertCard key={`critical-${index}`} alert={alert} providerId={alert.providerId} />
            ))}
            {warningAlerts.slice(0, 3).map((alert, index) => (
              <AlertCard key={`warning-${index}`} alert={alert} providerId={alert.providerId} />
            ))}
            {warningAlerts.length > 3 && (
              <p className="text-sm text-gray-500">
                And {warningAlerts.length - 3} more warning(s)...
              </p>
            )}
          </div>
        </PageSection>
      )}

      {/* Providers Grid */}
      <PageSection
        title="Provider Services"
        icon={Cpu}
      >
        {loading.dashboard ? (
          <div className="flex items-center justify-center py-12">
            <RefreshCw className="w-8 h-8 text-gray-400 animate-spin" />
          </div>
        ) : filteredProviders.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredProviders.map((provider) => (
              <ProviderCard
                key={provider.provider_id}
                provider={provider}
                onViewDetails={handleViewDetails}
              />
            ))}
          </div>
        ) : (
          <div className="text-center py-12">
            <Server className="w-12 h-12 text-gray-400 mx-auto mb-4" />
            <p className="text-gray-500">No provider services found</p>
          </div>
        )}
      </PageSection>
    </PageLayout>
  );
};