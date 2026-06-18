import React, { useState, useEffect, useMemo } from 'react';
import {
  RefreshCw, Coins, TrendingUp, AlertCircle, Filter, Users,
  BarChart3, PieChart, Clock, Activity, ChevronDown, ChevronUp,
  Download, Calendar, TrendingDown, Search, Eye, Edit, Trash2, Database
} from 'lucide-react';
import {
  LineChart, Line, BarChart, Bar, PieChart as RePieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  Area, AreaChart, ComposedChart
} from 'recharts';
import { tokenUsageApi } from '../services/api';
import { cn } from '../utils/helpers';
import { PageLayout, PageHeader, PageSection, Card } from './common';

interface TokenUsageRecord {
  id: number;
  task_id: string;
  worker_id: string;
  provider: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  success: boolean;
  key_used?: string;
  user_id?: string;
  request_type?: string;
  response_time_ms?: number;
  error_message?: string;
  timestamp: string;
  metadata?: any;
}

interface TaskGroup {
  task: string;
  count: number;
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  avgResponseTime: number;
  successRate: number;
  requests: TokenUsageRecord[];
}

interface UserStats {
  userId: string;
  requestCount: number;
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  avgResponseTime: number;
  successRate: number;
  tasks: Set<string>;
}

interface TimelineData {
  time: string;
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
  requests: number;
}

const CHART_COLORS = [
  '#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6',
  '#ec4899', '#06b6d4', '#84cc16', '#f97316', '#6366f1'
];

export const TokenUsageEnhanced: React.FC = () => {
  const [data, setData] = useState<TokenUsageRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null);

  // Filter states
  const [selectedTask, setSelectedTask] = useState<string>('all');
  const [selectedUser, setSelectedUser] = useState<string>('all');
  const [selectedProvider, setSelectedProvider] = useState<string>('all');
  const [dateRange, setDateRange] = useState<'1h' | '24h' | '7d' | '30d'>('24h');
  const [showFilters, setShowFilters] = useState(false);

  // View states
  const [activeTab, setActiveTab] = useState<'overview' | 'rawdata' | 'tasks' | 'users' | 'timeline' | 'distribution'>('overview');

  const fetchData = async () => {
    setLoading(true);
    setError(null);

    try {
      const records = await tokenUsageApi.getRawTokenUsage({ limit: 1000 });
      setData(records);
      setLastUpdate(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch token usage data');
      console.error('Error fetching token usage:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // Parse task from request_type (e.g., "graph-preconscious" -> "graph")
  const getTaskFromRequestType = (requestType?: string): string => {
    if (!requestType) return 'unknown';
    const parts = requestType.split('-');
    return parts[0] || 'unknown';
  };

  // Filtered data based on selections
  const filteredData = useMemo(() => {
    let filtered = [...data];

    // Filter by date range
    const now = new Date();
    const rangeMs = {
      '1h': 60 * 60 * 1000,
      '24h': 24 * 60 * 60 * 1000,
      '7d': 7 * 24 * 60 * 60 * 1000,
      '30d': 30 * 24 * 60 * 60 * 1000
    };

    filtered = filtered.filter(record => {
      const recordTime = new Date(record.timestamp).getTime();
      return now.getTime() - recordTime <= rangeMs[dateRange];
    });

    // Filter by task
    if (selectedTask !== 'all') {
      filtered = filtered.filter(record =>
        getTaskFromRequestType(record.request_type) === selectedTask
      );
    }

    // Filter by user
    if (selectedUser !== 'all') {
      filtered = filtered.filter(record => record.user_id === selectedUser);
    }

    // Filter by provider
    if (selectedProvider !== 'all') {
      filtered = filtered.filter(record => record.provider === selectedProvider);
    }

    return filtered;
  }, [data, selectedTask, selectedUser, selectedProvider, dateRange]);

  // Group data by task
  const taskGroups = useMemo((): TaskGroup[] => {
    const groups = new Map<string, TaskGroup>();

    filteredData.forEach(record => {
      const task = getTaskFromRequestType(record.request_type);

      if (!groups.has(task)) {
        groups.set(task, {
          task,
          count: 0,
          inputTokens: 0,
          outputTokens: 0,
          totalTokens: 0,
          avgResponseTime: 0,
          successRate: 0,
          requests: []
        });
      }

      const group = groups.get(task)!;
      group.count++;
      group.inputTokens += record.input_tokens;
      group.outputTokens += record.output_tokens;
      group.totalTokens += record.total_tokens;
      group.requests.push(record);
    });

    // Calculate averages
    groups.forEach(group => {
      const responseTimes = group.requests
        .filter(r => r.response_time_ms)
        .map(r => r.response_time_ms!);

      group.avgResponseTime = responseTimes.length > 0
        ? responseTimes.reduce((a, b) => a + b, 0) / responseTimes.length
        : 0;

      group.successRate = group.count > 0
        ? (group.requests.filter(r => r.success).length / group.count) * 100
        : 0;
    });

    return Array.from(groups.values()).sort((a, b) => b.totalTokens - a.totalTokens);
  }, [filteredData]);

  // Group data by user
  const userStats = useMemo((): UserStats[] => {
    const stats = new Map<string, UserStats>();

    filteredData.forEach(record => {
      const userId = record.user_id || 'anonymous';

      if (!stats.has(userId)) {
        stats.set(userId, {
          userId,
          requestCount: 0,
          inputTokens: 0,
          outputTokens: 0,
          totalTokens: 0,
          avgResponseTime: 0,
          successRate: 0,
          tasks: new Set()
        });
      }

      const userStat = stats.get(userId)!;
      userStat.requestCount++;
      userStat.inputTokens += record.input_tokens;
      userStat.outputTokens += record.output_tokens;
      userStat.totalTokens += record.total_tokens;
      userStat.tasks.add(getTaskFromRequestType(record.request_type));
    });

    // Calculate averages
    stats.forEach(stat => {
      const userRecords = filteredData.filter(r => (r.user_id || 'anonymous') === stat.userId);

      const responseTimes = userRecords
        .filter(r => r.response_time_ms)
        .map(r => r.response_time_ms!);

      stat.avgResponseTime = responseTimes.length > 0
        ? responseTimes.reduce((a, b) => a + b, 0) / responseTimes.length
        : 0;

      stat.successRate = userRecords.length > 0
        ? (userRecords.filter(r => r.success).length / userRecords.length) * 100
        : 0;
    });

    return Array.from(stats.values()).sort((a, b) => b.totalTokens - a.totalTokens);
  }, [filteredData]);

  // Timeline data
  const timelineData = useMemo((): TimelineData[] => {
    const intervals = dateRange === '1h' ? 12 : dateRange === '24h' ? 24 : dateRange === '7d' ? 7 : 30;
    const intervalMs = {
      '1h': 5 * 60 * 1000, // 5 minutes
      '24h': 60 * 60 * 1000, // 1 hour
      '7d': 24 * 60 * 60 * 1000, // 1 day
      '30d': 24 * 60 * 60 * 1000 // 1 day
    };

    const now = new Date();
    const timeline: TimelineData[] = [];

    for (let i = intervals - 1; i >= 0; i--) {
      const startTime = new Date(now.getTime() - (i + 1) * intervalMs[dateRange]);
      const endTime = new Date(now.getTime() - i * intervalMs[dateRange]);

      const intervalRecords = filteredData.filter(record => {
        const recordTime = new Date(record.timestamp).getTime();
        return recordTime >= startTime.getTime() && recordTime < endTime.getTime();
      });

      const timeLabel = dateRange === '1h'
        ? startTime.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' })
        : dateRange === '24h'
        ? startTime.toLocaleTimeString('en-US', { hour: '2-digit' })
        : startTime.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });

      timeline.push({
        time: timeLabel,
        inputTokens: intervalRecords.reduce((sum, r) => sum + r.input_tokens, 0),
        outputTokens: intervalRecords.reduce((sum, r) => sum + r.output_tokens, 0),
        totalTokens: intervalRecords.reduce((sum, r) => sum + r.total_tokens, 0),
        requests: intervalRecords.length
      });
    }

    return timeline;
  }, [filteredData, dateRange]);

  // Task distribution for pie chart
  const taskDistribution = useMemo(() => {
    const total = filteredData.reduce((sum, r) => sum + r.total_tokens, 0);
    return taskGroups.slice(0, 5).map((group, index) => ({
      name: group.task,
      value: group.totalTokens,
      percentage: total > 0 ? ((group.totalTokens / total) * 100).toFixed(1) : '0',
      color: CHART_COLORS[index % CHART_COLORS.length]
    }));
  }, [taskGroups, filteredData]);

  const formatNumber = (num: number) => {
    if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`;
    if (num >= 1000) return `${(num / 1000).toFixed(1)}K`;
    return num.toLocaleString();
  };

  const exportData = () => {
    const csv = [
      ['ID', 'Task ID', 'User ID', 'Provider', 'Model', 'Input Tokens', 'Output Tokens', 'Total Tokens', 'Request Type', 'Success', 'Response Time (ms)', 'Timestamp'],
      ...filteredData.map(r => [
        r.id,
        r.task_id,
        r.user_id || '',
        r.provider,
        r.model,
        r.input_tokens,
        r.output_tokens,
        r.total_tokens,
        r.request_type || '',
        r.success ? 'Yes' : 'No',
        r.response_time_ms || '',
        r.timestamp
      ])
    ].map(row => row.join(',')).join('\n');

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `token-usage-${new Date().toISOString()}.csv`;
    a.click();
  };

  const formatLastUpdate = () => {
    if (!lastUpdate) return null;
    return lastUpdate.toLocaleTimeString();
  };

  const tabs = [
    { key: 'overview', label: 'Overview', icon: BarChart3 },
    { key: 'rawdata', label: 'Raw Data', icon: Database },
    { key: 'tasks', label: 'Task Analysis', icon: Activity },
    { key: 'users', label: 'User Statistics', icon: Users },
    { key: 'timeline', label: 'Timeline', icon: Clock },
    { key: 'distribution', label: 'Distribution', icon: PieChart }
  ];

  const headerActions = (
    <>
      <button
        onClick={exportData}
        className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg flex items-center space-x-2 hover:bg-gray-200 transition-colors"
      >
        <Download className="w-4 h-4" />
        <span>Export</span>
      </button>
      <button
        onClick={fetchData}
        disabled={loading}
        className={cn(
          "px-4 py-2 bg-primary-600 text-white rounded-lg flex items-center space-x-2",
          "hover:bg-primary-700 transition-colors",
          "disabled:opacity-50 disabled:cursor-not-allowed"
        )}
      >
        <RefreshCw className={cn("w-4 h-4", loading && "animate-spin")} />
        <span>Refresh</span>
      </button>
    </>
  );

  return (
    <PageLayout>
      {/* Page Header */}
      <PageHeader
        title="Token Usage Analytics"
        subtitle="Comprehensive token consumption analysis and insights"
        icon={Coins}
        iconGradient="from-yellow-400 to-orange-500"
        lastUpdate={formatLastUpdate()}
        actions={headerActions}
        tabs={tabs}
        activeTab={activeTab}
        onTabChange={(tab) => setActiveTab(tab as any)}
      />

      {/* Error State */}
      {error && (
        <Card className="bg-red-50 border-red-200">
          <div className="flex items-start space-x-3">
            <AlertCircle className="w-5 h-5 text-red-500 mt-0.5" />
            <div className="flex-1">
              <h3 className="text-sm font-medium text-red-800">Error loading data</h3>
              <p className="text-sm text-red-700 mt-1">{error}</p>
            </div>
          </div>
        </Card>
      )}

      {/* Filters */}
      <Card>
        <div
          className="flex items-center justify-between cursor-pointer hover:bg-gray-50 -m-6 p-4 mb-0"
          onClick={() => setShowFilters(!showFilters)}
        >
          <div className="flex items-center space-x-2">
            <Filter className="w-5 h-5 text-gray-500" />
            <span className="font-medium text-gray-700">Filters</span>
          </div>
          {showFilters ? <ChevronUp className="w-5 h-5 text-gray-500" /> : <ChevronDown className="w-5 h-5 text-gray-500" />}
        </div>

        {showFilters && (
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mt-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Time Range</label>
              <select
                value={dateRange}
                onChange={(e) => setDateRange(e.target.value as any)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
              >
                <option value="1h">Last Hour</option>
                <option value="24h">Last 24 Hours</option>
                <option value="7d">Last 7 Days</option>
                <option value="30d">Last 30 Days</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Task Type</label>
              <select
                value={selectedTask}
                onChange={(e) => setSelectedTask(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
              >
                <option value="all">All Tasks</option>
                {Array.from(new Set(data.map(r => getTaskFromRequestType(r.request_type)))).map(task => (
                  <option key={task} value={task}>{task}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">User</label>
              <select
                value={selectedUser}
                onChange={(e) => setSelectedUser(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
              >
                <option value="all">All Users</option>
                {Array.from(new Set(data.map(r => r.user_id).filter(Boolean))).map(userId => (
                  <option key={userId} value={userId!}>
                    {userId!.substring(0, 8)}...
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Provider</label>
              <select
                value={selectedProvider}
                onChange={(e) => setSelectedProvider(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
              >
                <option value="all">All Providers</option>
                {Array.from(new Set(data.map(r => r.provider))).map(provider => (
                  <option key={provider} value={provider}>{provider}</option>
                ))}
              </select>
            </div>
          </div>
        )}
      </Card>

      {/* Tab Content */}
      {activeTab === 'overview' && (
        <PageSection>
          {/* Summary Stats Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              {
                title: 'Input Tokens',
                value: formatNumber(filteredData.reduce((sum, r) => sum + r.input_tokens, 0)),
                icon: TrendingUp,
                color: 'from-blue-500 to-blue-600',
                trend: 'stable',
                change: `Avg: ${formatNumber(Math.round(filteredData.reduce((sum, r) => sum + r.input_tokens, 0) / filteredData.length || 0))}`
              },
              {
                title: 'Output Tokens',
                value: formatNumber(filteredData.reduce((sum, r) => sum + r.output_tokens, 0)),
                icon: Activity,
                color: 'from-green-500 to-green-600',
                trend: 'stable',
                change: `Avg: ${formatNumber(Math.round(filteredData.reduce((sum, r) => sum + r.output_tokens, 0) / filteredData.length || 0))}`
              },
              {
                title: 'Total Requests',
                value: formatNumber(filteredData.length),
                icon: BarChart3,
                color: 'from-yellow-500 to-yellow-600',
                trend: 'up',
                change: `Success: ${((filteredData.filter(r => r.success).length / filteredData.length) * 100).toFixed(1)}%`
              },
              {
                title: 'Unique Users',
                value: new Set(filteredData.map(r => r.user_id).filter(Boolean)).size,
                icon: Users,
                color: 'from-purple-500 to-purple-600',
                trend: 'stable',
                change: `Tasks: ${taskGroups.length}`
              }
            ].map((stat, index) => {
              const Icon = stat.icon;
              const TrendIcon = stat.trend === 'up' ? TrendingUp : stat.trend === 'down' ? TrendingDown : Activity;
              return (
                <Card key={index} padding="sm">
                  <div className="flex items-center justify-between mb-3">
                    <div className={cn(
                      "w-10 h-10 rounded-lg flex items-center justify-center",
                      "bg-gradient-to-br text-white",
                      stat.color
                    )}>
                      <Icon className="w-5 h-5" />
                    </div>
                    {stat.trend && (
                      <div className="flex items-center space-x-1 text-sm">
                        <span className="text-gray-600">{stat.change}</span>
                      </div>
                    )}
                  </div>
                  <div>
                    <p className="text-2xl font-bold text-gray-900">{stat.value}</p>
                    <p className="text-sm text-gray-500 mt-1">{stat.title}</p>
                  </div>
                </Card>
              );
            })}
          </div>

          {/* Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Input vs Output Tokens</h3>
              <ResponsiveContainer width="100%" height={300}>
                <ComposedChart data={timelineData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                  <XAxis dataKey="time" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }}
                    formatter={(value: any) => formatNumber(value)}
                  />
                  <Legend />
                  <Area type="monotone" dataKey="inputTokens" stackId="1" stroke="#3b82f6" fill="#93c5fd" name="Input" />
                  <Area type="monotone" dataKey="outputTokens" stackId="1" stroke="#10b981" fill="#86efac" name="Output" />
                  <Line type="monotone" dataKey="requests" stroke="#f59e0b" strokeWidth={2} name="Requests" yAxisId="right" />
                  <YAxis yAxisId="right" orientation="right" />
                </ComposedChart>
              </ResponsiveContainer>
            </Card>

            <Card>
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Token Distribution by Task</h3>
              <ResponsiveContainer width="100%" height={300}>
                <RePieChart>
                  <Pie
                    data={taskDistribution}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, percentage }) => `${name}: ${percentage}%`}
                    outerRadius={100}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {taskDistribution.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(value: any) => formatNumber(value)} />
                </RePieChart>
              </ResponsiveContainer>
            </Card>
          </div>
        </PageSection>
      )}

      {activeTab === 'rawdata' && (
        <PageSection>
          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Raw Token Usage Data</h3>
            <div className="overflow-x-auto">
              <table className="min-w-full">
                <thead>
                  <tr className="border-b border-gray-200">
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">ID</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Task ID</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Worker</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Provider/Model</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Input</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Output</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Total</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Status</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Request Type</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Response Time</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">User</th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Timestamp</th>
                  </tr>
                </thead>
                <tbody>
                  {loading && filteredData.length === 0 ? (
                    <tr>
                      <td colSpan={12} className="px-4 py-8 text-center text-gray-500">
                        <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2" />
                        Loading token usage data...
                      </td>
                    </tr>
                  ) : filteredData.length === 0 ? (
                    <tr>
                      <td colSpan={12} className="px-4 py-8 text-center text-gray-500">
                        No token usage data available
                      </td>
                    </tr>
                  ) : (
                    filteredData.slice(0, 100).map((record, index) => (
                      <tr key={record.id} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                        <td className="py-3 px-4 text-sm text-gray-900">
                          {record.id}
                        </td>
                        <td className="py-3 px-4 text-sm">
                          <span className="font-mono text-xs text-gray-600">
                            {record.task_id.substring(0, 8)}...
                          </span>
                        </td>
                        <td className="py-3 px-4 text-sm">
                          <span className="font-mono text-xs text-gray-600">
                            {record.worker_id.substring(0, 8)}...
                          </span>
                        </td>
                        <td className="py-3 px-4 text-sm">
                          <div>
                            <div className="text-gray-900 font-medium">{record.provider}</div>
                            <div className="text-gray-500 text-xs">{record.model}</div>
                          </div>
                        </td>
                        <td className="text-right py-3 px-4 text-sm text-gray-900">
                          {formatNumber(record.input_tokens)}
                        </td>
                        <td className="text-right py-3 px-4 text-sm text-gray-900">
                          {formatNumber(record.output_tokens)}
                        </td>
                        <td className="text-right py-3 px-4 text-sm font-semibold text-gray-900">
                          {formatNumber(record.total_tokens)}
                        </td>
                        <td className="py-3 px-4 text-sm">
                          <span className={cn(
                            "inline-flex px-2 py-1 text-xs font-medium rounded-full",
                            record.success
                              ? "bg-green-100 text-green-800"
                              : "bg-red-100 text-red-800"
                          )}>
                            {record.success ? 'Success' : 'Failed'}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-sm">
                          {record.request_type ? (
                            <span className="inline-flex px-2 py-1 text-xs font-medium bg-blue-100 text-blue-800 rounded-full">
                              {record.request_type}
                            </span>
                          ) : (
                            <span className="text-gray-400">-</span>
                          )}
                        </td>
                        <td className="text-right py-3 px-4 text-sm text-gray-900">
                          {record.response_time_ms ? `${record.response_time_ms}ms` : '-'}
                        </td>
                        <td className="py-3 px-4 text-sm">
                          {record.user_id ? (
                            <span className="font-mono text-xs text-gray-600">
                              {record.user_id.substring(0, 8)}...
                            </span>
                          ) : (
                            <span className="text-gray-400">-</span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-sm text-gray-500">
                          {new Date(record.timestamp).toLocaleString('en-US', {
                            month: 'short',
                            day: 'numeric',
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            {filteredData.length > 100 && (
              <div className="mt-4 text-center text-sm text-gray-500">
                Showing first 100 records of {filteredData.length} total
              </div>
            )}
          </Card>
        </PageSection>
      )}

      {activeTab === 'tasks' && (
        <PageSection>
          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Task Performance Metrics</h3>
            <div className="overflow-x-auto">
              <table className="min-w-full">
                <thead>
                  <tr className="border-b border-gray-200">
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">Task</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Requests</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Input Tokens</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Output Tokens</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Total Tokens</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Avg Response</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Success Rate</th>
                  </tr>
                </thead>
                <tbody>
                  {taskGroups.map((group, index) => (
                    <tr key={group.task} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                      <td className="py-3 px-4">
                        <div className="flex items-center space-x-2">
                          <div className="w-3 h-3 rounded-full" style={{ backgroundColor: CHART_COLORS[index % CHART_COLORS.length] }} />
                          <span className="font-medium text-gray-900">{group.task}</span>
                        </div>
                      </td>
                      <td className="text-right py-3 px-4 text-gray-700">{formatNumber(group.count)}</td>
                      <td className="text-right py-3 px-4 text-gray-700">{formatNumber(group.inputTokens)}</td>
                      <td className="text-right py-3 px-4 text-gray-700">{formatNumber(group.outputTokens)}</td>
                      <td className="text-right py-3 px-4 font-semibold text-gray-900">{formatNumber(group.totalTokens)}</td>
                      <td className="text-right py-3 px-4 text-gray-700">
                        {group.avgResponseTime > 0 ? `${Math.round(group.avgResponseTime)}ms` : '-'}
                      </td>
                      <td className="text-right py-3 px-4">
                        <span className={cn(
                          "inline-flex px-2 py-1 text-xs font-medium rounded-full",
                          group.successRate >= 95 ? "bg-green-100 text-green-800" :
                          group.successRate >= 80 ? "bg-yellow-100 text-yellow-800" :
                          "bg-red-100 text-red-800"
                        )}>
                          {group.successRate.toFixed(1)}%
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Token Distribution by Task</h3>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={taskGroups.slice(0, 10)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="task" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }}
                  formatter={(value: any) => formatNumber(value)}
                />
                <Legend />
                <Bar dataKey="inputTokens" stackId="a" fill="#3b82f6" name="Input" />
                <Bar dataKey="outputTokens" stackId="a" fill="#10b981" name="Output" />
              </BarChart>
            </ResponsiveContainer>
          </Card>
        </PageSection>
      )}

      {activeTab === 'users' && (
        <PageSection>
          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">User Token Consumption</h3>
            <div className="overflow-x-auto">
              <table className="min-w-full">
                <thead>
                  <tr className="border-b border-gray-200">
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-700">User ID</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Requests</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Input Tokens</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Output Tokens</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Total Tokens</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Tasks Used</th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-700">Success Rate</th>
                  </tr>
                </thead>
                <tbody>
                  {userStats.slice(0, 20).map((user, index) => (
                    <tr key={user.userId} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                      <td className="py-3 px-4">
                        <span className="font-mono text-sm text-gray-900">
                          {user.userId === 'anonymous' ? 'Anonymous' : `${user.userId.substring(0, 8)}...`}
                        </span>
                      </td>
                      <td className="text-right py-3 px-4 text-gray-700">{formatNumber(user.requestCount)}</td>
                      <td className="text-right py-3 px-4 text-gray-700">{formatNumber(user.inputTokens)}</td>
                      <td className="text-right py-3 px-4 text-gray-700">{formatNumber(user.outputTokens)}</td>
                      <td className="text-right py-3 px-4 font-semibold text-gray-900">{formatNumber(user.totalTokens)}</td>
                      <td className="text-right py-3 px-4 text-gray-700">{user.tasks.size}</td>
                      <td className="text-right py-3 px-4">
                        <span className={cn(
                          "inline-flex px-2 py-1 text-xs font-medium rounded-full",
                          user.successRate >= 95 ? "bg-green-100 text-green-800" :
                          user.successRate >= 80 ? "bg-yellow-100 text-yellow-800" :
                          "bg-red-100 text-red-800"
                        )}>
                          {user.successRate.toFixed(1)}%
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Top 10 Users by Token Usage</h3>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={userStats.slice(0, 10).map(u => ({
                ...u,
                userIdShort: u.userId === 'anonymous' ? 'Anonymous' : `${u.userId.substring(0, 8)}...`
              }))}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="userIdShort" tick={{ fontSize: 10 }} angle={-45} textAnchor="end" height={80} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }}
                  formatter={(value: any) => formatNumber(value)}
                />
                <Legend />
                <Bar dataKey="inputTokens" stackId="a" fill="#3b82f6" name="Input" />
                <Bar dataKey="outputTokens" stackId="a" fill="#10b981" name="Output" />
              </BarChart>
            </ResponsiveContainer>
          </Card>
        </PageSection>
      )}

      {activeTab === 'timeline' && (
        <PageSection>
          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Token Usage Over Time</h3>
            <ResponsiveContainer width="100%" height={400}>
              <LineChart data={timelineData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="time" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }}
                  formatter={(value: any) => formatNumber(value)}
                />
                <Legend />
                <Line type="monotone" dataKey="inputTokens" stroke="#3b82f6" strokeWidth={2} name="Input Tokens" />
                <Line type="monotone" dataKey="outputTokens" stroke="#10b981" strokeWidth={2} name="Output Tokens" />
                <Line type="monotone" dataKey="totalTokens" stroke="#f59e0b" strokeWidth={2} name="Total Tokens" />
              </LineChart>
            </ResponsiveContainer>
          </Card>

          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Request Volume Trend</h3>
            <ResponsiveContainer width="100%" height={300}>
              <AreaChart data={timelineData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="time" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb', borderRadius: '8px' }}
                />
                <Area type="monotone" dataKey="requests" stroke="#8b5cf6" fill="#c4b5fd" name="Requests" />
              </AreaChart>
            </ResponsiveContainer>
          </Card>
        </PageSection>
      )}

      {activeTab === 'distribution' && (
        <PageSection>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Task Distribution</h3>
              <ResponsiveContainer width="100%" height={350}>
                <RePieChart>
                  <Pie
                    data={taskDistribution}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, percentage }) => `${name}: ${percentage}%`}
                    outerRadius={120}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {taskDistribution.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(value: any) => formatNumber(value)} />
                </RePieChart>
              </ResponsiveContainer>
            </Card>

            <Card>
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Provider Distribution</h3>
              <ResponsiveContainer width="100%" height={350}>
                <RePieChart>
                  <Pie
                    data={Array.from(
                      filteredData.reduce((acc, r) => {
                        const key = `${r.provider}/${r.model}`;
                        acc.set(key, (acc.get(key) || 0) + r.total_tokens);
                        return acc;
                      }, new Map<string, number>())
                    ).map(([name, value], index) => ({
                      name,
                      value,
                      color: CHART_COLORS[index % CHART_COLORS.length]
                    }))}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, value }) => {
                      const total = filteredData.reduce((sum, r) => sum + r.total_tokens, 0);
                      const percentage = total > 0 ? ((value / total) * 100).toFixed(1) : '0';
                      return `${name}: ${percentage}%`;
                    }}
                    outerRadius={120}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {Array.from({ length: 10 }).map((_, index) => (
                      <Cell key={`cell-${index}`} fill={CHART_COLORS[index % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(value: any) => formatNumber(value)} />
                </RePieChart>
              </ResponsiveContainer>
            </Card>
          </div>

          <Card>
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Token Type Distribution</h3>
            <div className="grid grid-cols-2 gap-4">
              <div className="border border-gray-200 rounded-lg p-6">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm text-gray-500">Input Tokens</p>
                    <p className="text-3xl font-bold text-blue-600 mt-2">
                      {formatNumber(filteredData.reduce((sum, r) => sum + r.input_tokens, 0))}
                    </p>
                    <p className="text-sm text-gray-500 mt-2">
                      {filteredData.length > 0 ?
                        ((filteredData.reduce((sum, r) => sum + r.input_tokens, 0) /
                          filteredData.reduce((sum, r) => sum + r.total_tokens, 0)) * 100).toFixed(1)
                        : '0'}% of total
                    </p>
                  </div>
                  <div className="w-16 h-16 bg-blue-100 rounded-full flex items-center justify-center">
                    <TrendingUp className="w-8 h-8 text-blue-600" />
                  </div>
                </div>
              </div>

              <div className="border border-gray-200 rounded-lg p-6">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm text-gray-500">Output Tokens</p>
                    <p className="text-3xl font-bold text-green-600 mt-2">
                      {formatNumber(filteredData.reduce((sum, r) => sum + r.output_tokens, 0))}
                    </p>
                    <p className="text-sm text-gray-500 mt-2">
                      {filteredData.length > 0 ?
                        ((filteredData.reduce((sum, r) => sum + r.output_tokens, 0) /
                          filteredData.reduce((sum, r) => sum + r.total_tokens, 0)) * 100).toFixed(1)
                        : '0'}% of total
                    </p>
                  </div>
                  <div className="w-16 h-16 bg-green-100 rounded-full flex items-center justify-center">
                    <Activity className="w-8 h-8 text-green-600" />
                  </div>
                </div>
              </div>
            </div>
          </Card>
        </PageSection>
      )}
    </PageLayout>
  );
};