import React, { useState, useEffect } from 'react';
import { 
  Users, 
  MessageSquare, 
  TrendingUp, 
  RefreshCw, 
  User,
  Activity,
  AlertCircle,
  CheckCircle,
  XCircle,
  Eye,
  Clock,
  BarChart3
} from 'lucide-react';
import { cn, formatDateTime, formatTimeAgo } from '../utils/helpers';
import { containerApi } from '../services/api';
import { useContainerStore } from '../stores/containerStore';
import type { 
  UserStatisticsResponse,
  UserStatisticsSummary,
  UserStatisticsItem,
  UserStatisticsHealthStatus
} from '../types';

interface UserStatisticsCardProps {
  autoRefresh?: boolean;
  refreshInterval?: number;
  onViewDetails?: (data: UserStatisticsResponse) => void;
}

export const UserStatisticsCard: React.FC<UserStatisticsCardProps> = ({
  autoRefresh = true,
  refreshInterval = 10000, // 10 seconds
  onViewDetails
}) => {
  const [statistics, setStatistics] = useState<UserStatisticsResponse | null>(null);
  const [summary, setSummary] = useState<UserStatisticsSummary | null>(null);
  const [health, setHealth] = useState<UserStatisticsHealthStatus | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastRefresh, setLastRefresh] = useState<string | null>(null);

  const { activeContainerId, selectedUserId } = useContainerStore();

  // Fetch user statistics
  const fetchUserStatistics = async () => {
    if (!selectedUserId) {
      setError("No user selected. Please select a container first.");
      setIsLoading(false);
      return;
    }

    try {
      setError(null);
      
      const [statsResponse, summaryResponse, healthResponse] = await Promise.all([
        containerApi.getUserStatisticsByUser(selectedUserId),
        containerApi.getUserStatisticsSummaryByUser(selectedUserId),
        containerApi.checkUserStatisticsHealthByUser(selectedUserId)
      ]);

      // Handle nested data structure from broker response
      const statsData = statsResponse.data?.data || statsResponse.data || statsResponse;
      const summaryData = summaryResponse.data?.data || summaryResponse.data || summaryResponse;
      const healthData = healthResponse.data?.data || healthResponse.data || healthResponse;

      setStatistics(statsData);
      setSummary(summaryData);
      setHealth(healthData);
      setLastRefresh(new Date().toISOString());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch user statistics');
    } finally {
      setIsLoading(false);
    }
  };

  // Initial fetch
  useEffect(() => {
    if (selectedUserId) {
      fetchUserStatistics();
    }
  }, [selectedUserId]);

  // Auto-refresh
  useEffect(() => {
    if (!autoRefresh || !selectedUserId) return;

    const interval = setInterval(fetchUserStatistics, refreshInterval);
    return () => clearInterval(interval);
  }, [autoRefresh, refreshInterval, selectedUserId]);

  // Get top users for display
  const getTopUsers = (userStats: UserStatisticsItem[], limit: number = 5) => {
    return userStats
      .sort((a, b) => b.conversation_count - a.conversation_count)
      .slice(0, limit);
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'healthy':
        return 'text-green-600 bg-green-50';
      case 'healthy_no_data':
        return 'text-yellow-600 bg-yellow-50';
      case 'unhealthy':
        return 'text-red-600 bg-red-50';
      default:
        return 'text-gray-600 bg-gray-50';
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 bg-blue-100 rounded-lg flex items-center justify-center">
            <RefreshCw className="w-4 h-4 text-blue-600 animate-spin" />
          </div>
          <div>
            <h4 className="text-lg font-semibold text-gray-900">Loading Statistics...</h4>
            <p className="text-sm text-gray-500">Fetching real-time user data</p>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="bg-gray-100 rounded-lg p-4 animate-pulse">
              <div className="h-8 bg-gray-200 rounded mb-2"></div>
              <div className="h-4 bg-gray-200 rounded"></div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 bg-red-100 rounded-lg flex items-center justify-center">
              <AlertCircle className="w-4 h-4 text-red-600" />
            </div>
            <div>
              <h4 className="text-lg font-semibold text-gray-900">Statistics Error</h4>
              <p className="text-sm text-red-600">{error}</p>
            </div>
          </div>
          <button
            onClick={fetchUserStatistics}
            className="flex items-center space-x-2 px-3 py-1.5 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
            <span>Retry</span>
          </button>
        </div>
      </div>
    );
  }

  const topUsers = statistics?.statistics?.user_stats ? getTopUsers(statistics.statistics.user_stats) : [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className={cn(
            "w-8 h-8 rounded-lg flex items-center justify-center",
            health ? getStatusColor(health.status) : "bg-gray-100"
          )}>
            <BarChart3 className="w-4 h-4" />
          </div>
          <div>
            <h4 className="text-lg font-semibold text-gray-900">Live User Statistics</h4>
            <p className="text-sm text-gray-500">Real-time analytics from conversation data</p>
          </div>
        </div>
        <div className="flex items-center space-x-2">
          {health?.status === 'healthy' ? (
            <CheckCircle className="w-5 h-5 text-green-500" />
          ) : health?.status === 'healthy_no_data' ? (
            <AlertCircle className="w-5 h-5 text-yellow-500" />
          ) : (
            <XCircle className="w-5 h-5 text-red-500" />
          )}
          <span className={cn(
            "text-sm font-medium",
            health?.status === 'healthy' ? "text-green-600" : 
            health?.status === 'healthy_no_data' ? "text-yellow-600" : "text-red-600"
          )}>
            {health?.status || 'unknown'}
          </span>
          <button
            onClick={fetchUserStatistics}
            className="p-1.5 rounded-lg hover:bg-gray-100 transition-colors"
          >
            <RefreshCw className="w-4 h-4 text-gray-500" />
          </button>
        </div>
      </div>

      {/* Summary Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-blue-50 rounded-lg p-4 border border-blue-200">
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 bg-blue-100 rounded-lg flex items-center justify-center">
              <Users className="w-4 h-4 text-blue-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-blue-900">
                {summary?.total_users || 0}
              </p>
              <p className="text-sm text-blue-600">Total Users</p>
            </div>
          </div>
        </div>
        <div className="bg-green-50 rounded-lg p-4 border border-green-200">
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 bg-green-100 rounded-lg flex items-center justify-center">
              <MessageSquare className="w-4 h-4 text-green-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-green-900">
                {summary?.total_conversations || 0}
              </p>
              <p className="text-sm text-green-600">Total Conversations</p>
            </div>
          </div>
        </div>
        <div className="bg-purple-50 rounded-lg p-4 border border-purple-200">
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 bg-purple-100 rounded-lg flex items-center justify-center">
              <Activity className="w-4 h-4 text-purple-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-purple-900">
                {summary?.active_users || 0}
              </p>
              <p className="text-sm text-purple-600">Active Users</p>
            </div>
          </div>
        </div>
        <div className="bg-yellow-50 rounded-lg p-4 border border-yellow-200">
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 bg-yellow-100 rounded-lg flex items-center justify-center">
              <TrendingUp className="w-4 h-4 text-yellow-600" />
            </div>
            <div>
              <p className="text-2xl font-bold text-yellow-900">
                {summary?.avg_conversations_per_user?.toFixed(1) || '0.0'}
              </p>
              <p className="text-sm text-yellow-600">Avg per User</p>
            </div>
          </div>
        </div>
      </div>

      {/* Processing Status */}
      {statistics?.statistics?.user_stats && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="bg-green-50 rounded-lg p-4 border border-green-200">
            <div className="flex items-center space-x-3">
              <div className="w-8 h-8 bg-green-100 rounded-lg flex items-center justify-center">
                <CheckCircle className="w-4 h-4 text-green-600" />
              </div>
              <div>
                <p className="text-xl font-bold text-green-900">
                  {statistics.statistics.user_stats.reduce((sum, user) => sum + (user.processed_conversations || 0), 0)}
                </p>
                <p className="text-sm text-green-600">Processed Conversations</p>
              </div>
            </div>
          </div>
          <div className="bg-yellow-50 rounded-lg p-4 border border-yellow-200">
            <div className="flex items-center space-x-3">
              <div className="w-8 h-8 bg-yellow-100 rounded-lg flex items-center justify-center">
                <Clock className="w-4 h-4 text-yellow-600" />
              </div>
              <div>
                <p className="text-xl font-bold text-yellow-900">
                  {statistics.statistics.user_stats.reduce((sum, user) => sum + (user.unprocessed_conversations || 0), 0)}
                </p>
                <p className="text-sm text-yellow-600">Pending Processing</p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Top Users */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h5 className="text-lg font-semibold text-gray-900">Most Active Users</h5>
          {summary?.most_active_user && (
            <div className="flex items-center space-x-2 text-sm text-gray-600">
              <User className="w-4 h-4" />
              <span>Top: {summary.most_active_user.conversation_count} conversations</span>
            </div>
          )}
        </div>
        
        {topUsers.length > 0 ? (
          <div className="grid grid-cols-1 gap-3">
            {topUsers.map((user, index) => (
              <div key={user.user_id} className="bg-gray-50 rounded-lg p-4 border border-gray-200">
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    <div className={cn(
                      "w-8 h-8 rounded-full flex items-center justify-center text-white font-bold text-sm",
                      index === 0 ? "bg-yellow-500" : 
                      index === 1 ? "bg-gray-400" : 
                      index === 2 ? "bg-orange-500" : "bg-gray-500"
                    )}>
                      {index + 1}
                    </div>
                    <div>
                      <p className="font-semibold text-gray-900">
                        {user.user_id.slice(0, 12)}...
                      </p>
                      <p className="text-sm text-gray-500">
                        Last: {formatDateTime(user.last_conversation)}
                      </p>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="text-xl font-bold text-gray-900">
                      {user.conversation_count}
                    </p>
                    <p className="text-sm text-gray-500 mb-2">conversations</p>
                    <div className="flex items-center space-x-2">
                      <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-green-100 text-green-800">
                        {user.processed_conversations || 0} processed
                      </span>
                      <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-yellow-100 text-yellow-800">
                        {user.unprocessed_conversations || 0} pending
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="text-center py-8">
            <div className="w-16 h-16 bg-gray-100 rounded-full flex items-center justify-center mx-auto mb-4">
              <Users className="w-8 h-8 text-gray-400" />
            </div>
            <p className="text-gray-500 font-medium">No user data available</p>
            <p className="text-sm text-gray-400">Statistics will appear when users start conversations</p>
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="flex items-center justify-between pt-4 border-t border-gray-200">
        <div className="flex items-center space-x-4">
          <button
            onClick={() => onViewDetails && statistics && onViewDetails(statistics)}
            className="flex items-center space-x-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
          >
            <Eye className="w-4 h-4" />
            <span>View Details</span>
          </button>
          <button
            onClick={fetchUserStatistics}
            className="flex items-center space-x-2 px-4 py-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
            <span>Refresh</span>
          </button>
        </div>
        {lastRefresh && (
          <p className="text-sm text-gray-500">
            Last updated: {formatTimeAgo(lastRefresh)}
          </p>
        )}
      </div>
    </div>
  );
}; 