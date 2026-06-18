import React, { useState, useMemo } from 'react';
import { TrendingUp, Clock, AlertCircle, BarChart3 } from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { cn } from '../../utils/helpers';
import type { AnalyzedTrafficData } from '../../utils/trafficAnalysis';
import type { TrafficMetrics } from '../../types/traffic';

interface TrafficEndpointAnalysisProps {
  analyzedData: AnalyzedTrafficData | null;
  timeRange: number;
}

export const TrafficEndpointAnalysis: React.FC<TrafficEndpointAnalysisProps> = ({ analyzedData, timeRange }) => {
  const [selectedEndpoint, setSelectedEndpoint] = useState('');
  const [selectedMethod, setSelectedMethod] = useState('');

  // Get available endpoints from analyzed data
  const availableEndpoints = useMemo(() => {
    if (!analyzedData?.endpointStats) return [];
    
    const endpoints = Array.from(analyzedData.endpointStats.entries())
      .map(([key, stats]) => {
        const [method, ...pathParts] = key.split(' ');
        const path = pathParts.join(' ');
        return { method, path, count: stats.count };
      })
      .sort((a, b) => b.count - a.count)
      .slice(0, 10);
    
    return endpoints;
  }, [analyzedData]);

  // Analyze selected endpoint
  const endpointAnalysis = useMemo(() => {
    if (!selectedEndpoint || !analyzedData) return null;
    
    const key = selectedMethod ? `${selectedMethod} ${selectedEndpoint}` : null;
    
    // Filter metrics for selected endpoint
    const metrics: TrafficMetrics[] = (analyzedData as any).rawData || [];
    const filteredMetrics = metrics.filter((m: TrafficMetrics) => {
      const pathMatch = m.path === selectedEndpoint || m.path.startsWith(selectedEndpoint);
      const methodMatch = !selectedMethod || m.method === selectedMethod;
      return pathMatch && methodMatch;
    });
    
    if (filteredMetrics.length === 0) return null;
    
    // Calculate statistics
    const responseTimes = filteredMetrics.map((m: TrafficMetrics) => m.response_time_ms).sort((a: number, b: number) => a - b);
    const totalRequests = filteredMetrics.length;
    const avgResponseTime = responseTimes.reduce((a, b) => a + b, 0) / totalRequests;
    const p95Index = Math.floor(totalRequests * 0.95);
    const p95ResponseTime = responseTimes[p95Index] || responseTimes[responseTimes.length - 1];
    const errors = filteredMetrics.filter((m: TrafficMetrics) => m.status_code >= 400);
    const errorRate = (errors.length / totalRequests) * 100;
    
    // Status distribution
    const statusMap = new Map<number, number>();
    filteredMetrics.forEach((m: TrafficMetrics) => {
      statusMap.set(m.status_code, (statusMap.get(m.status_code) || 0) + 1);
    });
    
    // Hourly distribution
    const hourlyMap = new Map<string, { count: number; totalTime: number }>();
    filteredMetrics.forEach((m: TrafficMetrics) => {
      const hour = new Date(m.requested_at);
      hour.setMinutes(0, 0, 0);
      const hourKey = hour.toISOString();
      const existing = hourlyMap.get(hourKey) || { count: 0, totalTime: 0 };
      hourlyMap.set(hourKey, {
        count: existing.count + 1,
        totalTime: existing.totalTime + m.response_time_ms
      });
    });
    
    const hourlyData = Array.from(hourlyMap.entries())
      .map(([hour, data]) => ({
        hour,
        request_count: data.count,
        avg_response_time_ms: data.totalTime / data.count
      }))
      .sort((a, b) => a.hour.localeCompare(b.hour));
    
    // Error details
    const errorMap = new Map<string, { type: string; message: string; count: number }>();
    errors.forEach((m: TrafficMetrics) => {
      if (m.error_type) {
        const key = `${m.error_type}:${m.error_message || 'Unknown'}`;
        const existing = errorMap.get(key);
        if (existing) {
          existing.count++;
        } else {
          errorMap.set(key, {
            type: m.error_type,
            message: m.error_message || 'Unknown error',
            count: 1
          });
        }
      }
    });
    
    return {
      statistics: {
        total_requests: totalRequests,
        avg_response_time_ms: avgResponseTime,
        p95_response_time_ms: p95ResponseTime,
        min_response_time_ms: responseTimes[0],
        max_response_time_ms: responseTimes[responseTimes.length - 1],
        error_count: errors.length,
        error_rate_percent: errorRate
      },
      status_distribution: Array.from(statusMap.entries()).map(([status_code, count]) => ({
        status_code,
        count
      })),
      hourly_distribution: hourlyData,
      errors: Array.from(errorMap.values()).map(e => ({
        error_type: e.type,
        error_message: e.message,
        count: e.count
      }))
    };
  }, [selectedEndpoint, selectedMethod, analyzedData]);

  const handleQuickSelect = (endpoint: { path: string; method: string }) => {
    setSelectedEndpoint(endpoint.path);
    setSelectedMethod(endpoint.method);
  };

  return (
    <div className="space-y-6">
      {/* Endpoint Selector */}
      <div className="bg-white rounded-xl shadow-soft p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Endpoint Analysis</h3>
        
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3">
            <div className="flex-1 min-w-[300px]">
              <label className="block text-sm font-medium text-gray-700 mb-1">Endpoint Path</label>
              <input
                type="text"
                placeholder="e.g., /api/users"
                value={selectedEndpoint}
                onChange={(e) => setSelectedEndpoint(e.target.value)}
                className="w-full px-4 py-2 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
            </div>
            
            <div className="min-w-[150px]">
              <label className="block text-sm font-medium text-gray-700 mb-1">Method (Optional)</label>
              <select
                value={selectedMethod}
                onChange={(e) => setSelectedMethod(e.target.value)}
                className="w-full px-4 py-2 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
              >
                <option value="">All Methods</option>
                <option value="GET">GET</option>
                <option value="POST">POST</option>
                <option value="PUT">PUT</option>
                <option value="DELETE">DELETE</option>
                <option value="PATCH">PATCH</option>
              </select>
            </div>
            
            <div className="flex items-end">
              <button
                onClick={() => {}}
                disabled={!selectedEndpoint || !analyzedData}
                className={cn(
                  "px-6 py-2 rounded-lg font-medium transition-colors",
                  selectedEndpoint && analyzedData
                    ? "bg-primary-600 text-white hover:bg-primary-700"
                    : "bg-gray-200 text-gray-400 cursor-not-allowed"
                )}
              >
                Analyze
              </button>
            </div>
          </div>

          {/* Quick Select from available endpoints */}
          {availableEndpoints.length > 0 && (
            <div>
              <p className="text-sm text-gray-600 mb-2">Top endpoints (by request count):</p>
              <div className="flex flex-wrap gap-2">
                {availableEndpoints.map((endpoint, index) => (
                  <button
                    key={index}
                    onClick={() => handleQuickSelect(endpoint)}
                    className="px-3 py-1 text-sm bg-gray-100 hover:bg-gray-200 rounded-lg transition-colors"
                    title={`${endpoint.count} requests`}
                  >
                    {endpoint.method} {endpoint.path}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* No Data Message */}
      {!analyzedData && (
        <div className="bg-gray-50 border border-gray-200 rounded-lg p-8 text-center">
          <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-3" />
          <p className="text-gray-600">No traffic data available. Please refresh the dashboard to load data.</p>
        </div>
      )}

      {/* Analysis Results */}
      {endpointAnalysis && (
        <>
          {/* Statistics Cards */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="bg-white rounded-xl shadow-soft p-6">
              <div className="flex items-center justify-between mb-2">
                <BarChart3 className="w-5 h-5 text-blue-600" />
                <span className="text-2xl font-bold text-gray-900">
                  {endpointAnalysis.statistics.total_requests.toLocaleString()}
                </span>
              </div>
              <p className="text-sm text-gray-600">Total Requests</p>
            </div>

            <div className="bg-white rounded-xl shadow-soft p-6">
              <div className="flex items-center justify-between mb-2">
                <Clock className="w-5 h-5 text-green-600" />
                <span className="text-2xl font-bold text-gray-900">
                  {endpointAnalysis.statistics.avg_response_time_ms.toFixed(1)} ms
                </span>
              </div>
              <p className="text-sm text-gray-600">Avg Response Time</p>
              <p className="text-xs text-gray-400 mt-1">
                P95: {endpointAnalysis.statistics.p95_response_time_ms.toFixed(1)} ms
              </p>
            </div>

            <div className="bg-white rounded-xl shadow-soft p-6">
              <div className="flex items-center justify-between mb-2">
                <AlertCircle className="w-5 h-5 text-red-600" />
                <span className="text-2xl font-bold text-gray-900">
                  {endpointAnalysis.statistics.error_rate_percent.toFixed(2)}%
                </span>
              </div>
              <p className="text-sm text-gray-600">Error Rate</p>
              <p className="text-xs text-gray-400 mt-1">
                {endpointAnalysis.statistics.error_count} errors
              </p>
            </div>

            <div className="bg-white rounded-xl shadow-soft p-6">
              <div className="flex items-center justify-between mb-2">
                <TrendingUp className="w-5 h-5 text-purple-600" />
                <span className="text-2xl font-bold text-gray-900">
                  {endpointAnalysis.statistics.max_response_time_ms.toFixed(0)} ms
                </span>
              </div>
              <p className="text-sm text-gray-600">Max Response Time</p>
              <p className="text-xs text-gray-400 mt-1">
                Min: {endpointAnalysis.statistics.min_response_time_ms.toFixed(1)} ms
              </p>
            </div>
          </div>

          {/* Hourly Distribution Chart */}
          {endpointAnalysis.hourly_distribution.length > 0 && (
            <div className="bg-white rounded-xl shadow-soft p-6">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Hourly Distribution</h3>
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={endpointAnalysis.hourly_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis 
                    dataKey="hour" 
                    stroke="#6b7280" 
                    fontSize={12}
                    tickFormatter={(value) => new Date(value).toLocaleTimeString([], { hour: '2-digit' })}
                  />
                  <YAxis stroke="#6b7280" fontSize={12} />
                  <YAxis yAxisId="right" orientation="right" stroke="#10b981" fontSize={12} />
                  <Tooltip 
                    labelFormatter={(value) => new Date(value).toLocaleString()}
                  />
                  <Legend />
                  <Line 
                    type="monotone" 
                    dataKey="request_count" 
                    stroke="#3b82f6" 
                    name="Request Count"
                    strokeWidth={2}
                  />
                  <Line 
                    type="monotone" 
                    dataKey="avg_response_time_ms" 
                    stroke="#10b981" 
                    name="Avg Response Time (ms)"
                    strokeWidth={2}
                    yAxisId="right"
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Status Distribution and Errors */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Status Distribution */}
            <div className="bg-white rounded-xl shadow-soft p-6">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Status Code Distribution</h3>
              <div className="space-y-2">
                {endpointAnalysis.status_distribution.map((status) => {
                  const percentage = (status.count / endpointAnalysis.statistics.total_requests * 100).toFixed(1);
                  const isSuccess = status.status_code >= 200 && status.status_code < 300;
                  const isError = status.status_code >= 400;
                  
                  return (
                    <div key={status.status_code} className="flex items-center justify-between">
                      <div className="flex items-center space-x-3">
                        <span className={cn(
                          "px-2 py-1 text-xs font-medium rounded",
                          isSuccess ? "bg-green-100 text-green-700" :
                          isError ? "bg-red-100 text-red-700" :
                          "bg-gray-100 text-gray-700"
                        )}>
                          {status.status_code}
                        </span>
                        <div className="flex-1 bg-gray-200 rounded-full h-2 max-w-xs">
                          <div 
                            className={cn(
                              "h-2 rounded-full",
                              isSuccess ? "bg-green-500" :
                              isError ? "bg-red-500" :
                              "bg-gray-500"
                            )}
                            style={{ width: `${percentage}%` }}
                          />
                        </div>
                      </div>
                      <div className="text-sm text-gray-600">
                        {status.count} ({percentage}%)
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Error Details */}
            {endpointAnalysis.errors.length > 0 && (
              <div className="bg-white rounded-xl shadow-soft p-6">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Error Details</h3>
                <div className="space-y-3">
                  {endpointAnalysis.errors.map((error, index) => (
                    <div key={index} className="border-l-4 border-red-500 pl-4 py-2">
                      <div className="font-medium text-red-700">{error.error_type}</div>
                      <div className="text-sm text-gray-600 mt-1">{error.error_message}</div>
                      <div className="text-xs text-gray-400 mt-1">{error.count} occurrences</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};