import React, { useState, useMemo } from 'react';
import { Search, Filter, AlertCircle, CheckCircle, Clock } from 'lucide-react';
import { cn } from '../../utils/helpers';
import type { TrafficMetrics } from '../../types/traffic';

interface TrafficRealtimeTableProps {
  metrics: TrafficMetrics[];
}

export const TrafficRealtimeTable: React.FC<TrafficRealtimeTableProps> = ({ metrics }) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [methodFilter, setMethodFilter] = useState<string>('all');

  const filteredMetrics = useMemo(() => {
    let filtered = [...metrics];

    // Search filter
    if (searchTerm) {
      const term = searchTerm.toLowerCase();
      filtered = filtered.filter(m => 
        m.path.toLowerCase().includes(term) ||
        m.user_id?.toLowerCase().includes(term) ||
        m.agent_id?.toLowerCase().includes(term) ||
        m.request_id.toLowerCase().includes(term)
      );
    }

    // Status filter
    if (statusFilter !== 'all') {
      if (statusFilter === 'success') {
        filtered = filtered.filter(m => m.status_code >= 200 && m.status_code < 300);
      } else if (statusFilter === 'error') {
        filtered = filtered.filter(m => m.status_code >= 400);
      }
    }

    // Method filter
    if (methodFilter !== 'all') {
      filtered = filtered.filter(m => m.method === methodFilter);
    }

    return filtered;
  }, [metrics, searchTerm, statusFilter, methodFilter]);

  const getStatusColor = (statusCode: number) => {
    if (statusCode >= 200 && statusCode < 300) return 'text-green-600 bg-green-50';
    if (statusCode >= 300 && statusCode < 400) return 'text-blue-600 bg-blue-50';
    if (statusCode >= 400 && statusCode < 500) return 'text-yellow-600 bg-yellow-50';
    if (statusCode >= 500) return 'text-red-600 bg-red-50';
    return 'text-gray-600 bg-gray-50';
  };

  const getMethodColor = (method: string) => {
    const colors: Record<string, string> = {
      GET: 'text-blue-600 bg-blue-50',
      POST: 'text-green-600 bg-green-50',
      PUT: 'text-yellow-600 bg-yellow-50',
      DELETE: 'text-red-600 bg-red-50',
      PATCH: 'text-purple-600 bg-purple-50',
    };
    return colors[method] || 'text-gray-600 bg-gray-50';
  };

  const getResponseTimeColor = (ms: number) => {
    if (ms < 100) return 'text-green-600';
    if (ms < 500) return 'text-yellow-600';
    if (ms < 1000) return 'text-orange-600';
    return 'text-red-600';
  };

  const formatTime = (timestamp: string) => {
    const date = new Date(timestamp);
    return date.toLocaleTimeString();
  };

  const uniqueMethods = Array.from(new Set(metrics.map(m => m.method)));

  return (
    <div className="bg-white rounded-xl shadow-soft">
      {/* Header and Filters */}
      <div className="p-6 border-b border-gray-200">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-900">Real-time Requests</h2>
          <div className="flex items-center space-x-2">
            <div className="px-3 py-1 bg-gray-100 rounded-lg text-sm text-gray-600">
              {filteredMetrics.length} / {metrics.length} requests
            </div>
          </div>
        </div>

        <div className="flex flex-wrap gap-3">
          {/* Search */}
          <div className="flex-1 min-w-[200px]">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
              <input
                type="text"
                placeholder="Search by path, user, agent, or request ID..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full pl-10 pr-4 py-2 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-sm"
              />
            </div>
          </div>

          {/* Status Filter */}
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-4 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          >
            <option value="all">All Status</option>
            <option value="success">Success (2xx)</option>
            <option value="error">Error (4xx, 5xx)</option>
          </select>

          {/* Method Filter */}
          <select
            value={methodFilter}
            onChange={(e) => setMethodFilter(e.target.value)}
            className="px-4 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          >
            <option value="all">All Methods</option>
            {uniqueMethods.map(method => (
              <option key={method} value={method}>{method}</option>
            ))}
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead className="bg-gray-50 border-b border-gray-200">
            <tr>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Time
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Method
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Path
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Status
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Response Time
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                User / Agent
              </th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Size
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {filteredMetrics.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-6 py-12 text-center text-gray-500">
                  <div className="flex flex-col items-center">
                    <AlertCircle className="w-12 h-12 text-gray-300 mb-3" />
                    <p className="text-sm">No requests found</p>
                    <p className="text-xs text-gray-400 mt-1">
                      {searchTerm || statusFilter !== 'all' || methodFilter !== 'all' 
                        ? 'Try adjusting your filters'
                        : 'Waiting for incoming requests...'}
                    </p>
                  </div>
                </td>
              </tr>
            ) : (
              filteredMetrics.map((metric) => (
                <tr key={metric.request_id} className="hover:bg-gray-50 transition-colors">
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    {formatTime(metric.requested_at)}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className={cn(
                      "px-2 py-1 text-xs font-medium rounded",
                      getMethodColor(metric.method)
                    )}>
                      {metric.method}
                    </span>
                  </td>
                  <td className="px-6 py-4">
                    <div className="text-sm text-gray-900 truncate max-w-xs" title={metric.path}>
                      {metric.path}
                    </div>
                    {metric.error_type && (
                      <div className="text-xs text-red-600 mt-1">
                        {metric.error_type}
                      </div>
                    )}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className={cn(
                      "px-2 py-1 text-xs font-medium rounded",
                      getStatusColor(metric.status_code)
                    )}>
                      {metric.status_code}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <div className="flex items-center space-x-1">
                      <Clock className="w-3 h-3 text-gray-400" />
                      <span className={cn("text-sm font-medium", getResponseTimeColor(metric.response_time_ms))}>
                        {metric.response_time_ms.toFixed(1)} ms
                      </span>
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <div className="text-sm">
                      {metric.user_id && (
                        <div className="text-gray-900" title={metric.user_id}>
                          {metric.user_id.substring(0, 8)}...
                        </div>
                      )}
                      {metric.agent_id && (
                        <div className="text-gray-500 text-xs" title={metric.agent_id}>
                          Agent: {metric.agent_id.substring(0, 8)}...
                        </div>
                      )}
                      {!metric.user_id && !metric.agent_id && (
                        <span className="text-gray-400">-</span>
                      )}
                    </div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    <div className="text-xs">
                      <div>↓ {metric.request_size_bytes} B</div>
                      <div>↑ {metric.response_size_bytes} B</div>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};