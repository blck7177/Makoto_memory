// API Response Types
export interface ApiResponse<T = any> {
  status: 'success' | 'error' | 'healthy' | 'unhealthy';
  data?: T;
  message?: string;
  detail?: string;
  timestamp?: string;
}

// Health Check Types
export interface HealthStatus {
  status: string;
  timestamp: string;
  message: string;
}

export interface ServiceHealthDetail {
  service: string;
  database?: string;
  healthy: boolean;
  error: string | null;
  response_time: number;
  checked_at: string;
  // Service-specific fields
  collections_count?: number; // Qdrant & MongoDB
  version?: string; // PostgreSQL
  table_count?: number; // PostgreSQL
  info?: RedisInfo; // Redis
  total_documents?: number; // MongoDB
  task_stats?: TaskStats; // MongoDB
}

export interface TaskStats {
  pending: number;
  completed: number;
  failed: number;
}

export interface RedisInfo {
  version: string;
  connected_clients: number;
  used_memory: number;
  uptime_in_seconds: number;
}

export interface DatabaseHealthData {
  task_id: string;
  timestamp: string;
  overall_healthy: boolean;
  services: {
    qdrant: ServiceHealthDetail;
    postgres_conversation: ServiceHealthDetail;
    redis: ServiceHealthDetail;
    mongodb: ServiceHealthDetail;
  };
}

export interface HealthSummary {
  overall_healthy: boolean;
  last_check: string;
  services_count: number;
  healthy_services: number;
  unhealthy_services: number;
  services_status: Record<string, ServiceStatus>;
}

export interface ServiceStatus {
  healthy: boolean;
  response_time: number;
  error: string | null;
}

// Conversation API Types
export interface ConversationData {
  user_id: string;
  user_input: string;
  response: string;
  timestamp: string;
  processed?: boolean;
}

export interface ConversationSubmissionRequest {
  data: ConversationData[];
}

export interface ConversationSubmissionResponse {
  status: 'accepted' | 'rejected';
  message: string;
  task_id: string;
  entries_count: number;
  timestamp: string;
}

export interface TaskStatus {
  task_id: string;
  status: 'PENDING' | 'SUCCESS' | 'FAILURE' | 'RETRY';
  result?: {
    processed_count: number;
    failed_count: number;
    total_count: number;
    errors: string[];
  };
}

// UI Component Types
export interface MetricCardData {
  title: string;
  value: string | number;
  status: 'healthy' | 'unhealthy' | 'unknown';
  trend?: 'up' | 'down' | 'stable';
  unit?: string;
  description?: string;
}

export interface ServiceCardData {
  name: string;
  displayName: string;
  status: 'healthy' | 'unhealthy' | 'unknown';
  responseTime: number;
  details: ServiceHealthDetail;
  lastChecked: string;
}

// Chart Data Types
export interface ChartDataPoint {
  timestamp: string;
  value: number;
  service: string;
}

export interface TimeSeriesData {
  [key: string]: ChartDataPoint[];
}

// Navigation Types
export interface NavigationItem {
  key: string;
  label: string;
  icon: string;
  path: string;
  badge?: number;
}

// Filter and Search Types
export interface FilterOption {
  key: string;
  label: string;
  value: string;
}

export interface SearchFilters {
  status?: 'all' | 'healthy' | 'unhealthy';
  service?: string;
  timeRange?: '1h' | '6h' | '24h' | '7d';
}

// Error Types
export interface ErrorInfo {
  code: string;
  message: string;
  details?: string;
  timestamp: string;
  service?: string;
}

// Loading States
export interface LoadingState {
  isLoading: boolean;
  error: string | null;
  lastUpdated: string | null;
}

// Store Types
export interface HealthStore {
  // State
  healthStatus: HealthStatus | null;
  databaseHealth: DatabaseHealthData | null;
  healthSummary: HealthSummary | null;
  healthHistory: DatabaseHealthData[];
  loading: LoadingState;
  
  // Actions
  fetchHealthStatus: () => Promise<void>;
  fetchDatabaseHealth: () => Promise<void>;
  fetchHealthSummary: () => Promise<void>;
  fetchHealthHistory: () => Promise<void>;
  refreshAll: () => Promise<void>;
  clearError: () => void;
}

export interface ConversationStore {
  // State
  submissions: ConversationSubmissionResponse[];
  taskStatuses: Record<string, TaskStatus>;
  loading: LoadingState;
  
  // Actions
  submitConversation: (data: ConversationData[]) => Promise<ConversationSubmissionResponse>;
  checkTaskStatus: (taskId: string) => Promise<TaskStatus>;
  clearSubmissions: () => void;
  clearError: () => void;
}

export interface UIStore {
  // State
  sidebarCollapsed: boolean;
  currentTab: string;
  theme: 'light' | 'dark';
  autoRefresh: boolean;
  refreshInterval: number;
  
  // Actions
  toggleSidebar: () => void;
  setCurrentTab: (tab: string) => void;
  setTheme: (theme: 'light' | 'dark') => void;
  setAutoRefresh: (enabled: boolean) => void;
  setRefreshInterval: (interval: number) => void;
}

// Container Management Types
export interface ContainerInfo {
  id: string;
  name: string;
  port: number;
  url: string;
  status: 'connected' | 'disconnected' | 'checking';
  lastChecked: string;
  description?: string;
  version?: string;
  ecs_id?: string;
  isDefault?: boolean;
  healthData?: DatabaseHealthData;
  statsSummary?: UserStatisticsSummary;
}

export interface ContainerStore {
  // State
  containers: ContainerInfo[];
  activeContainerId: string | null;
  loading: LoadingState;
  users: string[];  // List of user IDs for the active container
  selectedUserId: string | null;  // Currently selected user ID
  
  // Actions
  loadInitialContainers: () => Promise<void>;
  updateContainer: (id: string, updates: Partial<ContainerInfo>) => void;
  setActiveContainer: (id: string) => void;
  checkContainerStatus: (id: string) => Promise<void>;
  checkAllContainers: () => Promise<void>;
  loadContainers: () => void;
  saveContainers: () => void;
  loadContainerUsers: (containerId: string) => Promise<void>;  // Load users for a container
  setSelectedUser: (userId: string) => void;  // Set the selected user
  getFilteredUsers: (filterType?: 'all' | 'non-agent' | 'agent-only') => string[];  // Get filtered users
}

export interface AddContainerFormData {
  name: string;
  port: number;
  description?: string;
}

// Type for containers registered with the broker
export interface RegisteredContainer {
  container_id: string;
  internal_ip: string;
  port: number;
  container_name: string | null;
  container_description: string | null;
  ecs_id: string | null;
  registered_at: string;
  last_seen: string;
  status: 'registered' | 'confirmed' | 'active' | 'inactive' | 'error';
  confirmed: boolean;
  confirmed_at: string | null;
}

// Database Information Types
export interface DatabaseInfo {
  type: string;
  model_class: string;
  description: string;
  connection?: {
    host: string;
    port: number;
    database: string;
  };
  table?: string; // Single table (backward compatibility)
  tables?: string[]; // Multiple tables (new)
  tables_info?: Record<string, {
    fields: string[];
    record_count: number;
    error?: string;
  }>; // Table-specific info
  fields?: string[]; // Fields for single table
  all_fields?: string[]; // All fields across multiple tables
  status: 'available' | 'unavailable';
  // Database-specific fields
  total_records?: number; // Total records/points in database
  distinct_users?: number; // Distinct user count
  total_collections?: number; // Qdrant
  collection_names?: string[]; // Qdrant
  collection_details?: Array<{
    name: string;
    points: number;
  }>; // Qdrant
  note?: string; // Qdrant
}

export interface DatabaseInfoResponse {
  available_databases: {
    conversation: DatabaseInfo;
    qdrant: DatabaseInfo;
    mongodb?: DatabaseInfo;
  };
  usage: {
    extract_endpoint: string;
    parameters: {
      database_type: string[];
      limit: string;
      user_id: string;
    };
    examples: string[];
  };
}

// Database Extraction Types
export interface DatabaseExtractionMetadata {
  total_records?: number;
  returned_records?: number;
  table_name?: string;
  limit_applied?: boolean;
  limit_value?: number;
  // Qdrant specific
  total_collections?: number;
  collection_names?: string[];
  total_points?: number;
  returned_points?: number;
}

export interface DatabaseExtractionResponse {
  database_type: string;
  timestamp: string;
  data: any[] | any; // Array for PostgreSQL, Object for Qdrant
  metadata: DatabaseExtractionMetadata;
}

// UI Component Types for Database Display
export interface DatabaseCardData {
  type: 'conversation' | 'qdrant';
  displayName: string;
  description: string;
  info: DatabaseInfo;
  recordCount?: number;
  distinctUsers?: number;
  status: 'available' | 'unavailable';
}

export interface DatabaseExtractionState {
  isLoading: boolean;
  isExtracting: boolean;
  error: string | null;
  data: DatabaseExtractionResponse | null;
  lastExtracted: string | null;
}

// Database Clear Types
export interface DatabaseClearResponse {
  database_type: string;
  status: 'cleared' | 'no_data' | 'no_collection';
  message: string;
  deleted_records?: number;
  deleted_points?: number;
  total_before?: number;
  collection_name?: string;
  timestamp: string;
}

export interface DatabaseClearOptions {
  confirm: string; // Must be 'DELETE_ALL_DATA'
  force?: boolean;
  user_id?: string; // Required for Qdrant
}

// Store Types for Database Management
export interface DatabaseStore {
  // State
  databaseInfo: DatabaseInfoResponse | null;
  extractionStates: Record<string, DatabaseExtractionState>;
  clearStates: Record<string, {
    isClearing: boolean;
    error: string | null;
    lastCleared: string | null;
  }>;
  loading: LoadingState;
  
  // Actions
  fetchDatabaseInfo: () => Promise<void>;
  extractDatabaseData: (databaseType: string, options?: {
    limit?: number;
    user_id?: string;
  }) => Promise<void>;
  clearDatabaseData: (databaseType: string, options: DatabaseClearOptions) => Promise<void>;
  clearExtractionData: (databaseType: string) => void;
  clearAllExtractionData: () => void;
  clearError: () => void;
}

// User Statistics Types
export interface UserStatisticsItem {
  user_id: string;
  conversation_count: number;
  unprocessed_conversations: number;
  processed_conversations: number;
  first_conversation: string; // ISO datetime
  last_conversation: string; // ISO datetime
  avg_conversation_length: number;
}

export interface UserStatisticsData {
  total_users: number;
  total_conversations: number;
  user_stats: UserStatisticsItem[];
  last_updated: string; // ISO datetime
}

export interface UserStatisticsResponse {
  task_id: string;
  timestamp: string; // ISO datetime
  response_time: number;
  status: 'completed' | 'failed';
  statistics: UserStatisticsData;
}

export interface UserStatisticsHistoryResponse {
  count: number;
  history: UserStatisticsResponse[];
}

export interface UserStatisticsSummary {
  total_users: number;
  total_conversations: number;
  last_updated: string; // ISO datetime
  response_time: number;
  active_users: number;
  avg_conversations_per_user: number;
  most_active_user: {
    user_id: string;
    conversation_count: number;
  } | null;
  least_active_user: {
    user_id: string;
    conversation_count: number;
  } | null;
}

export interface UserStatisticsHealthStatus {
  status: 'healthy' | 'healthy_no_data' | 'unhealthy';
  timestamp: string; // ISO datetime
  message: string;
}

export interface UserStatisticsStore {
  // State
  statistics: UserStatisticsResponse | null;
  history: UserStatisticsHistoryResponse | null;
  summary: UserStatisticsSummary | null;
  health: UserStatisticsHealthStatus | null;
  loading: LoadingState;
  
  // Actions
  fetchUserStatistics: () => Promise<void>;
  fetchUserStatisticsHistory: (hours?: number) => Promise<void>;
  fetchUserStatisticsSummary: () => Promise<void>;
  fetchUserStatisticsHealth: () => Promise<void>;
  refreshAll: () => Promise<void>;
  clearError: () => void;
}

// ============================================================================
// Memory Processing Logs Types
// ============================================================================

export interface LogEntry {
  timestamp: string;
  session_id: string;
  task_id: string;
  user_id?: string;
  event: string;
  stage?: string;
  stage_name?: string;
  message: string;
  data?: Record<string, any>;
  is_error?: boolean;
  elapsed_seconds?: number;
  // LLM specific fields
  provider?: string;
  model?: string;
  config?: Record<string, any>;
  input_conversations_count?: number;
  input_conversations?: any[];
  success?: boolean;
  response_time?: number;
  tokens_used?: {
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
  };
  response_content?: string;
  start_time?: string;
}

export interface LogFileInfo {
  filename: string;
  path: string;
  size_bytes: number;
  timestamp: number;
  created_time: string;
  session_id: string;
  user_id?: string;
  is_user_specific: boolean;
  date: string;
  time: string;
}

export interface LogListResponse {
  total_files: number;
  files: LogFileInfo[];
  filtered_by_user?: string;
  query_timestamp: string;
}

export interface ProcessingStatus {
  task_id: string;
  user_id: string;
  status: 'success' | 'failed' | 'processing';
  timestamp: string;
  processing_time?: number;
  error?: string;
  conversations_processed?: number;
  memory_nodes_generated?: number;
  memory_nodes_stored?: number;
}

export interface RawMemoryLogResponse {
  user_id: string;
  session_id?: string;
  status?: ProcessingStatus;
  found: boolean;
  content: string;
  log_file?: string;
  log_count: number;
  filtered_stage?: string;
  query_timestamp: string;
}

export interface UserLogResponse {
  user_id: string;
  session_id?: string;
  status?: ProcessingStatus;
  logs: LogEntry[];
  log_file?: string;
  log_count: number;
  filtered_stage?: string;
  query_timestamp: string;
}


export interface LogHealthStatus {
  status: 'healthy' | 'degraded' | 'unhealthy';
  timestamp: string;
  checks: {
    log_directory?: {
      status: 'ok' | 'error';
      message: string;
    };
    redis?: {
      status: 'ok' | 'error';
      message: string;
    };
    log_files?: {
      status: 'ok' | 'error';
      message: string;
      count?: number;
    };
  };
}

export interface LogsStore {
  // State
  logFiles: LogListResponse | null;
  userLogs: UserLogResponse | null;
  health: LogHealthStatus | null;
  loading: LoadingState;
  
  // Actions
  fetchLogFiles: (filters?: {
    user_id?: string;
    limit?: number;
    sort?: 'newest' | 'oldest';
  }) => Promise<void>;
  fetchUserLogs: (userId: string, options?: {
    session_id?: string;
    stage?: string;
    include_details?: boolean;
  }) => Promise<void>;
  fetchLogsHealth: () => Promise<void>;
  clearLogs: () => void;
  clearError: () => void;
}

// ============================================================================
// Duplication Check Logs Types
// ============================================================================

export interface DuplicationCheckLogInfo {
  filename: string;
  path: string;
  size_bytes: number;
  session_id: string;
  user_id: string;
  timestamp: number;
  created_time: string;
}

export interface DuplicationCheckLogListResponse {
  total_files: number;
  files: DuplicationCheckLogInfo[];
  user_id: string;
  query_timestamp: string;
}

export interface DuplicationCheckLogResponse {
  user_id: string;
  session_id: string;
  found: boolean;
  content: string;
  file_info?: DuplicationCheckLogInfo;
  query_timestamp: string;
}

// Log Visualization Types
export interface LogStageInfo {
  stage: string;
  stage_name: string;
  start_time: string;
  end_time?: string;
  duration?: number;
  status: 'pending' | 'processing' | 'completed' | 'error';
  message: string;
  data?: Record<string, any>;
  log_count: number;
}

export interface LogProcessingTimeline {
  session_id: string;
  task_id: string;
  user_id: string;
  start_time: string;
  end_time?: string;
  total_duration?: number;
  status: 'success' | 'failed' | 'processing';
  stages: LogStageInfo[];
  total_logs: number;
  error_logs: number;
  conversations_processed?: number;
  memory_nodes_generated?: number;
  memory_nodes_stored?: number;
}

export interface LogFilterOptions {
  user_id?: string;
  session_id?: string;
  stage?: string;
  event_type?: string;
  date_range?: {
    start: string;
    end: string;
  };
  show_errors_only?: boolean;
  include_details?: boolean;
}

// ============================================================================
// Object Service Types
// ============================================================================

export interface ObjectServiceInfo {
  id: string;
  name: string;
  port: number;
  url: string;
  status: 'connected' | 'disconnected' | 'checking';
  lastChecked: string;
  description?: string;
  storageType?: string; // 'minio'
  minioEndpoint?: string;
  capabilities?: {
    audio_support: boolean;
    image_support: boolean;
    max_file_size_mb: number;
  };
  statsSummary?: ObjectServiceStats;
}

export interface RegisteredObjectService {
  object_service_id: string;
  service_name: string;
  internal_ip: string;
  port: number;
  service_description: string | null;
  storage_type: string | null;
  minio_endpoint: string | null;
  capabilities: any | null;
  registered_at: string;
  last_seen: string;
  status: 'registered' | 'confirmed' | 'active' | 'inactive';
  confirmed: boolean;
  confirmed_at: string | null;
}

export interface ObjectServiceStats {
  total_objects: number;
  total_users: number;
  total_conversations: number;
  total_size_bytes: number;
  storage_stats: {
    audio_objects: number;
    image_objects: number;
    total_size_mb: number;
    total_size_gb: number;
  };
}

export interface ObjectServiceStore {
  // State
  objectServices: ObjectServiceInfo[];
  activeObjectServiceId: string | null;
  loading: LoadingState;
  
  // Actions
  loadInitialObjectServices: () => Promise<void>;
  updateObjectService: (id: string, updates: Partial<ObjectServiceInfo>) => void;
  setActiveObjectService: (id: string) => void;
  checkObjectServiceStatus: (id: string) => Promise<void>;
  checkAllObjectServices: () => Promise<void>;
} 