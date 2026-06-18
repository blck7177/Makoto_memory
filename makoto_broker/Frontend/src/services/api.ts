// Simple fetch-based API client (avoiding axios dependency issues)
import { useAdminAuthStore } from '../stores/adminAuthStore';
import type {
  ApiResponse,
  HealthStatus,
  DatabaseHealthData,
  HealthSummary,
  ConversationData,
  ConversationSubmissionResponse,
  TaskStatus,
  DatabaseInfoResponse,
  DatabaseExtractionResponse,
  DatabaseClearResponse,
  DatabaseClearOptions,
  RegisteredContainer,
  RawMemoryLogResponse,
  DuplicationCheckLogListResponse,
  DuplicationCheckLogResponse,
} from '../types';
import type {
  MemoryGraphRequest,
  MemoryGraphResponse,
  UsersListResponse,
  GraphFilters,
} from '../types/memoryGraph';
import type {
  TrafficSummary,
  TrafficMetrics,
  EndpointAnalysis,
  SlowQuery,
} from '../types/traffic';

// Search related types
export interface SearchRequest {
  query: string;
  search_type: 'topic' | 'schema';
  user_id: string;
  threshold?: number;
  aggregation_strategy?: string;
  auto_search?: boolean;
}

export interface NodeSearchRequest {
  query: string;
  user_id: string;
  threshold?: number;
  limit?: number;
  search_mode?: 'direct' | 'semantic';
  input_type?: 'string' | 'vector';
  start_n?: number;
  lambda_param?: number;
}

export interface LogInspectRequest {
  query?: string;
  user_id?: string;
  time_range_hours?: number;
  limit?: number;
  log_types?: string;
}

export interface LogSearchResult {
  log_type: string;
  session_id: string;
  user_id: string;
  query: string;
  timestamp: string;
  file_path: string;
  summary: Record<string, any>;
}

export interface LogSearchResponse {
  total_found: number;
  results: LogSearchResult[];
  search_query?: string;
  search_user_id?: string;
  time_range_hours: number;
  query_timestamp: string;
}

// Entity Search related types
export interface EntitySearchRequest {
  keywords: string[];
  user_id: string;
  min_nodes?: number;
  max_nodes?: number;
  entity_similarity_threshold?: number;
}

export interface EntitySearchResponse {
  status: string;
  keywords: string[];
  matched_entities: Array<{
    keyword: string;
    entity: string;
    type: string;
    similarity: number;
  }>;
  nodes: any[];
  total_nodes: number;
  message: string;
}

// Agent Query related types
export interface AgentQueryRequest {
  query: string;
  user_id: string;
}

export interface AgentQueryResponse {
  query: string;
  user_id: string;
  results: Array<{
    score: number;
    question: string;
    explanation: string;
    node_id: string;
    node_type?: string;
    metadata: Record<string, any>;
  }>;
  count: number;
  message: string;
}

// Profile related types
export interface ProfileRequest {
  user_id: string;
}

export interface ProfileData {
  identity: string;
  education: string;
  work_and_skill: string;
  location: string;
  relationship: string;
  interest: string;
  lifestyle: string;
  health: string;
  finance: string;
  digital_behavior: string;
  values_beliefs: string;
  aspirations: string;
  generated_at: string;
}

export interface ProfileResponse {
  success: boolean;
  user_id: string;
  profile?: ProfileData;
  message: string;
  task_id?: string;
  generated_at?: string;
  retrieved_at?: string;
}

// Hot Reload related types
export interface HotReloadKeyword {
  keyword: string;
  score: string;
  score_num: number;
  entity_type: string;
  context: string;
  source_ids: number[];
  extracted_at: string;
  source: string;
  entity_label?: string;
  similarity_score?: number;
  keyword_quality?: number;
}

export interface HotReloadMemory {
  success: boolean;
  user_id: string;
  summary: string;
  generated_at: string;
  node_count: string;
  retrieved_at: string;
  keywords?: any[];
  memory_content?: {
    nodes?: Array<{
      id: string;
      label: string;
      type: string;
      content?: string;
      context?: string;
      [key: string]: any;
    }>;
    edges?: Array<{
      source: string;
      target: string;
      relationship?: string;
      [key: string]: any;
    }>;
  };
}

export interface HotReloadStatus {
  user_id: string;
  pipeline_status: string;
  pipeline_started_at?: string;
  pipeline_completed_at?: string;
  pipeline_duration_ms?: number;
  step1?: any;
  step2?: {
    keywords: HotReloadKeyword[];
    all_keywords: HotReloadKeyword[];
    keyword_count: number;
    score_distribution: Record<string, number>;
  };
  step3?: any;
  step4?: any;
  stepx?: {
    should_continue: boolean;
    reason: string;
    new_keywords_count: number;
    new_unique_count: number;
    cached_keywords_count: number;
    overlap_count: number;
  };
}

export interface HotReloadLogs {
  success: boolean;
  user_id: string;
  total_sessions: number;
  sessions: Array<{
    session_id: string;
    task_id: string;
    start_time: string;
    end_time: string;
    success: boolean;
    events: Array<{
      timestamp: string;
      session_id: string;
      event: string;
      message: string;
      data: any;
    }>;
  }>;
  retrieved_at: string;
}

export interface HotReloadForceUpdateResponse {
  success: boolean;
  user_id: string;
  task_id: string;
  status: string;
  force_mode: boolean;
  triggered_at: string;
}

export interface SearchResponse {
  task_id: string;
  status: string;
  query: string;
  search_type: string;
  message: string;
}

export interface SearchTaskStatus {
  task_id: string;
  status: 'PENDING' | 'PROGRESS' | 'SUCCESS' | 'FAILURE';
  message: string;
  result?: any;
  error?: string;
}

export interface SearchLogResponse {
  session_id: string;
  found: boolean;
  content: string;
  file_info?: any;
  query_timestamp: string;
}

// API Configuration
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080';
const API_TIMEOUT = 10000;

// Simple fetch wrapper with timeout and container routing
const fetchWithTimeout = async (
  url: string, 
  options: RequestInit = {},
  containerId?: string
): Promise<Response> => {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), API_TIMEOUT);

  // 构建headers，包含容器路由信息
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };

  // If specified, add the container ID to the routing header
  if (containerId) {
    headers['X-Container-Target'] = containerId;
    console.log(`[API] Routing to container ID: ${containerId}`);
  }

  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers,
    });
    clearTimeout(timeoutId);
    return response;
  } catch (error) {
    clearTimeout(timeoutId);
    throw error;
  }
};

// Request logger
const logRequest = (method: string, url: string, data?: any, containerId?: string) => {
  const logData = containerId ? { ...data, containerId } : data;
  console.log(`[API] ${method.toUpperCase()} ${url}`, logData);
};

// Response logger
const logResponse = (url: string, response: any) => {
  console.log(`[API] Response from ${url}:`, response);
};

// Error logger
const logError = (url: string, error: any) => {
  console.error(`[API] Error from ${url}:`, error);
};

// Health Check API - Based on test_health_check_system.py endpoints
export const healthApi = {
  /**
   * Basic health check - GET /health
   */
  async checkHealth(): Promise<HealthStatus> {
    const url = `${API_BASE_URL}/health`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(url, data);
      return data as HealthStatus;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to check API health');
    }
  },

  /**
   * Detailed database health check - GET /health/databases
   */
  async checkDatabaseHealth(): Promise<DatabaseHealthData> {
    const url = `${API_BASE_URL}/health/databases`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as ApiResponse<DatabaseHealthData>;
      logResponse(url, result);
      
      if (result.status === 'success' && result.data) {
        return result.data;
      }
      
      throw new Error(result.message || 'Failed to get database health');
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to check database health');
    }
  },

  /**
   * Health summary - GET /health/databases/summary
   */
  async getHealthSummary(): Promise<HealthSummary> {
    const url = `${API_BASE_URL}/health/databases/summary`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as ApiResponse<HealthSummary>;
      logResponse(url, result);
      
      if (result.status === 'success' && result.data) {
        return result.data;
      }
      
      throw new Error(result.message || 'Failed to get health summary');
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get health summary');
    }
  },

  /**
   * Health history - GET /health/databases/history
   */
  async getHealthHistory(): Promise<DatabaseHealthData[]> {
    const url = `${API_BASE_URL}/health/databases/history`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as ApiResponse<DatabaseHealthData[]>;
      logResponse(url, result);
      
      if (result.status === 'success' && result.data) {
        return result.data;
      }
      
      throw new Error(result.message || 'Failed to get health history');
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get health history');
    }
  },

  /**
   * Database schema information - GET /health/databases/schema
   */
  async getDatabaseSchema(): Promise<any> {
    const url = `${API_BASE_URL}/health/databases/schema`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as any;
      logResponse(url, result);
      
      if (result.status === 'success' && result.databases) {
        return result.databases;
      }
      
      throw new Error(result.message || 'Failed to get database schema');
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get database schema');
    }
  },
};

// Database Users types
export interface DatabaseUser {
  user_id: string;
  username: string;
  assigned_at: string | null;
}

export interface DatabaseWithUsers {
  container_id: string;
  container_name: string;
  status: string;
  internal_ip: string;
  port: number;
  registered_at: string | null;
  user_count: number;
  users: DatabaseUser[];
}

export interface RegisteredUser {
  id: string;
  username: string;
  created_at: string;
  last_seen: string;
}

export interface AgentSession {
  session_id: string;
  user_id: string;
  username: string;
  started_at: string | null;
  ended_at: string | null;
  is_active: boolean;
}

export interface AgentWithSessions {
  agent_info: any;
  sessions: AgentSession[];
}

export interface DatabaseUsersResponse {
  total_containers: number;
  total_users: number;
  total_registered_users: number;
  databases: DatabaseWithUsers[];
  users: RegisteredUser[];
  agent_sessions: Record<string, AgentWithSessions>;
}

// Admin-protected fetch wrapper
const adminFetch = async (
  path: string,
  options: RequestInit = {},
  bodyData?: any
): Promise<Response> => {
  const adminAuth = useAdminAuthStore.getState();
  
  if (!adminAuth.isAuthenticated) {
    throw new Error('Not authenticated. Please login first.');
  }
  
  try {
    // Use bodyData if provided, otherwise try to parse options.body
    const bodyForSignature = bodyData || (options.body ? (typeof options.body === 'string' ? JSON.parse(options.body) : options.body) : undefined);
    
    const authHeaders = adminAuth.getAuthHeaders(
      options.method || 'GET',
      path,
      bodyForSignature
    );
    
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...authHeaders,
      ...(options.headers as Record<string, string>),
    };
    
    return await fetchWithTimeout(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    });
  } catch (error) {
    if (error instanceof Error && error.message.includes('Not authenticated')) {
      // Clear auth state and redirect to login
      adminAuth.logout();
      window.location.href = '/login';
    }
    throw error;
  }
};

// Broker-specific API (now admin-protected)
export const brokerApi = {
  /**
   * Get all registered containers from the broker's database.
   * Admin protected endpoint.
   */
  async getContainers(): Promise<RegisteredContainer[]> {
    const url = `/admin/frontend/containers`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data as RegisteredContainer[];
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch registered containers from broker');
    }
  },

  /**
   * Get all registered object services from the broker's database.
   * Admin protected endpoint.
   */
  async getObjectServices(): Promise<any[]> {
    const url = `/admin/frontend/object-services`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch object services from broker');
    }
  },

  /**
   * Get all registered provider services from the broker's database.
   * Admin protected endpoint.
   */
  async getProviders(): Promise<any[]> {
    const url = `/admin/frontend/providers`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch providers from broker');
    }
  },

  /**
   * Get provider services summary statistics.
   * Admin protected endpoint.
   */
  async getProvidersSummary(): Promise<{
    total_registered: number;
    active_providers: number;
    confirmed_providers: number;
    inactive_providers: number;
    available_tts_models: string[];
    available_embedding_models: string[];
    providers: any[];
  }> {
    const url = `/admin/frontend/providers/summary`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch providers summary from broker');
    }
  },

  /**
   * Get WebSocket connection statistics.
   * Admin protected endpoint.
   */
  async getWebSocketStats(): Promise<{
    worker_id: string;
    local_client_connections: number;
    local_agent_connections: number;
    clients: string[];
    agents: string[];
  }> {
    const url = `/admin/ws-redis/stats`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        // If endpoint doesn't exist yet, return mock data
        if (response.status === 404) {
          return {
            worker_id: 'main',
            local_client_connections: 0,
            local_agent_connections: 0,
            clients: [],
            agents: []
          };
        }
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      // Return empty stats on error
      return {
        worker_id: 'main',
        local_client_connections: 0,
        local_agent_connections: 0,
        clients: [],
        agents: []
      };
    }
  },

  /**
   * Get reports for a specific object service
   * Admin protected endpoint.
   */
  async getObjectServiceReports(objectServiceId: string): Promise<any> {
    const url = `/admin/frontend/object-service-reports/${objectServiceId}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch object service reports from broker');
    }
  },

  /**
   * Get database users information - containers and their assigned users
   * Admin protected endpoint.
   */
  async getDatabaseUsers(): Promise<DatabaseUsersResponse> {
    const url = `/admin/frontend/database-users`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data as DatabaseUsersResponse;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch database users from broker');
    }
  },

  /**
   * Reset container mappings - deletes all user mappings and container registrations
   * WARNING: This action cannot be undone!
   * Admin protected endpoint.
   */
  async resetContainerMappings(): Promise<{ status: string; message: string; deleted: { user_mappings: number; containers: number } }> {
    const url = `/admin/frontend/reset-container-mappings?confirm=RESET_CONTAINER_MAPPINGS`;
    logRequest('DELETE', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url, {
        method: 'DELETE',
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to reset container mappings: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Reset all users - deletes all user records
   * WARNING: This action cannot be undone!
   * Admin protected endpoint.
   */
  async resetUsers(): Promise<{ status: string; message: string; deleted: { users: number } }> {
    const url = `/admin/frontend/reset-users?confirm=RESET_ALL_USERS`;
    logRequest('DELETE', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url, {
        method: 'DELETE',
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to reset users: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Reset all agent sessions - deletes all session records
   * WARNING: This action cannot be undone!
   * Admin protected endpoint.
   */
  async resetAgentSessions(): Promise<{ status: string; message: string; deleted: { sessions: number } }> {
    const url = `/admin/frontend/reset-agent-sessions?confirm=RESET_ALL_SESSIONS`;
    logRequest('DELETE', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url, {
        method: 'DELETE',
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to reset agent sessions: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },
};

// Conversation API
export const conversationApi = {
  /**
   * Submit conversation data - POST /conversation/add
   */
  async submitConversation(data: ConversationData[]): Promise<ConversationSubmissionResponse> {
    const url = `${API_BASE_URL}/conversation/add`;
    const requestData = { data };
    logRequest('POST', url, requestData);

    try {
      const response = await fetchWithTimeout(url, {
        method: 'POST',
        body: JSON.stringify(requestData),
      });
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as ConversationSubmissionResponse;
      logResponse(url, result);
      return result;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to submit conversation data');
    }
  },

  /**
   * Check task status - GET /conversation/task/{id}
   */
  async checkTaskStatus(taskId: string): Promise<TaskStatus> {
    const url = `${API_BASE_URL}/conversation/task/${taskId}`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as TaskStatus;
      logResponse(url, result);
      return result;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to check task status');
    }
  },

  /**
   * Conversation service health check - GET /conversation/health
   */
  async checkConversationHealth(): Promise<HealthStatus> {
    const url = `${API_BASE_URL}/conversation/health`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as HealthStatus;
      logResponse(url, result);
      return result;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to check conversation service health');
    }
  },
};

// Database API - New endpoints for data extraction
export const databaseApi = {
  /**
   * Get database information - GET /database/info
   */
  async getDatabaseInfo(): Promise<DatabaseInfoResponse> {
    const url = `${API_BASE_URL}/database/info`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json() as DatabaseInfoResponse;
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get database information');
    }
  },

  /**
   * Extract database data - GET /database/extract/{database_type}
   */
  async extractDatabaseData(
    databaseType: string,
    options: {
      limit?: number;
      user_id?: string;
      table?: string;
    } = {}
  ): Promise<DatabaseExtractionResponse> {
    const params = new URLSearchParams();
    if (options.limit) params.append('limit', options.limit.toString());
    if (options.user_id) params.append('user_id', options.user_id);
    if (options.table) params.append('table', options.table);
    
    const url = `${API_BASE_URL}/database/extract/${databaseType}${params.toString() ? `?${params.toString()}` : ''}`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json() as DatabaseExtractionResponse;
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error(`Failed to extract ${databaseType} database data`);
    }
  },

  /**
   * Clear database data - DELETE /database/clear/{database_type}
   */
  async clearDatabaseData(
    databaseType: string,
    options: DatabaseClearOptions
  ): Promise<DatabaseClearResponse> {
    const params = new URLSearchParams();
    params.append('confirm', options.confirm);
    if (options.force) params.append('force', 'true');
    if (options.user_id) params.append('user_id', options.user_id);
    
    const url = `${API_BASE_URL}/database/clear/${databaseType}?${params.toString()}`;
    logRequest('DELETE', url);

    try {
      const response = await fetchWithTimeout(url, {
        method: 'DELETE',
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      const data = await response.json() as DatabaseClearResponse;
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error(`Failed to clear ${databaseType} database: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Extract conversation data - 映射到通用端点
   */
  async extractConversationData(limit?: number): Promise<DatabaseExtractionResponse> {
    const url = `${API_BASE_URL}/database/extract/conversation`;
    const params = new URLSearchParams();
    if (limit) params.append('limit', limit.toString());
    
    const fullUrl = `${url}${params.toString() ? `?${params.toString()}` : ''}`;
    logRequest('GET', fullUrl);

    try {
      const response = await fetchWithTimeout(fullUrl);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json() as DatabaseExtractionResponse;
      logResponse(fullUrl, data);
      return data;
    } catch (error) {
      logError(fullUrl, error);
      throw new Error(`Failed to extract conversation database data`);
    }
  },


  /**
   * Extract Qdrant data - 映射到通用端点
   */
  async extractQdrantData(userId: string, limit?: number): Promise<DatabaseExtractionResponse> {
    const url = `${API_BASE_URL}/database/extract/qdrant`;
    const params = new URLSearchParams();
    if (limit) params.append('limit', limit.toString());
    if (userId) params.append('user_id', userId);
    
    const fullUrl = `${url}${params.toString() ? `?${params.toString()}` : ''}`;
    logRequest('GET', fullUrl);

    try {
      const response = await fetchWithTimeout(fullUrl);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json() as DatabaseExtractionResponse;
      logResponse(fullUrl, data);
      return data;
    } catch (error) {
      logError(fullUrl, error);
      throw new Error(`Failed to extract qdrant database data`);
    }
  },

  /**
   * Clear conversation data - 映射到通用端点
   */
  async clearConversationData(force: boolean = false): Promise<DatabaseClearResponse> {
    const url = `${API_BASE_URL}/database/clear/conversation`;
    const params = new URLSearchParams();
    params.append('confirm', 'DELETE_ALL_DATA');
    if (force) params.append('force', 'true');
    
    const fullUrl = `${url}?${params.toString()}`;
    logRequest('DELETE', fullUrl);

    try {
      const response = await fetchWithTimeout(fullUrl, {
        method: 'DELETE',
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      const data = await response.json() as DatabaseClearResponse;
      logResponse(fullUrl, data);
      return data;
    } catch (error) {
      logError(fullUrl, error);
      throw new Error(`Failed to clear conversation database: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },


  /**
   * Clear Qdrant data - 映射到通用端点
   */
  async clearQdrantData(userId: string, force: boolean = false): Promise<DatabaseClearResponse> {
    const url = `${API_BASE_URL}/database/clear/qdrant`;
    const params = new URLSearchParams();
    params.append('confirm', 'DELETE_ALL_DATA');
    if (force) params.append('force', 'true');
    if (userId) params.append('user_id', userId);
    
    const fullUrl = `${url}?${params.toString()}`;
    logRequest('DELETE', fullUrl);

    try {
      const response = await fetchWithTimeout(fullUrl, {
        method: 'DELETE',
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      const data = await response.json() as DatabaseClearResponse;
      logResponse(fullUrl, data);
      return data;
    } catch (error) {
      logError(fullUrl, error);
      throw new Error(`Failed to clear qdrant database: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },
};

// Container-specific API functions
export const containerApi = {
  /**
   * 向指定容器发送请求
   */
  async request(
    containerId: string,
    endpoint: string,
    method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH' = 'GET',
    data?: any
  ): Promise<any> {
    const url = `${API_BASE_URL}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;
    logRequest(method, url, data, containerId);

    try {
      const response = await fetchWithTimeout(url, {
        method,
        body: data ? JSON.stringify(data) : undefined,
      }, containerId);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json();
      logResponse(url, result);
      return result;
    } catch (error) {
      logError(url, error);
      throw error;
    }
  },

  /**
   * 健康检查 - 向指定容器发送
   */
  async checkHealth(containerId: string): Promise<HealthStatus> {
    return this.request(containerId, '/health');
  },

  /**
   * 数据库健康检查 - 向指定容器发送
   */
  async checkDatabaseHealth(containerId: string): Promise<DatabaseHealthData> {
    const result = await this.request(containerId, '/health/databases');
    
    if (result.status === 'success' && result.data) {
      return result.data;
    }
    
    throw new Error(result.message || 'Failed to get database health');
  },

  /**
   * 任务监控 - 向指定容器发送 (DEPRECATED - use getTaskMonitoringByUser)
   */
  async getTaskMonitoring(containerId: string): Promise<any> {
    return this.request(containerId, '/task-monitoring/');
  },

  /**
   * Get all users for a specific container
   * New admin endpoint that fetches users from a container
   */
  async getContainerUsers(containerId: string): Promise<any> {
    const url = `/admin/frontend/users/${containerId}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch container users');
    }
  },

  /**
   * Get task monitoring data for a specific user
   * Routes through broker to appropriate container based on user_id
   */
  async getTaskMonitoringByUser(userId: string): Promise<any> {
    const url = `/admin/task-monitoring/${userId}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch task monitoring data');
    }
  },

  /**
   * Get database info for a specific user
   * Routes through broker to appropriate container based on user_id
   */
  async getDatabaseInfoByUser(userId: string): Promise<any> {
    const url = `/admin/database/info/${userId}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch database info');
    }
  },

  /**
   * Extract database data for a specific user
   * Routes through broker to appropriate container based on user_id
   */
  async extractDatabaseByUser(
    userId: string, 
    databaseType: string,
    options?: { limit?: number; extract_user_id?: string; table?: string }
  ): Promise<any> {
    const params = new URLSearchParams();
    if (options?.limit) params.append('limit', options.limit.toString());
    if (options?.extract_user_id) params.append('extract_user_id', options.extract_user_id);
    if (options?.table) params.append('table', options.table);
    
    const queryString = params.toString();
    const url = `/admin/database/extract/${userId}/${databaseType}${queryString ? `?${queryString}` : ''}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to extract ${databaseType} data`);
    }
  },

  /**
   * Clear database data for a specific user
   * Routes through broker to appropriate container based on user_id
   */
  async clearDatabaseByUser(
    userId: string,
    databaseType: string,
    options?: { force?: boolean; clear_user_id?: string }
  ): Promise<any> {
    const params = new URLSearchParams();
    params.append('confirm', 'DELETE_ALL_DATA');
    if (options?.force) params.append('force', 'true');
    if (options?.clear_user_id) params.append('clear_user_id', options.clear_user_id);
    
    const queryString = params.toString();
    const url = `/admin/database/clear/${userId}/${databaseType}?${queryString}`;
    logRequest('DELETE', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url, { method: 'DELETE' });
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to clear ${databaseType} database`);
    }
  },

  /**
   * Get user statistics for a specific user
   * Routes through broker to appropriate container based on user_id
   */
  async getUserStatisticsByUser(userId: string): Promise<any> {
    const url = `/admin/user-statistics/${userId}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch user statistics');
    }
  },

  /**
   * Get user statistics summary for a specific user
   * Routes through broker to appropriate container based on user_id
   */
  async getUserStatisticsSummaryByUser(userId: string): Promise<any> {
    const url = `/admin/user-statistics/summary/${userId}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch user statistics summary');
    }
  },

  /**
   * Check user statistics health for a specific user
   * Routes through broker to appropriate container based on user_id
   */
  async checkUserStatisticsHealthByUser(userId: string): Promise<any> {
    const url = `/admin/user-statistics/health/${userId}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to check user statistics health');
    }
  },

  /**
   * 通用API调用 - 向指定容器发送
   */
  async call(
    containerId: string,
    endpoint: string,
    options: {
      method?: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH';
      data?: any;
    } = {}
  ): Promise<any> {
    const { method = 'GET', data } = options;
    return this.request(containerId, endpoint, method, data);
  },

  /**
   * Get user statistics from the specified container
   */
  async getUserStatistics(containerId: string): Promise<any> {
    return this.request(containerId, '/user-statistics/');
  },

  /**
   * Get user statistics history from the specified container
   */
  async getUserStatisticsHistory(containerId: string, hours: number = 24): Promise<any> {
    return this.request(containerId, `/user-statistics/history?hours=${hours}`);
  },

  /**
   * Get user statistics summary from the specified container
   */
  async getUserStatisticsSummary(containerId: string): Promise<any> {
    return this.request(containerId, '/user-statistics/summary');
  },

  /**
   * Check user statistics health from the specified container
   */
  async checkUserStatisticsHealth(containerId: string): Promise<any> {
    return this.request(containerId, '/user-statistics/health');
  },

  /**
   * Extract agent collection data from Qdrant
   */
  async extractAgentData(userId: string, containerId: string, limit: number = 1000): Promise<any> {
    return agentMemoryApi.extractCollection(userId, containerId, limit);
  },

  /**
   * Query agent collection
   */
  async queryAgent(query: string, userId: string): Promise<any> {
    return agentMemoryApi.query(query, userId);
  },

  // ========== Memory Graph Methods ==========
  /**
   * Get memory graph users by user ID (admin path)
   * The broker will find the correct container based on user_id
   */
  async getMemoryGraphUsersByUser(userId: string): Promise<any> {
    const url = `/admin/memory-graph/users/${userId}`;
    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      const result = await response.json();
      logResponse(`${API_BASE_URL}${url}`, result);
      
      // Handle nested data structure from broker
      const data = result.data?.data || result.data || result;
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch memory graph users');
    }
  },

  /**
   * Get memory graph Qdrant data by user ID (admin path)
   * The broker will find the correct container based on user_id
   */
  async getMemoryGraphQdrantByUser(userId: string, limit: number = 5000): Promise<any> {
    const url = `/admin/memory-graph/qdrant/${userId}?limit=${limit}`;
    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      const result = await response.json();
      logResponse(`${API_BASE_URL}${url}`, result);
      
      // Return the full result, let the component handle the nested structure
      // The structure is: result.data.data[userId].points
      return result;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch memory graph Qdrant data');
    }
  },

  // ========== Agent Memory Methods ==========
  /**
   * Extract agent memory data by user ID (admin path)
   * The broker will find the correct container based on user_id
   */
  async getAgentMemoryByUser(userId: string, limit: number = 1000): Promise<any> {
    const url = `/admin/agent-memory/extract/${userId}?limit=${limit}`;
    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      const result = await response.json();
      logResponse(`${API_BASE_URL}${url}`, result);
      
      // Return the full result, let the component handle the nested structure
      // The structure is: result.data.data[userId_agent].points
      return result;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch agent memory data');
    }
  },

  /**
   * Query agent memory by user ID (admin path)
   * The broker will find the correct container based on user_id
   */
  async queryAgentMemoryByUser(query: string, userId: string): Promise<any> {
    const url = `/admin/agent-memory/query`;
    try {
      const bodyData = { query, user_id: userId };
      const response = await adminFetch(url, {
        method: 'POST',
        body: JSON.stringify(bodyData)
      }, bodyData);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      const result = await response.json();
      logResponse(`${API_BASE_URL}${url}`, result);
      
      // Handle nested data structure from broker
      const data = result.data?.data || result.data || result;
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to query agent memory');
    }
  },
};

// User Statistics API - DEPRECATED in favor of containerApi
export const userStatisticsApi = {
  /**
   * Get latest user statistics - GET /user-statistics/
   */
  async getUserStatistics(): Promise<any> {
    const url = `${API_BASE_URL}/user-statistics/`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get user statistics');
    }
  },

  /**
   * Get user statistics history - GET /user-statistics/history
   */
  async getUserStatisticsHistory(hours: number = 24): Promise<any> {
    const url = `${API_BASE_URL}/user-statistics/history?hours=${hours}`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get user statistics history');
    }
  },

  /**
   * Get user statistics summary - GET /user-statistics/summary
   */
  async getUserStatisticsSummary(): Promise<any> {
    const url = `${API_BASE_URL}/user-statistics/summary`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get user statistics summary');
    }
  },

  /**
   * Check user statistics health - GET /user-statistics/health
   */
  async checkUserStatisticsHealth(): Promise<any> {
    const url = `${API_BASE_URL}/user-statistics/health`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to check user statistics health');
    }
  },
};

// Memory Graph API - For memory visualization
export const memoryGraphApi = {
  /**
   * Get memory graph data for a user - GET /memory/graph/{user_id}
   */
  async getMemoryGraph(userId: string, filters?: Partial<GraphFilters>): Promise<MemoryGraphResponse> {
    const params = new URLSearchParams();
    if (filters?.entityTypes?.length) {
      params.append('entity_types', filters.entityTypes.join(','));
    }
    if (filters?.entityValues?.length) {
      params.append('entity_values', filters.entityValues.join(','));
    }
    if (filters?.searchQuery) {
      params.append('search', filters.searchQuery);
    }
    if (filters?.dateRange?.start) {
      params.append('date_start', filters.dateRange.start);
    }
    if (filters?.dateRange?.end) {
      params.append('date_end', filters.dateRange.end);
    }
    
    const url = `${API_BASE_URL}/memory/graph/${userId}${params.toString() ? `?${params.toString()}` : ''}`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json() as MemoryGraphResponse;
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get memory graph data');
    }
  },

  /**
   * Get all users with memory data - GET /memory/users
   */
  async getUsers(): Promise<UsersListResponse> {
    const url = `${API_BASE_URL}/memory/users`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json() as UsersListResponse;
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get users list');
    }
  },

  /**
   * Get schemas for a user - GET /memory/schemas/{user_id}
   */
  async getUserSchemas(userId: string): Promise<any> {
    const url = `${API_BASE_URL}/memory/schemas/${userId}`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get user schemas');
    }
  },

  /**
   * Get topics for a user - GET /memory/topics/{user_id}
   */
  async getUserTopics(userId: string): Promise<any> {
    const url = `${API_BASE_URL}/memory/topics/${userId}`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get user topics');
    }
  },

  /**
   * Get memory nodes (situations/events) for a user - GET /memory/nodes/{user_id}
   */
  async getUserMemoryNodes(userId: string, limit?: number): Promise<any> {
    const params = new URLSearchParams();
    if (limit) params.append('limit', limit.toString());
    
    const url = `${API_BASE_URL}/memory/nodes/${userId}${params.toString() ? `?${params.toString()}` : ''}`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to get user memory nodes');
    }
  },

  /**
   * Search memory - GET /memory-graph/search
   */
  async searchMemory(userId: string, query: string, limit?: number): Promise<any> {
    const params = new URLSearchParams();
    params.append('query', query);
    if (limit) params.append('limit', limit.toString());
    
    const url = `${API_BASE_URL}/memory-graph/search/${userId}?${params.toString()}`;
    logRequest('GET', url);

    try {
      const response = await fetchWithTimeout(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(url, data);
      return data;
    } catch (error) {
      logError(url, error);
      throw new Error('Failed to search memory');
    }
  },
};

// Memory Processing Logs API
export const logsApi = {
  /**
   * Check logs health by user - GET /admin/logs/health/{user_id}
   */
  async checkLogsHealthByUser(userId: string): Promise<any> {
    const url = `/admin/logs/health/${userId}`;
    const response = await adminFetch(url);
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const result = await response.json();
    return result.data; // Return nested data
  },

  /**
   * List memory processing log files - GET /admin/logs/memory-processing
   */
  async listLogFiles(filters?: {
    user_id?: string;
    limit?: number;
    sort?: 'newest' | 'oldest';
  }): Promise<any> {
    const params = new URLSearchParams();
    if (filters?.user_id) params.append('user_id', filters.user_id);
    if (filters?.limit) params.append('limit', filters.limit.toString());
    if (filters?.sort) params.append('sort', filters.sort);
    
    const url = `/admin/logs/memory-processing${params.toString() ? `?${params.toString()}` : ''}`;
    const response = await adminFetch(url);
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const result = await response.json();
    return result.data; // Return nested data
  },

  /**
   * Get user memory processing logs - GET /admin/logs/memory-processing/{user_id}
   */
  async getUserLogsByUser(userId: string, options?: {
    session_id?: string;
    stage?: string;
    include_details?: boolean;
  }): Promise<RawMemoryLogResponse> {
    const params = new URLSearchParams();
    if (options?.session_id) params.append('session_id', options.session_id);
    if (options?.stage) params.append('stage', options.stage);
    if (options?.include_details) params.append('include_details', 'true');
    
    const url = `/admin/logs/memory-processing/${userId}${params.toString() ? `?${params.toString()}` : ''}`;
    const response = await adminFetch(url);
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const result = await response.json();
    return result.data; // Return nested data
  },

  /**
   * Get duplication check log content - GET /admin/logs/duplication-check/{user_id}/{session_id}
   */
  async getDuplicationCheckLogContentByUser(userId: string, sessionId: string): Promise<DuplicationCheckLogResponse> {
    const url = `/admin/logs/duplication-check/${userId}/${sessionId}`;
    const response = await adminFetch(url);
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const result = await response.json();
    return result.data; // Return nested data
  },
};

// Search API - For search functionality
export const searchApi = {
  /**
   * Entity Search - POST /admin/search/entities
   * Search for entities and collect related memory nodes through spreading algorithm
   * Admin protected endpoint.
   */
  async entitySearch(
    request: EntitySearchRequest,
    containerId?: string
  ): Promise<EntitySearchResponse> {
    const url = `/admin/search/entities`;
    logRequest('POST', `${API_BASE_URL}${url}`, request, containerId);

    try {
      const body = {
        keywords: request.keywords,
        user_id: request.user_id,
        min_nodes: request.min_nodes || 5,
        max_nodes: request.max_nodes || 20,
        entity_similarity_threshold: request.entity_similarity_threshold || 0.6,
      };

      const response = await adminFetch(
        url,
        {
          method: 'POST',
          body: JSON.stringify(body),
        },
        body
      );

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as EntitySearchResponse;
      logResponse(`${API_BASE_URL}${url}`, result);
      return result;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to perform entity search: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Agent Query - POST /admin/agent-memory/query
   * Query the agent collection with text
   * Admin protected endpoint.
   */
  async agentQuery(
    request: AgentQueryRequest
  ): Promise<AgentQueryResponse> {
    const url = `/admin/agent-memory/query`;
    logRequest('POST', `${API_BASE_URL}${url}`, request);

    try {
      const body = {
        query: request.query,
        user_id: request.user_id,
      };

      const response = await adminFetch(
        url,
        {
          method: 'POST',
          body: JSON.stringify(body),
        },
        body
      );

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as AgentQueryResponse;
      logResponse(`${API_BASE_URL}${url}`, result);
      return result;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to perform agent query: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },
};

// Agent Management API
export interface AgentRegistration {
  agent_id: string;
  agent_name: string;
  agent_type: string;
  agent_version?: string;
  internal_ip: string;
  port: number;
  agent_description?: string;
  capabilities?: Record<string, any>;
  host_info?: Record<string, any>;
  registered_at?: string;
  last_seen?: string;
  status?: string;
  confirmed?: boolean;
  confirmed_at?: string;
}

export interface AgentReport {
  agent_id: string;
  uptime_seconds: number;
  active_sessions: number;
  total_sessions: number;
  memory_usage?: Record<string, any>;
  performance_metrics?: Record<string, any>;
  reported_at?: string;
}


export interface AgentStatus {
  registration: AgentRegistration;
  latest_report?: AgentReport;
  current_active_sessions: number;
}

export interface AgentsStatusResponse {
  status: string;
  timestamp: string;
  summary: {
    total_agents: number;
    confirmed_agents: number;
    active_agents: number;
    total_active_sessions: number;
  };
  agents: Record<string, AgentStatus>;
}

// Traffic monitoring API endpoints
export const trafficApi = {
  async getRawMetrics(hours: number = 24, limit: number = 10000): Promise<TrafficMetrics[]> {
    const response = await adminFetch(`/admin/metrics/raw?hours=${hours}&limit=${limit}`);
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch raw metrics');
    }
    return response.json();
  },

  async getSummary(hours: number = 24): Promise<TrafficSummary> {
    const response = await adminFetch(`/admin/metrics/summary?hours=${hours}`);
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch traffic summary');
    }
    return response.json();
  },

  async getRealtimeMetrics(minutes: number = 5): Promise<TrafficMetrics[]> {
    const response = await adminFetch(`/admin/metrics/realtime?minutes=${minutes}`);
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch realtime metrics');
    }
    return response.json();
  },

  async getEndpointAnalysis(path: string, method?: string, hours: number = 24): Promise<EndpointAnalysis> {
    const params = new URLSearchParams({ path, hours: hours.toString() });
    if (method) params.append('method', method);
    
    const response = await adminFetch(`/admin/metrics/endpoint?${params}`);
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch endpoint analysis');
    }
    return response.json();
  },

  async getSlowQueries(thresholdMs: number = 1000, limit: number = 20): Promise<SlowQuery[]> {
    const response = await adminFetch(`/admin/metrics/slow-queries?threshold_ms=${thresholdMs}&limit=${limit}`);
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch slow queries');
    }
    return response.json();
  },

  async triggerCleanup(retentionDays: number = 3): Promise<{ deleted_records: number }> {
    const response = await adminFetch('/admin/metrics/cleanup', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ retention_days: retentionDays }),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to trigger cleanup');
    }
    return response.json();
  },
};

// Endpoints API
export const endpointsApi = {
  /**
   * Get all endpoints data - GET /admin/endpoints
   * Admin protected endpoint.
   */
  async getAllEndpoints(): Promise<any[]> {
    const url = `/admin/endpoints`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch endpoints data');
    }
  },
};

// Token Usage API
export const tokenUsageApi = {
  /**
   * Get raw token usage data - GET /admin/token-usage/raw
   * Admin protected endpoint.
   */
  async getRawTokenUsage(params?: {
    limit?: number;
    offset?: number;
    user_id?: string;
    provider?: string;
    start_date?: string;
    end_date?: string;
  }): Promise<any[]> {
    const queryParams = new URLSearchParams();
    if (params?.limit) queryParams.append('limit', params.limit.toString());
    if (params?.offset) queryParams.append('offset', params.offset.toString());
    if (params?.user_id) queryParams.append('user_id', params.user_id);
    if (params?.provider) queryParams.append('provider', params.provider);
    if (params?.start_date) queryParams.append('start_date', params.start_date);
    if (params?.end_date) queryParams.append('end_date', params.end_date);

    const url = `/admin/token-usage/raw${queryParams.toString() ? `?${queryParams.toString()}` : ''}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch token usage data');
    }
  },

  /**
   * Get token usage summary - GET /admin/token-usage/summary
   * Admin protected endpoint.
   */
  async getTokenUsageSummary(params?: {
    user_id?: string;
    start_date?: string;
    end_date?: string;
  }): Promise<any> {
    const queryParams = new URLSearchParams();
    if (params?.user_id) queryParams.append('user_id', params.user_id);
    if (params?.start_date) queryParams.append('start_date', params.start_date);
    if (params?.end_date) queryParams.append('end_date', params.end_date);

    const url = `/admin/token-usage/summary${queryParams.toString() ? `?${queryParams.toString()}` : ''}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch token usage summary');
    }
  },
};

export const agentApi = {
  /**
   * Get all agents status - GET /admin/agents/status
   * Admin protected endpoint.
   */
  async getAgentsStatus(): Promise<AgentsStatusResponse> {
    const url = `/admin/agents/status`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data as AgentsStatusResponse;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch agents status');
    }
  },

  /**
   * Get specific agent status - GET /admin/agents/{agent_id}/status
   * Admin protected endpoint.
   */
  async getAgentStatus(agentId: string): Promise<{
    status: string;
    agent_id: string;
    registration: AgentRegistration;
    latest_report?: AgentReport;
    current_active_sessions: number;
    is_reporting: boolean;
    is_confirmed: boolean;
  }> {
    const url = `/admin/agents/${agentId}/status`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to fetch agent ${agentId} status`);
    }
  },

  /**
   * Delete an agent registration - DELETE /admin/agents/{agent_id}
   * Admin protected endpoint.
   */
  async deleteAgent(agentId: string): Promise<{ status: string; message: string }> {
    const url = `/admin/agents/${agentId}`;
    logRequest('DELETE', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url, {
        method: 'DELETE',
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to delete agent ${agentId}: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Get available agents - GET /admin/agents/available
   * Admin protected endpoint.
   */
  async getAvailableAgents(): Promise<{
    status: string;
    timestamp: string;
    available_agents: Array<{
      agent_id: string;
      agent_name: string;
      agent_type: string;
      internal_ip: string;
      port: number;
      active_sessions: number;
      capabilities: Record<string, any>;
    }>;
    total_available: number;
  }> {
    const url = `/admin/agents/available`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch available agents');
    }
  },
};

// Profile API - Now admin-protected
export const profileApi = {
  /**
   * Generate a new user profile - POST /admin/profile/generate
   * This generates a new profile based on memory nodes
   * Admin protected endpoint that routes to the user's assigned container
   */
  async generateProfile(
    userId: string
  ): Promise<ProfileResponse> {
    const url = `/admin/profile/generate`;
    const requestData: ProfileRequest = { user_id: userId };
    
    logRequest('POST', `${API_BASE_URL}${url}`, requestData);

    try {
      const response = await adminFetch(url, {
        method: 'POST',
        body: JSON.stringify(requestData),
      }, requestData);
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      const result = await response.json() as ProfileResponse;
      logResponse(`${API_BASE_URL}${url}`, result);
      return result;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to generate profile: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Retrieve an existing user profile - POST /admin/profile/retrieve
   * This retrieves a previously generated profile from cache
   * Admin protected endpoint that routes to the user's assigned container
   */
  async retrieveProfile(
    userId: string
  ): Promise<ProfileResponse> {
    const url = `/admin/profile/retrieve`;
    const requestData: ProfileRequest = { user_id: userId };
    
    logRequest('POST', `${API_BASE_URL}${url}`, requestData);

    try {
      const response = await adminFetch(url, {
        method: 'POST',
        body: JSON.stringify(requestData),
      }, requestData);
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      const result = await response.json() as ProfileResponse;
      logResponse(`${API_BASE_URL}${url}`, result);
      return result;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to retrieve profile: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },
};

// Redis Monitor API - Now admin-protected
export const redisMonitorApi = {
  /**
   * Get list of available agents for monitoring
   * Admin protected endpoint.
   */
  async getAgents(): Promise<{
    agents: Array<{
      agent_id: string;
      agent_name: string;
      agent_type: string;
      agent_version?: string;
      status: string;
      last_seen?: string;
      internal_url: string;
    }>;
    total_count: number;
  }> {
    const url = `/admin/monitoring/agents`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to get monitoring agents');
    }
  },

  /**
   * Get users from a specific agent
   * Admin protected endpoint.
   */
  async getUsers(agentId: string): Promise<{
    users: Array<{
      user_id: string;
      execution_count: number;
      last_updated?: string;
    }>;
    total_users: number;
    last_updated?: string;
    storage_path: string;
  }> {
    const url = `/admin/monitoring/agents/${agentId}/users`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to get users from agent');
    }
  },

  /**
   * Get execution history for a user
   * Admin protected endpoint.
   */
  async getExecutions(agentId: string, userId: string): Promise<{
    user_id: string;
    executions: Array<{
      execution_id: string;
      timestamp: string;
      user_input: string;
      has_voice: boolean;
      has_image: boolean;
      nodes_executed: string[];
      file_size: number;
    }>;
    total_count: number;
    last_updated?: string;
  }> {
    const url = `/admin/monitoring/agents/${agentId}/users/${userId}/executions`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to get user executions');
    }
  },

  /**
   * Get specific execution state
   * Admin protected endpoint.
   */
  async getExecutionState(agentId: string, userId: string, executionId: string): Promise<{
    user_id: string;
    execution_id: string;
    state: any;
    file_info?: {
      size_bytes: number;
      modified_time: string;
    };
  }> {
    const url = `/admin/monitoring/agents/${agentId}/users/${userId}/executions/${executionId}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to get execution state');
    }
  },

  /**
   * Get latest execution for a user
   * Admin protected endpoint.
   */
  async getLatestExecution(agentId: string, userId: string): Promise<{
    user_id: string;
    execution_id: string;
    state: any;
    is_latest: boolean;
  }> {
    const url = `/admin/monitoring/agents/${agentId}/users/${userId}/latest`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to get latest execution');
    }
  },

  /**
   * Get storage information from an agent
   * Admin protected endpoint.
   */
  async getStorageInfo(agentId: string): Promise<{
    exists: boolean;
    path: string;
    user_count?: number;
    total_files?: number;
    total_size_bytes?: number;
    total_size_mb?: number;
    message?: string;
  }> {
    const url = `/admin/monitoring/agents/${agentId}/storage-info`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to get storage info');
    }
  },
};

// Hot Reload API
// Hot Reload API - Now admin-protected
export const hotReloadApi = {
  /**
   * Pull hot reload memory for a user
   * Admin protected endpoint.
   */
  async pullMemory(userId: string, containerId: string): Promise<HotReloadMemory> {
    const url = `/admin/hot-reload/pull/${userId}`;
    logRequest('GET', `${API_BASE_URL}${url}`, undefined, containerId);

    try {
      const response = await adminFetch(url, { method: 'GET' });
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json();
      logResponse(`${API_BASE_URL}${url}`, result);
      // Extract hot_reload_data from the response wrapper
      return result.hot_reload_data || result;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to pull hot reload memory: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Get hot reload status for a user
   * Admin protected endpoint.
   */
  async getStatus(userId: string, containerId: string): Promise<{ success: boolean; user_id: string; status_data: HotReloadStatus; checked_at: string }> {
    const url = `/admin/hot-reload/status/${userId}`;
    logRequest('GET', `${API_BASE_URL}${url}`, undefined, containerId);

    try {
      const response = await adminFetch(url, { method: 'GET' });
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json();
      logResponse(`${API_BASE_URL}${url}`, result);
      return result;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to get hot reload status: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Force update hot reload memory for a user
   */
  async forceUpdate(userId: string, containerId: string): Promise<HotReloadForceUpdateResponse> {
    const url = `${API_BASE_URL}/hot-reload/force-update/${userId}`;
    logRequest('POST', url, undefined, containerId);

    try {
      const response = await fetchWithTimeout(url, { method: 'POST' }, containerId);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as HotReloadForceUpdateResponse;
      logResponse(url, result);
      return result;
    } catch (error) {
      logError(url, error);
      throw new Error(`Failed to force update hot reload: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Get hot reload processing logs for a user
   */
  async getLogs(userId: string, containerId: string, limit: number = 10): Promise<HotReloadLogs> {
    const url = `${API_BASE_URL}/hot-reload/logs/${userId}?limit=${limit}`;
    logRequest('GET', url, { limit }, containerId);

    try {
      const response = await fetchWithTimeout(url, { method: 'GET' }, containerId);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json() as HotReloadLogs;
      logResponse(url, result);
      return result;
    } catch (error) {
      logError(url, error);
      throw new Error(`Failed to get hot reload logs: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },
};

// Agent Memory API
export const agentMemoryApi = {
  /**
   * Query agent collection - POST /admin/agent-memory/query
   * Performs semantic search on agent memory collection
   * Admin protected endpoint.
   */
  async query(
    query: string,
    userId: string
  ): Promise<any> {
    const url = `/admin/agent-memory/query`;
    const body = { query, user_id: userId };
    logRequest('POST', `${API_BASE_URL}${url}`, body);

    try {
      const response = await adminFetch(
        url,
        {
          method: 'POST',
          body: JSON.stringify(body),
        },
        body
      );

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json();
      logResponse(`${API_BASE_URL}${url}`, result);
      return result;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to query agent collection: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Extract full agent collection data from Qdrant
   * Uses existing database extraction endpoint with agent collection
   */
  async extractCollection(
    userId: string,
    containerId: string,
    limit: number = 1000
  ): Promise<any> {
    // Use direct Qdrant extraction with agent collection name
    const collectionName = `${userId}_agent`;
    const url = `${API_BASE_URL}/database/extract/qdrant?user_id=${collectionName}&limit=${limit}`;
    logRequest('GET', url, { user_id: collectionName, limit }, containerId);

    try {
      const response = await fetchWithTimeout(
        url,
        {
          method: 'GET',
          headers: {
            'Accept': 'application/json',
            'X-Container-Id': containerId,
          },
        },
        containerId
      );

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json();
      logResponse(url, result);
      return result;
    } catch (error) {
      logError(url, error);
      throw new Error(`Failed to extract agent collection: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },
};

// ============= Invite Management API =============
// Invite code management for admin users

export interface InviteCode {
  code: string;
  created_at: string;
  created_by: string;
  used_at: string | null;
  used_by_user_id: string | null;
  used_by_username: string | null;
  is_active: boolean;
  metadata: Record<string, any>;
}

export interface InviteStats {
  total_codes: number;
  active_codes: number;
  used_codes: number;
  deactivated_codes: number;
  usage_rate: string;
}

export interface GenerateInviteRequest {
  num_codes: number;
  metadata?: Record<string, any>;
}

export const inviteApi = {
  /**
   * Get invite codes list
   * Admin protected endpoint
   */
  async getCodes(onlyActive?: boolean, onlyUnused?: boolean): Promise<InviteCode[]> {
    const params = new URLSearchParams();
    if (onlyActive) params.append('only_active', 'true');
    if (onlyUnused) params.append('only_unused', 'true');
    
    const url = params.toString() ? `/admin/invites?${params}` : '/admin/invites';
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data as InviteCode[];
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch invite codes');
    }
  },

  /**
   * Get invite statistics
   * Admin protected endpoint
   */
  async getStats(): Promise<InviteStats> {
    const url = `/admin/invites/stats/summary`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data as InviteStats;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch invite statistics');
    }
  },

  /**
   * Generate new invite codes
   * Admin protected endpoint
   */
  async generateCodes(request: GenerateInviteRequest): Promise<string[]> {
    const url = `/admin/invites/generate`;
    logRequest('POST', `${API_BASE_URL}${url}`);

    try {
      const bodyData = {
        count: request.num_codes,
        metadata: request.metadata
      };
      const response = await adminFetch(url, {
        method: 'POST',
        body: JSON.stringify(bodyData),
      }, bodyData);
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data.codes || [];
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to generate invite codes: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Deactivate an invite code
   * Admin protected endpoint
   */
  async deactivateCode(code: string): Promise<void> {
    const url = `/admin/invites/${code}`;
    logRequest('DELETE', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url, {
        method: 'DELETE',
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      logResponse(`${API_BASE_URL}${url}`, 'Code deactivated');
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to deactivate code: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Activate an invite code
   * Admin protected endpoint
   */
  async activateCode(code: string): Promise<void> {
    const url = `/admin/invites/${code}/activate`;
    logRequest('POST', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url, {
        method: 'POST',
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMessage = errorData.detail || `HTTP ${response.status}: ${response.statusText}`;
        throw new Error(errorMessage);
      }

      logResponse(`${API_BASE_URL}${url}`, 'Code activated');
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error(`Failed to activate code: ${error instanceof Error ? error.message : 'Unknown error'}`);
    }
  },

  /**
   * Get specific invite code details
   * Admin protected endpoint
   */
  async getCode(code: string): Promise<InviteCode> {
    const url = `/admin/invites/${code}`;
    logRequest('GET', `${API_BASE_URL}${url}`);

    try {
      const response = await adminFetch(url);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      logResponse(`${API_BASE_URL}${url}`, data);
      return data as InviteCode;
    } catch (error) {
      logError(`${API_BASE_URL}${url}`, error);
      throw new Error('Failed to fetch invite code details');
    }
  },
}; 