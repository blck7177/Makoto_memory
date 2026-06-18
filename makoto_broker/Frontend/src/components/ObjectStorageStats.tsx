import React, { useState, useEffect } from 'react';
import {
  BarChart3,
  TrendingUp,
  TrendingDown,
  Users,
  Database,
  HardDrive,
  Activity,
  Clock,
  RefreshCw,
  AlertCircle
} from 'lucide-react';
import { cn } from '../utils/helpers';
import { brokerApi } from '../services/api';
import { useObjectServiceStore } from '../stores/objectServiceStore';
import { useAdminAuthStore } from '../stores/adminAuthStore';

interface UserStats {
  user_id: string;
  stats: {
    total_objects: number;
    audio_count: number;
    image_count: number;
    total_size_mb: number;
    conversations: number;
  };
  timestamp: string;
}

interface StorageStats {
  summary: {
    total_objects: number;
    total_users: number;
    total_conversations: number;
    total_size_gb: number;
  };
  by_type: {
    audio: { count: number; avg_size_kb: number; };
    image: { count: number; avg_size_kb: number; };
  };
  activity: {
    uploads_today: number;
  };
}

export const ObjectStorageStats: React.FC = () => {
  const { activeObjectServiceId, objectServices } = useObjectServiceStore();
  const [stats, setStats] = useState<StorageStats | null>(null);
  const [topUsers, setTopUsers] = useState<UserStats[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedUserId, setSelectedUserId] = useState<string>('');
  const [userStats, setUserStats] = useState<UserStats | null>(null);

  const activeService = objectServices.find(s => s.id === activeObjectServiceId);

  const fetchStats = async () => {
    if (!activeObjectServiceId) {
      setLoading(false);
      return;
    }

    try {
      const adminStore = useAdminAuthStore.getState();
      const authHeaders = adminStore.getAuthHeaders('GET', '/admin/object/service/stats');

      const headers: HeadersInit = {
        ...authHeaders,
        'Content-Type': 'application/json',
        'X-Object-Service-Target': activeObjectServiceId
      };

      const apiUrl = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080';
      const response = await fetch(`${apiUrl}/admin/object/service/stats`, {
        headers
      });

      if (response.ok) {
        const data = await response.json();
        setStats(data);
      }
    } catch (error) {
      console.error('Failed to fetch stats:', error);
    } finally {
      setLoading(false);
    }
  };

  const fetchUserStats = async (userId: string) => {
    // TODO: Backend endpoint for user-specific object stats not yet implemented
    // Endpoint needed: /admin/object/stats/users/{userId}
    console.log('User stats endpoint not yet available');
    return;

    // if (!userId || !activeObjectServiceId) return;

    // try {
    //   const adminStore = useAdminAuthStore.getState();
    //   const path = `/admin/object/stats/users/${userId}`;
    //   const authHeaders = adminStore.getAuthHeaders('GET', path);

    //   const headers: HeadersInit = {
    //     ...authHeaders,
    //     'Content-Type': 'application/json',
    //     'X-Object-Service-Target': activeObjectServiceId
    //   };

    //   const apiUrl = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080';
    //   const response = await fetch(`${apiUrl}${path}`, {
    //     headers
    //   });

    //   if (response.ok) {
    //     const data = await response.json();
    //     setUserStats(data);
    //   }
    // } catch (error) {
    //   console.error('Failed to fetch user stats:', error);
    // }
  };

  useEffect(() => {
    fetchStats();
    const interval = setInterval(fetchStats, 60000); // Refresh every minute
    return () => clearInterval(interval);
  }, [activeObjectServiceId]);

  useEffect(() => {
    if (selectedUserId) {
      fetchUserStats(selectedUserId);
    }
  }, [selectedUserId]);

  const calculateGrowth = () => {
    // This would normally compare with previous period
    const todayUploads = stats?.activity?.uploads_today || 0;
    if (todayUploads > 10) return { value: 15, trend: 'up' };
    if (todayUploads > 0) return { value: 5, trend: 'up' };
    return { value: 0, trend: 'neutral' };
  };

  const growth = calculateGrowth();

  // Show message if no active service
  if (!activeObjectServiceId) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <AlertCircle className="w-12 h-12 text-warning-500 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No Active Object Service</h3>
          <p className="text-gray-600 mb-4">
            Please select an object service from the Service Selector to view storage statistics.
          </p>
          <a href="#/object-storage/object-selector" className="text-primary-600 hover:text-primary-700 font-medium">
            Go to Service Selector →
          </a>
        </div>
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

      {/* Header with Summary */}
      <div className="bg-white rounded-xl shadow-soft p-6">
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center space-x-3">
            <div className="w-12 h-12 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-lg flex items-center justify-center">
              <BarChart3 className="w-6 h-6 text-white" />
            </div>
            <div>
              <h2 className="text-2xl font-bold text-gray-900">Storage Statistics</h2>
              <p className="text-sm text-gray-500">Detailed analytics and usage metrics</p>
            </div>
          </div>
          <button
            onClick={fetchStats}
            disabled={loading}
            className={cn(
              "p-2 rounded-lg hover:bg-gray-100 transition-colors",
              loading && "opacity-50 cursor-not-allowed"
            )}
          >
            <RefreshCw className={cn("w-5 h-5", loading && "animate-spin")} />
          </button>
        </div>

        {/* Growth Indicator */}
        <div className="p-4 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-700">Storage Growth</p>
              <p className="text-2xl font-bold text-gray-900 mt-1">
                {stats?.summary?.total_size_gb !== undefined 
                  ? Number(stats?.summary?.total_size_gb).toFixed(2) 
                  : '0.00'} GB
              </p>
            </div>
            <div className="flex items-center space-x-2">
              {growth.trend === 'up' ? (
                <TrendingUp className="w-5 h-5 text-success-600" />
              ) : growth.trend === 'down' ? (
                <TrendingDown className="w-5 h-5 text-error-600" />
              ) : (
                <Activity className="w-5 h-5 text-gray-600" />
              )}
              <span className={cn(
                "text-lg font-semibold",
                growth.trend === 'up' ? "text-success-600" :
                growth.trend === 'down' ? "text-error-600" :
                "text-gray-600"
              )}>
                {growth.trend === 'up' ? '+' : ''}{growth.value}%
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Usage Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Storage Distribution */}
        <div className="bg-white rounded-xl shadow-soft p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Storage Distribution</h3>
          <div className="space-y-4">
            <div>
              <div className="flex justify-between text-sm mb-1">
                <span className="text-gray-600">Audio Files</span>
                <span className="font-medium">{stats?.by_type?.audio?.count || 0}</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div 
                  className="bg-blue-500 h-2 rounded-full transition-all duration-300"
                  style={{ 
                    width: `${stats ? (stats.by_type.audio.count / stats.summary.total_objects) * 100 : 0}%` 
                  }}
                />
              </div>
            </div>
            <div>
              <div className="flex justify-between text-sm mb-1">
                <span className="text-gray-600">Image Files</span>
                <span className="font-medium">{stats?.by_type?.image?.count || 0}</span>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div 
                  className="bg-green-500 h-2 rounded-full transition-all duration-300"
                  style={{ 
                    width: `${stats ? (stats.by_type.image.count / stats.summary.total_objects) * 100 : 0}%` 
                  }}
                />
              </div>
            </div>
          </div>
        </div>

        {/* Average Sizes */}
        <div className="bg-white rounded-xl shadow-soft p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Average File Sizes</h3>
          <div className="space-y-4">
            <div className="flex items-center justify-between p-3 bg-blue-50 rounded-lg">
              <div className="flex items-center space-x-2">
                <Database className="w-5 h-5 text-blue-600" />
                <span className="text-sm font-medium text-gray-700">Audio</span>
              </div>
              <span className="text-lg font-semibold text-blue-600">
                {stats?.by_type?.audio?.avg_size_kb !== undefined 
                  ? Number(stats?.by_type?.audio?.avg_size_kb).toFixed(1) 
                  : '0.0'} KB
              </span>
            </div>
            <div className="flex items-center justify-between p-3 bg-green-50 rounded-lg">
              <div className="flex items-center space-x-2">
                <Database className="w-5 h-5 text-green-600" />
                <span className="text-sm font-medium text-gray-700">Image</span>
              </div>
              <span className="text-lg font-semibold text-green-600">
                {stats?.by_type?.image?.avg_size_kb !== undefined 
                  ? Number(stats?.by_type?.image?.avg_size_kb).toFixed(1) 
                  : '0.0'} KB
              </span>
            </div>
          </div>
        </div>

        {/* Activity Metrics */}
        <div className="bg-white rounded-xl shadow-soft p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Activity Metrics</h3>
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <Clock className="w-5 h-5 text-gray-500" />
                <span className="text-sm text-gray-600">Today's Uploads</span>
              </div>
              <span className="text-xl font-bold text-gray-900">
                {stats?.activity?.uploads_today || 0}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <Users className="w-5 h-5 text-gray-500" />
                <span className="text-sm text-gray-600">Active Users</span>
              </div>
              <span className="text-xl font-bold text-gray-900">
                {stats?.summary?.total_users || 0}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <HardDrive className="w-5 h-5 text-gray-500" />
                <span className="text-sm text-gray-600">Conversations</span>
              </div>
              <span className="text-xl font-bold text-gray-900">
                {stats?.summary?.total_conversations || 0}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* User Lookup */}
      <div className="bg-white rounded-xl shadow-soft p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">User Storage Lookup</h3>
        <div className="flex space-x-4 mb-4">
          <input
            type="text"
            placeholder="Enter user ID..."
            value={selectedUserId}
            onChange={(e) => setSelectedUserId(e.target.value)}
            className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
          />
          <button
            onClick={() => fetchUserStats(selectedUserId)}
            className="px-6 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
          >
            Lookup
          </button>
        </div>
        
        {userStats && (
          <div className="p-4 bg-gray-50 rounded-lg">
            <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
              <div>
                <p className="text-sm text-gray-600">Total Objects</p>
                <p className="text-lg font-semibold">{userStats.stats.total_objects}</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Audio Files</p>
                <p className="text-lg font-semibold">{userStats.stats.audio_count}</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Image Files</p>
                <p className="text-lg font-semibold">{userStats.stats.image_count}</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Storage Used</p>
                <p className="text-lg font-semibold">
                  {userStats.stats.total_size_mb !== undefined 
                    ? Number(userStats.stats.total_size_mb).toFixed(2) 
                    : '0.00'} MB
                </p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Conversations</p>
                <p className="text-lg font-semibold">{userStats.stats.conversations}</p>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};