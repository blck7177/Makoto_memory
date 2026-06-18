import React, { useState, useEffect } from 'react';
import {
  TrendingUp,
  Star,
  Users,
  MessageSquare,
  Calendar,
  RefreshCw,
  BarChart3,
  PieChart,
  Activity
} from 'lucide-react';
import { feedbackService, type FeedbackStats as FeedbackStatsType } from '../services/feedbackService';

export const FeedbackStats: React.FC = () => {
  const [stats, setStats] = useState<FeedbackStatsType | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [dateRange, setDateRange] = useState<'week' | 'month' | 'all'>('week');

  useEffect(() => {
    loadStats();
  }, [dateRange]);

  const loadStats = async () => {
    try {
      setLoading(true);
      setError(null);

      const filters: any = {};
      if (dateRange !== 'all') {
        const now = new Date();
        const start = new Date();
        if (dateRange === 'week') {
          start.setDate(now.getDate() - 7);
        } else {
          start.setMonth(now.getMonth() - 1);
        }
        filters.start_date = start.toISOString();
      }

      const data = await feedbackService.getFeedbackStats(filters);
      setStats(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load statistics');
    } finally {
      setLoading(false);
    }
  };

  const getRatingColor = (rating: number) => {
    if (rating >= 4) return 'text-green-600';
    if (rating <= 2) return 'text-red-600';
    return 'text-yellow-600';
  };

  const getRatingBgColor = (rating: number) => {
    if (rating >= 4) return 'bg-green-100';
    if (rating <= 2) return 'bg-red-100';
    return 'bg-yellow-100';
  };

  const calculateRatingPercentage = (rating: number) => {
    if (!stats || stats.total_feedbacks === 0) return 0;
    const count = stats.rating_distribution[rating.toString()] || 0;
    return (count / stats.total_feedbacks) * 100;
  };

  const calculateTypePercentage = (type: string) => {
    if (!stats) return 0;
    const total = Object.values(stats.feedback_types).reduce((sum, count) => sum + count, 0);
    if (total === 0) return 0;
    const count = stats.feedback_types[type] || 0;
    return (count / total) * 100;
  };

  const getMaxDailyCount = () => {
    if (!stats || !stats.daily_trend.length) return 0;
    return Math.max(...stats.daily_trend.map(d => d.count));
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white rounded-lg shadow-sm p-6">
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center space-x-3">
            <TrendingUp className="w-8 h-8 text-blue-500" />
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Feedback Analytics</h1>
              <p className="text-sm text-gray-500">Comprehensive feedback statistics and trends</p>
            </div>
          </div>

          <div className="flex items-center space-x-3">
            <select
              value={dateRange}
              onChange={(e) => setDateRange(e.target.value as any)}
              className="px-4 py-2 bg-white border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              <option value="week">Last 7 Days</option>
              <option value="month">Last 30 Days</option>
              <option value="all">All Time</option>
            </select>

            <button
              onClick={loadStats}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 flex items-center space-x-2"
            >
              <RefreshCw className="w-4 h-4" />
              <span>Refresh</span>
            </button>
          </div>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-64">
          <RefreshCw className="w-8 h-8 text-blue-500 animate-spin" />
        </div>
      ) : error ? (
        <div className="flex items-center justify-center h-64">
          <div className="text-center">
            <p className="text-red-500 mb-4">{error}</p>
            <button
              onClick={loadStats}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
            >
              Retry
            </button>
          </div>
        </div>
      ) : stats ? (
        <>
          {/* Key Metrics */}
          <div className="grid grid-cols-4 gap-6">
            <div className="bg-white rounded-lg shadow-sm p-6">
              <div className="flex items-center justify-between mb-4">
                <MessageSquare className="w-8 h-8 text-blue-500" />
                <span className="text-xs text-gray-500 font-medium">TOTAL</span>
              </div>
              <div className="text-3xl font-bold text-gray-900">
                {stats.total_feedbacks.toLocaleString()}
              </div>
              <p className="text-sm text-gray-500 mt-2">Total Feedbacks</p>
            </div>

            <div className="bg-white rounded-lg shadow-sm p-6">
              <div className="flex items-center justify-between mb-4">
                <Star className="w-8 h-8 text-yellow-500" />
                <span className="text-xs text-gray-500 font-medium">AVERAGE</span>
              </div>
              <div className={`text-3xl font-bold ${getRatingColor(stats.average_rating)}`}>
                {stats.average_rating.toFixed(2)}
              </div>
              <p className="text-sm text-gray-500 mt-2">Average Rating</p>
            </div>

            <div className="bg-white rounded-lg shadow-sm p-6">
              <div className="flex items-center justify-between mb-4">
                <Users className="w-8 h-8 text-green-500" />
                <span className="text-xs text-gray-500 font-medium">USERS</span>
              </div>
              <div className="text-3xl font-bold text-gray-900">
                {stats.unique_users.toLocaleString()}
              </div>
              <p className="text-sm text-gray-500 mt-2">Unique Users</p>
            </div>

            <div className="bg-white rounded-lg shadow-sm p-6">
              <div className="flex items-center justify-between mb-4">
                <Activity className="w-8 h-8 text-purple-500" />
                <span className="text-xs text-gray-500 font-medium">CONVERSATIONS</span>
              </div>
              <div className="text-3xl font-bold text-gray-900">
                {stats.unique_conversations.toLocaleString()}
              </div>
              <p className="text-sm text-gray-500 mt-2">Unique Conversations</p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-6">
            {/* Rating Distribution */}
            <div className="bg-white rounded-lg shadow-sm p-6">
              <div className="flex items-center space-x-2 mb-6">
                <BarChart3 className="w-5 h-5 text-gray-500" />
                <h3 className="text-lg font-semibold text-gray-900">Rating Distribution</h3>
              </div>

              <div className="space-y-4">
                {[5, 4, 3, 2, 1].map((rating) => {
                  const percentage = calculateRatingPercentage(rating);
                  const count = stats.rating_distribution[rating.toString()] || 0;

                  return (
                    <div key={rating} className="flex items-center space-x-3">
                      <div className="flex items-center space-x-1 w-20">
                        <span className="text-sm font-medium text-gray-700">{rating}</span>
                        <Star className="w-4 h-4 text-yellow-400 fill-current" />
                      </div>

                      <div className="flex-1">
                        <div className="bg-gray-200 rounded-full h-6 relative overflow-hidden">
                          <div
                            className={`h-full ${getRatingBgColor(rating)} transition-all duration-300`}
                            style={{ width: `${percentage}%` }}
                          />
                          <span className="absolute inset-0 flex items-center justify-center text-xs font-medium text-gray-700">
                            {count} ({percentage.toFixed(1)}%)
                          </span>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Feedback Types */}
            <div className="bg-white rounded-lg shadow-sm p-6">
              <div className="flex items-center space-x-2 mb-6">
                <PieChart className="w-5 h-5 text-gray-500" />
                <h3 className="text-lg font-semibold text-gray-900">Feedback Types</h3>
              </div>

              <div className="space-y-4">
                {Object.entries(stats.feedback_types).map(([type, count]) => {
                  const percentage = calculateTypePercentage(type);
                  const colors: Record<string, string> = {
                    helpful: 'bg-green-100',
                    not_helpful: 'bg-red-100',
                    wrong: 'bg-orange-100',
                    incomplete: 'bg-yellow-100',
                    other: 'bg-gray-100'
                  };

                  return (
                    <div key={type} className="flex items-center space-x-3">
                      <div className="w-24">
                        <span className="text-sm font-medium text-gray-700 capitalize">
                          {type.replace('_', ' ')}
                        </span>
                      </div>

                      <div className="flex-1">
                        <div className="bg-gray-200 rounded-full h-6 relative overflow-hidden">
                          <div
                            className={`h-full ${colors[type] || 'bg-gray-100'} transition-all duration-300`}
                            style={{ width: `${percentage}%` }}
                          />
                          <span className="absolute inset-0 flex items-center justify-center text-xs font-medium text-gray-700">
                            {count} ({percentage.toFixed(1)}%)
                          </span>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Daily Trend */}
          <div className="bg-white rounded-lg shadow-sm p-6">
            <div className="flex items-center space-x-2 mb-6">
              <Calendar className="w-5 h-5 text-gray-500" />
              <h3 className="text-lg font-semibold text-gray-900">Daily Trend</h3>
            </div>

            <div className="space-y-3">
              {stats.daily_trend.map((day) => {
                const maxCount = getMaxDailyCount();
                const percentage = maxCount > 0 ? (day.count / maxCount) * 100 : 0;

                return (
                  <div key={day.date} className="flex items-center space-x-4">
                    <div className="w-24 text-sm text-gray-600">
                      {new Date(day.date).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })}
                    </div>

                    <div className="flex-1">
                      <div className="bg-gray-200 rounded h-6 relative overflow-hidden">
                        <div
                          className="h-full bg-blue-500 transition-all duration-300"
                          style={{ width: `${percentage}%` }}
                        />
                        <span className="absolute inset-0 flex items-center justify-center text-xs font-medium text-gray-700">
                          {day.count} feedbacks
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center space-x-1">
                      <Star className="w-4 h-4 text-yellow-400 fill-current" />
                      <span className="text-sm font-medium text-gray-700">
                        {day.average_rating.toFixed(1)}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Top Users */}
          <div className="bg-white rounded-lg shadow-sm p-6">
            <div className="flex items-center space-x-2 mb-6">
              <Users className="w-5 h-5 text-gray-500" />
              <h3 className="text-lg font-semibold text-gray-900">Most Active Users</h3>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="border-b border-gray-200">
                  <tr>
                    <th className="text-left pb-3 text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Username
                    </th>
                    <th className="text-center pb-3 text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Feedbacks
                    </th>
                    <th className="text-center pb-3 text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Avg Rating
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {stats.top_users.map((user) => (
                    <tr key={user.user_id}>
                      <td className="py-3">
                        <div>
                          <div className="text-sm font-medium text-gray-900">
                            {user.username}
                          </div>
                          <div className="text-xs text-gray-500">
                            {user.user_id.substring(0, 8)}...
                          </div>
                        </div>
                      </td>
                      <td className="py-3 text-center">
                        <span className="text-sm font-medium text-gray-900">
                          {user.feedback_count}
                        </span>
                      </td>
                      <td className="py-3 text-center">
                        <div className="flex items-center justify-center space-x-1">
                          <span className={`text-sm font-medium ${getRatingColor(user.average_rating)}`}>
                            {user.average_rating.toFixed(1)}
                          </span>
                          <Star className="w-4 h-4 text-yellow-400 fill-current" />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
};