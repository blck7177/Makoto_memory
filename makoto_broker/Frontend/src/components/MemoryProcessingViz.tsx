import React, { useState, useEffect } from 'react';
import ReactDOM from 'react-dom';
import { 
  FileText, 
  Clock, 
  Zap, 
  Database, 
  CheckCircle, 
  AlertCircle,
  ArrowRight,
  Brain,
  Layers,
  Target,
  TrendingUp,
  BarChart3,
  Timer,
  Cpu,
  Activity,
  Search,
  Filter,
  RefreshCw,
  ChevronRight,
  ChevronDown,
  Code2,
  MessageSquare,
  Network,
  Settings,
  Eye,
  Hash,
  Copy,
  Check,
  X,
  Users,
  Heart,
  Tag,
  Wrench,
  MapPin,
  Calendar,
  Globe,
  Maximize,
  Minimize,
  FileJson
} from 'lucide-react';
import { cn } from '../utils/helpers';
import type { LogEntry, ProcessingStatus, RawMemoryLogResponse } from '../types';
import { DuplicationCheckViz } from './DuplicationCheckViz';
import { JsonLogViewer } from './JsonLogViewer';

interface MemoryProcessingVizProps {
  logs: LogEntry[] | any[]; // Support both old format (LogEntry[]) and new format (single object with final_state)
  session_id?: string;
  user_id: string;
  status?: ProcessingStatus;
  log_file: string;
  log_count: number;
  onClose?: () => void;
  onShowDuplicationClick?: (sessionId: string) => void;
}

interface ProcessingStage {
  id: string;
  name: string;
  displayName: string;
  startTime: string;
  endTime?: string;
  duration?: number;
  cumulativeDuration?: number;
  status: 'pending' | 'in-progress' | 'completed' | 'error';
  message: string;
  data?: any;
  icon: React.ComponentType<any>;
  color: string;
  logs: LogEntry[];
  isExpanded?: boolean;
}

interface LLMConfig {
  model: string;
  max_tokens: number;
  temperature: number;
  top_p: number;
  response_format: any;
  timeout: number;
  retry_attempts: number;
}

interface TokenUsage {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

interface DuplicationResult {
  type: string;
  total_checked: number;
  duplications_found: number;
  unique_items: number;
  details?: any;
}

interface InputConversation {
  user_input: string;
  response: string;
  "time-stamp": string;
}

interface MemoryTopic {
  "topic-name": string;
  situation: Array<{
    "situation-label": string;
    "log-time-stamp": string;
    "actual-time-stamp": string;
    Person: string[];
    Emotion: string[];
    Concept: string[];
    Tool: string[];
  }>;
  event: Array<{
    "event-label": string;
    "log-time-stamp": string;
    "actual-time-stamp": string;
    Person: string[];
    Emotion: string[];
    Concept: string[];
    Tool: string[];
  }>;
}

interface MemoryHierarchy {
  schema: string;
  topic: MemoryTopic[];
}

export const MemoryProcessingViz: React.FC<MemoryProcessingVizProps> = ({ 
  logs,
  session_id,
  user_id,
  status,
  log_file,
  log_count,
  onClose,
  onShowDuplicationClick
}) => {
  const [activeStage, setActiveStage] = useState<string | null>(null);
  const [showConfig, setShowConfig] = useState(false);
  const [showHierarchy, setShowHierarchy] = useState(false);
  const [showTokens, setShowTokens] = useState(false);
  const [showDuplication, setShowDuplication] = useState(false);
  const [showInputData, setShowInputData] = useState(false);
  const [showMemoryNodes, setShowMemoryNodes] = useState(false);
  const [showDurationDetails, setShowDurationDetails] = useState(false);
  const [showEntities, setShowEntities] = useState(false);
  const [showQualityMetrics, setShowQualityMetrics] = useState(false);
  const [showJsonLog, setShowJsonLog] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [expandedStages, setExpandedStages] = useState<Set<string>>(new Set());
  const [expandedTopics, setExpandedTopics] = useState<Set<string>>(new Set());
  const [copiedText, setCopiedText] = useState<string | null>(null);

  // Process logs into structured data
  const processLogs = (): { 
    stages: ProcessingStage[];
    llmConfig: LLMConfig | null;
    tokenUsage: TokenUsage | null;
    tokenUsageByStep: Record<string, {input: number, output: number, total: number, cached?: number}>;
    memoryHierarchy: MemoryHierarchy | null;
    inputConversations: InputConversation[];
    duplicationResults: DuplicationResult[];
  } => {
    // Check if this is the new format (single object with final_state)
    if (logs.length === 1 && typeof logs[0] === 'object' && 'final_state' in logs[0]) {
      // New format: Extract data directly from final_state
      const finalState = (logs[0] as any).final_state;
      
      // Extract stages from the final state timing information
      const stages: ProcessingStage[] = [];
      const stageConfig: Record<string, { name: string; icon: any; color: string }> = {
        step1: { name: 'Data Initialization', icon: Database, color: 'blue' },
        step1a: { name: 'Conversation Cleaning', icon: MessageSquare, color: 'green' },
        step2: { name: 'Node Generation', icon: Brain, color: 'orange' },
        step3: { name: 'Fact Filtering', icon: Filter, color: 'purple' },
        step4_time_filter: { name: 'Time Filtering', icon: Clock, color: 'cyan' },
        step4a: { name: 'Time Filtering', icon: Clock, color: 'cyan' },
        step4b_time_generation: { name: 'Time Generation', icon: TrendingUp, color: 'cyan' },
        step4b: { name: 'Time Generation', icon: TrendingUp, color: 'cyan' },
        step5: { name: 'Duplication Check', icon: Search, color: 'pink' },
        step5_duplication_check: { name: 'Duplication Check', icon: Search, color: 'pink' },
        step6: { name: 'SQL Storage', icon: Database, color: 'blue' },
        step6_sql_storage: { name: 'SQL Storage', icon: Database, color: 'blue' },
        step7_qdrant_storage: { name: 'Vector Storage', icon: Network, color: 'red' },
        step8: { name: 'Analytics Update', icon: BarChart3, color: 'indigo' },
        step8_analytics_update: { name: 'Analytics Update', icon: BarChart3, color: 'indigo' },
        merge: { name: 'Results Merge', icon: RefreshCw, color: 'green' }
      };

      // Process steps - check both old log format (completed_steps) and new format (individual step objects)
      const processStartTime = finalState.process_start_time ? new Date(finalState.process_start_time).getTime() : Date.now();
      
      // Get list of steps from various sources
      const stepsToProcess = new Set<string>();
      
      // Add from completed_steps if available (old format)
      if (finalState.completed_steps && Array.isArray(finalState.completed_steps)) {
        finalState.completed_steps.forEach((step: string) => stepsToProcess.add(step));
      }
      
      // Add steps that have data in the finalState object (new format)
      Object.keys(finalState).forEach(key => {
        if (key.startsWith('step') && typeof finalState[key] === 'object' && finalState[key] !== null) {
          stepsToProcess.add(key);
        }
      });
      
      stepsToProcess.forEach((stepName: string) => {
        const config = stageConfig[stepName] || { name: stepName, icon: Activity, color: 'gray' };
        
        // Get step data
        const stepData = finalState[stepName];
        
        // Get timing - try multiple approaches
        let startTime: Date | null = null;
        let endTime: Date | null = null;
        let duration = 0;
        
        if (stepData && typeof stepData === 'object') {
          // New format: step data contains timing info
          // Step 5 and Step 6 use statistics.duration
          if ((stepName === 'step5' || stepName === 'step6') && stepData.statistics?.duration !== undefined) {
            duration = stepData.statistics.duration;
            startTime = new Date(processStartTime);
            endTime = new Date(processStartTime + duration * 1000);
          } else if (stepData.performance) {
            duration = stepData.performance.duration || 0;
            // Calculate start/end times based on duration
            startTime = new Date(processStartTime);
            endTime = new Date(processStartTime + duration * 1000);
          } else if (stepData.duration) {
            duration = stepData.duration;
            startTime = new Date(processStartTime);
            endTime = new Date(processStartTime + duration * 1000);
          }
        }
        
        // Fallback to old format timing keys
        if (!startTime) {
          const stepKey = stepName.replace(/_duplication_check|_sql_storage|_qdrant_storage|_analytics_update|_time_filter|_time_generation/, '');
          const startTimeKey = `${stepKey}_start_time`;
          const endTimeKey = `${stepKey}_end_time`;
          
          if (finalState[startTimeKey]) {
            startTime = new Date(finalState[startTimeKey]);
            endTime = finalState[endTimeKey] ? new Date(finalState[endTimeKey]) : new Date();
            duration = (endTime.getTime() - startTime.getTime()) / 1000;
          }
        }
        
        // If we still don't have timing, skip this step
        if (!startTime) {
          startTime = new Date(processStartTime);
          endTime = new Date();
          duration = 0.001;
        }
        
        const cumulativeDuration = (endTime.getTime() - processStartTime) / 1000;
        
        // Prepare step-specific metadata
        let stepMetadata: any = {};
        
        // Extract step key for looking up related data
        const stepKey = stepName.replace(/_duplication_check|_sql_storage|_qdrant_storage|_analytics_update|_time_filter|_time_generation/, '');
        
        // Add token usage from step data if available (new format)
        if (stepData && stepData.usage) {
          stepMetadata.token_usage = {
            input_tokens: stepData.usage.input_tokens || 0,
            output_tokens: stepData.usage.output_tokens || 0,
            total_tokens: stepData.usage.total_tokens || 0
          };
        }
        // Fallback to old format token keys
        else if (stepKey === 'step2' || stepKey === 'step3' || stepKey === 'step4a' || stepKey === 'step4b' || stepKey === 'step5') {
          const inputTokensKey = `${stepKey}_input_tokens`;
          const outputTokensKey = `${stepKey}_output_tokens`;
          const totalTokensKey = `${stepKey}_total_tokens`;
          
          if (finalState[inputTokensKey] !== null) {
            stepMetadata.token_usage = {
              input_tokens: finalState[inputTokensKey] || 0,
              output_tokens: finalState[outputTokensKey] || 0,
              total_tokens: finalState[totalTokensKey] || 0
            };
          }
          
          // Add API response details if available
          const apiDetailsKey = stepKey === 'step2' ? 'api_response_details' : `${stepKey}_api_response_details`;
          if (finalState[apiDetailsKey]) {
            stepMetadata.api_details = finalState[apiDetailsKey];
          }
        }
        
        // Add step-specific metrics from new format
        if (stepData) {
          // New format: metrics are in step data object
          if (stepData.new_nodes) stepMetadata.nodes_generated = stepData.new_nodes;
          if (stepData.topics_count) stepMetadata.topics_count = stepData.topics_count;
          if (stepData.schemas_count) stepMetadata.schemas_count = stepData.schemas_count;
          if (stepData.filtered_nodes) stepMetadata.filtered_nodes = stepData.filtered_nodes;
          if (stepData.enhanced_nodes_count) stepMetadata.enhanced_nodes_count = stepData.enhanced_nodes_count;
          if (stepData.statistics) stepMetadata.statistics = stepData.statistics;
        }
        
        // Fallback to old format metrics
        if (stepKey === 'step2' && !stepMetadata.nodes_generated) {
          stepMetadata.nodes_generated = finalState.nodes_count || 0;
        } else if (stepKey === 'step3' && !stepMetadata.filtered_nodes) {
          stepMetadata.fact_nodes_count = finalState.fact_nodes_count || 0;
          stepMetadata.fact_filtered_ids = finalState.fact_filtered_ids?.length || 0;
        } else if (stepKey === 'step4a' && !stepMetadata.filtered_nodes) {
          stepMetadata.time_filtered_count = finalState.time_filtered_count || 0;
        } else if (stepKey === 'step4b' && !stepMetadata.enhanced_nodes_count) {
          stepMetadata.time_nodes_count = finalState.time_nodes_count || 0;
        } else if (stepKey === 'step5' && !stepMetadata.statistics) {
          stepMetadata.deduplication_stats = finalState.deduplication_stats || {};
        }
        
        // Create logs for expandable view
        const logs: LogEntry[] = [];
        
        // Add timing log
        logs.push({
          timestamp: startTime.toISOString(),
          event: 'timing',
          stage: stepName,
          message: `Step started`,
          data: { duration: duration },
          is_error: false
        } as LogEntry);
        
        // Add token usage log if available
        if (stepMetadata.token_usage) {
          logs.push({
            timestamp: startTime.toISOString(),
            event: 'token_usage',
            stage: stepName,
            message: `Token usage: ${stepMetadata.token_usage.total_tokens} total (${stepMetadata.token_usage.input_tokens} input, ${stepMetadata.token_usage.output_tokens} output)`,
            data: stepMetadata.token_usage,
            is_error: false
          } as LogEntry);
        }
        
        // Add API details log if available
        if (stepMetadata.api_details) {
          logs.push({
            timestamp: startTime.toISOString(),
            event: 'api_details',
            stage: stepName,
            message: `API: ${stepMetadata.api_details.provider} - ${stepMetadata.api_details.model} (${stepMetadata.api_details.response_time?.toFixed(2)}s)`,
            data: stepMetadata.api_details,
            is_error: false
          } as LogEntry);
        }
        
        // Add metrics log if available - support both old and new format
        if (stepMetadata.nodes_generated || stepMetadata.fact_nodes_count || stepMetadata.time_filtered_count || 
            stepMetadata.time_nodes_count || stepMetadata.deduplication_stats || stepMetadata.filtered_nodes ||
            stepMetadata.enhanced_nodes_count || stepMetadata.statistics || stepMetadata.topics_count) {
          
          let metricsMessage = 'Step completed';
          
          if (stepName === 'step1' && stepMetadata.topics_count) {
            metricsMessage = `Initialized ${stepMetadata.schemas_count || 0} schemas and ${stepMetadata.topics_count} topics`;
          } else if (stepName === 'step2' && stepMetadata.nodes_generated) {
            metricsMessage = `Generated ${stepMetadata.nodes_generated} nodes`;
          } else if (stepName === 'step3' && (stepMetadata.fact_nodes_count || stepMetadata.filtered_nodes)) {
            const count = stepMetadata.fact_nodes_count || stepMetadata.filtered_nodes;
            metricsMessage = `Identified ${count} fact nodes`;
          } else if ((stepName === 'step4a' || stepName === 'step4_time_filter') && stepMetadata.filtered_nodes) {
            metricsMessage = `Selected ${stepMetadata.filtered_nodes} nodes for time analysis`;
          } else if ((stepName === 'step4b' || stepName === 'step4b_time_generation') && stepMetadata.enhanced_nodes_count) {
            metricsMessage = `Enhanced ${stepMetadata.enhanced_nodes_count} nodes with time data`;
          } else if (stepName === 'step5' && (stepMetadata.deduplication_stats || stepMetadata.statistics)) {
            const stats = stepMetadata.deduplication_stats || stepMetadata.statistics;
            metricsMessage = `Checked ${stats.total_nodes || 0} nodes, found ${stats.duplicate_nodes_found || stats.nodes_dropped || 0} duplicates`;
          } else if (stepName === 'step6' && stepMetadata.statistics) {
            metricsMessage = `Stored ${stepMetadata.statistics.nodes_stored || 0} nodes to database`;
          }
          
          logs.push({
            timestamp: startTime.toISOString(),
            event: 'metrics',
            stage: stepName,
            message: metricsMessage,
            data: stepMetadata,
            is_error: false
          } as LogEntry);
        }
        
        stages.push({
          id: stepName,
          name: stepName,
          displayName: config.name,
          startTime: startTime.toISOString(),
          endTime: endTime.toISOString(),
          duration: Math.max(duration, 0.001),
          cumulativeDuration: cumulativeDuration,
          status: (finalState.failed_steps && finalState.failed_steps.includes(stepName)) ? 'error' : 'completed',
          message: `${config.name} completed`,
          data: stepMetadata,
          icon: config.icon,
          color: config.color,
          logs: logs,
          isExpanded: false
        });
      });

      // Extract token usage - support both old and new format
      let tokenUsage: TokenUsage | null = null;
      let tokenUsageByStep: Record<string, {input: number, output: number, total: number, cached?: number}> = {};
      
      // Try new format first (from step data)
      let totalPromptTokens = 0;
      let totalCompletionTokens = 0;
      let totalTokens = 0;
      
      // Include all steps that use tokens: step1, step1a, step2, step3, step4_time_filter, step4b_time_generation
      const tokenSteps = ['step1', 'step1a', 'step2', 'step3', 'step4_time_filter', 'step4b_time_generation'];
      
      tokenSteps.forEach(stepName => {
        if (finalState[stepName] && finalState[stepName].usage) {
          const usage = finalState[stepName].usage;
          const inputTokens = usage.input_tokens || 0;
          const outputTokens = usage.output_tokens || 0;
          // Calculate total from input + output if total_tokens is missing or seems wrong
          const totalStepTokens = usage.total_tokens || (inputTokens + outputTokens);
          const cachedTokens = usage.cached_tokens || 0;
          
          totalPromptTokens += inputTokens;
          totalCompletionTokens += outputTokens;
          // Use the calculated total
          totalTokens += totalStepTokens;
          
          // Store step-by-step breakdown
          tokenUsageByStep[stepName] = {
            input: inputTokens,
            output: outputTokens,
            total: totalStepTokens,
            cached: cachedTokens
          };
        }
      });
      
      // Fallback to old format if no tokens found
      if (totalTokens === 0) {
        totalPromptTokens = (finalState.step2_input_tokens || 0) + 
                           (finalState.step3_input_tokens || 0) + 
                           (finalState.step4a_input_tokens || 0) + 
                           (finalState.step4b_input_tokens || 0);
        totalCompletionTokens = (finalState.step2_output_tokens || 0) + 
                               (finalState.step3_output_tokens || 0) + 
                               (finalState.step4a_output_tokens || 0) + 
                               (finalState.step4b_output_tokens || 0);
        totalTokens = (finalState.step2_total_tokens || 0) + 
                     (finalState.step3_total_tokens || 0) + 
                     (finalState.step4a_total_tokens || 0) + 
                     (finalState.step4b_total_tokens || 0);
      }
      
      tokenUsage = {
        prompt_tokens: totalPromptTokens,
        completion_tokens: totalCompletionTokens,
        total_tokens: totalTokens
      };

      // Extract memory hierarchy from current_nodes (new format) or chunks_parsed (old format)
      let memoryHierarchy: MemoryHierarchy | null = null;
      const memoryData = finalState.current_nodes || finalState.chunks_parsed;
      
      if (memoryData && memoryData.length > 0) {
        // Group nodes/chunks by schema and topic
        const hierarchyMap: Record<string, Record<string, any[]>> = {};
        
        memoryData.forEach((node: any) => {
          const schema = node.schema || 'Unknown';
          const topic = node.topic || 'Unknown';
          
          if (!hierarchyMap[schema]) {
            hierarchyMap[schema] = {};
          }
          if (!hierarchyMap[schema][topic]) {
            hierarchyMap[schema][topic] = { situation: [], event: [] };
          }
          
          // Handle both old format (type field) and new format (node_type field)
          const nodeType = node.node_type || node.type || 'unknown';
          
          const item = {
            [`${nodeType === 'Evidence' || nodeType === 'Thoughts' || nodeType === 'Habits' ? 'situation' : 'event'}-label`]: node.label,
            'log-time-stamp': node.log_time_stamp || node['log-time-stamp'],
            'actual-time-stamp': node['start-time-stamp'] || node.log_time_stamp || node['log-time-stamp'],
            Person: node.Person || [],
            Emotion: node.Emotion || [],
            Concept: node.Concept || [],
            Tool: node.Tool || []
          };
          
          // Map node types to situation/event categories
          if (nodeType === 'Evidence' || nodeType === 'Thoughts' || nodeType === 'Habits' || 
              nodeType === 'Preferences' || nodeType === 'Desires' || nodeType === 'situation') {
            hierarchyMap[schema][topic].situation.push(item);
          } else {
            hierarchyMap[schema][topic].event.push(item);
          }
        });

        // Convert to the expected format (use the first schema found)
        const schemas = Object.keys(hierarchyMap);
        if (schemas.length > 0) {
          const firstSchema = schemas[0];
          const topics = Object.entries(hierarchyMap[firstSchema]).map(([topicName, data]) => ({
            'topic-name': topicName,
            situation: data.situation || [],
            event: data.event || []
          }));
          
          memoryHierarchy = {
            schema: firstSchema,
            topic: topics
          };
        }
      }

      // Extract LLM config from api_response_details
      let llmConfig: LLMConfig | null = null;
      if (finalState.api_response_details || finalState.step3_api_response_details) {
        // Use the first available api response details to get model info
        const apiDetails = finalState.api_response_details || 
                          finalState.step3_api_response_details || 
                          finalState.step4a_api_response_details || 
                          finalState.step4b_api_response_details;
        
        llmConfig = {
          model: apiDetails.model || 'unknown',
          max_tokens: 4000, // Default max tokens
          temperature: 0.5, // Default temperature
          top_p: 1.0,      // Default top_p
          response_format: {},
          timeout: 60000,
          retry_attempts: 3
        };
      }

      // Extract duplication results from deduplication_stats
      const duplicationResults: DuplicationResult[] = [];
      if (finalState.deduplication_stats) {
        duplicationResults.push({
          type: 'nodes',
          total_checked: finalState.deduplication_stats.total_nodes || 0,
          duplications_found: finalState.deduplication_stats.duplicate_nodes_found || 0,
          unique_items: (finalState.deduplication_stats.total_nodes || 0) - (finalState.deduplication_stats.duplicate_nodes_found || 0),
          details: finalState.deduplication_stats
        });
      }

      // Extract input conversations from new or old format
      let inputConversations: InputConversation[] = [];
      if (finalState.conversations && Array.isArray(finalState.conversations)) {
        // New format: conversations array
        inputConversations = finalState.conversations.map((conv: any) => ({
          user_input: conv.user_input,
          response: conv.response,
          'time-stamp': conv['time-stamp']
        }));
      } else if (finalState.formatted_conversation_entries) {
        // Old format
        inputConversations = finalState.formatted_conversation_entries;
      }
      
      return { 
        stages, 
        llmConfig, 
        tokenUsage,
        tokenUsageByStep,
        memoryHierarchy, 
        inputConversations,
        duplicationResults 
      };
    }

    // Old format: Keep existing processing logic
    const stages: ProcessingStage[] = [];
    const stageGroups: Record<string, LogEntry[]> = {};
    let llmConfig: LLMConfig | null = null;
    let tokenUsage: TokenUsage | null = null;
    let memoryHierarchy: MemoryHierarchy | null = null;
    let inputConversations: InputConversation[] = [];
    const duplicationResults: DuplicationResult[] = [];

    // Track duplication check types from start logs
    const duplicationCheckTypes: Record<string, string> = {};

    // Group logs by stage
    logs.forEach((log: LogEntry) => {
      if (log.stage) {
        if (!stageGroups[log.stage]) {
          stageGroups[log.stage] = [];
        }
        stageGroups[log.stage].push(log);
      }

      // Extract LLM config and input conversations
      if (log.event === 'llm_request_detailed') {
        if (log.config) {
          llmConfig = {
            model: log.config.model || '',
            max_tokens: log.config.max_tokens || 0,
            temperature: log.config.temperature || 0,
            top_p: log.config.top_p || 0,
            response_format: log.config.response_format || {},
            timeout: log.config.timeout || 0,
            retry_attempts: log.config.retry_attempts || 0
          };
        }
        
        // Extract input conversations
        if (log.input_conversations) {
          inputConversations = log.input_conversations as InputConversation[];
        }

        if (log.tokens_used) {
          tokenUsage = {
            prompt_tokens: log.tokens_used.prompt_tokens || 0,
            completion_tokens: log.tokens_used.completion_tokens || 0,
            total_tokens: log.tokens_used.total_tokens || 0
          };
        }
      }

      // Extract LLM response with hierarchy
      if (log.event === 'llm_response_detailed' && log.response_content) {
        try {
          const parsed = JSON.parse(log.response_content);
          if (parsed.schema && parsed.topic) {
            memoryHierarchy = parsed as MemoryHierarchy;
          }
        } catch (e) {
          console.warn('Failed to parse LLM response:', e);
        }
      }

      // Extract token usage from response
      if (log.event === 'stage' && log.stage === 'llm_response_received' && log.data?.tokens) {
        tokenUsage = {
          prompt_tokens: log.data.tokens.prompt_tokens || 0,
          completion_tokens: log.data.tokens.completion_tokens || 0,
          total_tokens: log.data.tokens.total_tokens || 0
        };
      }

      // Track duplication check start types
      if (log.event === 'stage' && log.stage === 'duplication_check_start' && log.data?.check_type) {
        duplicationCheckTypes[log.timestamp] = log.data.check_type;
      }

      // Extract duplication results
      if (log.event === 'stage' && log.stage === 'duplication_check_complete' && log.data) {
        // Try to get the type from the log data, or infer from the summary fields
        let checkType = log.data.check_type || 'unknown';
        
        // If check_type is not present, try to infer from the fields in the summary
        if (!log.data.check_type) {
          // Look for specific fields that indicate the type
          if (log.data.nodes_duplicates !== undefined || log.data.nodes_checked !== undefined) {
            checkType = 'nodes';
          } else if (log.data.entities_duplicates !== undefined || log.data.entities_checked !== undefined) {
            checkType = 'entities';
          } else if (log.data.topics_duplicates !== undefined || log.data.topics_checked !== undefined) {
            checkType = 'topics';
          } else if (log.data.schemas_duplicates !== undefined || log.data.schemas_checked !== undefined) {
            checkType = 'schemas';
          } else if (log.data.total_checked !== undefined) {
            // If it's a general duplication check, use "memory processing"
            checkType = 'memory processing';
          }
        }

        duplicationResults.push({
          type: checkType,
          total_checked: log.data.total_checked || 0,
          duplications_found: log.data.duplications_found || 0,
          unique_items: log.data.unique_items || 0,
          details: log.data
        });
      }
    });

    // Convert stage groups to structured stages
    const stageOrder = [
      'processing_start',
      'conversation_extraction',
      'timeline_generation',
      'conversation_formatting',
      'summary_generation_start',
      'llm_request_sent',
      'llm_response_received',
      'duplication_check_start',
      'duplication_check_schemas_start',
      'duplication_check_topics_start',
      'duplication_check_entities_start',
      'duplication_check_complete',
      'summary_parsing',
      'qdrant_preparation',
      'qdrant_storage',
      'sql_storage_start',
      'sql_topics_schemas_extraction',
      'sql_topics_schemas_storage',
      'sql_entities_extraction',
      'sql_entities_storage',
      'sql_storage_complete',
      'conversation_marking',
      'processing_complete'
    ];

    const stageConfig: Record<string, { name: string; icon: any; color: string }> = {
      processing_start: { name: 'Processing Start', icon: Activity, color: 'blue' },
      conversation_extraction: { name: 'Conversation Extraction', icon: MessageSquare, color: 'green' },
      timeline_generation: { name: 'Timeline Generation', icon: Clock, color: 'purple' },
      conversation_formatting: { name: 'Conversation Formatting', icon: Code2, color: 'cyan' },
      summary_generation_start: { name: 'LLM Processing', icon: Brain, color: 'orange' },
      llm_request_sent: { name: 'LLM Request', icon: Zap, color: 'yellow' },
      llm_response_received: { name: 'LLM Response', icon: CheckCircle, color: 'green' },
      duplication_check_start: { name: 'Node Duplication Check', icon: Search, color: 'pink' },
      duplication_check_schemas_start: { name: 'Schema Duplication Check', icon: Search, color: 'pink' },
      duplication_check_topics_start: { name: 'Topic Duplication Check', icon: Search, color: 'pink' },
      duplication_check_entities_start: { name: 'Entity Duplication Check', icon: Search, color: 'pink' },
      duplication_check_complete: { name: 'Duplication Complete', icon: Filter, color: 'pink' },
      summary_parsing: { name: 'Summary Parsing', icon: FileText, color: 'indigo' },
      qdrant_preparation: { name: 'Vector Preparation', icon: Target, color: 'red' },
      qdrant_storage: { name: 'Vector Storage', icon: Database, color: 'red' },
      sql_storage_start: { name: 'SQL Storage Start', icon: Database, color: 'blue' },
      sql_topics_schemas_extraction: { name: 'Topics/Schemas Extraction', icon: Layers, color: 'blue' },
      sql_topics_schemas_storage: { name: 'Topics/Schemas Storage', icon: Database, color: 'blue' },
      sql_entities_extraction: { name: 'Entities Extraction', icon: Hash, color: 'blue' },
      sql_entities_storage: { name: 'Entities Storage', icon: Database, color: 'blue' },
      sql_storage_complete: { name: 'SQL Storage Complete', icon: CheckCircle, color: 'blue' },
      conversation_marking: { name: 'Conversation Marking', icon: Check, color: 'green' },
      processing_complete: { name: 'Processing Complete', icon: CheckCircle, color: 'green' }
    };

    // Get the absolute start time of the session
    const sessionStartTime = logs.length > 0 ? new Date(logs[0].timestamp).getTime() : 0;

    // Filter to only include stages that are present in the logs
    const presentStageKeys = stageOrder.filter(stageKey => stageGroups[stageKey]);

    // Convert stage groups to structured stages
    presentStageKeys.forEach((stageKey, index) => {
      const stageLogs = stageGroups[stageKey];
      if (!stageLogs || stageLogs.length === 0) return;

      const firstLog = stageLogs[0];
      const config = stageConfig[stageKey];
      
      const startTime = new Date(firstLog.timestamp);
      let endTime: Date;
      let duration: number;

      // The end time of the current stage is the start time of the next stage
      const nextStageKey = presentStageKeys[index + 1];
      if (nextStageKey) {
        const nextStageFirstLog = stageGroups[nextStageKey][0];
        endTime = new Date(nextStageFirstLog.timestamp);
      } else {
        // For the last stage, the end time is its own last log's timestamp.
        const lastLog = stageLogs[stageLogs.length - 1];
        endTime = new Date(lastLog.timestamp);
      }

      duration = (endTime.getTime() - startTime.getTime()) / 1000;

      // The very first stage should have 0 duration
      if (index === 0) {
        duration = 0;
      }
      
      const cumulativeDuration = (endTime.getTime() - sessionStartTime) / 1000;

      const hasError = stageLogs.some(log => log.is_error);
      const status = hasError ? 'error' : 'completed';

      stages.push({
        id: stageKey,
        name: stageKey,
        displayName: config?.name || stageKey,
        startTime: firstLog.timestamp,
        endTime: endTime.toISOString(),
        duration: Math.max(duration, 0.001), // Ensure minimum 1ms duration
        cumulativeDuration: cumulativeDuration,
        status: status,
        message: firstLog.message, // Use first log's message as default
        data: firstLog.data,
        icon: config?.icon || Activity,
        color: config?.color || 'gray',
        logs: stageLogs,
        isExpanded: false
      });
    });

    return { stages, llmConfig, tokenUsage, tokenUsageByStep: {}, memoryHierarchy, inputConversations, duplicationResults };
  };

  const { stages, llmConfig, tokenUsage, tokenUsageByStep, memoryHierarchy, inputConversations, duplicationResults } = processLogs();

  const formatDuration = (seconds: number) => {
    if (seconds < 1) return `${Math.round(seconds * 1000)}ms`;
    if (seconds < 60) return `${seconds.toFixed(1)}s`;
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}m ${secs}s`;
  };

  const getStageColor = (color: string) => {
    const colors: Record<string, string> = {
      blue: 'bg-blue-500',
      green: 'bg-green-500',
      purple: 'bg-purple-500',
      cyan: 'bg-cyan-500',
      orange: 'bg-orange-500',
      yellow: 'bg-yellow-500',
      pink: 'bg-pink-500',
      indigo: 'bg-indigo-500',
      red: 'bg-red-500',
      gray: 'bg-gray-500'
    };
    return colors[color] || 'bg-gray-500';
  };

  const toggleStageExpansion = (stageId: string) => {
    setExpandedStages(prev => {
      const next = new Set(prev);
      if (next.has(stageId)) {
        next.delete(stageId);
      } else {
        next.add(stageId);
      }
      return next;
    });
  };

  const toggleTopicExpansion = (topicName: string) => {
    setExpandedTopics(prev => {
      const next = new Set(prev);
      if (next.has(topicName)) {
        next.delete(topicName);
      } else {
        next.add(topicName);
      }
      return next;
    });
  };

  const copyToClipboard = (text: string, type: string) => {
    navigator.clipboard.writeText(text);
    setCopiedText(type);
    setTimeout(() => setCopiedText(null), 2000);
  };

  const formatTimestamp = (timestamp: string) => {
    // Check if the timestamp is a valid date format
    const date = new Date(timestamp);
    if (!isNaN(date.getTime())) {
      return date.toLocaleString();
    }
    // If not a valid date, return the string as-is
    return timestamp;
  };

  const getEntityIcon = (type: string) => {
    switch (type) {
      case 'Person': return Users;
      case 'Emotion': return Heart;
      case 'Concept': return Tag;
      case 'Tool': return Wrench;
      default: return Tag;
    }
  };

  const getEntityColor = (type: string) => {
    switch (type) {
      case 'Person': return 'bg-blue-100 text-blue-800';
      case 'Emotion': return 'bg-red-100 text-red-800';
      case 'Concept': return 'bg-green-100 text-green-800';
      case 'Tool': return 'bg-purple-100 text-purple-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  // Use processing_time from the root log if available, otherwise calculate from stages
  const totalDuration = logs.length === 1 && typeof logs[0] === 'object' && 'processing_time' in logs[0]
    ? logs[0].processing_time
    : stages.length > 0 
      ? (new Date(stages[stages.length - 1].endTime || stages[stages.length - 1].startTime).getTime() - 
         new Date(stages[0].startTime).getTime()) / 1000 
      : 0;

  // Calculate step durations for the timeline bar
  const getStepDurations = () => {
    if (logs.length === 1 && 'final_state' in logs[0]) {
      const finalState = (logs[0] as any).final_state;
      const durations: Array<{name: string; duration: number; color: string; parallel?: boolean}> = [];
      
      // Step 1: Data initialization
      if (finalState.step1?.statistics?.duration) {
        durations.push({
          name: 'Data Init',
          duration: finalState.step1.statistics.duration,
          color: 'bg-blue-500'
        });
      }
      
      // Step 1a: Conversation cleaning
      if (finalState.step1a?.performance?.duration) {
        durations.push({
          name: 'Clean Conv',
          duration: finalState.step1a.performance.duration,
          color: 'bg-cyan-500'
        });
      }
      
      // Step 2: Node generation
      if (finalState.step2?.performance?.duration) {
        durations.push({
          name: 'Generate Nodes',
          duration: finalState.step2.performance.duration,
          color: 'bg-green-500'
        });
      }
      
      // Step 3 and Step 4 are parallel - show them separately
      const step3Duration = finalState.step3?.performance?.duration || 0;
      const step4Duration = finalState.step4_time_filter?.performance?.duration || 0;
      const step4bDuration = finalState.step4b_time_generation?.performance?.duration || 0;
      
      // Step 3: Fact Filtering (runs in parallel with step 4)
      if (step3Duration > 0) {
        durations.push({
          name: 'Fact Filter',
          duration: step3Duration,
          color: 'bg-purple-500',
          parallel: true
        });
      }
      
      // Step 4: Time Filter & Generation (runs in parallel with step 3)
      const step4TotalDuration = step4Duration + step4bDuration;
      if (step4TotalDuration > 0) {
        durations.push({
          name: 'Time Process',
          duration: step4TotalDuration,
          color: 'bg-yellow-500',
          parallel: true
        });
      }
      
      // Step 5: Duplication check - use statistics.duration
      if (finalState.step5?.statistics?.duration) {
        durations.push({
          name: 'Dup Check',
          duration: finalState.step5.statistics.duration,
          color: 'bg-orange-500'
        });
      }
      
      // Step 6: SQL Storage - use statistics.duration
      if (finalState.step6?.statistics?.duration) {
        durations.push({
          name: 'Storage',
          duration: finalState.step6.statistics.duration,
          color: 'bg-red-500'
        });
      }
      
      // Step 8: Analytics update
      if (finalState.step8?.duration) {
        durations.push({
          name: 'Analytics',
          duration: finalState.step8.duration,
          color: 'bg-indigo-500'
        });
      }
      
      return durations;
    }
    
    // Fallback for old format
    return stages.map(stage => ({
      name: stage.displayName,
      duration: stage.duration || 0,
      color: getColorClass(stage.color)
    }));
  };

  const stepDurations = getStepDurations();

  return ReactDOM.createPortal(
    <div className={cn(
      "fixed inset-0 bg-black/50 flex items-center justify-center z-[9999]",
      isFullscreen ? "p-0" : "p-4"
    )}>
      <div className={cn(
        "bg-white shadow-2xl flex flex-col",
        isFullscreen
          ? "w-full h-full rounded-none"
          : "rounded-2xl w-full max-w-7xl max-h-[90vh]"
      )}>
        {/* Header */}
        <div className="p-6 border-b border-gray-200 bg-gradient-to-r from-blue-600 to-purple-600 text-white flex-shrink-0">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <div className="p-2 bg-white/20 rounded-lg">
                <Brain className="w-6 h-6" />
              </div>
              <div>
                <h2 className="text-2xl font-bold">Memory Processing Visualization</h2>
                <p className="text-blue-100 mt-1">
                  Session: {session_id?.slice(0, 8)}... | User: {user_id.slice(0, 8)}...
                </p>
              </div>
            </div>
            <div className="flex items-center space-x-2">
              <button
                onClick={() => setIsFullscreen(!isFullscreen)}
                className="p-2 bg-white/20 rounded-lg hover:bg-white/30 transition-colors"
                title={isFullscreen ? "Exit Fullscreen" : "Enter Fullscreen"}
              >
                {isFullscreen ? (
                  <Minimize className="w-5 h-5" />
                ) : (
                  <Maximize className="w-5 h-5" />
                )}
              </button>
              <button
                onClick={onClose}
                className="p-2 bg-white/20 rounded-lg hover:bg-white/30 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto min-h-0">
          {/* Unified Action Cards */}
          <div className="p-6 border-b border-gray-200 bg-gray-50">
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              {/* Total Duration */}
              <div className={cn(
                "rounded-lg shadow-sm cursor-pointer hover:shadow-md transition-all",
                showDurationDetails 
                  ? "bg-gradient-to-r from-blue-500 via-purple-500 to-pink-500 p-[1px]" 
                  : "bg-white p-4"
              )}
                   onClick={() => setShowDurationDetails(!showDurationDetails)}>
                <div className={cn(
                  "bg-white rounded-lg flex items-center justify-between",
                  showDurationDetails ? "p-4" : ""
                )}>
                  <div>
                    <p className="text-sm text-gray-600">Total Duration</p>
                    <p className="text-2xl font-bold text-blue-600">{formatDuration(totalDuration)}</p>
                  </div>
                  <Timer className="w-8 h-8 text-blue-500" />
                </div>
              </div>
              
              {/* Total Tokens */}
              {tokenUsage && (
                <div className={cn(
                  "rounded-lg shadow-sm cursor-pointer hover:shadow-md transition-all",
                  showTokens 
                    ? "bg-gradient-to-r from-purple-500 via-pink-500 to-rose-500 p-[1px]" 
                    : "bg-white p-4"
                )}
                     onClick={() => setShowTokens(!showTokens)}>
                  <div className={cn(
                    "bg-white rounded-lg flex items-center justify-between",
                    showTokens ? "p-4" : ""
                  )}>
                    <div>
                      <p className="text-sm text-gray-600">Total Tokens</p>
                      <p className="text-2xl font-bold text-purple-600">{tokenUsage.total_tokens.toLocaleString()}</p>
                    </div>
                    <TrendingUp className="w-8 h-8 text-purple-500" />
                  </div>
                </div>
              )}
              
              {/* Memory Nodes */}
              <div className={cn(
                "rounded-lg shadow-sm cursor-pointer hover:shadow-md transition-all",
                showMemoryNodes 
                  ? "bg-gradient-to-r from-orange-500 via-red-500 to-pink-500 p-[1px]" 
                  : "bg-white p-4"
              )}
                   onClick={() => setShowMemoryNodes(!showMemoryNodes)}>
                <div className={cn(
                  "bg-white rounded-lg flex items-center justify-between",
                  showMemoryNodes ? "p-4" : ""
                )}>
                  <div>
                    <p className="text-sm text-gray-600">Memory Nodes</p>
                    <p className="text-2xl font-bold text-orange-600">
                      {logs.length === 1 && 'final_state' in logs[0] 
                        ? ((logs[0] as any).final_state.current_nodes?.length || 0)
                        : status?.memory_nodes_generated || 0}
                    </p>
                  </div>
                  <Network className="w-8 h-8 text-orange-500" />
                </div>
              </div>

              {/* Input Data */}
              {inputConversations.length > 0 && (
                <div className={cn(
                  "rounded-lg shadow-sm cursor-pointer hover:shadow-md transition-all",
                  showInputData 
                    ? "bg-gradient-to-r from-emerald-500 via-teal-500 to-cyan-500 p-[1px]" 
                    : "bg-white p-4"
                )}
                     onClick={() => setShowInputData(!showInputData)}>
                  <div className={cn(
                    "bg-white rounded-lg flex items-center justify-between",
                    showInputData ? "p-4" : ""
                  )}>
                    <div>
                      <p className="text-sm text-gray-600">Input Data</p>
                      <p className="text-2xl font-bold text-emerald-600">{inputConversations.length}</p>
                    </div>
                    <MessageSquare className="w-8 h-8 text-emerald-500" />
                  </div>
                </div>
              )}

              {/* Memory Hierarchy */}
              {(memoryHierarchy || (logs.length === 1 && 'final_state' in logs[0])) && (
                <div className={cn(
                  "rounded-lg shadow-sm cursor-pointer hover:shadow-md transition-all",
                  showHierarchy 
                    ? "bg-gradient-to-r from-indigo-500 via-blue-500 to-purple-500 p-[1px]" 
                    : "bg-white p-4"
                )}
                     onClick={() => setShowHierarchy(!showHierarchy)}>
                  <div className={cn(
                    "bg-white rounded-lg flex items-center justify-between",
                    showHierarchy ? "p-4" : ""
                  )}>
                    <div>
                      <p className="text-sm text-gray-600">Memory Topics</p>
                      <p className="text-2xl font-bold text-indigo-600">
                        {logs.length === 1 && 'final_state' in logs[0] && (logs[0] as any).final_state.step6
                          ? ((logs[0] as any).final_state.step6.statistics?.topics_stored || 0)
                          : memoryHierarchy?.topic.length || 0}
                      </p>
                    </div>
                    <Brain className="w-8 h-8 text-indigo-500" />
                  </div>
                </div>
              )}

              {/* Model Configuration */}
              {llmConfig && (
                <div className={cn(
                  "rounded-lg shadow-sm cursor-pointer hover:shadow-md transition-all",
                  showConfig 
                    ? "bg-gradient-to-r from-blue-500 via-cyan-500 to-teal-500 p-[1px]" 
                    : "bg-white p-4"
                )}
                     onClick={() => setShowConfig(!showConfig)}>
                  <div className={cn(
                    "bg-white rounded-lg flex items-center justify-between",
                    showConfig ? "p-4" : ""
                  )}>
                    <div>
                      <p className="text-sm text-gray-600">Model Config</p>
                      <p className="text-2xl font-bold text-blue-600">{llmConfig.model}</p>
                    </div>
                    <Settings className="w-8 h-8 text-blue-500" />
                  </div>
                </div>
              )}

              {/* Duplication Results */}
              {(logs.length === 1 && 'final_state' in logs[0] && (logs[0] as any).final_state.step5) && (
                <div className={cn(
                  "rounded-lg shadow-sm cursor-pointer hover:shadow-md transition-all",
                  showDuplication 
                    ? "bg-gradient-to-r from-pink-500 via-rose-500 to-red-500 p-[1px]" 
                    : "bg-white p-4"
                )}
                     onClick={() => setShowDuplication(!showDuplication)}>
                  <div className={cn(
                    "bg-white rounded-lg flex items-center justify-between",
                    showDuplication ? "p-4" : ""
                  )}>
                    <div>
                      <p className="text-sm text-gray-600">Duplications Found</p>
                      <p className="text-2xl font-bold text-pink-600">
                        {(() => {
                          const step5 = (logs[0] as any).final_state.step5;
                          // Get node duplications count
                          const nodeDups = step5.statistics?.nodes_dropped || 
                                          step5.dropped_node_ids?.length || 0;
                          // Get entity remapping count  
                          const entityDups = step5.statistics?.entities_remapped || 
                                           Object.keys(step5.entity_remapping || {}).length || 0;
                          return nodeDups + entityDups;
                        })()}
                      </p>
                    </div>
                    <Search className="w-8 h-8 text-pink-500" />
                  </div>
                </div>
              )}

              {/* Entity Information */}
              {logs.length === 1 && 'final_state' in logs[0] && (
                <div className={cn(
                  "rounded-lg shadow-sm cursor-pointer hover:shadow-md transition-all",
                  showEntities 
                    ? "bg-gradient-to-r from-teal-500 via-cyan-500 to-blue-500 p-[1px]" 
                    : "bg-white p-4"
                )}
                     onClick={() => setShowEntities(!showEntities)}>
                  <div className={cn(
                    "bg-white rounded-lg flex items-center justify-between",
                    showEntities ? "p-4" : ""
                  )}>
                    <div>
                      <p className="text-sm text-gray-600">Entities Extracted</p>
                      <p className="text-2xl font-bold text-teal-600">
                        {(() => {
                          const finalState = (logs[0] as any).final_state;
                          // Count from step6 entity_id_map or step2 entities_by_type
                          if (finalState.step6?.entity_id_map) {
                            return Object.keys(finalState.step6.entity_id_map).length;
                          } else if (finalState.step2?.entities_by_type) {
                            const entities = finalState.step2.entities_by_type;
                            return Object.values(entities).reduce((sum: number, arr: any) => sum + (Array.isArray(arr) ? arr.length : 0), 0);
                          }
                          return 0;
                        })()}
                      </p>
                    </div>
                    <Users className="w-8 h-8 text-teal-500" />
                  </div>
                </div>
              )}

              {/* Quality Metrics */}
              {logs.length === 1 && 'final_state' in logs[0] && (logs[0] as any).final_state?.quality_metrics && (
                <div className={cn(
                  "rounded-lg shadow-sm cursor-pointer hover:shadow-md transition-all",
                  showQualityMetrics 
                    ? "bg-gradient-to-r from-amber-500 via-orange-500 to-yellow-500 p-[1px]" 
                    : "bg-white p-4"
                )}
                     onClick={() => setShowQualityMetrics(!showQualityMetrics)}>
                  <div className={cn(
                    "bg-white rounded-lg flex items-center justify-between",
                    showQualityMetrics ? "p-4" : ""
                  )}>
                    <div>
                      <p className="text-sm text-gray-600">Avg Chars/Conv</p>
                      <p className="text-2xl font-bold text-amber-600">
                        {(logs[0] as any).final_state.quality_metrics.avg_chars_per_conversation?.toFixed(1) || 0}
                      </p>
                    </div>
                    <BarChart3 className="w-8 h-8 text-amber-500" />
                  </div>
                </div>
              )}

              {/* JSON Log View */}
              <div className={cn(
                "rounded-lg shadow-sm cursor-pointer hover:shadow-md transition-all",
                showJsonLog 
                  ? "bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 p-[1px]" 
                  : "bg-white p-4"
              )}
                   onClick={() => setShowJsonLog(!showJsonLog)}>
                <div className={cn(
                  "bg-white rounded-lg flex items-center justify-between",
                  showJsonLog ? "p-4" : ""
                )}>
                  <div>
                    <p className="text-sm text-gray-600">Raw JSON Log</p>
                    <p className="text-2xl font-bold text-indigo-600">View</p>
                  </div>
                  <FileJson className="w-8 h-8 text-indigo-500" />
                </div>
              </div>
            </div>
          </div>

          {/* Input Data Panel */}
          {showInputData && inputConversations.length > 0 && (
            <div className="p-6 border-b border-gray-200 bg-emerald-50">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold flex items-center space-x-2">
                  <MessageSquare className="w-5 h-5" />
                  <span>Input Data - {inputConversations.length} Conversations</span>
                </h3>
                <button
                  onClick={() => copyToClipboard(JSON.stringify(inputConversations, null, 2), 'inputData')}
                  className="flex items-center space-x-1 text-sm text-gray-600 hover:text-gray-800"
                >
                  {copiedText === 'inputData' ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
                  <span>Copy All</span>
                </button>
              </div>
              
              <div className="max-h-96 overflow-y-auto space-y-4">
                {inputConversations.map((conversation, index) => (
                  <div key={index} className="bg-white p-4 rounded-lg shadow-sm border-l-4 border-emerald-400">
                    <div className="flex items-start justify-between mb-2">
                      <span className="text-sm font-medium text-emerald-700">Conversation {index + 1}</span>
                      <span className="text-xs text-gray-500">{formatTimestamp(conversation["time-stamp"])}</span>
                    </div>
                    
                    <div className="space-y-3">
                      <div className="bg-gray-50 p-3 rounded-lg">
                        <p className="text-sm font-medium text-gray-700 mb-1">User Input:</p>
                        <p className="text-sm text-gray-900">{conversation.user_input}</p>
                      </div>
                      
                      <div className="bg-blue-50 p-3 rounded-lg">
                        <p className="text-sm font-medium text-blue-700 mb-1">Response:</p>
                        <p className="text-sm text-blue-900">{conversation.response}</p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Memory Nodes Panel */}
          {showMemoryNodes && (logs.length === 1 && 'final_state' in logs[0]) && (
            <div className="p-6 border-b border-gray-200 bg-orange-50">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold flex items-center space-x-2">
                  <Network className="w-5 h-5" />
                  <span>Memory Nodes - Final Results</span>
                </h3>
                <button
                  onClick={() => {
                    const finalState = (logs[0] as any).final_state;
                    const nodes = finalState.current_nodes || finalState.deduplicated_nodes || finalState.final_nodes || [];
                    copyToClipboard(JSON.stringify(nodes, null, 2), 'memoryNodes');
                  }}
                  className="flex items-center space-x-1 text-sm text-gray-600 hover:text-gray-800"
                >
                  {copiedText === 'memoryNodes' ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
                  <span>Copy All</span>
                </button>
              </div>
              
              {(() => {
                const finalState = (logs[0] as any).final_state;
                const nodes = finalState.current_nodes || finalState.deduplicated_nodes || finalState.final_nodes || [];
                
                if (nodes.length === 0) {
                  return (
                    <div className="text-center py-8 text-gray-500">
                      <Network className="w-12 h-12 mx-auto mb-2 opacity-50" />
                      <p>No memory nodes found</p>
                    </div>
                  );
                }
                
                // Group nodes by schema for better organization
                const nodesBySchema: Record<string, any[]> = {};
                nodes.forEach((node: any) => {
                  const schema = node.schema || 'Unknown';
                  if (!nodesBySchema[schema]) {
                    nodesBySchema[schema] = [];
                  }
                  nodesBySchema[schema].push(node);
                });
                
                return (
                  <div className="max-h-96 overflow-y-auto space-y-6">
                    {Object.entries(nodesBySchema).map(([schema, schemaNodes]) => (
                      <div key={schema} className="bg-white rounded-lg shadow-sm p-4">
                        <h4 className="text-lg font-medium text-gray-900 mb-4 flex items-center space-x-2">
                          <Layers className="w-5 h-5 text-orange-600" />
                          <span>{schema}</span>
                          <span className="text-sm text-gray-500">({schemaNodes.length} nodes)</span>
                        </h4>
                        
                        <div className="space-y-3">
                          {schemaNodes.map((node: any, nodeIndex: number) => (
                            <div key={nodeIndex} className="border-l-4 border-orange-300 pl-4 py-3 bg-gray-50 rounded-r-lg">
                              <div className="flex items-start justify-between mb-2">
                                <div className="flex-1">
                                  <h5 className="font-medium text-gray-900 mb-1">{node.label}</h5>
                                  <div className="flex items-center space-x-4 text-sm text-gray-600">
                                    <span className="flex items-center space-x-1">
                                      <Brain className="w-4 h-4" />
                                      <span>{node.topic || 'No topic'}</span>
                                    </span>
                                    <span className={cn(
                                      "px-2 py-0.5 rounded-full text-xs font-medium",
                                      node.node_type === 'Evidence' ? "bg-blue-100 text-blue-800" :
                                      node.node_type === 'Thoughts' ? "bg-purple-100 text-purple-800" :
                                      node.node_type === 'Habits' ? "bg-green-100 text-green-800" :
                                      node.node_type === 'Preferences' ? "bg-yellow-100 text-yellow-800" :
                                      node.node_type === 'Desires' ? "bg-pink-100 text-pink-800" :
                                      "bg-gray-100 text-gray-800"
                                    )}>
                                      {node.node_type || node.type || 'Unknown'}
                                    </span>
                                    {node.is_fact !== undefined && (
                                      <span className={cn(
                                        "text-xs",
                                        node.is_fact ? "text-green-600" : "text-gray-500"
                                      )}>
                                        {node.is_fact ? '✓ Fact' : 'Non-fact'}
                                      </span>
                                    )}
                                  </div>
                                </div>
                              </div>
                              
                              {/* Timestamps */}
                              {(node.start_time_stamp || node.end_time_stamp || node.log_time_stamp) && (
                                <div className="flex items-center space-x-2 text-xs text-gray-600 mb-2">
                                  <Calendar className="w-3 h-3" />
                                  <div className="flex-1">
                                    {node.log_time_stamp && (
                                      <div>
                                        <span className="font-medium">Logged:</span> {formatTimestamp(node.log_time_stamp)}
                                      </div>
                                    )}
                                    {node.start_time_stamp && (
                                      <div>
                                        <span className="font-medium">Start:</span> {formatTimestamp(node.start_time_stamp)}
                                      </div>
                                    )}
                                    {node.end_time_stamp && (
                                      <div>
                                        <span className="font-medium">End:</span> {formatTimestamp(node.end_time_stamp)}
                                      </div>
                                    )}
                                  </div>
                                </div>
                              )}
                              
                              {/* Time Series Note */}
                              {node.time_series_note && (
                                <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 mb-2">
                                  <div className="flex items-start space-x-2">
                                    <Clock className="w-4 h-4 text-blue-600 mt-0.5" />
                                    <div className="flex-1">
                                      <p className="text-xs font-medium text-blue-800 mb-1">Time Series Note:</p>
                                      <p className="text-sm text-blue-900">{node.time_series_note}</p>
                                    </div>
                                  </div>
                                </div>
                              )}
                              
                              {/* Entities */}
                              <div className="flex flex-wrap gap-1 mt-2">
                                {['Person', 'Emotion', 'Concept', 'Tool'].map(entityType => {
                                  const entities = node[entityType];
                                  if (!Array.isArray(entities) || entities.length === 0) return null;
                                  const IconComponent = getEntityIcon(entityType);
                                  return entities.map((entity: string, entityIndex: number) => (
                                    <span
                                      key={`${entityType}-${entityIndex}`}
                                      className={cn("inline-flex items-center space-x-1 px-2 py-1 text-xs rounded-full", getEntityColor(entityType))}
                                    >
                                      <IconComponent className="w-3 h-3" />
                                      <span>{entity}</span>
                                    </span>
                                  ));
                                })}
                              </div>
                              
                              {/* Additional metadata */}
                              <div className="mt-2 flex flex-wrap gap-2 text-xs text-gray-500">
                                {node.id && (
                                  <span>ID: {node.id}</span>
                                )}
                                {node.source_conversation_id && (
                                  <span>• Conv: #{node.source_conversation_id}</span>
                                )}
                                {node.log_time_stamp && (
                                  <span>• Logged: {formatTimestamp(node.log_time_stamp)}</span>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                );
              })()}
            </div>
          )}

          {/* Memory Hierarchy Panel - Topics and Schemas */}
          {showHierarchy && (logs.length === 1 && 'final_state' in logs[0]) && (
            <div className="p-6 border-b border-gray-200 bg-indigo-50">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold flex items-center space-x-2">
                  <Layers className="w-5 h-5" />
                  <span>Memory Hierarchy - Topics & Schemas</span>
                </h3>
              </div>
              
              {(() => {
                const finalState = (logs[0] as any).final_state;
                const nodes = finalState.current_nodes || [];
                
                if (nodes.length === 0) {
                  return (
                    <div className="text-center py-8 text-gray-500">
                      <Layers className="w-12 h-12 mx-auto mb-2 opacity-50" />
                      <p>No hierarchy data found</p>
                    </div>
                  );
                }
                
                // Group nodes by schema and then by topic
                const hierarchy: Record<string, Record<string, any[]>> = {};
                nodes.forEach((node: any) => {
                  const schema = node.schema || 'Unknown';
                  const topic = node.topic || 'Unknown';
                  
                  if (!hierarchy[schema]) {
                    hierarchy[schema] = {};
                  }
                  if (!hierarchy[schema][topic]) {
                    hierarchy[schema][topic] = [];
                  }
                  hierarchy[schema][topic].push(node);
                });
                
                return (
                  <div className="space-y-4 max-h-96 overflow-y-auto">
                    {Object.entries(hierarchy).map(([schema, topics]) => (
                      <div key={schema} className="bg-white rounded-lg shadow-sm p-4">
                        <div 
                          className="flex items-center justify-between cursor-pointer"
                          onClick={() => {
                            const key = `schema-${schema}`;
                            setExpandedTopics(prev => {
                              const next = new Set(prev);
                              if (next.has(key)) {
                                next.delete(key);
                              } else {
                                next.add(key);
                              }
                              return next;
                            });
                          }}
                        >
                          <h4 className="text-lg font-medium text-gray-900 flex items-center space-x-2">
                            <Layers className="w-5 h-5 text-indigo-600" />
                            <span>{schema}</span>
                            <span className="text-sm text-gray-500">
                              ({Object.keys(topics).length} topics, {Object.values(topics).flat().length} nodes)
                            </span>
                          </h4>
                          {expandedTopics.has(`schema-${schema}`) ? (
                            <ChevronDown className="w-5 h-5 text-gray-400" />
                          ) : (
                            <ChevronRight className="w-5 h-5 text-gray-400" />
                          )}
                        </div>
                        
                        {expandedTopics.has(`schema-${schema}`) && (
                          <div className="mt-4 space-y-3">
                            {Object.entries(topics).map(([topic, topicNodes]) => (
                              <div key={topic} className="border-l-4 border-indigo-300 pl-4">
                                <div 
                                  className="flex items-center justify-between cursor-pointer"
                                  onClick={() => {
                                    const key = `topic-${schema}-${topic}`;
                                    setExpandedTopics(prev => {
                                      const next = new Set(prev);
                                      if (next.has(key)) {
                                        next.delete(key);
                                      } else {
                                        next.add(key);
                                      }
                                      return next;
                                    });
                                  }}
                                >
                                  <h5 className="font-medium text-gray-800 flex items-center space-x-2">
                                    <Target className="w-4 h-4 text-indigo-500" />
                                    <span>{topic}</span>
                                    <span className="text-sm text-gray-500">({topicNodes.length} nodes)</span>
                                  </h5>
                                  {expandedTopics.has(`topic-${schema}-${topic}`) ? (
                                    <ChevronDown className="w-4 h-4 text-gray-400" />
                                  ) : (
                                    <ChevronRight className="w-4 h-4 text-gray-400" />
                                  )}
                                </div>
                                
                                {expandedTopics.has(`topic-${schema}-${topic}`) && (
                                  <div className="mt-2 space-y-2">
                                    {topicNodes.map((node: any, idx: number) => (
                                      <div key={idx} className="bg-gray-50 p-2 rounded text-sm">
                                        <p className="text-gray-800">{node.label}</p>
                                        <div className="flex items-center space-x-2 mt-1 text-xs text-gray-500">
                                          <span className={cn(
                                            "px-1.5 py-0.5 rounded",
                                            node.node_type === 'Evidence' ? "bg-blue-100 text-blue-700" :
                                            node.node_type === 'Thoughts' ? "bg-purple-100 text-purple-700" :
                                            node.node_type === 'Habits' ? "bg-green-100 text-green-700" :
                                            node.node_type === 'Preferences' ? "bg-yellow-100 text-yellow-700" :
                                            node.node_type === 'Desires' ? "bg-pink-100 text-pink-700" :
                                            "bg-gray-100 text-gray-700"
                                          )}>
                                            {node.node_type}
                                          </span>
                                          {node.is_fact && <span className="text-green-600">✓ Fact</span>}
                                        </div>
                                      </div>
                                    ))}
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                );
              })()}
            </div>
          )}

          {/* Entity Information Panel */}
          {showEntities && (logs.length === 1 && 'final_state' in logs[0]) && (
            <div className="p-6 border-b border-gray-200 bg-teal-50">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold flex items-center space-x-2">
                  <Users className="w-5 h-5" />
                  <span>Entity Analysis</span>
                </h3>
              </div>
              
              {(() => {
                const finalState = (logs[0] as any).final_state;
                const entities: Record<string, string[]> = {};
                
                // Extract entities from step2 or step6
                if (finalState.step2?.entities_by_type) {
                  Object.entries(finalState.step2.entities_by_type).forEach(([type, items]) => {
                    if (Array.isArray(items) && items.length > 0) {
                      entities[type] = items;
                    }
                  });
                } else if (finalState.step2?.new_entities) {
                  Object.entries(finalState.step2.new_entities).forEach(([type, items]) => {
                    if (Array.isArray(items) && items.length > 0) {
                      entities[type] = items;
                    }
                  });
                }
                
                // Also get stored entities from step6
                const storedEntities = finalState.step6?.entity_id_map || {};
                
                if (Object.keys(entities).length === 0 && Object.keys(storedEntities).length === 0) {
                  return (
                    <div className="text-center py-8 text-gray-500">
                      <Users className="w-12 h-12 mx-auto mb-2 opacity-50" />
                      <p>No entities found</p>
                    </div>
                  );
                }
                
                return (
                  <div className="space-y-6">
                    {/* Entities by Type */}
                    {Object.keys(entities).length > 0 && (
                      <div>
                        <h4 className="text-md font-semibold text-gray-700 mb-3">Extracted Entities by Type</h4>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                          {Object.entries(entities).map(([type, items]) => {
                            const IconComponent = getEntityIcon(type);
                            const colorClass = getEntityColor(type);
                            
                            return (
                              <div key={type} className="bg-white p-4 rounded-lg shadow-sm">
                                <div className="flex items-center space-x-2 mb-3">
                                  <IconComponent className="w-5 h-5" />
                                  <h5 className="font-medium text-gray-800">{type}</h5>
                                  <span className="text-sm text-gray-500">({items.length})</span>
                                </div>
                                
                                <div className="flex flex-wrap gap-1.5">
                                  {items.map((item: string, idx: number) => (
                                    <span
                                      key={idx}
                                      className={cn("inline-flex items-center space-x-1 px-2 py-1 text-xs rounded-full", colorClass)}
                                    >
                                      <span>{item}</span>
                                    </span>
                                  ))}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                    
                    {/* Stored Entities Summary */}
                    {Object.keys(storedEntities).length > 0 && (
                      <div>
                        <h4 className="text-md font-semibold text-gray-700 mb-3">
                          Stored Entities ({Object.keys(storedEntities).length} total)
                        </h4>
                        <div className="bg-white p-4 rounded-lg shadow-sm">
                          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                            <div>
                              <p className="text-gray-600">Total Stored</p>
                              <p className="text-xl font-bold text-teal-600">{Object.keys(storedEntities).length}</p>
                            </div>
                            <div>
                              <p className="text-gray-600">Unique IDs</p>
                              <p className="text-xl font-bold text-blue-600">
                                {new Set(Object.values(storedEntities)).size}
                              </p>
                            </div>
                            <div>
                              <p className="text-gray-600">New Entities</p>
                              <p className="text-xl font-bold text-green-600">
                                {finalState.step2?.new_entities ? 
                                  Object.values(finalState.step2.new_entities).flat().length : 0}
                              </p>
                            </div>
                            <div>
                              <p className="text-gray-600">Storage Rate</p>
                              <p className="text-xl font-bold text-purple-600">
                                {Object.keys(entities).length > 0 
                                  ? ((Object.keys(storedEntities).length / Object.values(entities).flat().length) * 100).toFixed(0) 
                                  : 100}%
                              </p>
                            </div>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })()}
            </div>
          )}

          {/* Quality Metrics Panel */}
          {showQualityMetrics && logs.length === 1 && 'final_state' in logs[0] && (logs[0] as any).final_state?.quality_metrics && (
            <div className="p-6 border-b border-gray-200 bg-amber-50">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold flex items-center space-x-2">
                  <BarChart3 className="w-5 h-5" />
                  <span>Quality Metrics Analysis</span>
                </h3>
              </div>
              
              {(() => {
                const metrics = (logs[0] as any).final_state.quality_metrics;
                
                return (
                  <div className="space-y-6">
                    {/* Main Metrics Grid */}
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                      <div className="bg-white p-4 rounded-lg shadow-sm">
                        <div className="flex items-center justify-between mb-2">
                          <p className="text-sm font-medium text-gray-600">Average Chars per Conversation</p>
                          <MessageSquare className="w-4 h-4 text-amber-500" />
                        </div>
                        <p className="text-2xl font-bold text-amber-600">{metrics.avg_chars_per_conversation?.toFixed(1) || 0}</p>
                        <p className="text-xs text-gray-500 mt-1">
                          Total: {metrics.total_user_input_chars?.toLocaleString() || 0} chars
                        </p>
                      </div>
                      
                      <div className="bg-white p-4 rounded-lg shadow-sm">
                        <div className="flex items-center justify-between mb-2">
                          <p className="text-sm font-medium text-gray-600">Node Density</p>
                          <Network className="w-4 h-4 text-blue-500" />
                        </div>
                        <p className="text-2xl font-bold text-blue-600">{metrics.node_density?.toFixed(1) || 0}</p>
                        <p className="text-xs text-gray-500 mt-1">
                          chars/node ({metrics.final_node_count || 0} nodes from {metrics.total_conversations || 0} conversations)
                        </p>
                      </div>
                      
                      <div className="bg-white p-4 rounded-lg shadow-sm">
                        <div className="flex items-center justify-between mb-2">
                          <p className="text-sm font-medium text-gray-600">Entity Density</p>
                          <Users className="w-4 h-4 text-green-500" />
                        </div>
                        <p className="text-2xl font-bold text-green-600">{metrics.entity_density?.toFixed(1) || 0}</p>
                        <p className="text-xs text-gray-500 mt-1">
                          chars/entity ({metrics.unique_entity_count || 0} unique entities)
                        </p>
                      </div>
                    </div>
                    
                    {/* Detailed Breakdown */}
                    <div className="bg-white rounded-lg shadow-sm p-4">
                      <h4 className="text-md font-semibold text-gray-700 mb-3">Processing Summary</h4>
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                        <div>
                          <p className="text-gray-600">Total Conversations</p>
                          <p className="text-lg font-semibold text-gray-900">{metrics.total_conversations || 0}</p>
                        </div>
                        <div>
                          <p className="text-gray-600">Input Characters</p>
                          <p className="text-lg font-semibold text-gray-900">{metrics.total_user_input_chars?.toLocaleString() || 0}</p>
                        </div>
                        <div>
                          <p className="text-gray-600">Final Nodes</p>
                          <p className="text-lg font-semibold text-gray-900">{metrics.final_node_count || 0}</p>
                        </div>
                        <div>
                          <p className="text-gray-600">Unique Entities</p>
                          <p className="text-lg font-semibold text-gray-900">{metrics.unique_entity_count || 0}</p>
                        </div>
                      </div>
                    </div>
                    
                    {/* Quality Indicators */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="bg-gradient-to-r from-amber-50 to-orange-50 p-4 rounded-lg border border-amber-200">
                        <div className="flex items-center space-x-3">
                          <div className="flex-shrink-0">
                            <div className="w-12 h-12 bg-amber-100 rounded-full flex items-center justify-center">
                              <TrendingUp className="w-6 h-6 text-amber-600" />
                            </div>
                          </div>
                          <div className="flex-1">
                            <p className="text-sm font-medium text-gray-700">Extraction Efficiency</p>
                            <p className="text-xs text-gray-600 mt-1">
                              {((metrics.final_node_count / metrics.total_conversations) * 100).toFixed(1)}% conversion rate
                            </p>
                          </div>
                        </div>
                      </div>
                      
                      <div className="bg-gradient-to-r from-blue-50 to-indigo-50 p-4 rounded-lg border border-blue-200">
                        <div className="flex items-center space-x-3">
                          <div className="flex-shrink-0">
                            <div className="w-12 h-12 bg-blue-100 rounded-full flex items-center justify-center">
                              <Activity className="w-6 h-6 text-blue-600" />
                            </div>
                          </div>
                          <div className="flex-1">
                            <p className="text-sm font-medium text-gray-700">Content Richness</p>
                            <p className="text-xs text-gray-600 mt-1">
                              {metrics.avg_chars_per_conversation > 100 ? 'High' : 
                               metrics.avg_chars_per_conversation > 50 ? 'Medium' : 'Low'} detail conversations
                            </p>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })()}
            </div>
          )}

          {/* Configuration Panel */}
          {showConfig && llmConfig && (
            <div className="p-6 border-b border-gray-200 bg-blue-50">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold flex items-center space-x-2">
                  <Settings className="w-5 h-5" />
                  <span>LLM Configuration</span>
                </h3>
                <button
                  onClick={() => copyToClipboard(JSON.stringify(llmConfig, null, 2), 'config')}
                  className="flex items-center space-x-1 text-sm text-gray-600 hover:text-gray-800"
                >
                  {copiedText === 'config' ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
                  <span>Copy</span>
                </button>
              </div>
              
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="bg-white p-3 rounded-lg">
                  <p className="text-sm font-medium text-gray-600">Model</p>
                  <p className="text-lg font-semibold">{llmConfig.model}</p>
                </div>
                <div className="bg-white p-3 rounded-lg">
                  <p className="text-sm font-medium text-gray-600">Temperature</p>
                  <p className="text-lg font-semibold">{llmConfig.temperature}</p>
                </div>
                <div className="bg-white p-3 rounded-lg">
                  <p className="text-sm font-medium text-gray-600">Max Tokens</p>
                  <p className="text-lg font-semibold">{llmConfig.max_tokens}</p>
                </div>
                <div className="bg-white p-3 rounded-lg">
                  <p className="text-sm font-medium text-gray-600">Top P</p>
                  <p className="text-lg font-semibold">{llmConfig.top_p}</p>
                </div>
              </div>
            </div>
          )}

          {/* Duration Details - Expandable section */}
          {showDurationDetails && stepDurations.length > 0 && (
            <div className="p-6 border-b border-gray-200 bg-blue-50">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold flex items-center space-x-2">
                  <Timer className="w-5 h-5" />
                  <span>Processing Time Breakdown</span>
                </h3>
              </div>
              
              {/* Time bar visualization */}
              <div className="mb-4">
                <div className="h-10 bg-gray-100 rounded-lg overflow-hidden flex shadow-inner">
                  {(() => {
                    // For visualization, we need to show the actual timeline
                    // Non-parallel steps get their full width
                    // Parallel steps share the same time slot (use max duration)
                    const orderedSteps: Array<{step: any, width: number}> = [];
                    let processedParallel = false;
                    
                    stepDurations.forEach(step => {
                      if (!step.parallel) {
                        orderedSteps.push({ 
                          step, 
                          width: (step.duration / totalDuration) * 100 
                        });
                      } else if (!processedParallel) {
                        // For parallel steps, use the max duration for width
                        const parallelSteps = stepDurations.filter(s => s.parallel);
                        const maxDuration = Math.max(...parallelSteps.map(s => s.duration));
                        orderedSteps.push({
                          step: {
                            ...step,
                            name: 'Parallel Tasks',
                            duration: maxDuration,
                            color: 'bg-gradient-to-r from-purple-500 to-yellow-500'
                          },
                          width: (maxDuration / totalDuration) * 100
                        });
                        processedParallel = true;
                      }
                    });
                    
                    return orderedSteps.map(({ step, width }, index) => (
                      <div
                        key={index}
                        className={cn(step.color, "relative group transition-all hover:opacity-90")}
                        style={{ width: `${width}%` }}
                        title={`${step.name}: ${formatDuration(step.duration)} (${width.toFixed(1)}%)`}
                      >
                        {width > 5 && (
                          <span className="absolute inset-0 flex items-center justify-center text-white text-xs font-medium drop-shadow">
                            {width.toFixed(0)}%
                          </span>
                        )}
                      </div>
                    ));
                  })()}
                </div>
                
                {/* Parallel steps detail */}
                <div className="mt-2 text-xs text-gray-600">
                  <span className="font-medium">Parallel Execution:</span> Fact Filter ({formatDuration(stepDurations.find(s => s.name === 'Fact Filter')?.duration || 0)}) 
                  and Time Process ({formatDuration(stepDurations.find(s => s.name === 'Time Process')?.duration || 0)}) run simultaneously
                </div>
              </div>
              
              {/* Legend */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
                {stepDurations.map((step, index) => (
                  <div key={index} className="bg-white p-3 rounded-lg">
                    <div className="flex items-center space-x-2 mb-1">
                      <div className={cn("w-3 h-3 rounded", step.color)} />
                      <span className="text-sm font-medium text-gray-700">{step.name}</span>
                    </div>
                    <div className="text-lg font-bold text-gray-900">{formatDuration(step.duration)}</div>
                    <div className="text-xs text-gray-500">
                      {((step.duration / totalDuration) * 100).toFixed(1)}% of total
                      {step.parallel && <span className="ml-1 text-purple-600">(parallel)</span>}
                    </div>
                  </div>
                ))}
              </div>
              
              {/* Additional metrics */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="bg-white p-4 rounded-lg">
                  <p className="text-sm font-medium text-gray-600">Sequential Time</p>
                  <p className="text-xl font-bold text-gray-900">
                    {formatDuration((() => {
                      // Calculate sequential time: non-parallel steps + max of parallel steps
                      const nonParallelTime = stepDurations
                        .filter(step => !step.parallel)
                        .reduce((sum, step) => sum + step.duration, 0);
                      const parallelSteps = stepDurations.filter(step => step.parallel);
                      const maxParallelTime = parallelSteps.length > 0 
                        ? Math.max(...parallelSteps.map(s => s.duration))
                        : 0;
                      return nonParallelTime + maxParallelTime;
                    })())}
                  </p>
                </div>
                <div className="bg-white p-4 rounded-lg">
                  <p className="text-sm font-medium text-gray-600">Parallel Time Saved</p>
                  <p className="text-xl font-bold text-purple-600">
                    {formatDuration((() => {
                      // For the new format, step3 duration is the time saved (since it runs in parallel with step4)
                      const parallelSteps = stepDurations.filter(s => s.parallel);
                      if (parallelSteps.length >= 2) {
                        // Time saved = shorter parallel step duration (typically step3)
                        const durations = parallelSteps.map(s => s.duration).sort((a, b) => a - b);
                        return durations[0]; // Return the shorter duration as time saved
                      }
                      return 0;
                    })())}
                  </p>
                </div>
                <div className="bg-white p-4 rounded-lg">
                  <p className="text-sm font-medium text-gray-600">Processing Efficiency</p>
                  <p className="text-xl font-bold text-green-600">
                    {(((() => {
                      // Efficiency = actual time / sum of all steps time
                      const allStepsTime = stepDurations.reduce((sum, step) => sum + step.duration, 0);
                      return allStepsTime / totalDuration;
                    })()) * 100).toFixed(1)}%
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Token Usage Panel */}
          {showTokens && tokenUsage && (
            <div className="p-6 border-b border-gray-200 bg-purple-50">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold flex items-center space-x-2">
                  <TrendingUp className="w-5 h-5" />
                  <span>Token Usage Analysis</span>
                </h3>
              </div>
              
              {/* Overall Summary */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
                <div className="bg-white p-4 rounded-lg">
                  <p className="text-sm font-medium text-gray-600">Input Tokens</p>
                  <p className="text-2xl font-bold text-blue-600">{tokenUsage.prompt_tokens.toLocaleString()}</p>
                  <div className="w-full bg-gray-200 rounded-full h-2 mt-2">
                    <div 
                      className="bg-blue-600 h-2 rounded-full"
                      style={{ width: `${(tokenUsage.prompt_tokens / tokenUsage.total_tokens) * 100}%` }}
                    />
                  </div>
                </div>
                
                <div className="bg-white p-4 rounded-lg">
                  <p className="text-sm font-medium text-gray-600">Output Tokens</p>
                  <p className="text-2xl font-bold text-green-600">{tokenUsage.completion_tokens.toLocaleString()}</p>
                  <div className="w-full bg-gray-200 rounded-full h-2 mt-2">
                    <div 
                      className="bg-green-600 h-2 rounded-full"
                      style={{ width: `${(tokenUsage.completion_tokens / tokenUsage.total_tokens) * 100}%` }}
                    />
                  </div>
                </div>
                
                <div className="bg-white p-4 rounded-lg">
                  <p className="text-sm font-medium text-gray-600">Total Tokens</p>
                  <p className="text-2xl font-bold text-purple-600">{tokenUsage.total_tokens.toLocaleString()}</p>
                  <p className="text-sm text-gray-500 mt-1">
                    Efficiency: {tokenUsage.prompt_tokens > 0 ? ((tokenUsage.completion_tokens / tokenUsage.prompt_tokens) * 100).toFixed(1) : '0'}%
                  </p>
                </div>
              </div>
              
              {/* Step-by-step Breakdown */}
              {Object.keys(tokenUsageByStep).length > 0 && (
                <div>
                  <h4 className="text-md font-semibold text-gray-700 mb-3">Token Usage by Step</h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                    {Object.entries(tokenUsageByStep).map(([stepName, usage]) => {
                      const stepDisplayNames: Record<string, string> = {
                        'step1': 'Data Init',
                        'step1a': 'Clean Conv',
                        'step2': 'Generate Nodes',
                        'step3': 'Fact Filter',
                        'step4_time_filter': 'Time Filter',
                        'step4b_time_generation': 'Time Generate'
                      };
                      
                      return (
                        <div key={stepName} className="bg-white p-3 rounded-lg border border-purple-200">
                          <h5 className="font-medium text-gray-800 mb-2">{stepDisplayNames[stepName] || stepName}</h5>
                          <div className="space-y-1 text-sm">
                            <div className="flex justify-between">
                              <span className="text-gray-600">Input:</span>
                              <span className="font-medium text-blue-600">{usage.input.toLocaleString()}</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-gray-600">Output:</span>
                              <span className="font-medium text-green-600">{usage.output.toLocaleString()}</span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-gray-600">Total:</span>
                              <span className="font-medium text-purple-600">{usage.total.toLocaleString()}</span>
                            </div>
                            {usage.cached !== undefined && usage.cached > 0 && (
                              <div className="flex justify-between">
                                <span className="text-gray-600">Cached:</span>
                                <span className="font-medium text-orange-600">{usage.cached.toLocaleString()}</span>
                              </div>
                            )}
                          </div>
                          {/* Mini progress bar showing contribution to total */}
                          <div className="mt-2 h-1 bg-gray-200 rounded-full overflow-hidden">
                            <div 
                              className="h-full bg-purple-500"
                              style={{ width: `${(usage.total / tokenUsage.total_tokens) * 100}%` }}
                            />
                          </div>
                          <p className="text-xs text-gray-500 mt-1">
                            {((usage.total / tokenUsage.total_tokens) * 100).toFixed(1)}% of total
                          </p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Duplication Results Panel */}
          {showDuplication && (logs.length === 1 && 'final_state' in logs[0]) && (
            <div className="p-6 border-b border-gray-200 bg-pink-50">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold flex items-center space-x-2">
                  <Search className="w-5 h-5" />
                  <span>Duplication Analysis</span>
                </h3>
              </div>
              
              {(() => {
                const finalState = (logs[0] as any).final_state;
                const step5 = finalState.step5;
                
                if (!step5) {
                  return (
                    <div className="text-center py-8 text-gray-500">
                      <Search className="w-12 h-12 mx-auto mb-2 opacity-50" />
                      <p>No duplication data found</p>
                    </div>
                  );
                }
                
                const stats = step5.statistics || {};
                const comparisonMatrix = step5.comparison_matrix || {};
                const entityRemapping = step5.entity_remapping || {};
                
                return (
                  <div className="space-y-6">
                    {/* Summary Statistics */}
                    <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                      <div className="bg-white p-4 rounded-lg">
                        <p className="text-sm text-gray-600">Nodes Checked</p>
                        <p className="text-2xl font-bold text-blue-600">
                          {stats.total_nodes_checked || 0}
                        </p>
                      </div>
                      <div className="bg-white p-4 rounded-lg">
                        <p className="text-sm text-gray-600">Nodes Dropped</p>
                        <p className="text-2xl font-bold text-orange-600">
                          {stats.nodes_dropped || step5.dropped_node_ids?.length || 0}
                        </p>
                      </div>
                      <div className="bg-white p-4 rounded-lg">
                        <p className="text-sm text-gray-600">Entities Checked</p>
                        <p className="text-2xl font-bold text-purple-600">
                          {stats.total_entities_checked || 0}
                        </p>
                      </div>
                      <div className="bg-white p-4 rounded-lg">
                        <p className="text-sm text-gray-600">Entities Remapped</p>
                        <p className="text-2xl font-bold text-green-600">
                          {stats.entities_remapped || Object.keys(entityRemapping).length || 0}
                        </p>
                      </div>
                    </div>
                    
                    {/* Skip Reason if exists */}
                    {stats.skipped_reason && (
                      <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                        <div className="flex items-start space-x-2">
                          <AlertCircle className="w-5 h-5 text-yellow-600 mt-0.5" />
                          <div>
                            <p className="font-medium text-yellow-800">Duplication Check Skipped</p>
                            <p className="text-sm text-yellow-700 mt-1">{stats.skipped_reason}</p>
                          </div>
                        </div>
                      </div>
                    )}
                    
                    {/* Entity Comparison Matrix */}
                    {comparisonMatrix.entities && comparisonMatrix.entities.length > 0 && (
                      <div>
                        <h4 className="text-md font-semibold text-gray-700 mb-3">Entity Similarity Matches</h4>
                        <div className="bg-white rounded-lg shadow-sm max-h-64 overflow-y-auto">
                          <table className="w-full text-sm">
                            <thead className="bg-gray-50 sticky top-0">
                              <tr>
                                <th className="px-4 py-2 text-left text-gray-700">New Entity</th>
                                <th className="px-4 py-2 text-left text-gray-700">Matched With</th>
                                <th className="px-4 py-2 text-left text-gray-700">Similarity</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-200">
                              {comparisonMatrix.entities.map((match: any, idx: number) => (
                                <tr key={idx} className="hover:bg-gray-50">
                                  <td className="px-4 py-2 font-medium text-gray-900">{match.new_entity}</td>
                                  <td className="px-4 py-2 text-gray-700">{match.matched_entity}</td>
                                  <td className="px-4 py-2">
                                    <div className="flex items-center space-x-2">
                                      <span className={cn(
                                        "font-medium",
                                        match.similarity >= 1.0 ? "text-green-600" : 
                                        match.similarity >= 0.9 ? "text-yellow-600" : 
                                        "text-orange-600"
                                      )}>
                                        {(match.similarity * 100).toFixed(1)}%
                                      </span>
                                      {match.similarity >= 1.0 && (
                                        <span className="text-xs bg-green-100 text-green-800 px-1.5 py-0.5 rounded">
                                          Exact Match
                                        </span>
                                      )}
                                    </div>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}
                    
                    {/* Entity Remapping Details */}
                    {Object.keys(entityRemapping).length > 0 && (
                      <div>
                        <h4 className="text-md font-semibold text-gray-700 mb-3">Entity Remapping</h4>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                          {Object.entries(entityRemapping).map(([oldEntity, newEntity]) => (
                            <div key={oldEntity} className="bg-white p-3 rounded-lg border border-gray-200">
                              <div className="flex items-center justify-between">
                                <span className="text-sm text-gray-600">{oldEntity}</span>
                                <ArrowRight className="w-4 h-4 text-gray-400" />
                                <span className="text-sm font-medium text-gray-900">{newEntity as string}</span>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                    
                    {/* Processing Time */}
                    {stats.duration !== undefined && (
                      <div className="text-right text-sm text-gray-500">
                        Processing Time: {formatDuration(stats.duration)}
                      </div>
                    )}
                  </div>
                );
              })()}
            </div>
          )}

          {/* JSON Log Viewer Panel */}
          {showJsonLog && (
            <div className="p-6 border-b border-gray-200 bg-indigo-50">
              <JsonLogViewer 
                data={logs.length === 1 && 'final_state' in logs[0] 
                  ? (logs[0] as any)
                  : { logs, status, session_id, user_id, log_file, log_count }}
                title="Raw JSON Log Data"
                maxHeight="500px"
              />
            </div>
          )}

        </div>
      </div>
      
      {/* Duplication Check Visualization for new format - DISABLED */}
      {/* {showDuplication && logs.length === 1 && 'final_state' in logs[0] && (
        <DuplicationCheckViz
          finalState={(logs[0] as any).final_state}
          sessionId={session_id || (logs[0] as any).session_id}
          userId={user_id}
          onClose={() => setShowDuplication(false)}
        />
      )} */}
    </div>,
    document.body
  );
}; 