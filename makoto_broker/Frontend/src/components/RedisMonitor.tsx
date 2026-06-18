import React, { useState, useEffect, useCallback } from 'react';
import { Database, RefreshCw, Server, User, Clock, FileText, ChevronRight, Activity, AlertCircle } from 'lucide-react';
import TreeView from './RedisMonitor/TreeView';
import { redisMonitorApi } from '../services/api';

// Type definitions
interface Agent {
  agent_id: string;
  agent_name: string;
  agent_type: string;
  agent_version?: string;
  status: string;
  last_seen?: string;
  internal_url: string;
}

interface UserType {
  user_id: string;
  execution_count: number;
  last_updated?: string;
}

interface Execution {
  execution_id: string;
  timestamp: string;
  user_input: string;
  has_voice: boolean;
  has_image: boolean;
  nodes_executed: string[];
  file_size: number;
}

interface GraphState {
  user_id: string;
  user_input?: string;
  voice_response?: boolean;
  image_description?: string | null;
  channels?: string[];
  recent_ctx_tokens?: number;
  targeted_response_id?: string;
  superego_from_previous?: {
    dialog_advice?: string;
    task_hint?: string;
    directive?: string;
  };
  mental_state_from_previous?: {
    stress_level?: number;
    energy_level?: number;
    curiosity_level?: number;
    focus_capacity?: number;
    mood_stability?: number;
    social_energy?: number;
    last_updated?: number;
  };
  memory_retrieval_node?: {
    memory?: {
      conversations?: Array<{
        id: string;
        user_id: string;
        user_input: string;
        response: string;
        timestamp: string;
      }>;
    };
  };
  [key: string]: any;
}

interface StorageInfo {
  exists: boolean;
  path: string;
  user_count?: number;
  total_files?: number;
  total_size_bytes?: number;
  total_size_mb?: number;
  message?: string;
}

const RedisMonitor: React.FC = () => {
  // State management
  const [agents, setAgents] = useState<Agent[]>([]);
  const [selectedAgent, setSelectedAgent] = useState<Agent | null>(null);
  const [users, setUsers] = useState<UserType[]>([]);
  const [selectedUser, setSelectedUser] = useState<UserType | null>(null);
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [selectedExecution, setSelectedExecution] = useState<Execution | null>(null);
  const [graphState, setGraphState] = useState<GraphState | null>(null);
  const [storageInfo, setStorageInfo] = useState<StorageInfo | null>(null);
  
  // UI state
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [viewMode, setViewMode] = useState<'tree' | 'raw'>('tree');

  // Load agents on mount
  useEffect(() => {
    loadAgents();
  }, []);

  // Refresh current view
  const refreshCurrentView = async () => {
    // Always reload agents list
    await loadAgents();
    
    // Refresh based on current selection
    if (selectedExecution && selectedAgent && selectedUser) {
      // Refresh execution state
      await loadExecutionState(selectedAgent.agent_id, selectedUser.user_id, selectedExecution.execution_id);
    } else if (selectedUser && selectedAgent) {
      // Refresh user's executions
      try {
        setLoading(true);
        const data = await redisMonitorApi.getExecutions(selectedAgent.agent_id, selectedUser.user_id);
        setExecutions(data.executions);
      } catch (err) {
        console.error('Failed to refresh executions:', err);
      } finally {
        setLoading(false);
      }
    } else if (selectedAgent) {
      // Refresh agent's users
      try {
        setLoading(true);
        const [usersData, storageData] = await Promise.all([
          redisMonitorApi.getUsers(selectedAgent.agent_id),
          redisMonitorApi.getStorageInfo(selectedAgent.agent_id)
        ]);
        setUsers(usersData.users);
        setStorageInfo(storageData);
      } catch (err) {
        console.error('Failed to refresh users:', err);
      } finally {
        setLoading(false);
      }
    }
  };

  // Auto-refresh
  useEffect(() => {
    if (!autoRefresh) return;
    
    const interval = setInterval(() => {
      if (selectedExecution && selectedAgent && selectedUser) {
        loadExecutionState(selectedAgent.agent_id, selectedUser.user_id, selectedExecution.execution_id);
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [autoRefresh, selectedExecution, selectedAgent, selectedUser]);

  // Load agents
  const loadAgents = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await redisMonitorApi.getAgents();
      setAgents(data.agents);
      
      // Auto-select first agent if available
      if (data.agents.length > 0 && !selectedAgent) {
        selectAgent(data.agents[0]);
      }
    } catch (err) {
      setError('Failed to load agents');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  // Select agent and load its users
  const selectAgent = async (agent: Agent) => {
    setSelectedAgent(agent);
    setSelectedUser(null);
    setSelectedExecution(null);
    setGraphState(null);
    setUsers([]);
    setExecutions([]);

    try {
      setLoading(true);
      const [usersData, storageData] = await Promise.all([
        redisMonitorApi.getUsers(agent.agent_id),
        redisMonitorApi.getStorageInfo(agent.agent_id)
      ]);
      
      setUsers(usersData.users);
      setStorageInfo(storageData);
      
      // Auto-select first user if available
      if (usersData.users.length > 0) {
        selectUser(usersData.users[0]);
      }
    } catch (err) {
      setError('Failed to load users');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  // Select user and load executions
  const selectUser = async (user: UserType) => {
    if (!selectedAgent) return;
    
    setSelectedUser(user);
    setSelectedExecution(null);
    setGraphState(null);
    setExecutions([]);

    try {
      setLoading(true);
      const data = await redisMonitorApi.getExecutions(selectedAgent.agent_id, user.user_id);
      setExecutions(data.executions);
      
      // Auto-load latest execution
      if (data.executions.length > 0) {
        selectExecution(data.executions[0]);
      }
    } catch (err) {
      setError('Failed to load executions');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  // Select execution and load state
  const selectExecution = async (execution: Execution) => {
    if (!selectedAgent || !selectedUser) return;
    
    setSelectedExecution(execution);
    await loadExecutionState(selectedAgent.agent_id, selectedUser.user_id, execution.execution_id);
  };

  // Load execution state
  const loadExecutionState = async (agentId: string, userId: string, executionId: string) => {
    try {
      const data = await redisMonitorApi.getExecutionState(agentId, userId, executionId);
      setGraphState(data.state);
    } catch (err) {
      setError('Failed to load execution state');
      console.error(err);
    }
  };

  // Format timestamp
  const formatTimestamp = (timestamp: string): string => {
    const date = new Date(timestamp);
    return date.toLocaleString();
  };

  // Format file size
  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <div className="flex h-full">
      {/* Left Panel - Agent/User/Execution Selector */}
      <div className="w-96 bg-white border-r border-gray-200 flex flex-col">
        {/* Header */}
        <div className="p-4 border-b border-gray-200">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold flex items-center">
              <Database className="w-5 h-5 mr-2" />
              Redis Monitor
            </h2>
            <button
              onClick={refreshCurrentView}
              className="p-1.5 rounded hover:bg-gray-100 transition-colors"
              title="Refresh current view"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
          
          {/* Auto-refresh toggle */}
          <div className="mt-2 flex items-center text-sm">
            <input
              type="checkbox"
              id="autoRefresh"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="mr-2"
            />
            <label htmlFor="autoRefresh" className="text-gray-600">
              Auto-refresh (2s)
            </label>
          </div>
        </div>

        {/* Error display */}
        {error && (
          <div className="p-3 bg-red-50 border-b border-red-200">
            <div className="flex items-center text-red-700 text-sm">
              <AlertCircle className="w-4 h-4 mr-2" />
              {error}
            </div>
          </div>
        )}

        {/* Agents Section */}
        <div className="border-b border-gray-200">
          <div className="p-3 bg-gray-50">
            <h3 className="text-sm font-medium text-gray-700 flex items-center">
              <Server className="w-4 h-4 mr-1" />
              Agents
            </h3>
          </div>
          <div className="max-h-32 overflow-y-auto">
            {agents.length === 0 ? (
              <div className="p-3 text-sm text-gray-500">No agents available</div>
            ) : (
              agents.map(agent => (
                <button
                  key={agent.agent_id}
                  onClick={() => selectAgent(agent)}
                  className={`w-full p-3 text-left hover:bg-gray-50 transition-colors ${
                    selectedAgent?.agent_id === agent.agent_id ? 'bg-blue-50 border-l-2 border-blue-500' : ''
                  }`}
                >
                  <div className="text-sm font-medium">{agent.agent_name}</div>
                  <div className="text-xs text-gray-500">{agent.agent_id}</div>
                  <div className="text-xs text-gray-400">v{agent.agent_version} • {agent.status}</div>
                </button>
              ))
            )}
          </div>
        </div>

        {/* Users Section */}
        {selectedAgent && (
          <div className="border-b border-gray-200">
            <div className="p-3 bg-gray-50">
              <h3 className="text-sm font-medium text-gray-700 flex items-center">
                <User className="w-4 h-4 mr-1" />
                Users
              </h3>
            </div>
            <div className="max-h-48 overflow-y-auto">
              {users.length === 0 ? (
                <div className="p-3 text-sm text-gray-500">No users found</div>
              ) : (
                users.map(user => (
                  <button
                    key={user.user_id}
                    onClick={() => selectUser(user)}
                    className={`w-full p-3 text-left hover:bg-gray-50 transition-colors ${
                      selectedUser?.user_id === user.user_id ? 'bg-blue-50 border-l-2 border-blue-500' : ''
                    }`}
                  >
                    <div className="text-sm font-medium truncate">{user.user_id}</div>
                    <div className="text-xs text-gray-500">
                      {user.execution_count} executions
                    </div>
                    {user.last_updated && (
                      <div className="text-xs text-gray-400">
                        {formatTimestamp(user.last_updated)}
                      </div>
                    )}
                  </button>
                ))
              )}
            </div>
          </div>
        )}

        {/* Executions Section */}
        {selectedUser && (
          <div className="flex-1 flex flex-col">
            <div className="p-3 bg-gray-50">
              <h3 className="text-sm font-medium text-gray-700 flex items-center">
                <Activity className="w-4 h-4 mr-1" />
                Executions
              </h3>
            </div>
            <div className="flex-1 overflow-y-auto">
              {executions.length === 0 ? (
                <div className="p-3 text-sm text-gray-500">No executions found</div>
              ) : (
                executions.map(exec => (
                  <button
                    key={exec.execution_id}
                    onClick={() => selectExecution(exec)}
                    className={`w-full p-3 text-left hover:bg-gray-50 transition-colors border-b border-gray-100 ${
                      selectedExecution?.execution_id === exec.execution_id ? 'bg-blue-50 border-l-2 border-blue-500' : ''
                    }`}
                  >
                    <div className="text-sm font-medium truncate">
                      {exec.user_input || 'No input'}
                    </div>
                    <div className="text-xs text-gray-500">
                      {formatTimestamp(exec.timestamp)}
                    </div>
                    <div className="flex items-center mt-1 space-x-2">
                      <span className="text-xs text-gray-400">
                        {formatFileSize(exec.file_size)}
                      </span>
                      {exec.has_voice && (
                        <span className="text-xs bg-green-100 text-green-700 px-1 rounded">Voice</span>
                      )}
                      {exec.has_image && (
                        <span className="text-xs bg-purple-100 text-purple-700 px-1 rounded">Image</span>
                      )}
                      {exec.nodes_executed.length > 0 && (
                        <span className="text-xs text-gray-500">
                          {exec.nodes_executed.length} nodes
                        </span>
                      )}
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>
        )}

        {/* Storage Info */}
        {storageInfo && storageInfo.exists && (
          <div className="p-3 border-t border-gray-200 bg-gray-50">
            <div className="text-xs text-gray-600">
              <div>Storage: {storageInfo.total_size_mb} MB</div>
              <div>{storageInfo.user_count} users • {storageInfo.total_files} files</div>
            </div>
          </div>
        )}
      </div>

      {/* Right Panel - State Viewer */}
      <div className="flex-1 bg-gray-50 flex flex-col">
        {/* Header */}
        <div className="p-4 bg-white border-b border-gray-200">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-semibold flex items-center">
              <FileText className="w-5 h-5 mr-2" />
              Graph State
            </h3>
            
            {/* View mode toggle */}
            <div className="flex items-center space-x-2">
              <button
                onClick={() => setViewMode('tree')}
                className={`px-3 py-1 text-sm rounded ${
                  viewMode === 'tree' ? 'bg-blue-500 text-white' : 'bg-gray-200 text-gray-700'
                }`}
              >
                Tree View
              </button>
              <button
                onClick={() => setViewMode('raw')}
                className={`px-3 py-1 text-sm rounded ${
                  viewMode === 'raw' ? 'bg-blue-500 text-white' : 'bg-gray-200 text-gray-700'
                }`}
              >
                Raw JSON
              </button>
            </div>
          </div>
          
          {selectedExecution && (
            <div className="mt-2 text-sm text-gray-600">
              Execution: {selectedExecution.execution_id}
            </div>
          )}
        </div>

        {/* Content */}
        <div className="flex-1 overflow-auto p-4">
          {!graphState ? (
            <div className="flex items-center justify-center h-full">
              <div className="text-center text-gray-500">
                <Database className="w-12 h-12 mx-auto mb-3 text-gray-300" />
                <p>Select an execution to view its state</p>
              </div>
            </div>
          ) : viewMode === 'tree' ? (
            <div className="bg-white rounded-lg shadow-sm p-4">
              <TreeView keyName="root" value={graphState} />
            </div>
          ) : (
            <pre className="bg-white rounded-lg shadow-sm p-4 text-xs whitespace-pre-wrap break-words overflow-y-auto max-w-full">
              {JSON.stringify(graphState, null, 2)}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
};

export default RedisMonitor;