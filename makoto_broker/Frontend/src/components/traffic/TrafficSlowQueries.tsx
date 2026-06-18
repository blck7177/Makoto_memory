import React from 'react';
import { Clock, AlertTriangle, RefreshCw, TrendingUp } from 'lucide-react';
import { cn } from '../../utils/helpers';
import type { TrafficMetrics } from '../../types/traffic';

interface TrafficSlowQueriesProps {
  slowQueries: TrafficMetrics[];
  onRefresh: () => void;
  isLoading: boolean;
}

export const TrafficSlowQueries: React.FC<TrafficSlowQueriesProps> = ({ 
  slowQueries, 
  onRefresh, 
  isLoading 
}) => {
  const formatTime = (timestamp: string) => {
    const date = new Date(timestamp);
    return date.toLocaleString();
  };

  const getResponseTimeColor = (ms: number) => {
    if (ms < 1000) return 'text-yellow-600 bg-yellow-50';
    if (ms < 3000) return 'text-orange-600 bg-orange-50';
    if (ms < 5000) return 'text-red-600 bg-red-50';
    return 'text-red-800 bg-red-100';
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

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white rounded-xl shadow-soft p-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 bg-red-100 rounded-lg flex items-center justify-center">
              <AlertTriangle className="w-5 h-5 text-red-600" />
            </div>
            <div>
              <h3 className="text-lg font-semibold text-gray-900">Slow Queries</h3>
              <p className="text-sm text-gray-500">
                Requests exceeding 1000ms • Found {slowQueries.length} slow queries
              </p>
            </div>
          </div>
          
          <button
            onClick={onRefresh}
            disabled={isLoading}
            className="flex items-center space-x-2 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <RefreshCw className={cn("w-4 h-4", isLoading && "animate-spin")} />
            <span>{isLoading ? 'Loading...' : 'Refresh'}</span>
          </button>
        </div>
      </div>

      {/* Slow Queries List */}
      <div className="bg-white rounded-xl shadow-soft overflow-hidden">
        {isLoading ? (
          <div className="p-12 text-center">
            <RefreshCw className="w-8 h-8 text-gray-400 animate-spin mx-auto mb-3" />
            <p className="text-gray-500">Loading slow queries...</p>
          </div>
        ) : slowQueries.length === 0 ? (
          <div className="p-12 text-center">
            <Clock className="w-12 h-12 text-gray-300 mx-auto mb-3" />
            <p className="text-gray-500">No slow queries found</p>
            <p className="text-sm text-gray-400 mt-1">
              All requests are responding within 1000ms
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Time
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Response Time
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
                    User / Agent
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {slowQueries.map((query) => (
                  <tr key={query.request_id} className="hover:bg-gray-50 transition-colors">
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {formatTime(query.requested_at)}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="flex items-center space-x-2">
                        <span className={cn(
                          "px-2 py-1 text-sm font-medium rounded",
                          getResponseTimeColor(query.response_time_ms)
                        )}>
                          {query.response_time_ms.toFixed(1)} ms
                        </span>
                        {query.response_time_ms > 3000 && (
                          <TrendingUp className="w-4 h-4 text-red-500" />
                        )}
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={cn(
                        "px-2 py-1 text-xs font-medium rounded",
                        getMethodColor(query.method)
                      )}>
                        {query.method}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <div className="text-sm text-gray-900 truncate max-w-xs" title={query.path}>
                        {query.path}
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={cn(
                        "px-2 py-1 text-xs font-medium rounded",
                        query.status_code >= 200 && query.status_code < 300
                          ? "bg-green-100 text-green-700"
                          : query.status_code >= 400
                          ? "bg-red-100 text-red-700"
                          : "bg-gray-100 text-gray-700"
                      )}>
                        {query.status_code}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm">
                      {query.user_id && (
                        <div className="text-gray-900" title={query.user_id}>
                          {query.user_id.substring(0, 8)}...
                        </div>
                      )}
                      {query.agent_id && (
                        <div className="text-gray-500 text-xs" title={query.agent_id}>
                          Agent: {query.agent_id.substring(0, 8)}...
                        </div>
                      )}
                      {!query.user_id && !query.agent_id && (
                        <span className="text-gray-400">-</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};