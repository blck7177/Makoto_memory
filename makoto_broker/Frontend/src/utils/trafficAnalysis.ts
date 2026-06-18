/**
 * Traffic data analysis utilities
 * 前端流量数据分析工具
 */

import type { TrafficMetrics } from '../types/traffic';

export interface AnalyzedTrafficData {
  // 总体统计
  totalRequests: number;
  avgResponseTime: number;
  minResponseTime: number;
  maxResponseTime: number;
  medianResponseTime: number;
  p95ResponseTime: number;
  p99ResponseTime: number;
  
  // 数据传输
  totalRequestBytes: number;
  totalResponseBytes: number;
  avgRequestSize: number;
  avgResponseSize: number;
  
  // 错误统计
  errorCount: number;
  errorRate: number;
  serverErrorCount: number;
  clientErrorCount: number;
  
  // 状态码分布
  statusDistribution: Map<number, number>;
  
  // 端点统计
  endpointStats: Map<string, {
    count: number;
    avgResponseTime: number;
    maxResponseTime: number;
    minResponseTime: number;
    errorCount: number;
  }>;
  
  // 方法分布
  methodDistribution: Map<string, number>;
  
  // 用户活动
  activeUsers: Set<string>;
  activeAgents: Set<string>;
  
  // 时间序列数据（按分钟聚合）
  timeSeries: Array<{
    timestamp: string;
    count: number;
    avgResponseTime: number;
    errorCount: number;
  }>;
  
  // 慢查询
  slowQueries: TrafficMetrics[];
  
  // 原始数据
  rawData: TrafficMetrics[];
}

/**
 * 分析流量数据
 */
export function analyzeTrafficData(
  rawMetrics: TrafficMetrics[],
  slowThresholdMs: number = 1000
): AnalyzedTrafficData {
  if (!rawMetrics || rawMetrics.length === 0) {
    return getEmptyAnalysis();
  }
  
  // 排序响应时间用于计算百分位
  const responseTimes = rawMetrics
    .map(m => m.response_time_ms)
    .filter(t => t !== null && t !== undefined)
    .sort((a, b) => a - b);
  
  // 基础统计
  const totalRequests = rawMetrics.length;
  const avgResponseTime = responseTimes.reduce((sum, t) => sum + t, 0) / responseTimes.length || 0;
  const minResponseTime = responseTimes[0] || 0;
  const maxResponseTime = responseTimes[responseTimes.length - 1] || 0;
  const medianResponseTime = getPercentile(responseTimes, 50);
  const p95ResponseTime = getPercentile(responseTimes, 95);
  const p99ResponseTime = getPercentile(responseTimes, 99);
  
  // 数据传输统计
  const totalRequestBytes = rawMetrics.reduce((sum, m) => sum + (m.request_size_bytes || 0), 0);
  const totalResponseBytes = rawMetrics.reduce((sum, m) => sum + (m.response_size_bytes || 0), 0);
  const avgRequestSize = totalRequestBytes / totalRequests || 0;
  const avgResponseSize = totalResponseBytes / totalRequests || 0;
  
  // 错误统计
  const errorMetrics = rawMetrics.filter(m => m.status_code >= 400);
  const errorCount = errorMetrics.length;
  const errorRate = (errorCount / totalRequests) * 100;
  const serverErrorCount = rawMetrics.filter(m => m.status_code >= 500).length;
  const clientErrorCount = rawMetrics.filter(m => m.status_code >= 400 && m.status_code < 500).length;
  
  // 状态码分布
  const statusDistribution = new Map<number, number>();
  rawMetrics.forEach(m => {
    const count = statusDistribution.get(m.status_code) || 0;
    statusDistribution.set(m.status_code, count + 1);
  });
  
  // 端点统计
  const endpointStats = new Map<string, any>();
  rawMetrics.forEach(m => {
    const key = `${m.method} ${m.path}`;
    const existing = endpointStats.get(key) || {
      count: 0,
      responseTimes: [],
      errorCount: 0
    };
    
    existing.count++;
    existing.responseTimes.push(m.response_time_ms);
    if (m.status_code >= 400) existing.errorCount++;
    
    endpointStats.set(key, existing);
  });
  
  // 计算端点的聚合统计
  endpointStats.forEach((stats, key) => {
    const times = stats.responseTimes.sort((a: number, b: number) => a - b);
    endpointStats.set(key, {
      count: stats.count,
      avgResponseTime: times.reduce((sum: number, t: number) => sum + t, 0) / times.length,
      maxResponseTime: times[times.length - 1],
      minResponseTime: times[0],
      errorCount: stats.errorCount
    });
  });
  
  // 方法分布
  const methodDistribution = new Map<string, number>();
  rawMetrics.forEach(m => {
    const count = methodDistribution.get(m.method) || 0;
    methodDistribution.set(m.method, count + 1);
  });
  
  // 活跃用户和代理
  const activeUsers = new Set<string>();
  const activeAgents = new Set<string>();
  rawMetrics.forEach(m => {
    if (m.user_id) activeUsers.add(m.user_id);
    if (m.agent_id) activeAgents.add(m.agent_id);
  });
  
  // 时间序列数据（按分钟聚合）
  const timeSeries = aggregateTimeSeries(rawMetrics);
  
  // 慢查询
  const slowQueries = rawMetrics
    .filter(m => m.response_time_ms > slowThresholdMs)
    .sort((a, b) => b.response_time_ms - a.response_time_ms)
    .slice(0, 100); // 最多返回100个慢查询
  
  return {
    totalRequests,
    avgResponseTime,
    minResponseTime,
    maxResponseTime,
    medianResponseTime,
    p95ResponseTime,
    p99ResponseTime,
    totalRequestBytes,
    totalResponseBytes,
    avgRequestSize,
    avgResponseSize,
    errorCount,
    errorRate,
    serverErrorCount,
    clientErrorCount,
    statusDistribution,
    endpointStats,
    methodDistribution,
    activeUsers,
    activeAgents,
    timeSeries,
    slowQueries,
    rawData: rawMetrics
  };
}

/**
 * 计算百分位数
 */
function getPercentile(sortedArray: number[], percentile: number): number {
  if (sortedArray.length === 0) return 0;
  
  const index = Math.ceil((percentile / 100) * sortedArray.length) - 1;
  return sortedArray[Math.max(0, Math.min(index, sortedArray.length - 1))];
}

/**
 * 按时间聚合数据
 */
function aggregateTimeSeries(metrics: TrafficMetrics[]): Array<{
  timestamp: string;
  count: number;
  avgResponseTime: number;
  errorCount: number;
}> {
  const grouped = new Map<string, TrafficMetrics[]>();
  
  // 按分钟分组
  metrics.forEach(m => {
    const date = new Date(m.requested_at);
    const minute = new Date(
      date.getFullYear(),
      date.getMonth(),
      date.getDate(),
      date.getHours(),
      date.getMinutes()
    ).toISOString();
    
    const group = grouped.get(minute) || [];
    group.push(m);
    grouped.set(minute, group);
  });
  
  // 计算每分钟的统计
  const result: Array<any> = [];
  grouped.forEach((group, timestamp) => {
    const responseTimes = group.map(m => m.response_time_ms);
    const avgResponseTime = responseTimes.reduce((sum, t) => sum + t, 0) / responseTimes.length;
    const errorCount = group.filter(m => m.status_code >= 400).length;
    
    result.push({
      timestamp,
      count: group.length,
      avgResponseTime,
      errorCount
    });
  });
  
  // 按时间排序
  return result.sort((a, b) => a.timestamp.localeCompare(b.timestamp));
}

/**
 * 获取空的分析结果
 */
function getEmptyAnalysis(): AnalyzedTrafficData {
  return {
    totalRequests: 0,
    avgResponseTime: 0,
    minResponseTime: 0,
    maxResponseTime: 0,
    medianResponseTime: 0,
    p95ResponseTime: 0,
    p99ResponseTime: 0,
    totalRequestBytes: 0,
    totalResponseBytes: 0,
    avgRequestSize: 0,
    avgResponseSize: 0,
    errorCount: 0,
    errorRate: 0,
    serverErrorCount: 0,
    clientErrorCount: 0,
    statusDistribution: new Map(),
    endpointStats: new Map(),
    methodDistribution: new Map(),
    activeUsers: new Set(),
    activeAgents: new Set(),
    timeSeries: [],
    slowQueries: [],
    rawData: []
  };
}

/**
 * 格式化字节大小
 */
export function formatBytes(bytes: number): string {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
}

/**
 * 格式化大数字
 */
export function formatNumber(num: number): string {
  if (num >= 1000000) return `${(num / 1000000).toFixed(1)}M`;
  if (num >= 1000) return `${(num / 1000).toFixed(1)}K`;
  return num.toString();
}