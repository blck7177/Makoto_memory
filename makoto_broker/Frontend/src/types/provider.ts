/**
 * Provider Service Type Definitions
 */

export interface ProviderCapabilities {
  tts?: boolean;
  embedding?: boolean;
}

export interface ProviderModels {
  tts?: string[];
  embedding?: string[];
}

export interface ProviderInfo {
  provider_id: string;
  provider_name: string;
  internal_ip: string;
  port: number;
  provider_description?: string;
  capabilities?: ProviderCapabilities;
  models?: ProviderModels;
  registered_at: string;
  last_seen: string;
  status: 'registered' | 'confirmed' | 'active' | 'inactive';
  confirmed: boolean;
  confirmed_at?: string;
  uptime_seconds?: number;
  cpu_usage?: number;
  memory_usage?: number;
  service_stats?: {
    tts_requests?: number;
    embedding_requests?: number;
    active_connections?: number;
  };
  last_report?: string;
}

export interface ProviderReport {
  provider_id: string;
  uptime_seconds: number;
  cpu_usage?: number;
  memory_usage?: number;
  service_stats?: {
    tts_requests: number;
    embedding_requests: number;
    active_connections: number;
  };
  reported_at: string;
}

export interface ProviderSummary {
  total_registered: number;
  active_providers: number;
  confirmed_providers: number;
  inactive_providers: number;
  available_tts_models: string[];
  available_embedding_models: string[];
  providers: ProviderInfo[];
}