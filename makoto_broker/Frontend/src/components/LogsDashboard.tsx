import React, { useState, useEffect } from 'react';
import { FileText, User, CheckCircle, XCircle, RefreshCw, Zap, Activity } from 'lucide-react';
import { logsApi, containerApi } from '../services/api';
import { MemoryProcessingViz } from './MemoryProcessingViz';
import { DuplicationCheckViz } from './DuplicationCheckViz';
import { useContainerStore } from '../stores/containerStore';
import { PageLayout, PageHeader, PageSection, Card } from './common';
import type {
  LogEntry,
  LogFileInfo,
  LogListResponse,
  ProcessingStatus,
  DuplicationCheckLogResponse,
  LogHealthStatus
} from '../types';
import { cn } from '../utils/helpers';

// Helper function to format file size
const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
};

// Helper to parse JSONL content
const parseJsonl = (content: string): LogEntry[] => {
  if (!content) return [];
  return content
    .split('\n')
    .filter(line => line.trim() !== '')
    .map(line => {
      try {
        return JSON.parse(line) as LogEntry;
      } catch (e) {
        console.warn('Failed to parse log line:', line, e);
        return null;
      }
    })
    .filter((entry): entry is LogEntry => entry !== null);
};


interface LogsDashboardProps {
  apiUrl?: string;
}

interface FileLogData {
  logs: LogEntry[];
  session_id?: string;
  user_id: string;
  status?: ProcessingStatus;
  log_file: string;
  log_count: number;
}

export const LogsDashboard: React.FC<LogsDashboardProps> = () => {
  const [health, setHealth] = useState<LogHealthStatus | null>(null);
  const [logFiles, setLogFiles] = useState<LogListResponse | null>(null);
  const [availableUsers, setAvailableUsers] = useState<string[]>([]);
  const [selectedUserId, setSelectedUserId] = useState<string>('');
  const [fileLogData, setFileLogData] = useState<Record<string, FileLogData>>({});
  const [duplicationLogData, setDuplicationLogData] = useState<Record<string, DuplicationCheckLogResponse>>({});
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [showViz, setShowViz] = useState<string | null>(null); // For MemoryProcessingViz
  const [showDuplicationViz, setShowDuplicationViz] = useState<string | null>(null); // For DuplicationCheckViz

  const { selectedUserId: storeSelectedUserId, users, activeContainerId } = useContainerStore();

  // Use users from store
  useEffect(() => {
    setAvailableUsers(users);
    if (!selectedUserId && users.length > 0) {
      setSelectedUserId(users[0]);
    }
  }, [users, selectedUserId]);

  // Sync with store's selected user
  useEffect(() => {
    if (storeSelectedUserId && storeSelectedUserId !== selectedUserId) {
      setSelectedUserId(storeSelectedUserId);
    }
  }, [storeSelectedUserId]);

  // Fetch logs health
  const fetchHealth = async () => {
    if (!selectedUserId) return;
    try {
      const data = await logsApi.checkLogsHealthByUser(selectedUserId);
      setHealth(data);
    } catch (err) {
      console.error('Failed to fetch logs health:', err);
    }
  };

  // Fetch log files
  const fetchLogFiles = async (filters?: { user_id?: string; limit?: number; sort?: 'newest' | 'oldest' }) => {
    if (!selectedUserId) return;
    try {
      setIsLoading(true);
      const data = await logsApi.listLogFiles(filters);
      setLogFiles(data);
    } catch (err) {
      setError('Failed to fetch log files');
      console.error('Failed to fetch log files:', err);
    } finally {
      setIsLoading(false);
    }
  };

  // Fetch user logs for a specific file
  const fetchFileContent = async (userId: string, sessionId?: string) => {
    console.log('fetchFileContent called with:', { userId, sessionId });
    
    try {
      const options: any = {
        include_details: true  // Important: Include detailed LLM request/response data
      };
      if (sessionId) {
        options.session_id = sessionId;
      }
      
      console.log('Fetching logs with options:', options);
      
      const rawData = await logsApi.getUserLogsByUser(userId, options);
      console.log('Received raw data:', rawData);
      
      // Check if we have actual content
      if (!rawData.content && rawData.status?.status === 'failed') {
        console.error('Log retrieval failed:', rawData.status?.error);
        setError(`Failed to retrieve logs: ${rawData.status?.error || 'Unknown error'}`);
        return;
      }
      
      // Parse the raw content and reconstruct the UserLogResponse object
      const parsedLogs = parseJsonl(rawData.content);
      const fileData: FileLogData = {
        user_id: rawData.user_id,
        session_id: sessionId || rawData.session_id,  // Prefer the requested sessionId
        status: rawData.status,
        logs: parsedLogs,
        log_file: rawData.log_file || '',
        log_count: rawData.log_count,
      };

      // Use consistent key format - match the key used in handleShowVisualization
      const dataKey = `${userId}-${sessionId}`;
      setFileLogData(prev => ({
        ...prev,
        [dataKey]: fileData
      }));
    } catch (err) {
      setError(`Failed to fetch logs for user ${userId}`);
      console.error('Failed to fetch user logs:', err);
    }
  };

  // Handle showing visualization - fetch data if needed
  const handleShowVisualization = async (file: LogFileInfo) => {
    console.log('handleShowVisualization called with file:', file);
    
    const logDataKey = `${file.user_id || 'unknown'}-${file.session_id}`;
    console.log('Generated logDataKey:', logDataKey);
    
    // Always fetch fresh log content to avoid stale data
    if (file.user_id) {
      await fetchFileContent(file.user_id, file.session_id);
    }
    
    // Show visualization
    setShowViz(logDataKey);
  };

  const handleShowDuplicationVisualization = async (sessionId: string) => {
    if (!selectedUserId) return;
    
    // Check if data is already fetched
    if (duplicationLogData[sessionId]) {
      setShowDuplicationViz(sessionId);
      return;
    }
    
    // Fetch duplication log content
    try {
      setIsLoading(true);
      const data = await logsApi.getDuplicationCheckLogContentByUser(selectedUserId, sessionId);
      setDuplicationLogData(prev => ({
        ...prev,
        [sessionId]: data
      }));
      setShowDuplicationViz(sessionId);
    } catch (err) {
      setError(`Failed to fetch duplication logs for session ${sessionId}`);
      console.error('Failed to fetch duplication logs:', err);
    } finally {
      setIsLoading(false);
    }
  };

  // Handle user filter change
  const handleUserFilterChange = (userId: string) => {
    setSelectedUserId(userId);
    // Clear cached data when switching users
    setFileLogData({});
    setDuplicationLogData({});
    setShowViz(null);
    setShowDuplicationViz(null);
    
    if (userId) {
      fetchLogFiles({ user_id: userId, limit: 20 });
    } else {
      // Clear log files when no user is selected
      setLogFiles(null);
    }
  };

  // Add function to show visualization
  const showVisualization = (logDataKey: string) => {
    setShowViz(logDataKey);
  };



  // Initialize when user changes
  useEffect(() => {
    if (selectedUserId) {
      fetchHealth();
      fetchLogFiles({ user_id: selectedUserId, limit: 20 });
    }
  }, [selectedUserId]);



  const formatLastUpdate = () => {
    return new Date().toLocaleTimeString();
  };

  const headerActions = (
    <button
      onClick={() => {
        // Clear all cached data on refresh
        setFileLogData({});
        setDuplicationLogData({});
        setShowViz(null);
        setShowDuplicationViz(null);

        fetchHealth();
        if (selectedUserId) {
          fetchLogFiles({ user_id: selectedUserId, limit: 20 });
        }
      }}
      className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 flex items-center space-x-2 transition-colors"
    >
      <RefreshCw className="w-4 h-4" />
      <span>Refresh</span>
    </button>
  );

  return (
    <PageLayout>
      {/* Page Header */}
      <PageHeader
        title="Memory Processing Logs"
        subtitle="Monitor and analyze memory processing workflows"
        icon={Activity}
        iconGradient="from-green-500 to-emerald-600"
        lastUpdate={formatLastUpdate()}
        dataCount={logFiles ? `${logFiles.total_files} files` : undefined}
        actions={headerActions}
        containerId={activeContainerId}
      />

      {/* Active Container Info */}
      {/* Connection status banner removed - using admin auth now */}

      {/* Health Status */}
      {health && (
        <PageSection>
          <Card>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">Health Overview</h3>
              <span className={cn(
                "px-3 py-1 rounded-full text-sm font-medium",
                health.status === 'healthy' ? 'bg-green-100 text-green-800' :
                health.status === 'degraded' ? 'bg-yellow-100 text-yellow-800' :
                'bg-red-100 text-red-800'
              )}>
                {health.status}
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {Object.entries(health.checks).map(([check, details]) => (
                <div key={check} className="flex items-center space-x-3">
                  {details.status === 'ok' ? (
                    <CheckCircle className="w-5 h-5 text-green-600" />
                  ) : (
                    <XCircle className="w-5 h-5 text-red-600" />
                  )}
                  <div>
                    <p className="font-medium capitalize">{check.replace('_', ' ')}</p>
                    <p className="text-sm text-gray-600">{details.message}</p>
                    {'count' in details && (
                      <p className="text-xs text-gray-500">{details.count} files</p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </PageSection>
      )}

      {/* Overview Content */}
      <PageSection>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Recent Activity */}
          <Card>
            <h3 className="text-lg font-semibold mb-4">Recent Activity</h3>
            {logFiles?.files.slice(0, 5).map((file) => (
              <div key={file.filename} className="flex items-center justify-between py-3 border-b last:border-b-0">
                <div className="flex items-center space-x-3">
                  <FileText className="w-5 h-5 text-gray-400" />
                  <div>
                    <p className="font-medium text-sm">{file.filename}</p>
                    <p className="text-xs text-gray-500">
                      {formatFileSize(file.size_bytes)} • {new Date(file.created_time).toLocaleString()}
                    </p>
                  </div>
                </div>
                {file.user_id && (
                  <span className="px-2 py-1 bg-blue-100 text-blue-800 text-xs rounded">
                    User: {file.user_id.slice(0, 8)}...
                  </span>
                )}
              </div>
            ))}
          </Card>

          {/* Stats */}
          <Card>
            <h3 className="text-lg font-semibold mb-4">Statistics</h3>
            <div className="space-y-4">
              <div className="flex justify-between">
                <span className="text-gray-600">Total Log Files</span>
                <span className="font-semibold">{logFiles?.total_files || 0}</span>
              </div>
              {health?.checks.log_files?.count && (
                <div className="flex justify-between">
                  <span className="text-gray-600">Available Files</span>
                  <span className="font-semibold">{health.checks.log_files.count}</span>
                </div>
              )}
              <div className="flex justify-between">
                <span className="text-gray-600">Available Users</span>
                <span className="font-semibold">{availableUsers.length}</span>
              </div>
            </div>
          </Card>
        </div>
      </PageSection>

      {/* User Filter and Log Files Section */}
      <PageSection>
        <Card
          header={
            <h3 className="text-lg font-semibold text-gray-900">User Filter</h3>
          }
        >
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center space-x-4 flex-1">
              <div className="flex-1">
                <label className="block text-sm font-medium text-gray-700 mb-1"></label>
                <select
                  value={selectedUserId}
                  onChange={(e) => handleUserFilterChange(e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-primary-500 font-mono text-sm"
                >
                  <option value="">-- Select a user to view their logs --</option>
                  {availableUsers.map(userId => (
                    <option key={userId} value={userId}>
                      {userId}
                    </option>
                  ))}
                </select>
              </div>

              {selectedUserId && (
                <div className="flex items-end">
                  <button
                    onClick={() => handleUserFilterChange('')}
                    className="px-3 py-2 text-sm text-gray-600 hover:text-gray-800"
                  >
                    Clear Filter
                  </button>
                </div>
              )}
            </div>
            <button
              onClick={() => {
                // Clear cached data to force fresh fetch
                setFileLogData({});
                setDuplicationLogData({});

                if (selectedUserId) {
                  fetchLogFiles({ user_id: selectedUserId, limit: 20 });
                }
              }}
              className="px-3 py-1 bg-gray-100 text-gray-700 rounded hover:bg-gray-200 flex items-center space-x-1"
            >
              <RefreshCw className="w-4 h-4" />
              <span>Refresh</span>
            </button>
          </div>

          {error && (
            <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-md">
              <div className="flex">
                <XCircle className="w-5 h-5 text-red-400" />
                <div className="ml-3">
                  <p className="text-sm text-red-800">{error}</p>
                </div>
                <button
                  onClick={() => setError(null)}
                  className="ml-auto -mr-1 -mt-1 p-1 text-red-400 hover:text-red-600"
                >
                  <XCircle className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
        </Card>

        {/* Log Files List */}
        <Card
          header={
            <h3 className="text-lg font-semibold text-gray-900">Log Files</h3>
          }
        >
          {isLoading ? (
            <div className="p-8 text-center">
              <RefreshCw className="w-8 h-8 text-gray-400 animate-spin mx-auto mb-4" />
              <p className="text-gray-600">Loading log files...</p>
            </div>
          ) : !selectedUserId ? (
            <div className="p-8 text-center">
              <User className="w-12 h-12 text-gray-400 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">Select a User to Continue</h3>
              <p className="text-gray-600">Please select a user from the dropdown above to view their processing logs.</p>
            </div>
          ) : (
            <div className="divide-y divide-gray-200">
              {logFiles?.files.map((file) => {
                console.log('Rendering file:', file); // Debug log
                return (
                  <div key={file.filename} className="p-6 hover:bg-gray-50">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center space-x-3">
                        <FileText className="w-5 h-5 text-gray-400" />
                        <div>
                          <h4 className="font-medium text-gray-900">{file.filename}</h4>
                          <p className="text-sm text-gray-500">
                            {formatFileSize(file.size_bytes)} • {new Date(file.created_time).toLocaleString()}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center space-x-3">
                        <span className="px-2 py-1 bg-gray-100 text-gray-800 text-xs rounded font-mono">
                          Session: {file.session_id}
                        </span>
                        {file.user_id && (
                          <span className="px-2 py-1 bg-blue-100 text-blue-800 text-xs rounded">
                            User: {file.user_id.slice(0, 8)}...
                          </span>
                        )}
                        <button
                          onClick={() => {
                            console.log('Button clicked for file:', file);
                            console.log('Session ID:', file.session_id);
                            handleShowVisualization(file);
                          }}
                          className="flex items-center space-x-2 px-4 py-2 bg-gradient-to-r from-blue-600 to-purple-600 text-white rounded-lg hover:from-blue-700 hover:to-purple-700 transition-all transform hover:scale-105"
                        >
                          <Zap className="w-4 h-4" />
                          <span>Professional Visualization</span>
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      </PageSection>

      {/* Add Visualization Modal */}
      {showViz && fileLogData[showViz] && (
        <MemoryProcessingViz
          {...fileLogData[showViz]}
          // onShowDuplicationClick={() => handleShowDuplicationVisualization(fileLogData[showViz].session_id!)}
          onClose={() => setShowViz(null)}
        />
      )}

      {/* Duplication Check Visualization Modal - Temporarily disabled */}
      {/* {showDuplicationViz && duplicationLogData[showDuplicationViz] && (
        <DuplicationCheckViz
          logData={duplicationLogData[showDuplicationViz]}
          onClose={() => setShowDuplicationViz(null)}
        />
      )} */}
    </PageLayout>
  );
}; 