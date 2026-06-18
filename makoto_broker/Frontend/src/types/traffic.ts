// Traffic monitoring types
export interface TrafficMetrics {
  request_id: string;
  method: string;
  path: string;
  status_code: number;
  response_time_ms: number;
  request_size_bytes: number;
  response_size_bytes: number;
  user_id?: string;
  agent_id?: string;
  auth_type?: string;
  client_ip?: string;
  error_type?: string;
  error_message?: string;
  requested_at: string;
}

export interface TrafficSummary {
  time_period: {
    hours: number;
    from: string;
    to: string;
  };
  overall: {
    total_requests: number;
    avg_response_time_ms: number;
    min_response_time_ms: number;
    max_response_time_ms: number;
    median_response_time_ms: number;
    p95_response_time_ms: number;
    p99_response_time_ms: number;
    avg_request_size_bytes: number;
    avg_response_size_bytes: number;
    total_request_bytes: number;
    total_response_bytes: number;
    error_rate_percent: number;
    server_error_rate_percent: number;
  };
  status_distribution: Array<{
    status_code: number;
    count: number;
  }>;
  top_endpoints: Array<{
    path: string;
    method: string;
    request_count: number;
    avg_response_time_ms: number;
    max_response_time_ms: number;
  }>;
  top_users: Array<{
    user_id: string;
    request_count: number;
    unique_endpoints: number;
  }>;
  top_agents: Array<{
    agent_id: string;
    request_count: number;
    avg_response_time_ms: number;
  }>;
}

export interface EndpointAnalysis {
  endpoint: {
    path: string;
    method?: string;
  };
  time_period: {
    hours: number;
    from: string;
    to: string;
  };
  statistics: {
    total_requests: number;
    avg_response_time_ms: number;
    min_response_time_ms: number;
    max_response_time_ms: number;
    median_response_time_ms: number;
    p95_response_time_ms: number;
    error_count: number;
    error_rate_percent: number;
  };
  hourly_distribution: Array<{
    hour: string;
    request_count: number;
    avg_response_time_ms: number;
  }>;
  status_distribution: Array<{
    status_code: number;
    count: number;
  }>;
  errors: Array<{
    error_type: string;
    error_message: string;
    count: number;
  }>;
}

export interface SlowQuery {
  request_id: string;
  method: string;
  path: string;
  response_time_ms: number;
  status_code: number;
  user_id?: string;
  agent_id?: string;
  requested_at: string;
}

export interface WebSocketMessage {
  type: 'connected' | 'metrics' | 'summary' | 'alert' | 'ping' | 'pong' | 'subscribed' | 'initial_data';
  data?: TrafficMetrics | TrafficSummary | any;
  message?: string;
  timestamp: string;
}