/**
 * Provider Monitoring Type Definitions
 * Matches the backend API responses from admin_routes.py
 */

// Container types
export interface ContainerMetrics {
  request_count: number;
  error_count: number;
  success_rate: number;
  avg_latency: number;
  p95_latency: number;
  p99_latency: number;
}

export interface ContainerResources {
  cpu_percent: number;
  memory_mb: number;
  gpu_percent?: number | null;
  gpu_memory_mb?: number | null;
}

export interface ProviderContainer {
  container_id: string;
  container_type: string;
  container_name: string;
  model_name?: string;
  status: 'idle' | 'working' | 'overloaded' | 'error' | 'offline';
  metrics: ContainerMetrics;
  resources: ContainerResources;
  queue_size: number;
  active_requests: number;
  capacity: number; // 0-1
  last_seen: string;
  uptime_seconds?: number | null;
}

// Provider types
export interface ProviderCapabilities {
  tts: boolean;
  stt: boolean;
  embedding: boolean;
  nlp: boolean;
  vision: boolean;
  custom?: Record<string, any>;
}

export interface ProviderModels {
  tts?: string[];
  stt?: string[];
  embedding?: string[];
  nlp?: string[];
  vision?: string[];
}

export interface ProviderMetrics {
  total_requests: number;  // Recent requests (e.g., last hour)
  total_errors: number;  // Recent errors (e.g., last hour)
  cumulative_total_requests: number;  // All-time total requests
  cumulative_total_errors: number;  // All-time total errors
  success_rate: number; // 0-1
  avg_latency: number;  // Recent average latency
  all_time_avg_latency: number;  // All-time average latency
  p95_latency: number;
  p99_latency: number;
  requests_per_second: number;
  errors_per_second: number;
}

export interface ProviderResources {
  total_cpu_percent: number;
  total_memory_mb: number;
  avg_cpu_percent: number;
  avg_memory_mb: number;
  total_gpu_percent?: number | null;
  total_gpu_memory_mb?: number | null;
}

export interface ProviderAlert {
  alert_type: 'offline' | 'high_error_rate' | 'high_latency' | 'resource_exhaustion';
  severity: 'critical' | 'warning' | 'info';
  message: string;
  timestamp?: string;
}

export interface Provider {
  provider_id: string;
  provider_name: string;
  description?: string;
  internal_ip: string;
  port: number;
  status: 'active' | 'inactive' | 'offline' | 'unhealthy' | 'unknown';
  health_score: number; // 0-100
  capabilities: ProviderCapabilities;
  models: ProviderModels;
  container_count: number;
  active_containers: number;
  containers: ProviderContainer[];
  metrics: ProviderMetrics;
  resources: ProviderResources;
  alerts: ProviderAlert[];
  registered_at: string;
  last_seen: string;
  confirmed: boolean;
}

// Dashboard response types
export interface DashboardSummary {
  total_providers: number;
  active_providers: number;
  offline_providers: number;
  unhealthy_providers: number;
  total_containers: number;
  active_containers: number;
  system_health: 'healthy' | 'degraded' | 'critical' | 'unknown';
  total_requests_24h: number;
  total_errors_24h: number;
  avg_success_rate: number;
  avg_latency_ms: number;
}

export interface ProviderDashboardResponse {
  providers: Provider[];
  summary: DashboardSummary;
  generated_at: string;
}

// Detailed status response
export interface ProviderDetailedStatusResponse {
  provider: Provider;
  recent_activity: Array<{
    timestamp: string;
    event_type: string;
    description: string;
  }>;
  performance_trend: 'improving' | 'degrading' | 'stable';
  uptime_percentage: number; // 0-100
  mttr: number; // Mean time to recovery in minutes
  mtbf: number; // Mean time between failures in hours
  recommendations: string[];
}

// Health overview response
export interface HealthOverviewResponse {
  overall_health: 'healthy' | 'degraded' | 'critical';
  health_score: number; // 0-100
  active_alerts: number;
  critical_alerts: number;
  warning_alerts: number;
  providers_health: Record<string, string>; // provider_id -> health_status
  recommendations: string[];
}

// Container performance response
export interface ContainerPerformance {
  container_id: string;
  provider_id: string;
  container_type: string;
  performance_score: number; // 0-100
  metrics: ContainerMetrics;
  rank: number;
}

// Time series data
export interface TimeSeriesDataPoint {
  timestamp: string;
  value: number;
  container_id?: string;
}

export interface TimeSeriesMetricsResponse {
  provider_id: string;
  metric_name: 'requests' | 'errors' | 'latency' | 'cpu' | 'memory';
  time_range: '1h' | '6h' | '24h' | '7d';
  interval: '1m' | '5m' | '1h' | '1d';
  data_points: TimeSeriesDataPoint[];
  aggregation: 'avg' | 'sum' | 'max' | 'min';
}

// Real-time stats
export interface RealtimeStatsResponse {
  timestamp: string;
  requests_per_second: number;
  errors_per_second: number;
  avg_latency_ms: number;
  active_requests: number;
  queued_requests: number;
  active_providers: number;
  active_containers: number;
  trending: 'increasing' | 'decreasing' | 'stable';
}

// Resource utilization
export interface ResourceProvider {
  provider_id: string;
  provider_name: string;
  avg_cpu: number;
  total_memory: number;
  avg_gpu: number;
  total_gpu_memory: number;
  container_count: number;
}

export interface ResourceSummaryResponse {
  timestamp: string;
  providers: ResourceProvider[];
  total_cpu_cores_used: number;
  total_memory_gb_used: number;
  total_gpu_count: number;
  total_gpu_memory_gb_used: number;
  resource_efficiency: number; // 0-100
}

// Request parameters
export interface TimeSeriesMetricsParams {
  provider_id: string;
  metric_name: 'requests' | 'errors' | 'latency' | 'cpu' | 'memory';
  time_range?: '1h' | '6h' | '24h' | '7d';
  interval?: '1m' | '5m' | '1h' | '1d';
}

// Filter types
export interface ProviderFilters {
  status?: ('active' | 'inactive' | 'offline' | 'unhealthy')[];
  capabilities?: string[];
  minHealthScore?: number;
  hasAlerts?: boolean;
}

export interface ContainerFilters {
  status?: ('idle' | 'working' | 'overloaded' | 'error' | 'offline')[];
  container_type?: string[];
  minPerformanceScore?: number;
  provider_id?: string;
}