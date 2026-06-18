import React, { useState, useEffect } from 'react';
import {
  Cloud,
  Database,
  HardDrive,
  Image,
  Music,
  RefreshCw,
  Activity,
  Users,
  FileText,
  TrendingUp,
  Server,
  CheckCircle,
  XCircle,
  AlertCircle,
  Package
} from 'lucide-react';
import { cn } from '../utils/helpers';
import { useObjectServiceStore } from '../stores/objectServiceStore';
import { useAdminAuthStore } from '../stores/adminAuthStore';

interface StorageStats {
  summary: {
    total_objects: number;
    total_users: number;
    total_conversations: number;
    total_size_bytes: number;
    total_size_mb: number;
    total_size_gb: number;
  };
  by_type: {
    audio: {
      count: number;
      avg_size_kb: number;
    };
    image: {
      count: number;
      avg_size_kb: number;
    };
  };
  activity: {
    uploads_today: number;
  };
  timestamp: string;
}

interface HealthStatus {
  status: string;
  checks?: {
    database: boolean;
    minio: boolean;
    openai: boolean;
  };
  container_id?: string;
  version?: string;
}

export const ObjectServiceDashboard: React.FC = () => {
  const { activeObjectServiceId, objectServices } = useObjectServiceStore();
  const [stats, setStats] = useState<StorageStats | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastRefresh, setLastRefresh] = useState<Date>(new Date());

  const activeService = objectServices.find(s => s.id === activeObjectServiceId);

  const fetchData = async () => {
    if (!activeObjectServiceId) {
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    
    try {
      const adminStore = useAdminAuthStore.getState();
      const statsAuthHeaders = adminStore.getAuthHeaders('GET', '/admin/object/service/stats');
      const healthAuthHeaders = adminStore.getAuthHeaders('GET', `/admin/object-service/${activeObjectServiceId}/status`);

      const headers: HeadersInit = {
        'Content-Type': 'application/json',
        'X-Object-Service-Target': activeObjectServiceId
      };

      // Fetch statistics
      const apiUrl = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080';
      const statsResponse = await fetch(`${apiUrl}/admin/object/service/stats`, {
        headers: { ...headers, ...statsAuthHeaders }
      });
      if (!statsResponse.ok) throw new Error('Failed to fetch statistics');
      const statsData = await statsResponse.json();
      setStats(statsData);

      // Fetch health status
      const healthResponse = await fetch(`${apiUrl}/admin/object-service/${activeObjectServiceId}/status`, {
        headers: { ...headers, ...healthAuthHeaders }
      });
      if (!healthResponse.ok) throw new Error('Failed to fetch health status');
      const healthData = await healthResponse.json();
      setHealth(healthData);

      setLastRefresh(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30000); // Refresh every 30 seconds
    return () => clearInterval(interval);
  }, [activeObjectServiceId]);

  const getHealthIcon = (status: boolean | undefined) => {
    if (status === undefined) return <AlertCircle className="w-4 h-4 text-gray-400" />;
    return status ? 
      <CheckCircle className="w-4 h-4 text-success-500" /> : 
      <XCircle className="w-4 h-4 text-error-500" />;
  };

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(2)} KB`;
    if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
  };

  // Show message if no active service
  if (!activeObjectServiceId) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <Package className="w-12 h-12 text-warning-500 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No Active Object Service</h3>
          <p className="text-gray-600 mb-4">
            Please select an object service from the Service Selector to view the dashboard.
          </p>
          <a href="#/object-storage/object-selector" className="text-primary-600 hover:text-primary-700 font-medium">
            Go to Service Selector →
          </a>
        </div>
      </div>
    );
  }

  if (loading && !stats) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="bg-white rounded-xl shadow-soft p-6">
          <div className="h-8 bg-gray-200 rounded w-1/3 mb-4"></div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map(i => (
              <div key={i} className="h-24 bg-gray-100 rounded-lg"></div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-error-50 border border-error-200 rounded-xl p-6">
        <div className="flex items-center space-x-3">
          <XCircle className="w-6 h-6 text-error-600" />
          <div>
            <h3 className="font-semibold text-error-900">Error Loading Data</h3>
            <p className="text-error-700">{error}</p>
          </div>
        </div>
        <button
          onClick={fetchData}
          className="mt-4 px-4 py-2 bg-error-600 text-white rounded-lg hover:bg-error-700 transition-colors"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Active Service Info */}
      {activeService && (
        <div className="bg-gradient-to-r from-primary-50 to-primary-100 rounded-lg p-4 border border-primary-200">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-primary-600">Connected to Object Service</p>
              <p className="font-medium text-primary-900">{activeService.name}</p>
            </div>
            <div className="text-right">
              <p className="text-xs text-primary-600">{activeService.url}</p>
              <p className="text-xs text-primary-600">ID: {activeService.id}</p>
            </div>
          </div>
        </div>
      )}

      {/* Header */}
      <div className="bg-white rounded-xl shadow-soft p-6">
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center space-x-3">
            <div className="w-12 h-12 bg-gradient-to-br from-blue-500 to-blue-600 rounded-lg flex items-center justify-center">
              <Cloud className="w-6 h-6 text-white" />
            </div>
            <div>
              <h2 className="text-2xl font-bold text-gray-900">Object Storage Service</h2>
              <p className="text-sm text-gray-500">Audio and image storage with AI descriptions</p>
            </div>
          </div>
          <button
            onClick={fetchData}
            disabled={loading}
            className={cn(
              "p-2 rounded-lg hover:bg-gray-100 transition-colors",
              loading && "opacity-50 cursor-not-allowed"
            )}
          >
            <RefreshCw className={cn("w-5 h-5", loading && "animate-spin")} />
          </button>
        </div>

        {/* Health Status */}
        <div className="flex items-center space-x-6 p-4 bg-gray-50 rounded-lg">
          <div className="flex items-center space-x-2">
            <Server className="w-5 h-5 text-gray-600" />
            <span className="text-sm font-medium text-gray-700">Service Status:</span>
            <span className={cn(
              "px-2 py-1 rounded-full text-xs font-semibold",
              health?.status === 'healthy' ? "bg-success-100 text-success-800" :
              health?.status === 'degraded' ? "bg-warning-100 text-warning-800" :
              "bg-error-100 text-error-800"
            )}>
              {health?.status || 'Unknown'}
            </span>
          </div>
          
          {health?.checks && (
            <div className="flex items-center space-x-4">
              <div className="flex items-center space-x-1">
                {getHealthIcon(health.checks.database)}
                <span className="text-sm text-gray-600">Database</span>
              </div>
              <div className="flex items-center space-x-1">
                {getHealthIcon(health.checks.minio)}
                <span className="text-sm text-gray-600">MinIO</span>
              </div>
              <div className="flex items-center space-x-1">
                {getHealthIcon(health.checks.openai)}
                <span className="text-sm text-gray-600">OpenAI</span>
              </div>
            </div>
          )}
          
          {health?.container_id && (
            <div className="text-sm text-gray-500">
              Container: {health.container_id}
            </div>
          )}
        </div>
      </div>

      {/* Statistics Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {/* Total Objects */}
        <div className="bg-white rounded-xl shadow-soft p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="w-12 h-12 bg-primary-50 rounded-lg flex items-center justify-center">
              <Database className="w-6 h-6 text-primary-600" />
            </div>
            <TrendingUp className="w-5 h-5 text-success-500" />
          </div>
          <h3 className="text-2xl font-bold text-gray-900">
            {stats?.summary?.total_objects?.toLocaleString() || '0'}
          </h3>
          <p className="text-sm text-gray-500 mt-1">Total Objects</p>
          <div className="mt-3 text-xs text-gray-400">
            {stats?.activity?.uploads_today || 0} uploaded today
          </div>
        </div>

        {/* Storage Size */}
        <div className="bg-white rounded-xl shadow-soft p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="w-12 h-12 bg-success-50 rounded-lg flex items-center justify-center">
              <HardDrive className="w-6 h-6 text-success-600" />
            </div>
          </div>
          <h3 className="text-2xl font-bold text-gray-900">
            {stats?.summary?.total_size_gb !== undefined 
              ? Number(stats?.summary?.total_size_gb).toFixed(2) 
              : '0.00'} GB
          </h3>
          <p className="text-sm text-gray-500 mt-1">Total Storage</p>
          <div className="mt-3 text-xs text-gray-400">
            {formatSize(stats?.summary?.total_size_bytes || 0)}
          </div>
        </div>

        {/* Users */}
        <div className="bg-white rounded-xl shadow-soft p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="w-12 h-12 bg-warning-50 rounded-lg flex items-center justify-center">
              <Users className="w-6 h-6 text-warning-600" />
            </div>
          </div>
          <h3 className="text-2xl font-bold text-gray-900">
            {stats?.summary?.total_users || 0}
          </h3>
          <p className="text-sm text-gray-500 mt-1">Active Users</p>
          <div className="mt-3 text-xs text-gray-400">
            {stats?.summary?.total_conversations || 0} conversations
          </div>
        </div>

        {/* Activity */}
        <div className="bg-white rounded-xl shadow-soft p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="w-12 h-12 bg-purple-50 rounded-lg flex items-center justify-center">
              <Activity className="w-6 h-6 text-purple-600" />
            </div>
          </div>
          <h3 className="text-2xl font-bold text-gray-900">
            {stats?.activity?.uploads_today || 0}
          </h3>
          <p className="text-sm text-gray-500 mt-1">Today's Uploads</p>
          <div className="mt-3 text-xs text-gray-400">
            Last refresh: {lastRefresh.toLocaleTimeString()}
          </div>
        </div>
      </div>

      {/* Object Type Breakdown */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Audio Stats */}
        <div className="bg-white rounded-xl shadow-soft p-6">
          <div className="flex items-center space-x-3 mb-4">
            <div className="w-10 h-10 bg-blue-50 rounded-lg flex items-center justify-center">
              <Music className="w-5 h-5 text-blue-600" />
            </div>
            <h3 className="text-lg font-semibold text-gray-900">Audio Files</h3>
          </div>
          <div className="space-y-3">
            <div className="flex justify-between items-center">
              <span className="text-sm text-gray-600">Total Count</span>
              <span className="text-lg font-semibold">{stats?.by_type?.audio?.count || 0}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm text-gray-600">Average Size</span>
              <span className="text-lg font-semibold">
                {stats?.by_type?.audio?.avg_size_kb !== undefined
                  ? Number(stats?.by_type?.audio?.avg_size_kb).toFixed(2) 
                  : '0.00'} KB
              </span>
            </div>
            <div className="pt-3 border-t border-gray-100">
              <div className="flex items-center justify-between">
                <span className="text-xs text-gray-500">Format</span>
                <span className="text-xs font-medium text-gray-700">WAV</span>
              </div>
            </div>
          </div>
        </div>

        {/* Image Stats */}
        <div className="bg-white rounded-xl shadow-soft p-6">
          <div className="flex items-center space-x-3 mb-4">
            <div className="w-10 h-10 bg-green-50 rounded-lg flex items-center justify-center">
              <Image className="w-5 h-5 text-green-600" />
            </div>
            <h3 className="text-lg font-semibold text-gray-900">Image Files</h3>
          </div>
          <div className="space-y-3">
            <div className="flex justify-between items-center">
              <span className="text-sm text-gray-600">Total Count</span>
              <span className="text-lg font-semibold">{stats?.by_type?.image?.count || 0}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm text-gray-600">Average Size</span>
              <span className="text-lg font-semibold">
                {stats?.by_type?.image?.avg_size_kb !== undefined
                  ? Number(stats?.by_type?.image?.avg_size_kb).toFixed(2) 
                  : '0.00'} KB
              </span>
            </div>
            <div className="pt-3 border-t border-gray-100">
              <div className="flex items-center justify-between">
                <span className="text-xs text-gray-500">AI Descriptions</span>
                <span className="text-xs font-medium text-gray-700">GPT-4 Vision</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};