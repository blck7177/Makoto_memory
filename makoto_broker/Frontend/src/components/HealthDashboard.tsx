import React, { useState, useEffect, useCallback } from 'react';
import { 
  Activity, 
  Database, 
  Server, 
  Clock, 
  CheckCircle, 
  XCircle, 
  AlertCircle,
  TrendingUp,
  TrendingDown,
  Minus,
  RefreshCw,
  Wifi,
  WifiOff
} from 'lucide-react';
import { cn, formatDateTime, formatTimeAgo, formatDateTimeLocal, formatTimeAgoLocal, formatResponseTime, getStatusColor, getTimezoneInfo } from '../utils/helpers';
import { containerApi } from '../services/api';
import { useContainerStore } from '../stores/containerStore';
import { ConnectionStatusBanner } from './ConnectionStatusBanner';

// Import types from our API types
import type { DatabaseHealthData, ServiceHealthDetail } from '../types';

interface MetricCardProps {
  title: string;
  value: string | number;
  icon: React.ComponentType<any>;
  status: 'healthy' | 'unhealthy' | 'warning';
  trend?: 'up' | 'down' | 'stable';
  subtitle?: string;
}

const MetricCard: React.FC<MetricCardProps> = ({ 
  title, 
  value, 
  icon: Icon, 
  status, 
  trend, 
  subtitle 
}) => {
  const statusColors = {
    healthy: 'text-success-600 bg-success-50 border-success-200',
    unhealthy: 'text-error-600 bg-error-50 border-error-200',
    warning: 'text-warning-600 bg-warning-50 border-warning-200',
  };

  const trendIcons = {
    up: TrendingUp,
    down: TrendingDown,
    stable: Minus,
  };

  const TrendIcon = trend ? trendIcons[trend] : null;

  return (
    <div className="bg-white rounded-xl shadow-soft border border-gray-200 p-6">
      <div className="flex items-center justify-between mb-4">
        <div className={cn(
          "w-10 h-10 rounded-lg flex items-center justify-center",
          statusColors[status]
        )}>
          <Icon className="w-5 h-5" />
        </div>
        {TrendIcon && (
          <div className="flex items-center space-x-1">
            <TrendIcon className="w-4 h-4 text-gray-400" />
          </div>
        )}
      </div>
      <div className="space-y-1">
        <p className="text-2xl font-bold text-gray-900">{value}</p>
        <p className="text-sm font-medium text-gray-600">{title}</p>
        {subtitle && (
          <p className="text-xs text-gray-500">{subtitle}</p>
        )}
      </div>
    </div>
  );
};

interface ServiceCardProps {
  service: ServiceHealthDetail;
  displayName: string;
  icon: React.ComponentType<any>;
}

const ServiceCard: React.FC<ServiceCardProps> = ({ service, displayName, icon: Icon }) => {
  const status = service.healthy ? 'healthy' : 'unhealthy';
  const statusIcon = service.healthy ? CheckCircle : XCircle;
  const StatusIcon = statusIcon;

  return (
    <div className="bg-white rounded-xl shadow-soft border border-gray-200 p-6">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center space-x-3">
          <div className={cn(
            "w-10 h-10 rounded-lg flex items-center justify-center",
            service.healthy ? "bg-success-50 text-success-600" : "bg-error-50 text-error-600"
          )}>
            <Icon className="w-5 h-5" />
          </div>
          <div>
            <h3 className="font-semibold text-gray-900">{displayName}</h3>
            <p className="text-sm text-gray-500">{service.service}</p>
          </div>
        </div>
        <StatusIcon className={cn(
          "w-6 h-6",
          service.healthy ? "text-success-500" : "text-error-500"
        )} />
      </div>
      
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-sm text-gray-500">Response Time</span>
          <span className={cn(
            "text-sm font-medium",
            service.response_time < 0.1 ? "text-success-600" : 
            service.response_time < 0.5 ? "text-warning-600" : "text-error-600"
          )}>
            {formatResponseTime(service.response_time * 1000)}
          </span>
        </div>
        
        {service.error && (
          <div className="mt-3 p-3 bg-error-50 border border-error-200 rounded-lg">
            <p className="text-sm text-error-700">{service.error}</p>
          </div>
        )}
      </div>
    </div>
  );
};

export const HealthDashboard: React.FC = () => {
  const [healthData, setHealthData] = useState<DatabaseHealthData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState(new Date().toISOString());
  
  const { activeContainerId } = useContainerStore();

  const fetchHealthData = useCallback(async () => {
    if (!activeContainerId) {
      setError('No active container selected');
      return;
    }

    setLoading(true);
    setError(null);
    
    try {
      console.log('[HealthDashboard] Fetching health data for container ID:', activeContainerId);
      
      const data = await containerApi.checkDatabaseHealth(activeContainerId);
      console.log('[HealthDashboard] Received health data:', data);
      
      setHealthData(data);
      setLastUpdated(new Date().toISOString());
    } catch (error) {
      console.error('[HealthDashboard] Failed to fetch health data:', error);
      setError(error instanceof Error ? error.message : 'Failed to fetch health data');
    } finally {
      setLoading(false);
    }
  }, [activeContainerId]);

  useEffect(() => {
    fetchHealthData();
    const interval = setInterval(fetchHealthData, 30000); // Refresh every 30 seconds
    return () => clearInterval(interval);
  }, [fetchHealthData]);

  // Show loading state
  if (loading && !healthData) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="flex items-center space-x-2">
          <RefreshCw className="w-5 h-5 animate-spin text-primary-600" />
          <span className="text-gray-600">Loading health data...</span>
        </div>
      </div>
    );
  }

  // Show error state
  if (error && !healthData) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <XCircle className="w-12 h-12 text-error-500 mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-gray-900 mb-2">Connection Failed</h3>
          <p className="text-gray-600 mb-4">{error}</p>
          <button
            onClick={fetchHealthData}
            className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
          >
            Retry Connection
          </button>
        </div>
      </div>
    );
  }

  // Show empty state
  if (!healthData) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-gray-900 mb-2">No Data Available</h3>
          <p className="text-gray-600">Unable to load health data</p>
        </div>
      </div>
    );
  }

  const services = healthData.services ? Object.values(healthData.services) : [];
  const healthyServices = services.filter(s => s.healthy).length;
  const unhealthyServices = services.filter(s => !s.healthy).length;
  const avgResponseTime = services.length > 0 ? services.reduce((acc, s) => acc + s.response_time, 0) / services.length : 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">System Health Monitor</h2>
          <div className="flex items-center space-x-4">
            <p className="text-gray-600">Real-time monitoring of Memory Management Container services</p>
            <span className="text-xs text-gray-500 bg-gray-100 px-2 py-1 rounded-full">
              {getTimezoneInfo().name} ({getTimezoneInfo().abbreviation})
            </span>
          </div>
        </div>
        <button
          onClick={fetchHealthData}
          disabled={loading}
          className="flex items-center space-x-2 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50 transition-colors"
        >
          <RefreshCw className={cn("w-4 h-4", loading && "animate-spin")} />
          <span>Refresh</span>
        </button>
      </div>

      {/* Active Container Info */}
      <ConnectionStatusBanner
        containerId={activeContainerId}
        titlePrefix="Monitoring:"
        subtitlePrefix="Container ID:"
        connectionStatus={
          healthData?.overall_healthy ? 'live' : 'disconnected'
        }
        padding="p-4"
        iconSize="small"
      />

      {/* Overall Status */}
      <div className="bg-white rounded-xl shadow-soft border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900">Overall System Status</h3>
          <div className="flex items-center space-x-2">
            {healthData.overall_healthy ? (
              <Wifi className="w-5 h-5 text-success-500" />
            ) : (
              <WifiOff className="w-5 h-5 text-error-500" />
            )}
            <span className={cn(
              "text-sm font-medium",
              healthData.overall_healthy ? "text-success-600" : "text-error-600"
            )}>
              {healthData.overall_healthy ? 'All Systems Operational' : 'System Issues Detected'}
            </span>
          </div>
        </div>
        
        <div className="flex items-center justify-between text-sm text-gray-500">
          <span>Last updated: {formatTimeAgoLocal(lastUpdated)}</span>
          <span>Next check: {formatDateTimeLocal(new Date(Date.now() + 30000))}</span>
        </div>
        <div className="mt-2 text-xs text-gray-400">
          * All times displayed in your local timezone ({getTimezoneInfo().abbreviation})
        </div>
      </div>

      {/* Metrics Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <MetricCard
          title="Total Services"
          value={services.length}
          icon={Server}
          status="healthy"
          trend="stable"
        />
        <MetricCard
          title="Healthy Services"
          value={healthyServices}
          icon={CheckCircle}
          status="healthy"
          trend="stable"
        />
        <MetricCard
          title="Service Issues"
          value={unhealthyServices}
          icon={AlertCircle}
          status={unhealthyServices > 0 ? "unhealthy" : "healthy"}
          trend="stable"
        />
        <MetricCard
          title="Avg Response Time"
          value={formatResponseTime(avgResponseTime * 1000)}
          icon={Clock}
          status={avgResponseTime < 0.1 ? "healthy" : avgResponseTime < 0.5 ? "warning" : "unhealthy"}
          trend="stable"
        />
      </div>

      {/* Services Grid */}
      {healthData.services && (
        <div>
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Service Details</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {healthData.services.qdrant && (
              <ServiceCard
                service={healthData.services.qdrant}
                displayName="Qdrant Vector Database"
                icon={Database}
              />
            )}
            {healthData.services.postgres_vector && (
              <ServiceCard
                service={healthData.services.postgres_vector}
                displayName="PostgreSQL Vector"
                icon={Database}
              />
            )}
            {healthData.services.postgres_conversation && (
              <ServiceCard
                service={healthData.services.postgres_conversation}
                displayName="PostgreSQL Conversation"
                icon={Database}
              />
            )}
            {healthData.services.redis && (
              <ServiceCard
                service={healthData.services.redis}
                displayName="Redis Cache"
                icon={Activity}
              />
            )}
          </div>
        </div>
      )}
    </div>
  );
}; 