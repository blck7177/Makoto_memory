import React, { useState, useEffect } from 'react';
import { brokerApi, agentApi } from '../services/api';
import type { DatabaseUsersResponse, DatabaseWithUsers, AgentsStatusResponse, RegisteredUser, AgentWithSessions } from '../services/api';
import { AlertCircle, Database, Users, Activity, ChevronDown, ChevronRight, User, Clock, Bot, Trash2, UserCheck, Hash, RefreshCw, Search, Server } from 'lucide-react';

interface DatabaseUsersViewerProps {
  initialTab?: 'containers' | 'users' | 'sessions';
}

export const DatabaseUsersViewer: React.FC<DatabaseUsersViewerProps> = ({ initialTab = 'containers' }) => {
  const [data, setData] = useState<DatabaseUsersResponse | null>(null);
  const [agentsData, setAgentsData] = useState<AgentsStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'containers' | 'users' | 'sessions'>(initialTab);
  const [expandedDatabases, setExpandedDatabases] = useState<Set<string>>(new Set());
  const [expandedAgents, setExpandedAgents] = useState<Set<string>>(new Set());
  const [lastRefresh, setLastRefresh] = useState<Date>(new Date());
  const [deletingAgent, setDeletingAgent] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [resetting, setResetting] = useState<'containers' | 'users' | 'sessions' | null>(null);

  const fetchData = async () => {
    try {
      setLoading(true);
      setError(null);
      const [usersResponse, agentsResponse] = await Promise.all([
        brokerApi.getDatabaseUsers(),
        agentApi.getAgentsStatus()
      ]);
      setData(usersResponse);
      setAgentsData(agentsResponse);
      setLastRefresh(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch data');
      console.error('Failed to fetch data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    
    // Auto-refresh every 30 seconds
    const interval = setInterval(fetchData, 30000);
    
    return () => clearInterval(interval);
  }, []);

  const toggleDatabase = (containerId: string) => {
    const newExpanded = new Set(expandedDatabases);
    if (newExpanded.has(containerId)) {
      newExpanded.delete(containerId);
    } else {
      newExpanded.add(containerId);
    }
    setExpandedDatabases(newExpanded);
  };

  const toggleAgent = (agentId: string) => {
    const newExpanded = new Set(expandedAgents);
    if (newExpanded.has(agentId)) {
      newExpanded.delete(agentId);
    } else {
      newExpanded.add(agentId);
    }
    setExpandedAgents(newExpanded);
  };

  const handleDeleteAgent = async (agentId: string) => {
    if (!confirm(`Are you sure you want to delete agent ${agentId}? This action cannot be undone.`)) {
      return;
    }

    try {
      setDeletingAgent(agentId);
      await agentApi.deleteAgent(agentId);
      await fetchData();
    } catch (err) {
      console.error('Failed to delete agent:', err);
      alert(`Failed to delete agent: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setDeletingAgent(null);
    }
  };

  const handleResetContainers = async () => {
    if (!confirm('Are you sure you want to reset all container mappings? This will delete all containers and their user mappings. This action cannot be undone!')) {
      return;
    }

    try {
      setResetting('containers');
      await brokerApi.resetContainerMappings();
      await fetchData();
    } catch (err) {
      console.error('Failed to reset container mappings:', err);
      alert(`Failed to reset container mappings: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setResetting(null);
    }
  };

  const handleResetUsers = async () => {
    if (!confirm('Are you sure you want to delete all registered users? This action cannot be undone!')) {
      return;
    }

    try {
      setResetting('users');
      await brokerApi.resetUsers();
      await fetchData();
    } catch (err) {
      console.error('Failed to reset users:', err);
      alert(`Failed to reset users: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setResetting(null);
    }
  };

  const handleResetSessions = async () => {
    if (!confirm('Are you sure you want to delete all agent sessions? This action cannot be undone!')) {
      return;
    }

    try {
      setResetting('sessions');
      await brokerApi.resetAgentSessions();
      await fetchData();
    } catch (err) {
      console.error('Failed to reset agent sessions:', err);
      alert(`Failed to reset agent sessions: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setResetting(null);
    }
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return 'N/A';
    const date = new Date(dateStr);
    return date.toLocaleString();
  };

  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'active':
        return 'bg-green-100 text-green-800 border-green-200';
      case 'confirmed':
        return 'bg-blue-100 text-blue-800 border-blue-200';
      case 'registered':
      case 'pending':
        return 'bg-yellow-100 text-yellow-800 border-yellow-200';
      case 'inactive':
      case 'offline':
        return 'bg-red-100 text-red-800 border-red-200';
      default:
        return 'bg-gray-100 text-gray-800 border-gray-200';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status.toLowerCase()) {
      case 'active':
        return '🟢';
      case 'confirmed':
        return '🔵';
      case 'registered':
      case 'pending':
        return '🟡';
      case 'inactive':
      case 'offline':
        return '🔴';
      default:
        return '⚪';
    }
  };

  if (loading && !data) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <div className="animate-pulse">
          <div className="h-6 bg-gray-200 rounded w-1/3 mb-4"></div>
          <div className="space-y-3">
            <div className="h-20 bg-gray-200 rounded"></div>
            <div className="h-20 bg-gray-200 rounded"></div>
          </div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-lg shadow p-6">
        <div className="flex items-center gap-2 text-red-600 mb-4">
          <AlertCircle className="h-5 w-5" />
          <h3 className="text-lg font-semibold">Error Loading Database Users</h3>
        </div>
        <p className="text-gray-600">{error}</p>
        <button 
          onClick={fetchData}
          className="mt-4 px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 transition-colors"
        >
          Retry
        </button>
      </div>
    );
  }

  if (!data) {
    return null;
  }

  return (
    <div className="bg-white rounded-lg shadow">
      <div className="p-6 border-b">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Database className="h-6 w-6 text-blue-600" />
            <h2 className="text-xl font-bold">User Database Management</h2>
          </div>
          <button 
            onClick={fetchData}
            disabled={loading}
            className="px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 transition-colors disabled:opacity-50 flex items-center gap-2"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            {loading ? 'Refreshing...' : 'Refresh'}
          </button>
        </div>
        
        <div className="flex items-center gap-6 text-sm text-gray-600">
          <div className="flex items-center gap-1">
            <Server className="h-4 w-4" />
            <span>{data.total_containers} Containers</span>
          </div>
          <div className="flex items-center gap-1">
            <Users className="h-4 w-4" />
            <span>{data.total_users} Container Users</span>
          </div>
          <div className="flex items-center gap-1">
            <UserCheck className="h-4 w-4" />
            <span>{data.total_registered_users} Registered Users</span>
          </div>
          <div className="flex items-center gap-1">
            <Clock className="h-4 w-4" />
            <span>Last updated: {lastRefresh.toLocaleTimeString()}</span>
          </div>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="border-b">
        <nav className="-mb-px flex">
          <button
            onClick={() => setActiveTab('containers')}
            className={`px-6 py-3 font-medium text-sm border-b-2 transition-colors ${
              activeTab === 'containers' 
                ? 'border-blue-500 text-blue-600' 
                : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
            }`}
          >
            <div className="flex items-center gap-2">
              <Server className="h-4 w-4" />
              Container Mappings
              <span className="bg-gray-100 px-2 py-0.5 rounded-full text-xs">{data.total_containers}</span>
            </div>
          </button>
          <button
            onClick={() => setActiveTab('users')}
            className={`px-6 py-3 font-medium text-sm border-b-2 transition-colors ${
              activeTab === 'users' 
                ? 'border-blue-500 text-blue-600' 
                : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
            }`}
          >
            <div className="flex items-center gap-2">
              <UserCheck className="h-4 w-4" />
              User Registry
              <span className="bg-gray-100 px-2 py-0.5 rounded-full text-xs">{data.total_registered_users}</span>
            </div>
          </button>
          <button
            onClick={() => setActiveTab('sessions')}
            className={`px-6 py-3 font-medium text-sm border-b-2 transition-colors ${
              activeTab === 'sessions' 
                ? 'border-blue-500 text-blue-600' 
                : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
            }`}
          >
            <div className="flex items-center gap-2">
              <Hash className="h-4 w-4" />
              Agent Executions
              <span className="bg-gray-100 px-2 py-0.5 rounded-full text-xs">
                {Object.values(data.agent_sessions || {}).reduce((acc, agent) => acc + agent.sessions.length, 0)}
              </span>
            </div>
          </button>
        </nav>
      </div>

      <div className="p-6">
        {/* Container Mappings Tab */}
        {activeTab === 'containers' && (
          <div>
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-lg font-semibold">Memory Container User Mappings</h3>
                <p className="text-sm text-gray-600 mt-1">Shows users assigned to each memory container instance</p>
              </div>
              <button
                onClick={handleResetContainers}
                disabled={resetting === 'containers'}
                className="px-4 py-2 bg-red-500 text-white rounded hover:bg-red-600 transition-colors disabled:opacity-50 flex items-center gap-2"
              >
                <Trash2 className="h-4 w-4" />
                {resetting === 'containers' ? 'Resetting...' : 'Reset All Containers'}
              </button>
            </div>

            <div className="space-y-4">
              {data.databases.map((database) => (
                <div key={database.container_id} className="border rounded-lg overflow-hidden">
                  <div 
                    className="p-4 bg-gray-50 hover:bg-gray-100 cursor-pointer transition-colors"
                    onClick={() => toggleDatabase(database.container_id)}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div className="text-gray-400">
                          {expandedDatabases.has(database.container_id) ? 
                            <ChevronDown className="h-5 w-5" /> : 
                            <ChevronRight className="h-5 w-5" />
                          }
                        </div>
                        <div>
                          <div className="font-semibold">{database.container_name}</div>
                          <div className="text-sm text-gray-600">
                            {database.internal_ip}:{database.port}
                          </div>
                        </div>
                        <span className={`px-2 py-1 text-xs font-medium rounded-full border ${getStatusColor(database.status)}`}>
                          {getStatusIcon(database.status)} {database.status}
                        </span>
                      </div>
                      
                      <div className="flex items-center gap-4">
                        <div className="text-right">
                          <div className="font-semibold">{database.user_count}</div>
                          <div className="text-sm text-gray-600">users</div>
                        </div>
                        <Activity className={`h-5 w-5 ${database.user_count > 0 ? 'text-green-500' : 'text-gray-400'}`} />
                      </div>
                    </div>
                  </div>

                  {expandedDatabases.has(database.container_id) && (
                    <div className="border-t">
                      <div className="p-4 bg-gray-50">
                        <div className="text-sm text-gray-600 mb-2">
                          Container ID: <span className="font-mono">{database.container_id}</span>
                        </div>
                        <div className="text-sm text-gray-600 mb-3">
                          Registered: {formatDate(database.registered_at)}
                        </div>
                      </div>
                      
                      {database.users.length > 0 ? (
                        <div className="max-h-64 overflow-y-auto">
                          {database.users.map((user, index) => (
                            <div 
                              key={user.user_id} 
                              className={`px-4 py-3 border-t flex items-center justify-between ${
                                index % 2 === 0 ? 'bg-white' : 'bg-gray-50'
                              }`}
                            >
                              <div className="flex items-center gap-2">
                                <User className="h-4 w-4 text-gray-400" />
                                <div>
                                  <span className="font-semibold text-sm">{user.username}</span>
                                  <span className="font-mono text-xs text-gray-500 block">{user.user_id}</span>
                                </div>
                              </div>
                              <div className="text-sm text-gray-600">
                                Assigned: {formatDate(user.assigned_at)}
                              </div>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="p-8 text-center text-gray-500">
                          No users assigned to this container
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))}

              {data.databases.length === 0 && (
                <div className="text-center py-8 text-gray-500">
                  No registered containers found
                </div>
              )}
            </div>

            {/* Registered Agents Section */}
            {agentsData && Object.keys(agentsData.agents).length > 0 && (
              <div className="mt-8 pt-8 border-t">
                <div className="flex items-center gap-2 mb-4">
                  <Bot className="h-5 w-5 text-purple-600" />
                  <h3 className="text-lg font-semibold">Registered Agents</h3>
                  <span className="text-sm text-gray-600">({agentsData.summary.total_agents} total)</span>
                </div>

                <div className="space-y-4">
                  {Object.entries(agentsData.agents).map(([agentId, agent]) => (
                    <div key={agentId} className="border rounded-lg overflow-hidden">
                      <div 
                        className="p-4 bg-purple-50 hover:bg-purple-100 cursor-pointer transition-colors"
                        onClick={() => toggleAgent(agentId)}
                      >
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-3">
                            <div className="text-gray-400">
                              {expandedAgents.has(agentId) ? 
                                <ChevronDown className="h-5 w-5" /> : 
                                <ChevronRight className="h-5 w-5" />
                              }
                            </div>
                            <div>
                              <div className="font-semibold">{agent.registration.agent_name}</div>
                              <div className="text-sm text-gray-600">
                                {agent.registration.agent_type} • {agent.registration.internal_ip}:{agent.registration.port}
                              </div>
                            </div>
                            <span className={`px-2 py-1 text-xs font-medium rounded-full border ${getStatusColor(agent.registration.status || 'unknown')}`}>
                              {getStatusIcon(agent.registration.status || 'unknown')} {agent.registration.status || 'unknown'}
                            </span>
                          </div>
                          
                          <div className="flex items-center gap-4">
                            <div className="text-right">
                              <div className="font-semibold">{agent.current_active_sessions || 0}</div>
                              <div className="text-sm text-gray-600">active executions</div>
                            </div>
                            <Activity className={`h-5 w-5 ${agent.latest_report ? 'text-green-500' : 'text-gray-400'}`} />
                          </div>
                        </div>
                      </div>

                      {expandedAgents.has(agentId) && (
                        <div className="border-t">
                          <div className="p-4 bg-gray-50">
                            <div className="grid grid-cols-2 gap-4 text-sm">
                              <div>
                                <span className="text-gray-600">Agent ID:</span>
                                <span className="font-mono ml-2">{agentId}</span>
                              </div>
                              <div>
                                <span className="text-gray-600">Version:</span>
                                <span className="ml-2">{agent.registration.agent_version || 'N/A'}</span>
                              </div>
                              <div>
                                <span className="text-gray-600">Registered:</span>
                                <span className="ml-2">{formatDate(agent.registration.registered_at || null)}</span>
                              </div>
                              <div>
                                <span className="text-gray-600">Last Seen:</span>
                                <span className="ml-2">{formatDate(agent.registration.last_seen || null)}</span>
                              </div>
                            </div>

                            <div className="mt-4 pt-4 border-t flex justify-end">
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleDeleteAgent(agentId);
                                }}
                                disabled={deletingAgent === agentId}
                                className="flex items-center gap-2 px-3 py-1.5 bg-red-500 text-white rounded hover:bg-red-600 transition-colors disabled:opacity-50"
                              >
                                <Trash2 className="h-4 w-4" />
                                {deletingAgent === agentId ? 'Deleting...' : 'Delete Agent'}
                              </button>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* User Registry Tab */}
        {activeTab === 'users' && data.users && (
          <div>
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-lg font-semibold">User ID to Username Registry</h3>
                <p className="text-sm text-gray-600 mt-1">Complete list of all registered users in the system</p>
              </div>
              <button
                onClick={handleResetUsers}
                disabled={resetting === 'users'}
                className="px-4 py-2 bg-red-500 text-white rounded hover:bg-red-600 transition-colors disabled:opacity-50 flex items-center gap-2"
              >
                <Trash2 className="h-4 w-4" />
                {resetting === 'users' ? 'Resetting...' : 'Delete All Users'}
              </button>
            </div>

            <div className="mb-4">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-5 w-5 text-gray-400" />
                <input
                  type="text"
                  placeholder="Search by username or ID..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>

            <div className="border rounded-lg overflow-hidden">
              <table className="w-full">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">Username</th>
                    <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">User ID</th>
                    <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">Created At</th>
                    <th className="px-4 py-3 text-left text-sm font-medium text-gray-700">Last Seen</th>
                  </tr>
                </thead>
                <tbody>
                  {data.users
                    .filter(user => 
                      searchTerm === '' || 
                      user.username.toLowerCase().includes(searchTerm.toLowerCase()) ||
                      user.id.toLowerCase().includes(searchTerm.toLowerCase())
                    )
                    .map((user, index) => (
                      <tr key={user.id} className={index % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                        <td className="px-4 py-3 font-semibold">{user.username}</td>
                        <td className="px-4 py-3">
                          <span className="font-mono text-sm text-gray-600">{user.id}</span>
                        </td>
                        <td className="px-4 py-3 text-sm text-gray-600">
                          {formatDate(user.created_at)}
                        </td>
                        <td className="px-4 py-3 text-sm text-gray-600">
                          {formatDate(user.last_seen)}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
              {data.users.filter(user => 
                searchTerm === '' || 
                user.username.toLowerCase().includes(searchTerm.toLowerCase()) ||
                user.id.toLowerCase().includes(searchTerm.toLowerCase())
              ).length === 0 && (
                <div className="p-8 text-center text-gray-500">
                  No users found matching "{searchTerm}"
                </div>
              )}
            </div>
          </div>
        )}

        {/* Agent Executions Tab */}
        {activeTab === 'sessions' && data.agent_sessions && (
          <div>
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-lg font-semibold">Agent Executions</h3>
                <p className="text-sm text-gray-600 mt-1">All graph executions by agents, including active and completed</p>
              </div>
              <button
                onClick={handleResetSessions}
                disabled={resetting === 'sessions'}
                className="px-4 py-2 bg-red-500 text-white rounded hover:bg-red-600 transition-colors disabled:opacity-50 flex items-center gap-2"
              >
                <Trash2 className="h-4 w-4" />
                {resetting === 'sessions' ? 'Resetting...' : 'Delete All Executions'}
              </button>
            </div>

            <div className="space-y-4">
              {Object.entries(data.agent_sessions).map(([agentId, agentData]) => {
                const activeExecutions = agentData.sessions.filter(s => s.is_active).length;
                return (
                  <div key={agentId} className="border rounded-lg overflow-hidden">
                    <div className="p-4 bg-orange-50">
                      <div className="flex items-center justify-between">
                        <div>
                          <div className="font-semibold">{agentData.agent_info.agent_name}</div>
                          <div className="text-sm text-gray-600">
                            Agent ID: <span className="font-mono">{agentId}</span>
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="font-semibold">{agentData.sessions.length} executions</div>
                          <div className="text-sm text-gray-600">{activeExecutions} active</div>
                        </div>
                      </div>
                    </div>

                    {agentData.sessions.length > 0 && (
                      <div className="max-h-64 overflow-y-auto">
                        {agentData.sessions.map((session, index) => (
                          <div 
                            key={session.session_id}
                            className={`px-4 py-3 border-t flex items-center justify-between ${
                              index % 2 === 0 ? 'bg-white' : 'bg-gray-50'
                            }`}
                          >
                            <div className="flex items-center gap-4">
                              <Activity className={`h-4 w-4 ${session.is_active ? 'text-green-500' : 'text-gray-400'}`} />
                              <div>
                                <span className="font-semibold text-sm">{session.username}</span>
                                <span className="font-mono text-xs text-gray-500 block">{session.user_id}</span>
                              </div>
                            </div>
                            <div className="text-sm text-gray-600">
                              <div>Started: {formatDate(session.started_at)}</div>
                              {session.ended_at && (
                                <div>Ended: {formatDate(session.ended_at)}</div>
                              )}
                              {session.is_active && (
                                <span className="text-green-600 font-medium">Active</span>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
              
              {Object.keys(data.agent_sessions).length === 0 && (
                <div className="text-center py-8 text-gray-500">
                  No agent sessions found
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};