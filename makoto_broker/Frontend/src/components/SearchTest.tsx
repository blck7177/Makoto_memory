import React, { useState, useEffect } from 'react';
import { Search, Send, Clock, CheckCircle, XCircle, AlertCircle, User, ChevronDown, Users, RefreshCw, Database, Network, FileText, Target, Eye, Zap, BarChart, UserCircle, Home, Heart, DollarSign, Smartphone, Compass, Star } from 'lucide-react';
import { searchApi, databaseApi, profileApi } from '../services/api';
import type { SearchRequest, SearchResponse, SearchTaskStatus, SearchLogResponse, NodeSearchRequest, LogInspectRequest, LogSearchResponse, ProfileResponse, ProfileData, EntitySearchRequest, EntitySearchResponse, AgentQueryRequest, AgentQueryResponse } from '../services/api';
import { useContainerStore } from '../stores/containerStore';
import { cn } from '../utils/helpers';
import { HotReloadCard } from './HotReloadCard';
import { PageLayout, PageHeader, PageSection, Card, StatCard, StatusBadge, InfoItem } from './common';

// User information interface
interface UserInfo {
  id: string;
  name: string;
  email: string;
  memoryCount: number;
  lastActivity: string;
}

// Search component props interface
interface SearchComponentProps {
  users: UserInfo[];
  selectedUserId: string | null;
  activeContainerId: string | null;
  onUserSelect: (userId: string) => void;
  showUserDropdown: boolean;
  setShowUserDropdown: (show: boolean) => void;
  isLoadingUsers: boolean;
}

// Centroids Gate Search Component - DISABLED
const CentroidsGateSearch: React.FC<SearchComponentProps> = ({ 
  users, 
  selectedUserId, 
  activeContainerId,
  onUserSelect, 
  showUserDropdown, 
  setShowUserDropdown, 
  isLoadingUsers 
}) => {
  return (
    <div className="flex items-center justify-center h-64 bg-gray-50 rounded-lg border-2 border-gray-200">
      <div className="text-center">
        <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <p className="text-lg font-medium text-gray-600">Centroids Gate Search is temporarily disabled</p>
        <p className="text-sm text-gray-500 mt-2">This feature is undergoing security updates</p>
      </div>
    </div>
  );
};

// Original Centroids Gate Search Component - DISABLED
const CentroidsGateSearchDisabled: React.FC<SearchComponentProps> = ({ 
  users, 
  selectedUserId, 
  activeContainerId,
  onUserSelect, 
  showUserDropdown, 
  setShowUserDropdown, 
  isLoadingUsers 
}) => {
  const [query, setQuery] = useState<string>('');
  const [searchType, setSearchType] = useState<'topic' | 'schema'>('topic');
  const [showSearchTypeDropdown, setShowSearchTypeDropdown] = useState(false);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [searchResults, setSearchResults] = useState<SearchResponse[]>([]);
  const [taskStatuses, setTaskStatuses] = useState<Map<string, SearchTaskStatus>>(new Map());
  const [searchLogs, setSearchLogs] = useState<Map<string, SearchLogResponse>>(new Map());
  const [isLoadingLogs, setIsLoadingLogs] = useState<Set<string>>(new Set());
  const [threshold, setThreshold] = useState<number>(0.5);
  const [aggregationStrategy, setAggregationStrategy] = useState<string>('weighted_average');

  const handleSearch = async () => {
    if (!query.trim()) {
      alert('Please enter a search query');
      return;
    }

    if (!selectedUserId) {
      alert('Please select a user');
      return;
    }
    if (!activeContainerId) {
      alert('No active container selected');
      return;
    }

    setIsLoading(true);
    
    try {
      const requestData: SearchRequest = {
        query: query.trim(),
        search_type: searchType,
        user_id: selectedUserId,
        threshold: threshold,
        aggregation_strategy: aggregationStrategy,
        auto_search: false, // Set to false for isolation testing
      };

      const result = await searchApi.centroidsGate(requestData, activeContainerId);
      setSearchResults(prev => [result, ...prev]);
      pollTaskStatus(result.task_id);
      
    } catch (error) {
      console.error('Search failed:', error);
      alert(`Search failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
    } finally {
      setIsLoading(false);
    }
  };

  const pollTaskStatus = async (taskId: string) => {
    const maxAttempts = 30;
    let attempts = 0;

    const poll = async () => {
      if (!activeContainerId) return;
      try {
        const status = await searchApi.getTaskStatus(taskId, activeContainerId);
        setTaskStatuses(prev => new Map(prev.set(taskId, status)));

        if (status.status === 'SUCCESS' || status.status === 'FAILURE') {
          // If search completed successfully, automatically load logs
          if (status.status === 'SUCCESS') {
            handleViewLogs(taskId);
          }
          return;
        }

        if (status.status === 'PENDING' || status.status === 'PROGRESS') {
          attempts++;
          if (attempts < maxAttempts) {
            setTimeout(poll, 1000);
          }
        }
      } catch (error) {
        console.error('Failed to query task status:', error);
        setTaskStatuses(prev => new Map(prev.set(taskId, {
          task_id: taskId,
          status: 'FAILURE',
          message: 'Failed to query task status',
          error: error instanceof Error ? error.message : 'Unknown error'
        })));
      }
    };

    poll();
  };

  const handleViewLogs = async (taskId: string) => {
    if (searchLogs.has(taskId) || isLoadingLogs.has(taskId) || !activeContainerId) return;
    
    console.log('Starting to load logs for task:', taskId);
    
    setIsLoadingLogs(prev => new Set(prev).add(taskId));
    
    try {
      // 重新获取最新的任务状态，而不是使用缓存的状态
      console.log('Fetching latest task status...');
      const latestTaskStatus = await searchApi.getTaskStatus(taskId, activeContainerId);
      
      console.log('Latest task status:', latestTaskStatus);
      
      // 更新任务状态缓存
      setTaskStatuses(prev => new Map(prev).set(taskId, latestTaskStatus));
      
      let searchId = taskId; // 默认使用task_id
      
      // 如果任务成功完成且有session_id，优先使用session_id
      if (latestTaskStatus && latestTaskStatus.status === 'SUCCESS' && latestTaskStatus.result && latestTaskStatus.result.session_id) {
        searchId = latestTaskStatus.result.session_id;
        console.log('Using session_id:', searchId);
      } else {
        console.log('Using task_id as searchId:', searchId);
      }
      
      console.log('Calling API with searchId:', searchId);
      
      const logs = await searchApi.getCentroidsGateSearchLogs(
        searchId,
        selectedUserId || undefined,
        activeContainerId
      );
      
      console.log('API response:', logs);
      
      setSearchLogs(prev => new Map(prev).set(taskId, logs));
      
      console.log('Logs successfully loaded and set');
      
    } catch (error) {
      console.error('Failed to load search logs:', error);
      alert(`Failed to load search logs: ${error instanceof Error ? error.message : 'Unknown error'}`);
    } finally {
      setIsLoadingLogs(prev => {
        const newSet = new Set(prev);
        newSet.delete(taskId);
        return newSet;
      });
      
      console.log('Loading state cleared');
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'SUCCESS':
        return <CheckCircle className="w-5 h-5 text-green-500" />;
      case 'FAILURE':
        return <XCircle className="w-5 h-5 text-red-500" />;
      case 'PROGRESS':
        return <Clock className="w-5 h-5 text-blue-500 animate-spin" />;
      default:
        return <AlertCircle className="w-5 h-5 text-yellow-500" />;
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'SUCCESS':
        return 'bg-green-50 border-green-200 text-green-800';
      case 'FAILURE':
        return 'bg-red-50 border-red-200 text-red-800';
      case 'PROGRESS':
        return 'bg-blue-50 border-blue-200 text-blue-800';
      default:
        return 'bg-yellow-50 border-yellow-200 text-yellow-800';
    }
  };

  return (
    <div className="space-y-6">
      {/* Search Form */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="space-y-4">
          {/* Query Input */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Search Query
            </label>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Enter search query..."
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              disabled={isLoading}
            />
          </div>

          {/* Search Parameters Grid */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {/* Search Type Selection */}
            <div className="md:col-span-1">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Search Type
              </label>
              <div className="relative">
                <button
                  onClick={() => setShowSearchTypeDropdown(!showSearchTypeDropdown)}
                  disabled={isLoading}
                  className="w-full flex items-center justify-between px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed bg-white"
                >
                  <div className="flex items-center space-x-2">
                    <Search className="w-4 h-4 text-gray-400" />
                    <span className="text-sm capitalize">{searchType}</span>
                  </div>
                  <ChevronDown className="w-4 h-4 text-gray-400" />
                </button>
                
                {showSearchTypeDropdown && (
                  <div className="absolute top-full left-0 mt-1 w-full bg-white border border-gray-200 rounded-md shadow-lg z-10">
                    <button
                      onClick={() => {
                        setSearchType('topic');
                        setShowSearchTypeDropdown(false);
                      }}
                      className={cn(
                        "w-full px-3 py-2 text-left hover:bg-gray-50 text-sm capitalize",
                        searchType === 'topic' ? "bg-blue-50 text-blue-700" : "text-gray-900"
                      )}
                    >
                      Topic
                    </button>
                    <button
                      onClick={() => {
                        setSearchType('schema');
                        setShowSearchTypeDropdown(false);
                      }}
                      className={cn(
                        "w-full px-3 py-2 text-left hover:bg-gray-50 text-sm capitalize",
                        searchType === 'schema' ? "bg-blue-50 text-blue-700" : "text-gray-900"
                      )}
                    >
                      Schema
                    </button>
                  </div>
                )}
              </div>
            </div>

            {/* Threshold Input */}
            <div className="md:col-span-1">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Threshold
              </label>
              <input
                type="number"
                value={threshold}
                onChange={(e) => setThreshold(parseFloat(e.target.value))}
                step="0.05"
                min="0"
                max="1"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                disabled={isLoading}
              />
            </div>

            {/* Aggregation Strategy */}
            <div className="md:col-span-1">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Aggregation Strategy
              </label>
              <select
                value={aggregationStrategy}
                onChange={(e) => setAggregationStrategy(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                disabled={isLoading}
              >
                <option value="weighted_average">Weighted Average</option>
                <option value="best_cluster">Best Cluster</option>
                <option value="multi_cluster">Multi-cluster</option>
                <option value="threshold_based">Threshold Based</option>
              </select>
            </div>
          </div>
          {/* User Selection */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              User Selection
            </label>
            <div className="relative">
              <button
                onClick={() => setShowUserDropdown(!showUserDropdown)}
                disabled={isLoading || isLoadingUsers || users.length === 0}
                className="w-full flex items-center justify-between px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed bg-white"
              >
                <div className="flex items-center space-x-2">
                  <User className="w-4 h-4 text-gray-400" />
                  <span className="text-sm">
                    {selectedUserId 
                      ? `${selectedUserId} (${users.find(u => u.id === selectedUserId)?.memoryCount || 0} memories)`
                      : isLoadingUsers 
                        ? 'Loading users...' 
                        : users.length === 0 
                          ? 'No users available' 
                          : 'Select user...'}
                  </span>
                </div>
                <ChevronDown className="w-4 h-4 text-gray-400" />
              </button>
              
              {showUserDropdown && users.length > 0 && (
                <div className="absolute top-full left-0 mt-1 w-full bg-white border border-gray-200 rounded-md shadow-lg z-10 max-h-60 overflow-y-auto">
                  {users.map(user => (
                    <button
                      key={user.id}
                      onClick={() => onUserSelect(user.id)}
                      className={cn(
                        "w-full px-3 py-2 text-left hover:bg-gray-50 flex items-center justify-between",
                        user.id === selectedUserId ? "bg-blue-50 text-blue-700" : "text-gray-900"
                      )}
                    >
                      <span className="text-sm">{user.id}</span>
                      <span className="text-xs text-gray-500">{user.memoryCount} memories</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Search Button */}
          <button
            onClick={handleSearch}
            disabled={isLoading || !query.trim() || !selectedUserId}
            className="w-full bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center transition-colors"
          >
            {isLoading ? (
              <>
                <Clock className="w-4 h-4 mr-2 animate-spin" />
                Searching...
              </>
            ) : (
              <>
                <Send className="w-4 h-4 mr-2" />
                Start Search
              </>
            )}
          </button>
        </div>
      </div>

      {/* Search Results */}
      <div className="space-y-6">
        <h3 className="text-2xl font-bold text-gray-900">Search Analytics</h3>
        
        {searchResults.length === 0 ? (
          <div className="bg-gradient-to-br from-gray-50 to-gray-100 rounded-2xl p-12 text-center border border-gray-200">
            <div className="w-16 h-16 bg-gradient-to-br from-blue-100 to-blue-200 rounded-full flex items-center justify-center mx-auto mb-6">
              <Search className="w-8 h-8 text-blue-600" />
            </div>
            <p className="text-gray-600 text-lg font-medium">No search analytics yet</p>
            <p className="text-gray-500 mt-2">Start a search to see detailed performance metrics</p>
          </div>
        ) : (
          <div className="space-y-6">
            {searchResults.map((result) => {
              const taskStatus = taskStatuses.get(result.task_id);
              const searchLogsData = searchLogs.get(result.task_id);
              
              // Extract metrics from logs
              const getMetrics = () => {
                if (!searchLogsData?.content) return null;
                
                console.log('Raw content type:', typeof searchLogsData.content);
                console.log('Raw content first 200 chars:', searchLogsData.content.substring(0, 200));
                
                const logLines = searchLogsData.content.split('\n').filter(line => line.trim());
                console.log('Number of log lines:', logLines.length);
                
                const logs = logLines.map(line => {
                  try {
                    return JSON.parse(line);
                  } catch (e) {
                    console.error('Failed to parse line:', line);
                    console.error('Parse error:', e);
                    return null;
                  }
                }).filter(log => log !== null);
                
                console.log('Parsed logs:', logs);
                
                if (logs.length === 0) return null;
                
                // Extract different log events
                const searchStartLog = logs.find(log => log.event === 'search_start');
                const embeddingEndLog = logs.find(log => log.event === 'embedding_call_end');
                const sqlQueryEndLog = logs.find(log => log.event === 'sql_query_end');
                const clusterSearchMatrixLog = logs.find(log => log.event === 'cluster_search_matrix');
                const thresholdFilteringMatrixLog = logs.find(log => log.event === 'threshold_filtering_matrix');
                const performanceMetricsLog = logs.find(log => log.event === 'cluster_performance_metrics');
                const kmeansFinalResultsLog = logs.find(log => log.event === 'kmeans_final_results');
                const searchEndLog = logs.find(log => log.event === 'search_end');
                
                // Extract additional timing events for calculations
                const kmeansSearchStartLog = logs.find(log => log.event === 'kmeans_search_start');
                const sqlQueryStartLog = logs.find(log => log.event === 'sql_query_start');
                
                // Extract basic metrics
                const threshold = searchStartLog?.threshold || 0.5;
                const embeddingTime = embeddingEndLog?.duration_ms || 0;
                const sqlQueryTime = sqlQueryEndLog?.duration_ms || 0;
                const totalTime = searchEndLog?.execution_time_ms || 0;
                const success = searchEndLog?.success || false;
                
                // Calculate cluster similarity calculation time from log timestamps
                let clusterSimilarityTime = 0;
                if (kmeansSearchStartLog && sqlQueryStartLog) {
                  const kmeansStartTime = kmeansSearchStartLog.timestamp_ms;
                  const sqlStartTime = sqlQueryStartLog.timestamp_ms;
                  if (kmeansStartTime && sqlStartTime && sqlStartTime > kmeansStartTime) {
                    clusterSimilarityTime = sqlStartTime - kmeansStartTime;
                  }
                }
                
                // Extract search matrix (comparison matrix)
                const searchMatrix = clusterSearchMatrixLog?.search_matrix || {};
                const matrixStats = clusterSearchMatrixLog?.matrix_statistics || {};
                
                // Extract filtering matrix
                const filteringMatrix = thresholdFilteringMatrixLog?.filtering_matrix || {};
                
                // Extract performance metrics
                const performanceMetrics = performanceMetricsLog?.performance_metrics || {};
                
                // Extract final results
                const finalResults = kmeansFinalResultsLog?.final_results || {};
                const rawResults = finalResults.raw_results || [];
                const filteredResults = finalResults.filtered_results || [];
                
                // Build comparison matrix for display
                const comparisonMatrix = Object.entries(searchMatrix).map(([parentLabel, parentData]: [string, any]) => ({
                  parentLabel,
                  parentType: parentData.parent_type,
                  parentId: parentData.parent_id,
                  totalClusters: parentData.total_clusters,
                  clustersAboveThreshold: parentData.clusters_above_threshold,
                  aggregatedScore: parentData.aggregated_score,
                  aggregationMethod: parentData.aggregation_method,
                  clusters: parentData.clusters || []
                }));
                
                // Build filtering details
                const filteringDetails = filteringMatrix.per_parent_filtering || [];
                
                // Create corrected performance metrics using individual events when summary is incomplete
                const correctedPerformanceMetrics = {
                  ...performanceMetrics,
                  // Use embedding event time if performance summary shows 0
                  query_embedding_time_ms: performanceMetrics.query_embedding_time_ms || embeddingTime,
                  // Use SQL event time (should be correct but ensure consistency)
                  sql_query_time_ms: performanceMetrics.sql_query_time_ms || sqlQueryTime,
                  // Use search end total time if performance summary is different
                  total_search_time_ms: performanceMetrics.total_search_time_ms || totalTime,
                  // Use calculated cluster similarity time instead of potentially incorrect summary value
                  cluster_similarity_calculation_time_ms: clusterSimilarityTime || performanceMetrics.cluster_similarity_calculation_time_ms || 0,
                  // Add other metrics from individual events
                  embedding_generation_time_ms: embeddingTime,
                  sql_database_query_time_ms: sqlQueryTime,
                  end_to_end_execution_time_ms: totalTime
                };
                
                return {
                  // Basic metrics
                  totalTime,
                  threshold,
                  embeddingTime,
                  sqlQueryTime,
                  success,
                  
                  // Calculated metrics
                  clusterSimilarityTime,
                  
                  // Matrix data
                  comparisonMatrix,
                  matrixStats,
                  filteringDetails,
                  
                  // Results
                  rawResults,
                  filteredResults,
                  totalResults: matrixStats.total_parents || 0,
                  clustersProcessed: matrixStats.total_clusters || 0,
                  
                  // Performance (use corrected metrics)
                  performanceMetrics: correctedPerformanceMetrics,
                  
                  // Final aggregated scores
                  aggregatedScores: finalResults.aggregated_scores || {}
                };
              };
              
              const metrics = getMetrics();
              const currentStatus = taskStatus?.status || 'PENDING';
              
              return (
                <div
                  key={result.task_id}
                  className="bg-white rounded-2xl shadow-lg border border-gray-200 overflow-hidden"
                >
                  {/* Header */}
                  <div className="bg-gradient-to-r from-blue-500 to-purple-600 px-6 py-4">
                    <div className="flex items-center justify-between">
                      <div className="text-white">
                        <h4 className="text-xl font-bold mb-1">{result.query}</h4>
                        <p className="text-blue-100 text-sm">
                          {result.search_type.toUpperCase()} • {result.task_id.slice(0, 8)}...
                        </p>
                      </div>
                      <div className="flex items-center space-x-3">
                        <div className={`px-3 py-1 rounded-full text-xs font-medium ${
                          currentStatus === 'SUCCESS' ? 'bg-green-100 text-green-700 border border-green-200' :
                          currentStatus === 'FAILURE' ? 'bg-red-100 text-red-700 border border-red-200' :
                          'bg-yellow-100 text-yellow-700 border border-yellow-200'
                        }`}>
                          {currentStatus}
                        </div>
                        
                        {currentStatus === 'SUCCESS' && (
                          <button
                            onClick={() => handleViewLogs(result.task_id)}
                            disabled={isLoadingLogs.has(result.task_id)}
                            className="flex items-center space-x-2 px-4 py-2 bg-white/20 text-white rounded-lg hover:bg-white/30 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                          >
                            {isLoadingLogs.has(result.task_id) ? (
                              <>
                                <Clock className="w-4 h-4 animate-spin" />
                                <span className="text-sm">Loading...</span>
                              </>
                            ) : (
                              <>
                                <Eye className="w-4 h-4" />
                                <span className="text-sm">Load Metrics</span>
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Metrics Dashboard */}
                  {metrics && (
                    <div className="p-6">
                      {/* Key Metrics Grid */}
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
                        {/* Total Time */}
                        <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-xl p-4 border border-blue-200">
                          <div className="flex items-center justify-between mb-2">
                            <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center">
                              <Clock className="w-4 h-4 text-white" />
                            </div>
                            <span className="text-xs text-blue-600 font-medium">TOTAL TIME</span>
                          </div>
                          <div className="text-2xl font-bold text-blue-900">{metrics.totalTime.toFixed(0)}ms</div>
                          <div className="text-xs text-blue-600 mt-1">End-to-end execution</div>
                        </div>

                        {/* Threshold */}
                        <div className="bg-gradient-to-br from-purple-50 to-purple-100 rounded-xl p-4 border border-purple-200">
                          <div className="flex items-center justify-between mb-2">
                            <div className="w-8 h-8 bg-purple-500 rounded-lg flex items-center justify-center">
                              <AlertCircle className="w-4 h-4 text-white" />
                            </div>
                            <span className="text-xs text-purple-600 font-medium">THRESHOLD</span>
                          </div>
                          <div className="text-2xl font-bold text-purple-900">{(metrics.threshold * 100).toFixed(0)}%</div>
                          <div className="text-xs text-purple-600 mt-1">Similarity cutoff</div>
                        </div>

                        {/* Embedding Time */}
                        <div className="bg-gradient-to-br from-green-50 to-green-100 rounded-xl p-4 border border-green-200">
                          <div className="flex items-center justify-between mb-2">
                            <div className="w-8 h-8 bg-green-500 rounded-lg flex items-center justify-center">
                              <Zap className="w-4 h-4 text-white" />
                            </div>
                            <span className="text-xs text-green-600 font-medium">EMBEDDING</span>
                          </div>
                          <div className="text-2xl font-bold text-green-900">{metrics.embeddingTime.toFixed(0)}ms</div>
                          <div className="text-xs text-green-600 mt-1">Vector generation</div>
                        </div>

                        {/* Clusters Processed */}
                        <div className="bg-gradient-to-br from-orange-50 to-orange-100 rounded-xl p-4 border border-orange-200">
                          <div className="flex items-center justify-between mb-2">
                            <div className="w-8 h-8 bg-orange-500 rounded-lg flex items-center justify-center">
                              <BarChart className="w-4 h-4 text-white" />
                            </div>
                            <span className="text-xs text-orange-600 font-medium">CLUSTERS</span>
                          </div>
                          <div className="text-2xl font-bold text-orange-900">{metrics.clustersProcessed}</div>
                          <div className="text-xs text-orange-600 mt-1">Total processed</div>
                        </div>
                      </div>

                      {/* Search Matrix (Comparison Matrix) */}
                      {metrics.comparisonMatrix.length > 0 && (
                        <div className="bg-gradient-to-br from-indigo-50 to-indigo-100 rounded-xl p-6 border border-indigo-200 mb-8">
                          <div className="flex items-center justify-between mb-6">
                            <h5 className="text-lg font-bold text-indigo-900">K-means Cluster Search Matrix</h5>
                            <div className="flex items-center space-x-4">
                              <div className="flex items-center space-x-2">
                                <div className="w-6 h-6 bg-indigo-500 rounded-lg flex items-center justify-center">
                                  <Network className="w-3 h-3 text-white" />
                                </div>
                                <span className="text-sm text-indigo-600 font-medium">
                                  {metrics.comparisonMatrix.length} parents
                                </span>
                              </div>
                              <div className="flex items-center space-x-2">
                                <div className="w-6 h-6 bg-purple-500 rounded-lg flex items-center justify-center">
                                  <BarChart className="w-3 h-3 text-white" />
                                </div>
                                <span className="text-sm text-purple-600 font-medium">
                                  {metrics.clustersProcessed} clusters
                                </span>
                              </div>
                            </div>
                          </div>
                          
                          <div className="space-y-6">
                            {metrics.comparisonMatrix.map((parent: any, parentIndex: number) => (
                              <div key={parentIndex} className="bg-white rounded-lg p-6 border border-indigo-200">
                                {/* Parent Header */}
                                <div className="flex items-center justify-between mb-4">
                                  <div>
                                    <h6 className="font-bold text-gray-900 text-lg">{parent.parentLabel}</h6>
                                    <p className="text-sm text-gray-600 capitalize">
                                      {parent.parentType} • {parent.totalClusters} clusters • 
                                      Aggregated Score: <span className="font-medium text-indigo-600">
                                        {(parent.aggregatedScore * 100).toFixed(1)}%
                                      </span>
                                    </p>
                                  </div>
                                  <div className="text-right">
                                    <div className={`px-3 py-1 rounded-full text-xs font-medium ${
                                      parent.clustersAboveThreshold > 0 
                                        ? 'bg-green-100 text-green-700' 
                                        : 'bg-red-100 text-red-700'
                                    }`}>
                                      {parent.clustersAboveThreshold > 0 ? 'PASSED' : 'FILTERED'}
                                    </div>
                                  </div>
                                </div>

                                {/* Clusters */}
                                <div className="space-y-3">
                                  {parent.clusters.map((cluster: any, clusterIndex: number) => {
                                    const passedThreshold = cluster.similarity >= metrics.threshold;
                                    return (
                                      <div key={clusterIndex} className={`rounded-lg p-4 border ${
                                        passedThreshold 
                                          ? 'bg-green-50 border-green-200' 
                                          : 'bg-gray-50 border-gray-200'
                                      }`}>
                                        <div className="flex items-center justify-between mb-3">
                                          <div className="flex items-center space-x-3">
                                            <span className="text-sm font-medium text-gray-700">
                                              Cluster {cluster.cluster_id}
                                            </span>
                                            <span className="text-xs bg-blue-100 text-blue-700 px-2 py-1 rounded-full">
                                              {cluster.n_points} points
                                            </span>
                                            <span className="text-xs bg-gray-100 text-gray-700 px-2 py-1 rounded-full">
                                              Weight: {(cluster.cluster_weight * 100).toFixed(1)}%
                                            </span>
                                            {passedThreshold && (
                                              <span className="text-xs bg-green-100 text-green-700 px-2 py-1 rounded-full font-medium">
                                                PASSED
                                              </span>
                                            )}
                                          </div>
                                          <div className="text-right">
                                            <span className={`text-lg font-bold ${
                                              passedThreshold ? 'text-green-600' : 'text-gray-600'
                                            }`}>
                                              {(cluster.similarity * 100).toFixed(1)}%
                                            </span>
                                          </div>
                                        </div>
                                        
                                        {/* Similarity Bar with Threshold Line */}
                                        <div className="relative">
                                          <div className="w-full bg-gray-200 rounded-full h-3">
                                            <div 
                                              className={`h-3 rounded-full transition-all duration-300 ${
                                                passedThreshold 
                                                  ? 'bg-gradient-to-r from-green-500 to-emerald-500'
                                                  : 'bg-gradient-to-r from-gray-400 to-gray-500'
                                              }`}
                                              style={{ width: `${cluster.similarity * 100}%` }}
                                            ></div>
                                          </div>
                                          {/* Threshold Line */}
                                          <div 
                                            className="absolute top-0 w-0.5 h-3 bg-purple-600 rounded-full"
                                            style={{ left: `${metrics.threshold * 100}%` }}
                                            title={`Threshold: ${(metrics.threshold * 100).toFixed(0)}%`}
                                          ></div>
                                        </div>
                                        
                                        {/* Cluster Details */}
                                        <div className="mt-3 grid grid-cols-2 gap-4 text-xs text-gray-600">
                                          <div>
                                            <span className="font-medium">Centroid ID:</span>
                                            <br />
                                            <span className="font-mono">{cluster.centroid_id?.slice(0, 8)}...</span>
                                          </div>
                                          <div>
                                            <span className="font-medium">Silhouette Score:</span>
                                            <br />
                                            <span>{cluster.silhouette_score?.toFixed(3)}</span>
                                          </div>
                                        </div>
                                      </div>
                                    );
                                  })}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Filtering Results */}
                      {metrics.filteringDetails.length > 0 && (
                        <div className="bg-gradient-to-br from-amber-50 to-amber-100 rounded-xl p-6 border border-amber-200 mb-8">
                          <div className="flex items-center justify-between mb-6">
                            <h5 className="text-lg font-bold text-amber-900">Threshold Filtering Results</h5>
                            <div className="flex items-center space-x-2">
                              <div className="w-6 h-6 bg-amber-500 rounded-lg flex items-center justify-center">
                                <Target className="w-3 h-3 text-white" />
                              </div>
                              <span className="text-sm text-amber-600 font-medium">
                                Threshold: {(metrics.threshold * 100).toFixed(0)}%
                              </span>
                            </div>
                          </div>
                          
                          <div className="space-y-4">
                            {metrics.filteringDetails.map((filterDetail: any, index: number) => (
                              <div key={index} className="bg-white rounded-lg p-4 border border-amber-200">
                                <div className="flex items-center justify-between mb-3">
                                  <h6 className="font-medium text-gray-900">{filterDetail.parent_name}</h6>
                                  <div className={`px-2 py-1 rounded-full text-xs font-medium ${
                                    filterDetail.passed_parent_threshold 
                                      ? 'bg-green-100 text-green-700' 
                                      : 'bg-red-100 text-red-700'
                                  }`}>
                                    {filterDetail.passed_parent_threshold ? 'PASSED' : 'FILTERED'}
                                  </div>
                                </div>
                                
                                <div className="grid grid-cols-2 gap-4 text-sm">
                                  <div>
                                    <span className="text-gray-600">Before Filtering:</span>
                                    <div className="font-medium">
                                      {filterDetail.clusters_before_filtering?.length || 0} clusters
                                    </div>
                                    <div className="text-xs text-gray-500">
                                      Score: {(filterDetail.aggregated_score_before * 100).toFixed(1)}%
                                    </div>
                                  </div>
                                  <div>
                                    <span className="text-gray-600">After Filtering:</span>
                                    <div className="font-medium">
                                      {filterDetail.clusters_after_filtering?.length || 0} clusters
                                    </div>
                                    <div className="text-xs text-gray-500">
                                      Score: {(filterDetail.aggregated_score_after * 100).toFixed(1)}%
                                    </div>
                                  </div>
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Performance Metrics */}
                      {metrics.performanceMetrics && Object.keys(metrics.performanceMetrics).length > 0 && (
                        <div className="bg-gradient-to-br from-gray-50 to-gray-100 rounded-xl p-6 border border-gray-200">
                          <div className="flex items-center justify-between mb-4">
                            <h5 className="text-lg font-bold text-gray-900">Performance Breakdown</h5>
                            <div className="flex items-center space-x-2">
                              <div className="w-6 h-6 bg-gray-500 rounded-lg flex items-center justify-center">
                                <Clock className="w-3 h-3 text-white" />
                              </div>
                              <span className="text-sm text-gray-600 font-medium">Detailed Timing</span>
                            </div>
                          </div>
                          
                          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
                            {/* Show only essential, non-duplicated metrics */}
                            <div className="bg-white rounded-lg p-3 border border-gray-200">
                              <div className="text-xs text-gray-600 uppercase tracking-wide">
                                Query Embedding
                              </div>
                              <div className="text-lg font-bold text-gray-900">
                                {metrics.embeddingTime.toFixed(1)}ms
                              </div>
                            </div>
                            
                            <div className="bg-white rounded-lg p-3 border border-gray-200">
                              <div className="text-xs text-gray-600 uppercase tracking-wide">
                                SQL Query
                              </div>
                              <div className="text-lg font-bold text-gray-900">
                                {metrics.sqlQueryTime.toFixed(1)}ms
                              </div>
                            </div>
                            
                            <div className="bg-white rounded-lg p-3 border border-gray-200">
                              <div className="text-xs text-gray-600 uppercase tracking-wide">
                                Filtering
                              </div>
                              <div className="text-lg font-bold text-gray-900">
                                {(metrics.performanceMetrics.filtering_time_ms || 0).toFixed(1)}ms
                              </div>
                            </div>
                            
                            <div className="bg-white rounded-lg p-3 border border-gray-200">
                              <div className="text-xs text-gray-600 uppercase tracking-wide">
                                Aggregation
                              </div>
                              <div className="text-lg font-bold text-gray-900">
                                {(metrics.performanceMetrics.aggregation_time_ms || 0).toFixed(1)}ms
                              </div>
                            </div>
                            
                            <div className="bg-white rounded-lg p-3 border border-gray-200">
                              <div className="text-xs text-gray-600 uppercase tracking-wide">
                                Cluster Similarity
                              </div>
                              <div className="text-lg font-bold text-gray-900">
                                {metrics.clusterSimilarityTime.toFixed(1)}ms
                              </div>
                            </div>
                            
                            <div className="bg-white rounded-lg p-3 border border-gray-200">
                              <div className="text-xs text-gray-600 uppercase tracking-wide">
                                Total Execution
                              </div>
                              <div className="text-lg font-bold text-gray-900">
                                {metrics.totalTime.toFixed(1)}ms
                              </div>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {/* Loading or Error State */}
                  {!metrics && currentStatus === 'SUCCESS' && (
                    <div className="p-6 text-center">
                      <div className="text-gray-500">
                        <Database className="w-12 h-12 mx-auto mb-4 text-gray-400" />
                        <p className="text-lg font-medium mb-2">Ready to Load Metrics</p>
                        <p className="text-sm">Click "Load Metrics" to view detailed analytics</p>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};

// Node Search Component - DISABLED
const NodeSearch: React.FC<SearchComponentProps> = ({ 
  users, 
  selectedUserId, 
  activeContainerId,
  onUserSelect, 
  showUserDropdown, 
  setShowUserDropdown, 
  isLoadingUsers 
}) => {
  return (
    <div className="flex items-center justify-center h-64 bg-gray-50 rounded-lg border-2 border-gray-200">
      <div className="text-center">
        <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <p className="text-lg font-medium text-gray-600">Node Search is temporarily disabled</p>
        <p className="text-sm text-gray-500 mt-2">This feature is undergoing security updates</p>
      </div>
    </div>
  );
};

// Original Node Search Component - DISABLED
const NodeSearchDisabled: React.FC<SearchComponentProps> = ({ 
  users, 
  selectedUserId, 
  activeContainerId,
  onUserSelect, 
  showUserDropdown, 
  setShowUserDropdown, 
  isLoadingUsers 
}) => {
  const [query, setQuery] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [searchResults, setSearchResults] = useState<SearchResponse[]>([]);
  const [taskStatuses, setTaskStatuses] = useState<Map<string, SearchTaskStatus>>(new Map());
  const [searchLogs, setSearchLogs] = useState<Map<string, SearchLogResponse>>(new Map());
  const [isLoadingLogs, setIsLoadingLogs] = useState<Set<string>>(new Set());
  
  // Node search specific parameters
  const [threshold, setThreshold] = useState<number>(0.5);
  const [limit, setLimit] = useState<number>(10);
  const [startN, setStartN] = useState<number>(50);
  const [lambdaParam, setLambdaParam] = useState<number>(0.5);

  const handleSearch = async () => {
    if (!query.trim()) {
      alert('Please enter a search query');
      return;
    }

    if (!selectedUserId) {
      alert('Please select a user');
      return;
    }
    if (!activeContainerId) {
      alert('No active container selected');
      return;
    }

    setIsLoading(true);
    
    try {
      const requestData: NodeSearchRequest = {
        query: query.trim(),
        user_id: selectedUserId,
        threshold: threshold,
        limit: limit,
        search_mode: 'direct',
        input_type: 'string',
        start_n: startN,
        lambda_param: lambdaParam,
      };

      const result = await searchApi.nodeSearch(requestData, activeContainerId);
      setSearchResults(prev => [result, ...prev]);
      pollTaskStatus(result.task_id);
      
    } catch (error) {
      console.error('Search failed:', error);
      alert(`Search failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
    } finally {
      setIsLoading(false);
    }
  };

  const pollTaskStatus = async (taskId: string) => {
    const maxAttempts = 30;
    let attempts = 0;

    const poll = async () => {
      if (!activeContainerId) return;
      try {
        const status = await searchApi.getTaskStatus(taskId, activeContainerId);
        setTaskStatuses(prev => new Map(prev.set(taskId, status)));

        if (status.status === 'SUCCESS' || status.status === 'FAILURE') {
          // If search completed successfully, automatically load logs
          if (status.status === 'SUCCESS') {
            handleViewLogs(taskId);
          }
          return;
        }

        if (status.status === 'PENDING' || status.status === 'PROGRESS') {
          attempts++;
          if (attempts < maxAttempts) {
            setTimeout(poll, 1000);
          }
        }
      } catch (error) {
        console.error('Failed to query task status:', error);
        setTaskStatuses(prev => new Map(prev.set(taskId, {
          task_id: taskId,
          status: 'FAILURE',
          message: 'Failed to query task status',
          error: error instanceof Error ? error.message : 'Unknown error'
        })));
      }
    };

    poll();
  };

  const handleViewLogs = async (taskId: string) => {
    if (searchLogs.has(taskId) || isLoadingLogs.has(taskId) || !activeContainerId) return;
    
    console.log('Starting to load node search logs for task:', taskId);
    
    setIsLoadingLogs(prev => new Set(prev).add(taskId));
    
    try {
      // Get latest task status
      const latestTaskStatus = await searchApi.getTaskStatus(taskId, activeContainerId);
      setTaskStatuses(prev => new Map(prev).set(taskId, latestTaskStatus));
      
      let searchId = taskId; // Use task_id as default
      
      // Use session_id if available
      if (latestTaskStatus && latestTaskStatus.status === 'SUCCESS' && latestTaskStatus.result && latestTaskStatus.result.session_id) {
        searchId = latestTaskStatus.result.session_id;
        console.log('Using session_id:', searchId);
      } else {
        console.log('Using task_id as searchId:', searchId);
      }
      
      const logs = await searchApi.getNodeSearchLogs(
        searchId,
        selectedUserId || undefined,
        activeContainerId
      );
      
      setSearchLogs(prev => new Map(prev).set(taskId, logs));
      
    } catch (error) {
      console.error('Failed to load node search logs:', error);
      alert(`Failed to load search logs: ${error instanceof Error ? error.message : 'Unknown error'}`);
    } finally {
      setIsLoadingLogs(prev => {
        const newSet = new Set(prev);
        newSet.delete(taskId);
        return newSet;
      });
    }
  };

  return (
    <div className="space-y-6">
      {/* Search Form */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="space-y-4">
          {/* Query Input */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Search Query
            </label>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Enter search query..."
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              disabled={isLoading}
            />
          </div>

          {/* Search Parameters Grid */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {/* Threshold Input */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Threshold
              </label>
              <input
                type="number"
                value={threshold}
                onChange={(e) => setThreshold(parseFloat(e.target.value))}
                step="0.05"
                min="0"
                max="1"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                disabled={isLoading}
              />
            </div>

            {/* Result Limit */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Result Limit
              </label>
              <input
                type="number"
                value={limit}
                onChange={(e) => setLimit(parseInt(e.target.value))}
                min="1"
                max="50"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                disabled={isLoading}
              />
            </div>

            {/* Start N (MMR initial results) */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Start N (MMR)
              </label>
              <input
                type="number"
                value={startN}
                onChange={(e) => setStartN(parseInt(e.target.value))}
                min="10"
                max="200"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                disabled={isLoading}
              />
            </div>

            {/* Lambda Parameter (MMR diversity) */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Lambda (Diversity)
              </label>
              <input
                type="number"
                value={lambdaParam}
                onChange={(e) => setLambdaParam(parseFloat(e.target.value))}
                step="0.1"
                min="0"
                max="1"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                disabled={isLoading}
              />
            </div>
          </div>

          {/* User Selection */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              User Selection
            </label>
            <div className="relative">
              <button
                onClick={() => setShowUserDropdown(!showUserDropdown)}
                disabled={isLoading || isLoadingUsers || users.length === 0}
                className="w-full flex items-center justify-between px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed bg-white"
              >
                <div className="flex items-center space-x-2">
                  <User className="w-4 h-4 text-gray-400" />
                  <span className="text-sm">
                    {selectedUserId 
                      ? `${selectedUserId} (${users.find(u => u.id === selectedUserId)?.memoryCount || 0} memories)`
                      : isLoadingUsers 
                        ? 'Loading users...' 
                        : users.length === 0 
                          ? 'No users available' 
                          : 'Select user...'}
                  </span>
                </div>
                <ChevronDown className="w-4 h-4 text-gray-400" />
              </button>
              
              {showUserDropdown && users.length > 0 && (
                <div className="absolute top-full left-0 mt-1 w-full bg-white border border-gray-200 rounded-md shadow-lg z-10 max-h-60 overflow-y-auto">
                  {users.map(user => (
                    <button
                      key={user.id}
                      onClick={() => onUserSelect(user.id)}
                      className={cn(
                        "w-full px-3 py-2 text-left hover:bg-gray-50 flex items-center justify-between",
                        user.id === selectedUserId ? "bg-blue-50 text-blue-700" : "text-gray-900"
                      )}
                    >
                      <span className="text-sm">{user.id}</span>
                      <span className="text-xs text-gray-500">{user.memoryCount} memories</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Search Button */}
          <button
            onClick={handleSearch}
            disabled={isLoading || !query.trim() || !selectedUserId}
            className="w-full bg-green-600 text-white py-2 px-4 rounded-md hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center transition-colors"
          >
            {isLoading ? (
              <>
                <Clock className="w-4 h-4 mr-2 animate-spin" />
                Searching...
              </>
            ) : (
              <>
                <Send className="w-4 h-4 mr-2" />
                Start Node Search
              </>
            )}
          </button>
        </div>
      </div>

      {/* Search Results */}
      <div className="space-y-6">
        <h3 className="text-2xl font-bold text-gray-900">Node Search Results</h3>
        
        {searchResults.length === 0 ? (
          <div className="bg-gradient-to-br from-gray-50 to-gray-100 rounded-2xl p-12 text-center border border-gray-200">
            <div className="w-16 h-16 bg-gradient-to-br from-green-100 to-green-200 rounded-full flex items-center justify-center mx-auto mb-6">
              <Database className="w-8 h-8 text-green-600" />
            </div>
            <p className="text-gray-600 text-lg font-medium">No node search results yet</p>
            <p className="text-gray-500 mt-2">Start a search to see memory nodes and performance metrics</p>
          </div>
        ) : (
          <div className="space-y-6">
            {searchResults.map((result) => {
              const taskStatus = taskStatuses.get(result.task_id);
              const searchLogsData = searchLogs.get(result.task_id);
              const currentStatus = taskStatus?.status || 'PENDING';
              
              // Extract node search metrics from logs
              const getNodeMetrics = () => {
                if (!searchLogsData?.content) return null;
                
                const logLines = searchLogsData.content.split('\n').filter(line => line.trim());
                const logs = logLines.map(line => {
                  try {
                    return JSON.parse(line);
                  } catch (e) {
                    return null;
                  }
                }).filter(log => log !== null);
                
                if (logs.length === 0) return null;
                
                // Extract node search specific events from actual log format
                const searchStartLog = logs.find(log => log.event === 'node_search_start');
                const embeddingTimingLog = logs.find(log => log.event === 'embedding_timing');
                const qdrantTimingLog = logs.find(log => log.event === 'qdrant_search_timing');
                const performanceSummaryLog = logs.find(log => log.event === 'node_search_performance_summary');
                const comparisonMatrixLog = logs.find(log => log.event === 'comparison_matrix');
                const searchEndLog = logs.find(log => log.event === 'search_end');
                
                // Extract timing data from logs
                const embeddingTime = embeddingTimingLog?.duration_ms || 0;
                const qdrantTime = qdrantTimingLog?.duration_ms || 0;
                const totalTime = searchEndLog?.execution_time_ms || performanceSummaryLog?.timings?.total_time_ms || 0;
                const mmrTime = performanceSummaryLog?.timings?.mmr_time_ms || 0;
                
                // Extract comparison matrix and results data first
                const comparisonMatrix = comparisonMatrixLog?.comparison_matrix || {};
                const results = comparisonMatrix?.results || [];
                const totalFound = comparisonMatrix?.total_results || searchEndLog?.total_results || 0;
                const finalCount = performanceSummaryLog?.final_results_count || comparisonMatrix?.total_results || 0;
                
                // Extract configuration
                const config = searchStartLog?.config || performanceSummaryLog?.config || {};
                
                // Extract success status
                const success = searchEndLog?.success || false;
                
                // Determine if MMR was applied (if mmr_time > 0)
                const mmrApplied = mmrTime > 0;
                
                // Extract method used
                const method = comparisonMatrix?.method_used || 'direct';
                
                return {
                  // Basic metrics
                  totalTime,
                  embeddingTime,
                  qdrantTime,
                  mmrTime,
                  
                  // Search results
                  totalFound,
                  finalCount,
                  results,
                  mmrApplied,
                  method,
                  
                  // Configuration
                  config,
                  
                  // Success status
                  success,
                  
                  // Debug info
                  logEventsCounted: logs.length,
                  embeddingLength: embeddingTimingLog?.embedding_length || 0,
                  directReturnReason: logs.find(log => log.event === 'direct_return')?.reason || null
                };
              };
              
              const metrics = getNodeMetrics();
              
              return (
                <div
                  key={result.task_id}
                  className="bg-white rounded-2xl shadow-lg border border-gray-200 overflow-hidden"
                >
                  {/* Header */}
                  <div className="bg-gradient-to-r from-green-500 to-teal-600 px-6 py-4">
                    <div className="flex items-center justify-between">
                      <div className="text-white">
                        <h4 className="text-xl font-bold mb-1">{result.query}</h4>
                        <p className="text-green-100 text-sm">
                          NODE SEARCH • {result.task_id.slice(0, 8)}...
                        </p>
                      </div>
                      <div className="flex items-center space-x-3">
                        <div className={`px-3 py-1 rounded-full text-xs font-medium ${
                          currentStatus === 'SUCCESS' ? 'bg-green-100 text-green-700 border border-green-200' :
                          currentStatus === 'FAILURE' ? 'bg-red-100 text-red-700 border border-red-200' :
                          'bg-yellow-100 text-yellow-700 border border-yellow-200'
                        }`}>
                          {currentStatus}
                        </div>
                        
                        {currentStatus === 'SUCCESS' && (
                          <button
                            onClick={() => handleViewLogs(result.task_id)}
                            disabled={isLoadingLogs.has(result.task_id)}
                            className="flex items-center space-x-2 px-4 py-2 bg-white/20 text-white rounded-lg hover:bg-white/30 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                          >
                            {isLoadingLogs.has(result.task_id) ? (
                              <>
                                <Clock className="w-4 h-4 animate-spin" />
                                <span className="text-sm">Loading...</span>
                              </>
                            ) : (
                              <>
                                <Eye className="w-4 h-4" />
                                <span className="text-sm">Load Results</span>
                              </>
                            )}
                          </button>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Results Dashboard */}
                  {metrics && (
                    <div className="p-6">
                      {/* Key Metrics Grid */}
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                        {/* Total Time */}
                        <div className="bg-gradient-to-br from-green-50 to-green-100 rounded-xl p-4 border border-green-200">
                          <div className="flex items-center justify-between mb-2">
                            <div className="w-8 h-8 bg-green-500 rounded-lg flex items-center justify-center">
                              <Clock className="w-4 h-4 text-white" />
                            </div>
                            <span className="text-xs text-green-600 font-medium">TOTAL TIME</span>
                          </div>
                          <div className="text-2xl font-bold text-green-900">{metrics.totalTime?.toFixed(0) || 0}ms</div>
                          <div className="text-xs text-green-600 mt-1">End-to-end execution</div>
                        </div>

                        {/* Results Found */}
                        <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-xl p-4 border border-blue-200">
                          <div className="flex items-center justify-between mb-2">
                            <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center">
                              <Database className="w-4 h-4 text-white" />
                            </div>
                            <span className="text-xs text-blue-600 font-medium">RESULTS</span>
                          </div>
                          <div className="text-2xl font-bold text-blue-900">{metrics.finalCount}/{metrics.totalFound}</div>
                          <div className="text-xs text-blue-600 mt-1">Final/Initial found</div>
                        </div>

                        {/* MMR Applied */}
                        <div className="bg-gradient-to-br from-purple-50 to-purple-100 rounded-xl p-4 border border-purple-200">
                          <div className="flex items-center justify-between mb-2">
                            <div className="w-8 h-8 bg-purple-500 rounded-lg flex items-center justify-center">
                              <Zap className="w-4 h-4 text-white" />
                            </div>
                            <span className="text-xs text-purple-600 font-medium">MMR</span>
                          </div>
                          <div className="text-2xl font-bold text-purple-900">{metrics.mmrApplied ? 'YES' : 'NO'}</div>
                          <div className="text-xs text-purple-600 mt-1">{metrics.mmrTime?.toFixed(0) || 0}ms reranking</div>
                        </div>

                        {/* Method */}
                        <div className="bg-gradient-to-br from-teal-50 to-teal-100 rounded-xl p-4 border border-teal-200">
                          <div className="flex items-center justify-between mb-2">
                            <div className="w-8 h-8 bg-teal-500 rounded-lg flex items-center justify-center">
                              <Target className="w-4 h-4 text-white" />
                            </div>
                            <span className="text-xs text-teal-600 font-medium">METHOD</span>
                          </div>
                          <div className="text-lg font-bold text-teal-900 capitalize">{metrics.method?.replace('_', ' ') || 'Direct'}</div>
                          <div className="text-xs text-teal-600 mt-1">Search method</div>
                        </div>
                      </div>

                      {/* Memory Nodes Results */}
                      {metrics.results && metrics.results.length > 0 && (
                        <div className="bg-gradient-to-br from-slate-50 to-slate-100 rounded-xl p-6 border border-slate-200 mb-6">
                          <div className="flex items-center justify-between mb-6">
                            <h5 className="text-lg font-bold text-slate-900">Memory Nodes Found</h5>
                            <div className="flex items-center space-x-2">
                              <div className="w-6 h-6 bg-slate-500 rounded-lg flex items-center justify-center">
                                <Database className="w-3 h-3 text-white" />
                              </div>
                              <span className="text-sm text-slate-600 font-medium">
                                {metrics.results.length} nodes
                              </span>
                            </div>
                          </div>
                          
                          <div className="space-y-4">
                            {metrics.results.slice(0, 5).map((node: any, index: number) => (
                              <div key={index} className="bg-white rounded-lg p-4 border border-slate-200">
                                <div className="flex items-start justify-between mb-3">
                                  <div className="flex-1">
                                    <div className="flex items-center space-x-2 mb-2">
                                      <span className="text-sm font-mono text-gray-500">
                                        {node.id?.slice(0, 8)}...
                                      </span>
                                      <span className="px-2 py-1 bg-green-100 text-green-700 text-xs rounded-full font-medium">
                                        {(node.similarity * 100).toFixed(1)}% match
                                      </span>
                                    </div>
                                    <div className="text-sm text-gray-900 mb-2">
                                      <strong>Content:</strong> {node.label || node.payload_summary?.label || node.payload?.label || node.payload?.content || 'No content available'}
                                    </div>
                                    <div className="text-xs text-gray-500 space-y-1">
                                      {(node.payload_summary?.topic || node.payload?.topic) && (
                                        <div><strong>Topic:</strong> {node.payload_summary?.topic || node.payload?.topic}</div>
                                      )}
                                      {(node.payload_summary?.schema || node.payload?.schema) && (
                                        <div><strong>Schema:</strong> {node.payload_summary?.schema || node.payload?.schema}</div>
                                      )}
                                      {node.payload?.timestamp && (
                                        <div><strong>Time:</strong> {new Date(node.payload.timestamp).toLocaleString()}</div>
                                      )}
                                    </div>
                                  </div>
                                </div>
                                
                                {/* Similarity Bar */}
                                <div className="w-full bg-gray-200 rounded-full h-2">
                                  <div 
                                    className="h-2 rounded-full bg-gradient-to-r from-green-500 to-emerald-500"
                                    style={{ width: `${node.similarity * 100}%` }}
                                  ></div>
                                </div>
                              </div>
                            ))}
                            
                            {metrics.results.length > 5 && (
                              <div className="text-center text-sm text-gray-500 mt-4">
                                ... and {metrics.results.length - 5} more results
                              </div>
                            )}
                          </div>
                        </div>
                      )}

                      {/* Performance Breakdown */}
                      <div className="bg-gradient-to-br from-gray-50 to-gray-100 rounded-xl p-6 border border-gray-200">
                        <div className="flex items-center justify-between mb-4">
                          <h5 className="text-lg font-bold text-gray-900">Performance Breakdown</h5>
                          <div className="flex items-center space-x-2">
                            <div className="w-6 h-6 bg-gray-500 rounded-lg flex items-center justify-center">
                              <BarChart className="w-3 h-3 text-white" />
                            </div>
                            <span className="text-sm text-gray-600 font-medium">Timing Details</span>
                          </div>
                        </div>
                        
                        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                          <div className="bg-white rounded-lg p-3 border border-gray-200">
                            <div className="text-xs text-gray-600 uppercase tracking-wide">
                              Embedding
                            </div>
                            <div className="text-lg font-bold text-gray-900">
                              {metrics.embeddingTime?.toFixed(1) || 0}ms
                            </div>
                          </div>
                          
                          <div className="bg-white rounded-lg p-3 border border-gray-200">
                            <div className="text-xs text-gray-600 uppercase tracking-wide">
                              Qdrant Search
                            </div>
                            <div className="text-lg font-bold text-gray-900">
                              {metrics.qdrantTime?.toFixed(1) || 0}ms
                            </div>
                          </div>
                          
                          <div className="bg-white rounded-lg p-3 border border-gray-200">
                            <div className="text-xs text-gray-600 uppercase tracking-wide">
                              MMR Reranking
                            </div>
                            <div className="text-lg font-bold text-gray-900">
                              {metrics.mmrTime?.toFixed(1) || 0}ms
                            </div>
                          </div>
                          
                          <div className="bg-white rounded-lg p-3 border border-gray-200">
                            <div className="text-xs text-gray-600 uppercase tracking-wide">
                              Total Time
                            </div>
                            <div className="text-lg font-bold text-gray-900">
                              {metrics.totalTime?.toFixed(1) || 0}ms
                            </div>
                          </div>
                        </div>

                        {/* Configuration Display */}
                        {metrics.config && (
                          <div className="mt-4 p-3 bg-white rounded-lg border border-gray-200">
                            <div className="text-xs text-gray-600 uppercase tracking-wide mb-2">Search Configuration</div>
                            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
                              <div>
                                <span className="font-medium">Threshold:</span>
                                <div>{metrics.config.threshold}</div>
                              </div>
                              <div>
                                <span className="font-medium">Start N:</span>
                                <div>{metrics.config.start_n}</div>
                              </div>
                              <div>
                                <span className="font-medium">Target N:</span>
                                <div>{metrics.config.target_n}</div>
                              </div>
                              <div>
                                <span className="font-medium">Lambda:</span>
                                <div>{metrics.config.lambda_param}</div>
                              </div>
                            </div>
                          </div>
                        )}

                        {/* Debug Information */}
                        <div className="mt-4 p-3 bg-yellow-50 rounded-lg border border-yellow-200">
                          <div className="text-xs text-yellow-700 uppercase tracking-wide mb-2">Debug Information</div>
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs text-yellow-800">
                            <div>
                              <span className="font-medium">Log Events Parsed:</span>
                              <div>{metrics.logEventsCounted || 0}</div>
                            </div>
                            <div>
                              <span className="font-medium">Embedding Length:</span>
                              <div>{metrics.embeddingLength || 0} dimensions</div>
                            </div>
                            {metrics.directReturnReason && (
                              <div className="md:col-span-2">
                                <span className="font-medium">Search Result:</span>
                                <div className="text-yellow-900 font-medium">{metrics.directReturnReason}</div>
                              </div>
                            )}
                            <div className="md:col-span-2">
                              <span className="font-medium">Search Status:</span>
                              <div className={`font-medium ${metrics.success ? 'text-green-700' : 'text-red-700'}`}>
                                {metrics.success ? 'SUCCESS' : 'FAILED'} - Found {metrics.totalFound} results
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Loading or Error State */}
                  {!metrics && currentStatus === 'SUCCESS' && (
                    <div className="p-6 text-center">
                      <div className="text-gray-500">
                        <Database className="w-12 h-12 mx-auto mb-4 text-gray-400" />
                        <p className="text-lg font-medium mb-2">Ready to Load Results</p>
                        <p className="text-sm">Click "Load Results" to view memory nodes and metrics</p>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};

// Log Inspect Component - DISABLED
const LogInspect: React.FC<SearchComponentProps> = ({ 
  users, 
  selectedUserId, 
  activeContainerId,
  onUserSelect, 
  showUserDropdown, 
  setShowUserDropdown, 
  isLoadingUsers 
}) => {
  return (
    <div className="flex items-center justify-center h-64 bg-gray-50 rounded-lg border-2 border-gray-200">
      <div className="text-center">
        <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <p className="text-lg font-medium text-gray-600">Log Inspect is temporarily disabled</p>
        <p className="text-sm text-gray-500 mt-2">This feature is undergoing security updates</p>
      </div>
    </div>
  );
};

// Original Log Inspect Component - DISABLED
const LogInspectDisabled: React.FC<SearchComponentProps> = ({ 
  users, 
  selectedUserId, 
  activeContainerId,
  onUserSelect, 
  showUserDropdown, 
  setShowUserDropdown, 
  isLoadingUsers 
}) => {
  const [query, setQuery] = useState<string>('');
  const [timeRangeHours, setTimeRangeHours] = useState<number>(24);
  const [limit, setLimit] = useState<number>(10);
  const [logTypes, setLogTypes] = useState<string>('centroids-gate,node-search');
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [searchResults, setSearchResults] = useState<LogSearchResponse | null>(null);

  const handleSearch = async () => {
    if (!activeContainerId) {
      alert('No active container selected');
      return;
    }

    setIsLoading(true);
    
    try {
      const requestData: LogInspectRequest = {
        query: query.trim() || undefined,
        user_id: selectedUserId || undefined,
        time_range_hours: timeRangeHours,
        limit: limit,
        log_types: logTypes,
      };

      const result = await searchApi.logInspect(requestData, activeContainerId);
      setSearchResults(result);
      
    } catch (error) {
      console.error('Log inspect failed:', error);
      alert(`Log inspect failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
    } finally {
      setIsLoading(false);
    }
  };

  const formatTimestamp = (timestamp: string) => {
    try {
      return new Date(timestamp).toLocaleString();
    } catch {
      return timestamp;
    }
  };

  const getLogTypeColor = (logType: string) => {
    switch (logType) {
      case 'centroids-gate':
        return 'bg-blue-100 text-blue-700 border-blue-200';
      case 'node-search':
        return 'bg-green-100 text-green-700 border-green-200';
      default:
        return 'bg-gray-100 text-gray-700 border-gray-200';
    }
  };

  const getLogTypeIcon = (logType: string) => {
    switch (logType) {
      case 'centroids-gate':
        return <Target className="w-4 h-4" />;
      case 'node-search':
        return <Database className="w-4 h-4" />;
      default:
        return <FileText className="w-4 h-4" />;
    }
  };

  return (
    <div className="space-y-6">
      {/* Search Form */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="space-y-4">
          <h3 className="text-lg font-semibold text-gray-900 flex items-center">
            <Eye className="w-5 h-5 mr-2 text-blue-600" />
            Log Inspect - Query-Based Search
          </h3>

          {/* Query Input */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Search Query (Optional)
            </label>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Enter query to search in logs (leave empty to search all)..."
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              disabled={isLoading}
            />
          </div>

          {/* Search Parameters Grid */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {/* Time Range */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Time Range (Hours)
              </label>
              <select
                value={timeRangeHours}
                onChange={(e) => setTimeRangeHours(parseInt(e.target.value))}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                disabled={isLoading}
              >
                <option value={1}>Last 1 hour</option>
                <option value={6}>Last 6 hours</option>
                <option value={24}>Last 24 hours</option>
                <option value={72}>Last 3 days</option>
                <option value={168}>Last 7 days</option>
              </select>
            </div>

            {/* Result Limit */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Result Limit
              </label>
              <select
                value={limit}
                onChange={(e) => setLimit(parseInt(e.target.value))}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                disabled={isLoading}
              >
                <option value={5}>5 results</option>
                <option value={10}>10 results</option>
                <option value={20}>20 results</option>
                <option value={50}>50 results</option>
              </select>
            </div>

            {/* Log Types */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Log Types
              </label>
              <select
                value={logTypes}
                onChange={(e) => setLogTypes(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                disabled={isLoading}
              >
                <option value="centroids-gate,node-search">All Search Logs</option>
                <option value="centroids-gate">Centroids Gate Only</option>
                <option value="node-search">Node Search Only</option>
              </select>
            </div>
          </div>

          {/* User Selection */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              User Filter (Optional)
            </label>
            <div className="relative">
              <button
                onClick={() => setShowUserDropdown(!showUserDropdown)}
                disabled={isLoading || isLoadingUsers}
                className="w-full flex items-center justify-between px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed bg-white"
              >
                <div className="flex items-center space-x-2">
                  <User className="w-4 h-4 text-gray-400" />
                  <span className="text-sm">
                    {selectedUserId 
                      ? `${selectedUserId} (${users.find(u => u.id === selectedUserId)?.memoryCount || 0} memories)`
                      : isLoadingUsers 
                        ? 'Loading users...' 
                        : 'All users (no filter)'}
                  </span>
                </div>
                <ChevronDown className="w-4 h-4 text-gray-400" />
              </button>
              
              {showUserDropdown && (
                <div className="absolute top-full left-0 mt-1 w-full bg-white border border-gray-200 rounded-md shadow-lg z-10 max-h-60 overflow-y-auto">
                  <button
                    onClick={() => {
                      onUserSelect('');
                      setShowUserDropdown(false);
                    }}
                    className="w-full px-3 py-2 text-left hover:bg-gray-50 text-sm text-gray-500"
                  >
                    All users (no filter)
                  </button>
                  {users.map(user => (
                    <button
                      key={user.id}
                      onClick={() => {
                        onUserSelect(user.id);
                        setShowUserDropdown(false);
                      }}
                      className={cn(
                        "w-full px-3 py-2 text-left hover:bg-gray-50 flex items-center justify-between",
                        user.id === selectedUserId ? "bg-blue-50 text-blue-700" : "text-gray-900"
                      )}
                    >
                      <span className="text-sm">{user.id}</span>
                      <span className="text-xs text-gray-500">{user.memoryCount} memories</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Search Button */}
          <button
            onClick={handleSearch}
            disabled={isLoading}
            className="w-full bg-purple-600 text-white py-2 px-4 rounded-md hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center transition-colors"
          >
            {isLoading ? (
              <>
                <Clock className="w-4 h-4 mr-2 animate-spin" />
                Searching Logs...
              </>
            ) : (
              <>
                <Eye className="w-4 h-4 mr-2" />
                Inspect Logs
              </>
            )}
          </button>
        </div>
      </div>

      {/* Search Results */}
      <div className="space-y-6">
        <h3 className="text-2xl font-bold text-gray-900">Log Search Results</h3>
        
        {!searchResults ? (
          <div className="bg-gradient-to-br from-gray-50 to-gray-100 rounded-2xl p-12 text-center border border-gray-200">
            <div className="w-16 h-16 bg-gradient-to-br from-purple-100 to-purple-200 rounded-full flex items-center justify-center mx-auto mb-6">
              <Eye className="w-8 h-8 text-purple-600" />
            </div>
            <p className="text-gray-600 text-lg font-medium">No log search performed yet</p>
            <p className="text-gray-500 mt-2">Use the form above to search and analyze logs</p>
          </div>
        ) : (
          <div className="space-y-6">
            {/* Summary Stats */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="text-center">
                  <div className="text-3xl font-bold text-purple-600">{searchResults.total_found}</div>
                  <div className="text-sm text-gray-600">Total Found</div>
                </div>
                <div className="text-center">
                  <div className="text-3xl font-bold text-blue-600">{searchResults.time_range_hours}h</div>
                  <div className="text-sm text-gray-600">Time Range</div>
                </div>
                <div className="text-center">
                  <div className="text-3xl font-bold text-green-600">
                    {searchResults.results.filter(r => r.log_type === 'centroids-gate').length}
                  </div>
                  <div className="text-sm text-gray-600">Centroids Gate</div>
                </div>
                <div className="text-center">
                  <div className="text-3xl font-bold text-teal-600">
                    {searchResults.results.filter(r => r.log_type === 'node-search').length}
                  </div>
                  <div className="text-sm text-gray-600">Node Search</div>
                </div>
              </div>
            </div>

            {/* Log Entries */}
            {searchResults.results.length === 0 ? (
              <div className="bg-yellow-50 rounded-xl p-6 text-center border border-yellow-200">
                <div className="text-yellow-700 text-lg font-medium">No logs found</div>
                <div className="text-yellow-600 text-sm mt-1">
                  Try adjusting your search criteria or expanding the time range
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                {searchResults.results.map((result, index) => (
                  <div
                    key={`${result.session_id}-${index}`}
                    className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden"
                  >
                    <div className="p-6">
                      {/* Header */}
                      <div className="flex items-start justify-between mb-4">
                        <div className="flex items-center space-x-3">
                          <div className={`px-3 py-1 rounded-full text-sm font-medium border flex items-center space-x-1 ${getLogTypeColor(result.log_type)}`}>
                            {getLogTypeIcon(result.log_type)}
                            <span className="capitalize">{result.log_type.replace('-', ' ')}</span>
                          </div>
                          <div className="text-sm text-gray-500">
                            {formatTimestamp(result.timestamp)}
                          </div>
                        </div>
                        <div className="text-sm font-mono text-gray-400">
                          {result.session_id.slice(0, 8)}...
                        </div>
                      </div>

                      {/* Query and User */}
                      <div className="mb-4">
                        <div className="text-lg font-medium text-gray-900 mb-1">
                          "{result.query}"
                        </div>
                        <div className="text-sm text-gray-600">
                          User: <span className="font-medium">{result.user_id}</span>
                        </div>
                      </div>

                      {/* Summary Information */}
                      <div className="bg-gray-50 rounded-lg p-4">
                        <h4 className="text-sm font-medium text-gray-700 mb-2">Summary</h4>
                        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
                          {Object.entries(result.summary).map(([key, value]) => {
                            if (value === null || value === undefined) return null;
                            return (
                              <div key={key}>
                                <span className="text-gray-600 capitalize">
                                  {key.replace(/_/g, ' ')}:
                                </span>
                                <div className="font-medium text-gray-900">
                                  {typeof value === 'boolean' ? 
                                    (value ? '✅ Yes' : '❌ No') : 
                                    typeof value === 'number' && key.includes('time') ?
                                      `${value.toFixed(1)}ms` :
                                      String(value)
                                  }
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>

                      {/* File Path */}
                      <div className="mt-3 text-xs text-gray-500 font-mono">
                        {result.file_path}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

// Entity Search Component - Search for entities and collect related memory nodes
const EntitySearchComponent: React.FC<SearchComponentProps> = ({ 
  users, 
  selectedUserId, 
  activeContainerId,
  onUserSelect, 
  showUserDropdown, 
  setShowUserDropdown, 
  isLoadingUsers 
}) => {
  const [keywords, setKeywords] = useState<string[]>(['']);
  const [minNodes, setMinNodes] = useState<number>(5);
  const [maxNodes, setMaxNodes] = useState<number>(20);
  const [entityThreshold, setEntityThreshold] = useState<number>(0.6);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [searchResult, setSearchResult] = useState<EntitySearchResponse | null>(null);

  const handleSearch = async () => {
    if (!selectedUserId) {
      alert('Please select a user');
      return;
    }
    if (!activeContainerId) {
      alert('No active container selected');
      return;
    }
    
    const validKeywords = keywords.filter(k => k.trim());
    if (validKeywords.length === 0) {
      alert('Please enter at least one keyword');
      return;
    }

    setIsLoading(true);
    
    try {
      const requestData: EntitySearchRequest = {
        keywords: validKeywords,
        user_id: selectedUserId,
        min_nodes: minNodes,
        max_nodes: maxNodes,
        entity_similarity_threshold: entityThreshold,
      };

      const result = await searchApi.entitySearch(requestData, activeContainerId);
      setSearchResult(result);
      
    } catch (error) {
      console.error('Entity search failed:', error);
      alert(`Entity search failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeywordChange = (index: number, value: string) => {
    const newKeywords = [...keywords];
    newKeywords[index] = value;
    setKeywords(newKeywords);
  };

  const addKeyword = () => {
    if (keywords.length < 2) {
      setKeywords([...keywords, '']);
    }
  };

  const removeKeyword = (index: number) => {
    const newKeywords = keywords.filter((_, i) => i !== index);
    setKeywords(newKeywords);
  };

  return (
    <div className="space-y-6">
      {/* Search Form */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="space-y-4">
          <h3 className="text-lg font-semibold text-gray-900 flex items-center">
            <Compass className="w-5 h-5 mr-2 text-purple-600" />
            Entity Search
          </h3>

          {/* Keywords Input */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Keywords (Max 2)
            </label>
            {keywords.map((keyword, index) => (
              <div key={index} className="flex space-x-2 mb-2">
                <input
                  type="text"
                  value={keyword}
                  onChange={(e) => handleKeywordChange(index, e.target.value)}
                  placeholder={`Enter keyword ${index + 1}...`}
                  className="flex-1 px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                  disabled={isLoading}
                />
                {keywords.length > 1 && (
                  <button
                    onClick={() => removeKeyword(index)}
                    disabled={isLoading}
                    className="px-3 py-2 border border-gray-300 rounded-md hover:bg-gray-50 disabled:opacity-50"
                  >
                    <XCircle className="w-4 h-4 text-red-500" />
                  </button>
                )}
              </div>
            ))}
            {keywords.length < 2 && (
              <button
                onClick={addKeyword}
                disabled={isLoading}
                className="mt-2 px-3 py-1 text-sm text-purple-600 border border-purple-300 rounded-md hover:bg-purple-50"
              >
                + Add Keyword
              </button>
            )}
          </div>

          {/* Search Parameters */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Min Nodes
              </label>
              <input
                type="number"
                value={minNodes}
                onChange={(e) => setMinNodes(Math.max(1, Math.min(50, parseInt(e.target.value) || 5)))}
                min="1"
                max="50"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-purple-500"
                disabled={isLoading}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Max Nodes
              </label>
              <input
                type="number"
                value={maxNodes}
                onChange={(e) => setMaxNodes(Math.max(1, Math.min(100, parseInt(e.target.value) || 20)))}
                min="1"
                max="100"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-purple-500"
                disabled={isLoading}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Entity Threshold
              </label>
              <input
                type="number"
                value={entityThreshold}
                onChange={(e) => setEntityThreshold(Math.max(0, Math.min(1, parseFloat(e.target.value) || 0.6)))}
                min="0"
                max="1"
                step="0.1"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-purple-500"
                disabled={isLoading}
              />
            </div>
          </div>

          {/* User Selection */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              User Selection
            </label>
            <div className="relative">
              <button
                onClick={() => setShowUserDropdown(!showUserDropdown)}
                disabled={isLoading || isLoadingUsers}
                className="w-full flex items-center justify-between px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed bg-white"
              >
                <div className="flex items-center space-x-2">
                  <User className="w-4 h-4 text-gray-400" />
                  <span className="text-sm">
                    {selectedUserId 
                      ? `${selectedUserId} (${users.find(u => u.id === selectedUserId)?.memoryCount || 0} memories)`
                      : isLoadingUsers 
                        ? 'Loading users...' 
                        : 'Select a user...'}
                  </span>
                </div>
                <ChevronDown className="w-4 h-4 text-gray-400" />
              </button>
              
              {showUserDropdown && (
                <div className="absolute top-full left-0 mt-1 w-full bg-white border border-gray-200 rounded-md shadow-lg z-10 max-h-60 overflow-y-auto">
                  {users.map(user => (
                    <button
                      key={user.id}
                      onClick={() => {
                        onUserSelect(user.id);
                        setShowUserDropdown(false);
                      }}
                      className={cn(
                        "w-full px-3 py-2 text-left hover:bg-gray-50 flex items-center justify-between",
                        selectedUserId === user.id && "bg-purple-50 border-l-2 border-purple-500"
                      )}
                    >
                      <div className="flex items-center space-x-2">
                        <User className="w-4 h-4 text-gray-400" />
                        <span className="text-sm">{user.id}</span>
                      </div>
                      <span className="text-xs text-gray-500">{user.memoryCount} memories</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Search Button */}
          <button
            onClick={handleSearch}
            disabled={isLoading || !selectedUserId}
            className="w-full flex items-center justify-center space-x-2 px-4 py-2 bg-purple-600 text-white rounded-md hover:bg-purple-700 focus:outline-none focus:ring-2 focus:ring-purple-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isLoading ? (
              <>
                <RefreshCw className="w-5 h-5 animate-spin" />
                <span>Searching...</span>
              </>
            ) : (
              <>
                <Search className="w-5 h-5" />
                <span>Start Entity Search</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Search Results */}
      {searchResult && (
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
          <h4 className="text-lg font-semibold text-gray-900 mb-4">Search Results</h4>
          
          {/* Matched Entities */}
          {searchResult.matched_entities && searchResult.matched_entities.length > 0 && (
            <div className="mb-6">
              <h5 className="text-sm font-medium text-gray-700 mb-2">Matched Entities</h5>
              <div className="space-y-2">
                {searchResult.matched_entities.map((entity, index) => (
                  <div key={index} className="flex items-center justify-between p-3 bg-purple-50 rounded-md">
                    <div>
                      <span className="font-medium text-purple-900">{entity.entity}</span>
                      <span className="ml-2 text-sm text-purple-700">({entity.type})</span>
                      {entity.keyword && (
                        <span className="ml-2 text-xs text-purple-600">Keyword: {entity.keyword}</span>
                      )}
                    </div>
                    <div className="text-sm text-purple-600">
                      Similarity: {typeof entity.similarity === 'number' 
                        ? `${(entity.similarity * 100).toFixed(1)}%`
                        : entity.similarity || 'N/A'}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
          
          {/* Collected Nodes */}
          <div>
            <h5 className="text-sm font-medium text-gray-700 mb-2">
              Collected Nodes ({searchResult.total_nodes})
            </h5>
            <div className="max-h-96 overflow-y-auto space-y-2">
              {searchResult.nodes && searchResult.nodes.map((node, index) => {
                // Handle both string nodes and object nodes
                const nodeContent = typeof node === 'string' ? node : (node.label || node.content || 'No content');
                const isObject = typeof node === 'object' && node !== null;
                
                return (
                  <div key={index} className="p-3 border border-gray-200 rounded-md hover:bg-gray-50">
                    <p className="text-sm text-gray-900">{nodeContent}</p>
                    {isObject && (
                      <div className="mt-1 flex flex-wrap gap-2">
                        {node.schema && (
                          <span className="text-xs px-2 py-1 bg-blue-100 text-blue-700 rounded">
                            Schema: {node.schema}
                          </span>
                        )}
                        {node.topic && (
                          <span className="text-xs px-2 py-1 bg-green-100 text-green-700 rounded">
                            Topic: {node.topic}
                          </span>
                        )}
                        {node.node_type && (
                          <span className="text-xs px-2 py-1 bg-gray-100 text-gray-700 rounded">
                            Type: {node.node_type}
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// Agent Query Component - Query the agent collection
const AgentQueryComponent: React.FC<SearchComponentProps> = ({ 
  users, 
  selectedUserId, 
  activeContainerId,
  onUserSelect, 
  showUserDropdown, 
  setShowUserDropdown, 
  isLoadingUsers 
}) => {
  const [query, setQuery] = useState<string>('');
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [searchResult, setSearchResult] = useState<AgentQueryResponse | null>(null);

  const handleSearch = async () => {
    if (!query.trim()) {
      alert('Please enter a query');
      return;
    }
    if (!selectedUserId) {
      alert('Please select a user');
      return;
    }
    if (!activeContainerId) {
      alert('No active container selected');
      return;
    }

    setIsLoading(true);
    
    try {
      const requestData: AgentQueryRequest = {
        query: query.trim(),
        user_id: selectedUserId,
      };

      const result = await searchApi.agentQuery(requestData);
      // Extract actual query response from broker wrapper
      const queryResponse = (result as any).data || result;
      setSearchResult(queryResponse);
      
    } catch (error) {
      console.error('Agent query failed:', error);
      alert(`Agent query failed: ${error instanceof Error ? error.message : 'Unknown error'}`);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Search Form */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="space-y-4">
          <h3 className="text-lg font-semibold text-gray-900 flex items-center">
            <Star className="w-5 h-5 mr-2 text-yellow-600" />
            Agent Query
          </h3>
          <p className="text-sm text-gray-600">
            Query the agent collection to find relevant questions and explanations (threshold: 0.85, limit: 2)
          </p>

          {/* Query Input */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Search Query
            </label>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Enter your query (e.g., 什么是家庭成员)..."
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-yellow-500 focus:border-transparent"
              disabled={isLoading}
            />
          </div>

          {/* User Selection */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              User Selection
            </label>
            <div className="relative">
              <button
                onClick={() => setShowUserDropdown(!showUserDropdown)}
                disabled={isLoading || isLoadingUsers}
                className="w-full flex items-center justify-between px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-yellow-500 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed bg-white"
              >
                <div className="flex items-center space-x-2">
                  <User className="w-4 h-4 text-gray-400" />
                  <span className="text-sm">
                    {selectedUserId 
                      ? `${selectedUserId} (${users.find(u => u.id === selectedUserId)?.memoryCount || 0} memories)`
                      : isLoadingUsers 
                        ? 'Loading users...' 
                        : 'Select a user...'}
                  </span>
                </div>
                <ChevronDown className="w-4 h-4 text-gray-400" />
              </button>
              
              {showUserDropdown && (
                <div className="absolute top-full left-0 mt-1 w-full bg-white border border-gray-200 rounded-md shadow-lg z-10 max-h-60 overflow-y-auto">
                  {users.map(user => (
                    <button
                      key={user.id}
                      onClick={() => {
                        onUserSelect(user.id);
                        setShowUserDropdown(false);
                      }}
                      className={cn(
                        "w-full px-3 py-2 text-left hover:bg-gray-50 flex items-center justify-between",
                        selectedUserId === user.id && "bg-yellow-50 border-l-2 border-yellow-500"
                      )}
                    >
                      <div className="flex items-center space-x-2">
                        <User className="w-4 h-4 text-gray-400" />
                        <span className="text-sm">{user.id}</span>
                      </div>
                      <span className="text-xs text-gray-500">{user.memoryCount} memories</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Search Button */}
          <button
            onClick={handleSearch}
            disabled={isLoading || !selectedUserId || !query.trim()}
            className="w-full flex items-center justify-center space-x-2 px-4 py-2 bg-yellow-600 text-white rounded-md hover:bg-yellow-700 focus:outline-none focus:ring-2 focus:ring-yellow-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isLoading ? (
              <>
                <RefreshCw className="w-5 h-5 animate-spin" />
                <span>Querying...</span>
              </>
            ) : (
              <>
                <Search className="w-5 h-5" />
                <span>Start Agent Query</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Search Results */}
      {searchResult && (
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
          <h4 className="text-lg font-semibold text-gray-900 mb-4">
            Query Results ({searchResult.count})
          </h4>
          
          {searchResult.results && searchResult.results.length > 0 ? (
            <div className="space-y-4">
              {searchResult.results.map((result, index) => (
                <div key={index} className="p-4 border border-gray-200 rounded-lg hover:bg-gray-50">
                  {/* Score Badge */}
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-sm font-medium text-gray-700">Result #{index + 1}</span>
                    <span className="px-3 py-1 bg-yellow-100 text-yellow-800 rounded-full text-sm font-medium">
                      Score: {(result.score * 100).toFixed(1)}%
                    </span>
                  </div>
                  
                  {/* Question */}
                  <div className="mb-3">
                    <h5 className="text-sm font-semibold text-gray-700 mb-1">Question:</h5>
                    <p className="text-gray-900">{result.question}</p>
                  </div>
                  
                  {/* Explanation */}
                  <div className="mb-3">
                    <h5 className="text-sm font-semibold text-gray-700 mb-1">Explanation:</h5>
                    <p className="text-gray-700 whitespace-pre-wrap">{result.explanation}</p>
                  </div>
                  
                  {/* Metadata */}
                  <div className="flex flex-wrap gap-2 mt-3">
                    <span className="text-xs px-2 py-1 bg-gray-100 text-gray-700 rounded">
                      ID: {result.node_id}
                    </span>
                    {result.node_type && (
                      <span className="text-xs px-2 py-1 bg-blue-100 text-blue-700 rounded">
                        Type: {result.node_type}
                      </span>
                    )}
                    {result.metadata.name && (
                      <span className="text-xs px-2 py-1 bg-green-100 text-green-700 rounded">
                        Name: {result.metadata.name}
                      </span>
                    )}
                    {result.metadata.level && (
                      <span className="text-xs px-2 py-1 bg-purple-100 text-purple-700 rounded">
                        Level: {result.metadata.level}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-gray-500">
              <AlertCircle className="w-12 h-12 mx-auto mb-3 text-gray-400" />
              <p>No results found above threshold (0.85)</p>
              <p className="text-sm mt-1">{searchResult.message}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

// Hot Reload Memory wrapper component
const HotReloadMemoryWrapper: React.FC<SearchComponentProps> = ({ 
  users, 
  selectedUserId, 
  activeContainerId,
  onUserSelect, 
  showUserDropdown, 
  setShowUserDropdown, 
  isLoadingUsers 
}) => {
  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
      <div className="space-y-6">
        {/* Header */}
        <div>
          <h3 className="text-lg font-semibold text-gray-900 flex items-center space-x-2">
            <Zap className="w-5 h-5 text-yellow-600" />
            <span>Hot Reload Memory</span>
          </h3>
          <p className="mt-1 text-sm text-gray-500">
            View and manage hot reload memory for quick context retrieval
          </p>
        </div>

        {/* User Selection */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            User Selection
          </label>
          <div className="relative">
            <button
              onClick={() => setShowUserDropdown(!showUserDropdown)}
              disabled={isLoadingUsers}
              className="w-full flex items-center justify-between px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-yellow-500 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed bg-white"
            >
              <div className="flex items-center space-x-2">
                <User className="w-4 h-4 text-gray-400" />
                {selectedUserId ? (
                  <span className="text-sm">{users.find(u => u.id === selectedUserId)?.name || selectedUserId}</span>
                ) : (
                  <span className="text-sm text-gray-500">Select a user...</span>
                )}
              </div>
              <ChevronDown className="w-4 h-4 text-gray-400" />
            </button>
            
            {showUserDropdown && (
              <div className="absolute z-10 mt-1 w-full bg-white border border-gray-300 rounded-md shadow-lg max-h-60 overflow-y-auto">
                {users.map((user) => (
                  <button
                    key={user.id}
                    onClick={() => {
                      onUserSelect(user.id);
                      setShowUserDropdown(false);
                    }}
                    className={cn(
                      "w-full text-left px-3 py-2 hover:bg-gray-100 flex items-center justify-between",
                      selectedUserId === user.id && "bg-blue-50"
                    )}
                  >
                    <div className="flex items-center space-x-2">
                      <User className="w-4 h-4 text-gray-400" />
                      <span className="text-sm">{user.name}</span>
                    </div>
                    {user.memoryCount > 0 && (
                      <span className="text-xs text-gray-500">
                        {user.memoryCount} memories
                      </span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Hot Reload Card */}
        {selectedUserId ? (
          <HotReloadCard userId={selectedUserId} activeContainerId={activeContainerId} />
        ) : (
          <div className="text-center py-8 text-gray-500">
            Please select a user to view hot reload memory
          </div>
        )}
      </div>
    </div>
  );
};

// User Profile Component
const UserProfile: React.FC<SearchComponentProps> = ({ 
  users, 
  selectedUserId, 
  activeContainerId,
  onUserSelect, 
  showUserDropdown, 
  setShowUserDropdown, 
  isLoadingUsers 
}) => {
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [isRetrieving, setIsRetrieving] = useState<boolean>(false);
  const [profileData, setProfileData] = useState<ProfileResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleGenerateProfile = async () => {
    if (!selectedUserId) {
      setError('Please select a user');
      return;
    }

    setIsGenerating(true);
    setError(null);
    
    try {
      const result = await profileApi.generateProfile(selectedUserId);
      setProfileData(result);
    } catch (error) {
      console.error('Failed to generate profile:', error);
      setError(error instanceof Error ? error.message : 'Failed to generate profile');
    } finally {
      setIsGenerating(false);
    }
  };

  const handleRetrieveProfile = async () => {
    if (!selectedUserId) {
      setError('Please select a user');
      return;
    }

    setIsRetrieving(true);
    setError(null);
    
    try {
      const result = await profileApi.retrieveProfile(selectedUserId);
      setProfileData(result);
    } catch (error) {
      console.error('Failed to retrieve profile:', error);
      setError(error instanceof Error ? error.message : 'Failed to retrieve profile');
    } finally {
      setIsRetrieving(false);
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
      <div className="space-y-6">
        {/* Header */}
        <div>
          <h3 className="text-lg font-semibold text-gray-900 flex items-center space-x-2">
            <UserCircle className="w-5 h-5 text-gray-600" />
            <span>User Profile Analysis</span>
          </h3>
          <p className="mt-1 text-sm text-gray-500">
            Generate or retrieve comprehensive user profiles based on memory nodes
          </p>
        </div>

        {/* User Selection */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            User Selection
          </label>
          <div className="relative">
            <button
              onClick={() => setShowUserDropdown(!showUserDropdown)}
              disabled={isLoadingUsers || isGenerating || isRetrieving}
              className="w-full flex items-center justify-between px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:opacity-50 disabled:cursor-not-allowed bg-white"
            >
              <div className="flex items-center space-x-2">
                <User className="w-4 h-4 text-gray-400" />
                {selectedUserId ? (
                  <span className="text-sm">{users.find(u => u.id === selectedUserId)?.name || selectedUserId}</span>
                ) : (
                  <span className="text-sm text-gray-500">Select a user...</span>
                )}
              </div>
              <ChevronDown className="w-4 h-4 text-gray-400" />
            </button>
            
            {showUserDropdown && (
              <div className="absolute z-10 mt-1 w-full bg-white border border-gray-300 rounded-md shadow-lg max-h-60 overflow-y-auto">
                {users.map((user) => (
                  <button
                    key={user.id}
                    onClick={() => onUserSelect(user.id)}
                    className="w-full text-left px-3 py-2 hover:bg-gray-50 flex items-center justify-between group"
                  >
                    <div>
                      <div className="text-sm font-medium text-gray-900">{user.name}</div>
                      <div className="text-xs text-gray-500">{user.email}</div>
                    </div>
                    <div className="text-xs text-gray-400">
                      {user.memoryCount} memories
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex space-x-4">
          <button
            onClick={handleGenerateProfile}
            disabled={isGenerating || isRetrieving || !selectedUserId}
            className={cn(
              "flex-1 flex items-center justify-center space-x-2 px-4 py-2 rounded-md font-medium transition-colors",
              isGenerating || isRetrieving || !selectedUserId
                ? "bg-gray-100 text-gray-400 cursor-not-allowed"
                : "bg-blue-600 text-white hover:bg-blue-700"
            )}
          >
            {isGenerating ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Generating...</span>
              </>
            ) : (
              <>
                <Zap className="w-4 h-4" />
                <span>Generate New</span>
              </>
            )}
          </button>
          
          <button
            onClick={handleRetrieveProfile}
            disabled={isGenerating || isRetrieving || !selectedUserId}
            className={cn(
              "flex-1 flex items-center justify-center space-x-2 px-4 py-2 rounded-md font-medium transition-colors",
              isGenerating || isRetrieving || !selectedUserId
                ? "bg-gray-100 text-gray-400 cursor-not-allowed"
                : "bg-green-600 text-white hover:bg-green-700"
            )}
          >
            {isRetrieving ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Retrieving...</span>
              </>
            ) : (
              <>
                <Database className="w-4 h-4" />
                <span>Retrieve</span>
              </>
            )}
          </button>
        </div>

        {/* Error Display */}
        {error && (
          <div className="flex items-center space-x-2 p-3 bg-red-50 rounded-md">
            <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0" />
            <span className="text-sm text-red-700">{error}</span>
          </div>
        )}

        {/* Profile Results */}
        {profileData && (
          <div className="space-y-4">
            {/* Status */}
            <div className="flex items-center justify-between p-3 bg-gray-50 rounded-md">
              <div className="flex items-center space-x-2">
                {profileData.success ? (
                  <CheckCircle className="w-5 h-5 text-green-600" />
                ) : (
                  <XCircle className="w-5 h-5 text-red-600" />
                )}
                <span className="text-sm font-medium text-gray-700">
                  {profileData.message}
                </span>
              </div>
              {profileData.generated_at && (
                <span className="text-xs text-gray-500">
                  Generated: {new Date(profileData.generated_at).toLocaleString()}
                </span>
              )}
            </div>

            {/* Profile Data */}
            {profileData.profile && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Identity */}
                <div className="p-4 bg-blue-50 rounded-lg border border-blue-200">
                  <h4 className="text-sm font-semibold text-blue-900 mb-2 flex items-center space-x-2">
                    <User className="w-4 h-4" />
                    <span>身份特征 (Identity)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.identity}</p>
                </div>

                {/* Education */}
                <div className="p-4 bg-purple-50 rounded-lg border border-purple-200">
                  <h4 className="text-sm font-semibold text-purple-900 mb-2 flex items-center space-x-2">
                    <FileText className="w-4 h-4" />
                    <span>教育背景 (Education)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.education}</p>
                </div>

                {/* Work & Skills */}
                <div className="p-4 bg-green-50 rounded-lg border border-green-200">
                  <h4 className="text-sm font-semibold text-green-900 mb-2 flex items-center space-x-2">
                    <Zap className="w-4 h-4" />
                    <span>职业技能 (Work & Skills)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.work_and_skill}</p>
                </div>

                {/* Location */}
                <div className="p-4 bg-yellow-50 rounded-lg border border-yellow-200">
                  <h4 className="text-sm font-semibold text-yellow-900 mb-2 flex items-center space-x-2">
                    <Target className="w-4 h-4" />
                    <span>地理背景 (Location)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.location}</p>
                </div>

                {/* Relationships */}
                <div className="p-4 bg-pink-50 rounded-lg border border-pink-200">
                  <h4 className="text-sm font-semibold text-pink-900 mb-2 flex items-center space-x-2">
                    <Users className="w-4 h-4" />
                    <span>社会关系 (Relationships)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.relationship}</p>
                </div>

                {/* Interests */}
                <div className="p-4 bg-indigo-50 rounded-lg border border-indigo-200">
                  <h4 className="text-sm font-semibold text-indigo-900 mb-2 flex items-center space-x-2">
                    <BarChart className="w-4 h-4" />
                    <span>兴趣偏好 (Interests)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.interest}</p>
                </div>

                {/* Lifestyle */}
                <div className="p-4 bg-orange-50 rounded-lg border border-orange-200">
                  <h4 className="text-sm font-semibold text-orange-900 mb-2 flex items-center space-x-2">
                    <Home className="w-4 h-4" />
                    <span>生活方式 (Lifestyle)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.lifestyle}</p>
                </div>

                {/* Health */}
                <div className="p-4 bg-red-50 rounded-lg border border-red-200">
                  <h4 className="text-sm font-semibold text-red-900 mb-2 flex items-center space-x-2">
                    <Heart className="w-4 h-4" />
                    <span>健康状态 (Health)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.health}</p>
                </div>

                {/* Finance */}
                <div className="p-4 bg-emerald-50 rounded-lg border border-emerald-200">
                  <h4 className="text-sm font-semibold text-emerald-900 mb-2 flex items-center space-x-2">
                    <DollarSign className="w-4 h-4" />
                    <span>财务状况 (Finance)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.finance}</p>
                </div>

                {/* Digital Behavior */}
                <div className="p-4 bg-cyan-50 rounded-lg border border-cyan-200">
                  <h4 className="text-sm font-semibold text-cyan-900 mb-2 flex items-center space-x-2">
                    <Smartphone className="w-4 h-4" />
                    <span>数字行为 (Digital Behavior)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.digital_behavior}</p>
                </div>

                {/* Values & Beliefs */}
                <div className="p-4 bg-violet-50 rounded-lg border border-violet-200">
                  <h4 className="text-sm font-semibold text-violet-900 mb-2 flex items-center space-x-2">
                    <Compass className="w-4 h-4" />
                    <span>价值观与信念 (Values & Beliefs)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.values_beliefs}</p>
                </div>

                {/* Aspirations */}
                <div className="p-4 bg-teal-50 rounded-lg border border-teal-200">
                  <h4 className="text-sm font-semibold text-teal-900 mb-2 flex items-center space-x-2">
                    <Star className="w-4 h-4" />
                    <span>人生目标与规划 (Aspirations)</span>
                  </h4>
                  <p className="text-sm text-gray-700">{profileData.profile.aspirations}</p>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

// Search method configuration
interface SearchMethod {
  id: string;
  name: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
  component: React.ComponentType<SearchComponentProps>;
}

// Available search methods
const searchMethods: SearchMethod[] = [
  {
    id: 'centroids-gate',
    name: 'Centroids Gate',
    description: 'Fast pre-filtering mechanism to quickly detect relevant content in database',
    icon: Target,
    component: CentroidsGateSearch,
  },
  {
    id: 'node-search',
    name: 'Node Search',
    description: 'Direct search through memory nodes and content',
    icon: Database,
    component: NodeSearch,
  },
  {
    id: 'entity-search',
    name: 'Entity Search',
    description: 'Search for entities and collect related memory nodes through spreading algorithm',
    icon: Compass,
    component: EntitySearchComponent,
  },
  {
    id: 'agent-query',
    name: 'Agent Query',
    description: 'Query the agent collection to find relevant questions and explanations',
    icon: Star,
    component: AgentQueryComponent,
  },
  {
    id: 'log-inspect',
    name: 'Log Inspect',
    description: 'Inspect and analyze search and memory processing logs',
    icon: Eye,
    component: LogInspect,
  },
  {
    id: 'hot-reload',
    name: 'Hot Reload Memory',
    description: 'View and manage hot reload memory generation with keyword visualization',
    icon: Zap,
    component: HotReloadMemoryWrapper,
  },
  {
    id: 'user-profile',
    name: 'User Profile',
    description: 'Generate and retrieve comprehensive user profiles from memory nodes',
    icon: UserCircle,
    component: UserProfile,
  },
];

const SearchTest: React.FC = () => {
  const [selectedMethod, setSelectedMethod] = useState<string>('centroids-gate');
  const [users, setUsers] = useState<UserInfo[]>([]);
  const [selectedUserId, setSelectedUserId] = useState<string | null>(null);
  const [showUserDropdown, setShowUserDropdown] = useState(false);
  const [isLoadingUsers, setIsLoadingUsers] = useState(false);
  
  // Container store for API access and user management
  const { activeContainerId, users: storeUsers, loadContainerUsers, getFilteredUsers } = useContainerStore();

  // Load users on component mount and when container changes
  useEffect(() => {
    loadUsers();
  }, [activeContainerId]);

  const loadUsers = async () => {
    setIsLoadingUsers(true);
    
    if (!activeContainerId) {
      console.log('No active container connected');
      setIsLoadingUsers(false);
      return;
    }

    try {
      // Load users using containerStore's functionality
      await loadContainerUsers(activeContainerId);
      
      // Get users without _agent suffix
      const userIds = getFilteredUsers('non-agent');
      
      // Convert to UserInfo format
      const userList: UserInfo[] = userIds.map((userId: string) => ({
        id: userId,
        name: userId,
        email: `${userId}@memory.local`,
        memoryCount: 0,
        lastActivity: new Date().toISOString()
      }));

      // If no users found, create a fallback user list
      if (userList.length === 0) {
        console.log('No users found in container, creating fallback user');
        userList.push({
          id: 'default_user',
          name: 'Default User',
          email: 'default@memory.local',
          memoryCount: 0,
          lastActivity: new Date().toISOString()
        });
      }
      
      setUsers(userList);
      // Automatically select the first user
      if (userList.length > 0 && !selectedUserId) {
        setSelectedUserId(userList[0].id);
      }
      
      console.log(`Loaded ${userList.length} users from container`);
      
    } catch (error) {
      console.error('Failed to load users:', error);
      // Create a fallback user on error
      const fallbackUsers: UserInfo[] = [{
        id: 'default_user',
        name: 'Default User', 
        email: 'default@memory.local',
        memoryCount: 0,
        lastActivity: new Date().toISOString()
      }];
      setUsers(fallbackUsers);
      if (!selectedUserId) {
        setSelectedUserId('default_user');
      }
    } finally {
      setIsLoadingUsers(false);
    }
  };

  const handleUserSelect = (userId: string) => {
    setSelectedUserId(userId);
    setShowUserDropdown(false);
  };

  const selectedMethodConfig = searchMethods.find(m => m.id === selectedMethod);
  const SelectedComponent = selectedMethodConfig?.component;

  return (
    <PageLayout>
      <PageHeader
        title="Search Test"
        subtitle="Test various search methods to explore memory data"
        icon={Search}
        iconGradient="from-pink-500 to-violet-600"
        containerId={activeContainerId}
        dataCount={isLoadingUsers ? 'Loading...' : `${users.length} users`}
        actions={
          <button
            onClick={loadUsers}
            disabled={isLoadingUsers}
            className="flex items-center space-x-2 px-3 py-2 bg-gray-100 hover:bg-gray-200 rounded-md transition-colors disabled:opacity-50"
          >
            <RefreshCw className={cn("w-4 h-4", isLoadingUsers && "animate-spin")} />
            <span className="text-sm">Refresh Users</span>
          </button>
        }
      />

      <PageSection>
      </PageSection>

      <PageSection>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
          {searchMethods.map((method) => {
            const Icon = method.icon;
            const isSelected = selectedMethod === method.id;

            return (
              <button
                  key={method.id}
                  onClick={() => setSelectedMethod(method.id)}
                  className={cn(
                    "p-4 rounded-lg border transition-all duration-200 text-left",
                    isSelected
                      ? "border-blue-500 bg-blue-50 shadow-md"
                      : "border-gray-200 bg-white hover:border-gray-300 hover:shadow-sm"
                  )}
                >
                  <div className="flex items-center space-x-3 mb-2">
                    <Icon className={cn(
                      "w-5 h-5",
                      isSelected ? "text-blue-600" : "text-gray-400"
                    )} />
                    <h4 className={cn(
                      "font-medium",
                      isSelected ? "text-blue-900" : "text-gray-900"
                    )}>
                      {method.name}
                    </h4>
                  </div>
                  <p className={cn(
                    "text-sm",
                    isSelected ? "text-blue-700" : "text-gray-500"
                  )}>
                    {method.description}
                  </p>
                </button>
              );
            })}
        </div>
      </PageSection>

      {/* Selected Search Method Component */}
      {SelectedComponent && (
        <PageSection>
          <SelectedComponent
            users={users}
            selectedUserId={selectedUserId}
            activeContainerId={activeContainerId}
            onUserSelect={handleUserSelect}
            showUserDropdown={showUserDropdown}
            setShowUserDropdown={setShowUserDropdown}
            isLoadingUsers={isLoadingUsers}
          />
        </PageSection>
      )}
    </PageLayout>
  );
};

export default SearchTest; 