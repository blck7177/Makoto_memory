import React, { useMemo } from 'react';
import {
  LineChart, Line, AreaChart, Area, PieChart, Pie,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell
} from 'recharts';
import { TrendingUp, Clock, AlertCircle, Activity } from 'lucide-react';
import type { AnalyzedTrafficData } from '../../utils/trafficAnalysis';

interface TrafficChartsProps {
  analyzedData: AnalyzedTrafficData | null;
}

export const TrafficCharts: React.FC<TrafficChartsProps> = ({ analyzedData }) => {
  const [hideAdminEndpoints, setHideAdminEndpoints] = React.useState(false);
  // Format time series data for charts
  const timeSeriesData = useMemo(() => {
    if (!analyzedData?.timeSeries) return [];
    
    return analyzedData.timeSeries.map(item => ({
      time: new Date(item.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      count: item.count,
      avgResponseTime: Math.round(item.avgResponseTime * 10) / 10,
      errorRate: item.count > 0 ? (item.errorCount / item.count * 100) : 0
    }));
  }, [analyzedData]);

  // Status distribution for pie chart
  const statusDistribution = useMemo(() => {
    if (!analyzedData?.statusDistribution) return [];
    
    const grouped = new Map<string, { count: number; codes: number[] }>();
    analyzedData.statusDistribution.forEach((count, statusCode) => {
      const category = `${Math.floor(statusCode / 100)}xx`;
      const existing = grouped.get(category) || { count: 0, codes: [] };
      existing.count += count;
      existing.codes.push(statusCode);
      grouped.set(category, existing);
    });
    
    // Sort by status code category and prepare data
    const sortedEntries = Array.from(grouped.entries())
      .sort((a, b) => a[0].localeCompare(b[0]));
    
    return sortedEntries.map(([name, data]) => ({
      name,
      value: data.count,
      codes: data.codes
    }));
  }, [analyzedData]);

  // Top endpoints for table
  const topEndpoints = useMemo(() => {
    if (!analyzedData?.endpointStats) return [];
    
    let endpoints = Array.from(analyzedData.endpointStats.entries());
    
    // Filter out admin endpoints if hideAdminEndpoints is true
    if (hideAdminEndpoints) {
      endpoints = endpoints.filter(([name]) => {
        // Extract path from "METHOD /path" format
        const pathMatch = name.match(/^\w+\s+(.+)$/);
        const path = pathMatch ? pathMatch[1] : name;
        return !path.startsWith('/admin');
      });
    }
    
    return endpoints
      .sort((a, b) => b[1].count - a[1].count)
      .slice(0, 10)
      .map(([name, stats]) => ({
        name: name.length > 40 ? name.substring(0, 37) + '...' : name,
        fullName: name,
        requests: stats.count,
        avgTime: Math.round(stats.avgResponseTime * 10) / 10,
      }));
  }, [analyzedData, hideAdminEndpoints]);

  // Method distribution data
  const methodDistribution = useMemo(() => {
    if (!analyzedData?.methodDistribution) return [];
    
    return Array.from(analyzedData.methodDistribution.entries()).map(([method, count]) => ({
      name: method,
      value: count
    }));
  }, [analyzedData]);

  // Better color mapping for status codes
  const getStatusColor = (name: string) => {
    switch(name) {
      case '2xx': return '#10b981'; // Green for success
      case '3xx': return '#3b82f6'; // Blue for redirects  
      case '4xx': return '#f59e0b'; // Yellow/Orange for client errors
      case '5xx': return '#ef4444'; // Red for server errors
      default: return '#6b7280';   // Gray for others
    }
  };

  if (!analyzedData) {
    return (
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {[1, 2, 3, 4].map(i => (
          <div key={i} className="bg-white rounded-xl shadow-soft p-6 animate-pulse">
            <div className="h-6 bg-gray-200 rounded w-1/3 mb-4"></div>
            <div className="h-64 bg-gray-100 rounded"></div>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Response Time Trend */}
      <div className="bg-white rounded-xl shadow-soft p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center space-x-2">
            <Clock className="w-5 h-5 text-blue-600" />
            <h3 className="text-lg font-semibold text-gray-900">Response Time Trend</h3>
          </div>
          <div className="text-sm text-gray-500">{timeSeriesData.length} data points</div>
        </div>
        <ResponsiveContainer width="100%" height={250}>
          <LineChart data={timeSeriesData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
            <XAxis dataKey="time" stroke="#6b7280" fontSize={12} />
            <YAxis stroke="#6b7280" fontSize={12} />
            <YAxis yAxisId="right" orientation="right" stroke="#ef4444" fontSize={12} />
            <Tooltip />
            <Legend />
            <Line 
              type="monotone" 
              dataKey="avgResponseTime" 
              stroke="#3b82f6" 
              name="Avg Response Time (ms)"
              strokeWidth={2}
              dot={false}
            />
            <Line 
              type="monotone" 
              dataKey="errorRate" 
              stroke="#ef4444" 
              name="Error Rate (%)"
              strokeWidth={2}
              dot={false}
              yAxisId="right"
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Request Volume */}
      <div className="bg-white rounded-xl shadow-soft p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center space-x-2">
            <Activity className="w-5 h-5 text-green-600" />
            <h3 className="text-lg font-semibold text-gray-900">Request Volume</h3>
          </div>
          <div className="text-sm text-gray-500">Requests per minute</div>
        </div>
        <ResponsiveContainer width="100%" height={250}>
          <AreaChart data={timeSeriesData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
            <XAxis dataKey="time" stroke="#6b7280" fontSize={12} />
            <YAxis stroke="#6b7280" fontSize={12} />
            <Tooltip />
            <Area 
              type="monotone" 
              dataKey="count" 
              stroke="#10b981" 
              fill="#10b981" 
              fillOpacity={0.3}
              name="Requests"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Status Distribution and Top Endpoints in same row */}
      <div className="bg-white rounded-xl shadow-soft p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center space-x-2">
              <AlertCircle className="w-5 h-5 text-yellow-600" />
              <h3 className="text-lg font-semibold text-gray-900">Status Distribution</h3>
            </div>
          </div>
        <div className="flex flex-col items-center">
          <ResponsiveContainer width="100%" height={350}>
            <PieChart>
              <Pie
                data={statusDistribution}
                cx="50%"
                cy="50%"
                innerRadius={70}
                outerRadius={110}
                paddingAngle={2}
                dataKey="value"
              >
                  {statusDistribution.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={getStatusColor(entry.name)} />
                  ))}
                </Pie>
                <Tooltip 
                  formatter={(value: number) => `${value} requests`}
                  contentStyle={{ backgroundColor: 'white', border: '1px solid #e5e7eb', borderRadius: '8px' }}
                />
              </PieChart>
            </ResponsiveContainer>
            
          {/* Legend with counts */}
          <div className="w-full space-y-2 mt-6 px-8">
            {statusDistribution.map((entry, index) => {
              const percentage = analyzedData ? (entry.value / analyzedData.totalRequests * 100).toFixed(1) : 0;
              return (
                <div key={index} className="flex items-center justify-between px-4 py-2 rounded hover:bg-gray-50">
                  <div className="flex items-center space-x-2">
                    <div 
                      className="w-3 h-3 rounded-full" 
                      style={{ backgroundColor: getStatusColor(entry.name) }}
                    />
                    <span className="text-sm font-medium text-gray-700">{entry.name}</span>
                  </div>
                  <div className="text-right">
                    <span className="text-sm font-semibold text-gray-900">{entry.value}</span>
                    <span className="text-xs text-gray-500 ml-1">({percentage}%)</span>
                  </div>
                </div>
              );
            })}
            {statusDistribution.length === 0 && (
              <div className="text-sm text-gray-400 text-center">No data available</div>
            )}
          </div>
          <div className="text-sm text-gray-500 mt-4 text-center font-medium">
            Total: {analyzedData?.totalRequests || 0} requests
          </div>
        </div>
      </div>

      {/* Top Endpoints */}
      <div className="bg-white rounded-xl shadow-soft p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center space-x-2">
            <TrendingUp className="w-5 h-5 text-purple-600" />
            <h3 className="text-lg font-semibold text-gray-900">Top Endpoints</h3>
          </div>
          <div className="flex items-center space-x-4">
            <button
              onClick={() => setHideAdminEndpoints(!hideAdminEndpoints)}
              className={`px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${
                hideAdminEndpoints 
                  ? 'bg-purple-100 text-purple-700 hover:bg-purple-200' 
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              }`}
            >
              {hideAdminEndpoints ? '✓ Hiding /admin' : 'Hide /admin'}
            </button>
            <div className="text-sm text-gray-500">By request count</div>
          </div>
        </div>
        {topEndpoints.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">#</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Endpoint</th>
                  <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">Requests</th>
                  <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">Avg Time (ms)</th>
                  <th className="px-4 py-3 text-center text-xs font-medium text-gray-500 uppercase tracking-wider">Trend</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {topEndpoints.map((endpoint, index) => {
                  const isHighTraffic = endpoint.requests > 100;
                  const isSlowEndpoint = endpoint.avgTime > 1000;
                  return (
                    <tr key={index} className="hover:bg-gray-50 transition-colors">
                      <td className="px-4 py-3 text-sm text-gray-500">{index + 1}</td>
                      <td className="px-4 py-3">
                        <div className="text-sm font-medium text-gray-900" title={endpoint.fullName || endpoint.name}>
                          {endpoint.name}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <span className={`text-sm font-semibold ${isHighTraffic ? 'text-purple-600' : 'text-gray-700'}`}>
                          {endpoint.requests.toLocaleString()}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <span className={`text-sm font-medium ${
                          isSlowEndpoint ? 'text-red-600' : endpoint.avgTime > 500 ? 'text-yellow-600' : 'text-green-600'
                        }`}>
                          {endpoint.avgTime.toFixed(1)}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-center">
                        <div className="w-full bg-gray-200 rounded-full h-2">
                          <div 
                            className="bg-purple-500 h-2 rounded-full transition-all"
                            style={{ width: `${(endpoint.requests / topEndpoints[0].requests) * 100}%` }}
                          />
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="h-[250px] flex items-center justify-center text-gray-400">
            No endpoint data available
          </div>
        )}
      </div>
    </div>
  );
};