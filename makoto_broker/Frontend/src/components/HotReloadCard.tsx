import React, { useState, useEffect } from 'react';
import { Zap, RefreshCw, ChevronDown, ChevronUp, Tag, Hash, Calendar, AlertCircle, CheckCircle, XCircle, Clock } from 'lucide-react';
import { hotReloadApi } from '../services/api';
import type { HotReloadMemory, HotReloadStatus, HotReloadLogs, HotReloadKeyword } from '../services/api';

interface HotReloadCardProps {
  userId: string | null;
  activeContainerId: string | null;
}

export const HotReloadCard: React.FC<HotReloadCardProps> = ({ userId, activeContainerId }) => {
  const [memory, setMemory] = useState<HotReloadMemory | null>(null);
  const [status, setStatus] = useState<HotReloadStatus | null>(null);
  const [logs, setLogs] = useState<HotReloadLogs | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isForceUpdating, setIsForceUpdating] = useState(false);
  const [showDetails, setShowDetails] = useState(false);
  const [showLogs, setShowLogs] = useState(false);
  const [selectedSession, setSelectedSession] = useState<string | null>(null);

  // Fetch hot reload data when user changes
  useEffect(() => {
    if (userId && activeContainerId) {
      fetchHotReloadData();
    }
  }, [userId, activeContainerId]);

  const fetchHotReloadData = async () => {
    if (!userId || !activeContainerId) return;
    
    setIsLoading(true);
    try {
      // Fetch memory and status in parallel
      const [memoryData, statusData] = await Promise.all([
        hotReloadApi.pullMemory(userId, activeContainerId),
        hotReloadApi.getStatus(userId, activeContainerId)
      ]);
      
      setMemory(memoryData);
      setStatus(statusData.status_data);
    } catch (error) {
      console.error('Failed to fetch hot reload data:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const fetchLogs = async () => {
    if (!userId || !activeContainerId) return;
    
    try {
      const logsData = await hotReloadApi.getLogs(userId, activeContainerId, 5);
      setLogs(logsData);
    } catch (error) {
      console.error('Failed to fetch hot reload logs:', error);
    }
  };

  const handleForceUpdate = async () => {
    if (!userId || !activeContainerId) return;
    
    const confirmed = window.confirm('Force update will regenerate the hot reload memory even if there are not enough new keywords. Continue?');
    if (!confirmed) return;
    
    setIsForceUpdating(true);
    try {
      await hotReloadApi.forceUpdate(userId, activeContainerId);
      // Start polling for status
      pollStatus();
    } catch (error) {
      console.error('Failed to force update:', error);
      alert('Failed to trigger force update');
    } finally {
      setIsForceUpdating(false);
    }
  };

  const pollStatus = async () => {
    if (!userId || !activeContainerId) return;
    
    const maxAttempts = 30;
    let attempts = 0;
    
    const poll = async () => {
      try {
        const statusData = await hotReloadApi.getStatus(userId, activeContainerId);
        setStatus(statusData.status_data);
        
        if (statusData.status_data.pipeline_status === 'completed' || 
            statusData.status_data.pipeline_status === 'failed') {
          // Refresh memory data after completion
          fetchHotReloadData();
          return;
        }
        
        if (statusData.status_data.pipeline_status === 'processing' && attempts < maxAttempts) {
          attempts++;
          setTimeout(poll, 2000);
        }
      } catch (error) {
        console.error('Failed to poll status:', error);
      }
    };
    
    poll();
  };

  const getScoreColor = (score_num: number) => {
    if (score_num >= 7) return 'text-red-600 bg-red-50';
    if (score_num >= 5) return 'text-orange-600 bg-orange-50';
    if (score_num >= 3) return 'text-yellow-600 bg-yellow-50';
    return 'text-gray-600 bg-gray-50';
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="w-5 h-5 text-green-500" />;
      case 'processing':
        return <Clock className="w-5 h-5 text-blue-500 animate-spin" />;
      case 'failed':
        return <XCircle className="w-5 h-5 text-red-500" />;
      default:
        return <AlertCircle className="w-5 h-5 text-gray-500" />;
    }
  };

  const renderKeywords = () => {
    if (!status?.step2?.keywords) return null;
    
    const keywords = status.step2.keywords.slice(0, 10); // Show top 10 keywords
    
    return (
      <div className="mt-4">
        <h4 className="text-sm font-medium text-gray-700 mb-2">Keywords Used in Summary:</h4>
        <div className="flex flex-wrap gap-2">
          {keywords.map((keyword: HotReloadKeyword, index: number) => (
            <div
              key={index}
              className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-medium ${getScoreColor(keyword.score_num)}`}
            >
              <Tag className="w-3 h-3 mr-1" />
              {keyword.keyword}
              <span className="ml-1 opacity-75">({keyword.score})</span>
            </div>
          ))}
        </div>
      </div>
    );
  };

  const renderSessionLogs = (session: any) => {
    if (!session) return null;
    
    const step2Event = session.events.find((e: any) => e.event === 'step2_complete');
    const step3Event = session.events.find((e: any) => e.event === 'step3_complete');
    const stepxEvent = session.events.find((e: any) => e.event === 'stepx_decision');
    
    return (
      <div className="mt-4 space-y-4">
        {/* StepX Decision */}
        {stepxEvent && (
          <div className="bg-blue-50 p-3 rounded-lg">
            <h5 className="text-sm font-medium text-blue-900 mb-2">Pipeline Decision</h5>
            <p className="text-sm text-blue-700">
              {stepxEvent.data.should_continue ? '✅ Continued' : '⏭️ Skipped'} - {stepxEvent.data.reason}
            </p>
            <div className="mt-2 text-xs text-blue-600">
              New keywords: {stepxEvent.data.new_keywords_count} | 
              Unique: {stepxEvent.data.new_unique_count} | 
              Overlap: {stepxEvent.data.overlap_count}
            </div>
          </div>
        )}
        
        {/* Keywords Extraction */}
        {step2Event && (
          <div className="bg-gray-50 p-3 rounded-lg">
            <h5 className="text-sm font-medium text-gray-900 mb-2">
              Extracted Keywords ({step2Event.data.keyword_count})
            </h5>
            <div className="flex flex-wrap gap-1">
              {step2Event.data.keywords.map((kw: HotReloadKeyword, idx: number) => (
                <span
                  key={idx}
                  className={`inline-flex items-center px-2 py-0.5 rounded text-xs ${getScoreColor(kw.score_num)}`}
                >
                  {kw.keyword}
                </span>
              ))}
            </div>
          </div>
        )}
        
        {/* Unified Keywords */}
        {step3Event && (
          <div className="bg-green-50 p-3 rounded-lg">
            <h5 className="text-sm font-medium text-green-900 mb-2">
              Unified Keywords ({step3Event.data.unified_count})
            </h5>
            <div className="flex flex-wrap gap-1">
              {step3Event.data.keywords.map((kw: any, idx: number) => (
                <span
                  key={idx}
                  className="inline-flex items-center px-2 py-0.5 rounded text-xs bg-green-100 text-green-700"
                >
                  {kw.keyword} → {kw.entity_label}
                </span>
              ))}
            </div>
            
            {step3Event.data.dropped_keywords && step3Event.data.dropped_keywords.length > 0 && (
              <div className="mt-2">
                <p className="text-xs text-red-600 mb-1">Dropped ({step3Event.data.dropped_count}):</p>
                <div className="flex flex-wrap gap-1">
                  {step3Event.data.dropped_keywords.map((kw: any, idx: number) => (
                    <span
                      key={idx}
                      className="inline-flex items-center px-2 py-0.5 rounded text-xs bg-red-100 text-red-600 line-through"
                    >
                      {kw.keyword}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    );
  };

  if (!userId || !activeContainerId) {
    return (
      <div className="bg-white rounded-lg shadow-sm p-6 border border-gray-200">
        <div className="flex items-center justify-center text-gray-500">
          <AlertCircle className="w-5 h-5 mr-2" />
          <span>Select a user to view hot reload memory</span>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200">
      {/* Header */}
      <div className="p-6 border-b border-gray-200">
        <div className="flex items-center justify-between">
          <div className="flex items-center">
            <Zap className="w-6 h-6 text-yellow-500 mr-2" />
            <h3 className="text-lg font-semibold text-gray-900">Hot Reload Memory</h3>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={fetchHotReloadData}
              disabled={isLoading}
              className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
            >
              <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={handleForceUpdate}
              disabled={isForceUpdating || isLoading}
              className="px-4 py-2 bg-yellow-500 text-white rounded-lg hover:bg-yellow-600 disabled:opacity-50 transition-colors"
            >
              {isForceUpdating ? 'Updating...' : 'Force Update'}
            </button>
          </div>
        </div>
      </div>

      {/* Summary Section */}
      {memory && memory.summary ? (
        <div className="p-6 border-b border-gray-200">
          <div className="mb-4">
            <h4 className="text-sm font-medium text-gray-700 mb-2">Summary:</h4>
            <p className="text-sm text-gray-900 leading-relaxed">{memory.summary}</p>
          </div>
          
          <div className="flex items-center space-x-6 text-sm text-gray-600">
            <div className="flex items-center">
              <Hash className="w-4 h-4 mr-1" />
              <span>{memory.node_count} nodes</span>
            </div>
            <div className="flex items-center">
              <Calendar className="w-4 h-4 mr-1" />
              <span>{new Date(memory.generated_at).toLocaleString()}</span>
            </div>
            {status && (
              <div className="flex items-center">
                {getStatusIcon(status.pipeline_status)}
                <span className="ml-1">{status.pipeline_status}</span>
              </div>
            )}
          </div>

          {/* Keywords Display */}
          {renderKeywords()}

          {/* Memory Content Display */}
          {memory.memory_content && memory.memory_content.nodes && memory.memory_content.nodes.length > 0 && (
            <div className="mt-4">
              <h4 className="text-sm font-medium text-gray-700 mb-2">Memory Context:</h4>
              <div className="space-y-2 max-h-96 overflow-y-auto">
                {memory.memory_content.nodes.map((node, index) => (
                  <div key={node.id || index} className="bg-gray-50 p-3 rounded-lg">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-xs font-medium text-blue-600">{node.type}</span>
                          {node.label && (
                            <span className="text-xs text-gray-500">• {node.label}</span>
                          )}
                        </div>
                        {node.context && (
                          <p className="text-sm text-gray-800">{node.context}</p>
                        )}
                        {node.content && !node.context && (
                          <p className="text-sm text-gray-800">{node.content}</p>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      ) : memory && !memory.summary ? (
        <div className="p-6 border-b border-gray-200">
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <AlertCircle className="w-12 h-12 text-gray-400 mb-3" />
            <p className="text-gray-600 mb-1">No hot reload memory found for this user</p>
            <p className="text-sm text-gray-500 mb-4">Click 'Force Update' to generate hot reload memory</p>
          </div>
        </div>
      ) : null}

      {/* Details Toggle */}
      <div className="px-6 py-3 border-b border-gray-200">
        <button
          onClick={() => {
            setShowDetails(!showDetails);
            if (!showDetails && !logs) {
              fetchLogs();
            }
          }}
          className="flex items-center text-sm text-gray-600 hover:text-gray-900 transition-colors"
        >
          {showDetails ? <ChevronUp className="w-4 h-4 mr-1" /> : <ChevronDown className="w-4 h-4 mr-1" />}
          {showDetails ? 'Hide' : 'Show'} Processing Logs
        </button>
      </div>

      {/* Logs Section */}
      {showDetails && logs && (
        <div className="p-6">
          <div className="space-y-4">
            {logs.sessions.map((session) => (
              <div key={session.session_id} className="border rounded-lg">
                <button
                  onClick={() => setSelectedSession(
                    selectedSession === session.session_id ? null : session.session_id
                  )}
                  className="w-full px-4 py-3 flex items-center justify-between hover:bg-gray-50 transition-colors"
                >
                  <div className="flex items-center">
                    {session.success ? (
                      <CheckCircle className="w-4 h-4 text-green-500 mr-2" />
                    ) : (
                      <XCircle className="w-4 h-4 text-red-500 mr-2" />
                    )}
                    <span className="text-sm font-medium">
                      Session {session.session_id.slice(0, 8)}
                    </span>
                    <span className="ml-2 text-xs text-gray-500">
                      {new Date(session.start_time).toLocaleString()}
                    </span>
                  </div>
                  {selectedSession === session.session_id ? (
                    <ChevronUp className="w-4 h-4 text-gray-400" />
                  ) : (
                    <ChevronDown className="w-4 h-4 text-gray-400" />
                  )}
                </button>
                
                {selectedSession === session.session_id && (
                  <div className="px-4 pb-4">
                    {renderSessionLogs(session)}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Loading State */}
      {isLoading && !memory && (
        <div className="p-6">
          <div className="flex items-center justify-center text-gray-500">
            <RefreshCw className="w-5 h-5 mr-2 animate-spin" />
            <span>Loading hot reload data...</span>
          </div>
        </div>
      )}
    </div>
  );
};