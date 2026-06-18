// TypeScript type definitions for Makoto v5 Graph Structure

// ===========================
// Node State Definitions
// ===========================

// Main Graph State
export interface GraphState {
  // Input fields
  user_id: string;
  user_input: string;
  voice_response: boolean;
  image_description?: string;
  
  // Preloaded from Redis
  mental_state?: MentalState;
  
  // Config fields
  channels?: string[];
  recent_ctx_tokens?: number;
  
  // Superego fields (optional)
  superego_dialog?: string;
  superego_task?: string;
  superego_directive?: string;
  
  // Task execution
  task_id?: string;
  summary_so_far?: string;
  task_execution?: TaskExecution;
  
  // Response management
  targeted_response_id?: string;
  task_response_id?: string;
  
  // Control flags
  dialog_complete?: boolean;
  force_response_only?: boolean;
  
  // Node outputs
  memory_retrieval_node?: MemoryNodeOutput;
  judge_node?: JudgeNodeOutput;
  ego_node?: EgoNodeOutput;
  
  // Dynamic response fields (response_xxxxxx)
  [key: string]: any;
}

// Mental State
export interface MentalState {
  stress_level: number;
  energy_level: number;
  curiosity_level: number;
  focus_capacity: number;
  mood_stability: number;
  social_energy: number;
}

// ===========================
// Memory Node
// ===========================

export interface MemoryNodeOutput {
  memory_context: MemoryContext[];
  retrieval_metadata: {
    total_memories: number;
    filtered_memories: number;
    retrieval_time_ms: number;
    filter_criteria: string;
  };
  performance: NodePerformance;
}

export interface MemoryContext {
  content: string;
  timestamp: string;
  relevance_score: number;
  memory_type: string;
}

// ===========================
// Judge Node
// ===========================

export interface JudgeNodeOutput {
  intent: IntentClassification;
  metadata: JudgeMetadata;
  performance: NodePerformance;
  error: NodeError;
}

export interface IntentClassification {
  intent_type: 'chat' | 'knowledge' | 'task' | 'personal_opinion' | 'clarify';
  intent_category: string;
  confidence: number;
  reasoning: string;
  search_query?: string;
}

export interface JudgeMetadata {
  decision_time: string;
  llm_model: string;
  llm_provider: string;
  memory_context_used: boolean;
  tasks_available_count: number;
  task_matched: boolean;
}

// ===========================
// Task Subgraph
// ===========================

export interface TaskExecution {
  task_id: string;
  tasks_executed: number;
  tasks_failed: number;
  summary: string;
}

export interface TaskAnalysis {
  needs_tasks: boolean;
  reason: string;
  tasks: Array<{
    name: string;
    args: Record<string, any>;
  }>;
}

export interface TaskResults {
  results: Record<string, any>;
  errors: Record<string, string>;
}

// ===========================
// Ego Node
// ===========================

export interface EgoNodeOutput {
  // Direct fields
  ego_thought: string;
  moderated_emotion: string;
  defense_strategy: any;
  response_text: string;
  response_segments: string[];
  
  // Sub-node outputs
  ego_rational: EgoRationalOutput;
  ego_memory_retrieval: EgoMemoryOutput;
  preconscious: PreconsciousOutput;
  followup: FollowupOutput;
  response: ResponseOutput;
  
  // Metadata
  total_execution_time_ms: number;
  parallel_execution_time_ms: number;
  followup_execution_time_ms: number;
  response_execution_time_ms: number;
}

export interface EgoRationalOutput {
  scene_analysis: {
    scene: string;
    confidence: number;
  };
  intent_analysis: {
    intent: string;
    intent_keywords: string[];
  };
  tool_requirement: {
    need_tool: boolean;
    tool: string;
    tool_reason: string;
  };
  execution_time_ms: number;
}

export interface EgoMemoryOutput {
  relevant_memories: Array<{
    content: string;
    relevance: number;
  }>;
  memory_count: number;
  retrieval_time_ms: number;
}

export interface PreconsciousOutput {
  emotion_locus: string;
  moderated_emotion: string;
  defense_strategy: string[];
  analysis: string;
  execution_time_ms: number;
}

export interface FollowupOutput {
  ego_thought: string;
  thought_type: string;
  thought_history: string[];
  execution_time_ms: number;
}

export interface ResponseOutput {
  response_text: string;
  response_segments: string[];
  response_type: string;
  tone_hint: string;
  execution_time_ms: number;
}

// ===========================
// Common Types
// ===========================

export interface NodePerformance {
  execution_time_ms: number;
  llm_calls: number;
  total_tokens: number;
  llm_call_records: LLMCallRecord[];
}

export interface LLMCallRecord {
  model: string;
  provider: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  latency_ms: number;
  timestamp: string;
}

export interface NodeError {
  has_error: boolean;
  error_message?: string;
  error_type?: string;
}

// ===========================
// Graph Visualization Types
// ===========================

export interface GraphNode {
  id: string;
  type: 'node' | 'subgraph' | 'condition' | 'parallel';
  label: string;
  description: string;
  category: 'memory' | 'analysis' | 'task' | 'response' | 'control';
  position: { x: number; y: number };
  data: {
    stateType?: string;
    inputs?: string[];
    outputs?: string[];
    parallel?: string[];
    conditions?: GraphCondition[];
  };
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  type?: 'default' | 'conditional';
  animated?: boolean;
  condition?: string;
}

export interface GraphCondition {
  condition: string;
  target: string;
  description: string;
}

// ===========================
// Execution State
// ===========================

export interface ExecutionState {
  execution_id: string;
  user_id: string;
  status: 'running' | 'completed' | 'error';
  current_node?: string;
  completed_nodes: string[];
  node_outputs: Record<string, any>;
  timestamps: Record<string, number>;
  performance_metrics: {
    total_time_ms: number;
    llm_calls: number;
    total_tokens: number;
  };
}