import React, { useState, useEffect } from 'react';
import { 
  Database, 
  BarChart3, 
  Settings,
  TrendingUp,
  FileText,
  Zap,
  Layers,
  ChevronRight,
  Download,
  Eye,
  RefreshCw,
  Users,
  Hash,
  CheckCircle,
  XCircle,
  AlertTriangle,
  Trash2,
  ChevronDown
} from 'lucide-react';
import { cn, formatTimeAgo } from '../utils/helpers';
import { UserStatisticsCard } from './UserStatisticsCard';
import { useContainerStore } from '../stores/containerStore';
import { containerApi } from '../services/api';
import type { 
  DatabaseInfo, 
  DatabaseExtractionState, 
  DatabaseClearResponse,
  DatabaseExtractionResponse
} from '../types';

interface DatabaseDetailSectionProps {
  selectedDatabase: 'conversation' | 'qdrant' | 'mongodb';
  databases: {
    conversation: DatabaseInfo;
    qdrant: DatabaseInfo;
    mongodb?: DatabaseInfo;
  };
  extractionStates: Record<string, DatabaseExtractionState>;
  clearStates: Record<string, {
    isClearing: boolean;
    error: string | null;
    lastResult: DatabaseClearResponse | null;
  }>;
  onExtractData: (type: string, options?: any) => Promise<DatabaseExtractionResponse | null>;
  onViewData: (data: DatabaseExtractionResponse) => void;
  onClearData: (type: string, info: DatabaseInfo) => void;
}

interface User {
  id: string;
  name: string;
}

const ConversationDetailSection: React.FC<{
  database: DatabaseInfo;
  extractionState: DatabaseExtractionState;
  clearState: {
    isClearing: boolean;
    error: string | null;
    lastResult: DatabaseClearResponse | null;
  };
  onExtractData: (type: string, options?: { limit?: number; user_id?: string; table?: string }) => Promise<DatabaseExtractionResponse | null>;
  onViewData: (data: DatabaseExtractionResponse) => void;
  onClearData: (type: string, info: DatabaseInfo) => void;
}> = ({ database, extractionState, clearState, onExtractData, onViewData, onClearData }) => {
  const [users, setUsers] = useState<string[]>([]);
  const [selectedUser, setSelectedUser] = useState<string>('');
  const [limit, setLimit] = useState<number>(100);
  const [loadingUsers, setLoadingUsers] = useState<boolean>(false);
  const [usersError, setUsersError] = useState<string | null>(null);
  const [showUserDropdown, setShowUserDropdown] = useState<boolean>(false);
  
  const { activeContainerId } = useContainerStore();

  // Fetch users when component mounts
  useEffect(() => {
    fetchUsers();
  }, []);

  const fetchUsers = async () => {
    if (!activeContainerId) return;
    
    setLoadingUsers(true);
    setUsersError(null);
    
    try {
      const data = await containerApi.call(activeContainerId, '/database/users');
      setUsers(data.users || []);
    } catch (err) {
      setUsersError(err instanceof Error ? err.message : 'Failed to fetch users');
    } finally {
      setLoadingUsers(false);
    }
  };

  const handleExtractAndView = async () => {
    const options = { 
      limit: limit,
      ...(selectedUser && { user_id: selectedUser })
    };
    
    // Extract data
    const data = await onExtractData('conversation', options);
    if (data) {
      onViewData(data);
    }
  };

  // Auto-view data when extraction completes (only when extraction just finished)
  useEffect(() => {
    // This effect is being removed to prevent the off-canvas from automatically reopening.
    // The viewing logic is now handled directly in handleExtractAndView.
  }, []);

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'available':
        return 'text-green-600 bg-green-50';
      case 'unavailable':
        return 'text-red-600 bg-red-50';
      default:
        return 'text-gray-600 bg-gray-50';
    }
  };

  return (
    <div className="space-y-6">
      {/* Main Database Card */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200">
        {/* Header */}
        <div className="bg-gradient-to-r from-green-500 to-green-600 p-6 text-white rounded-t-xl">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <div className="w-12 h-12 bg-white bg-opacity-20 rounded-lg flex items-center justify-center">
                <Database className="w-6 h-6 text-white" />
              </div>
              <div>
                <h3 className="text-xl font-bold text-white">Conversation Database</h3>
                <p className="text-green-100">{database.description}</p>
              </div>
            </div>
            <div className="flex items-center space-x-2">
              {database.status === 'available' ? (
                <CheckCircle className="w-5 h-5 text-white" />
              ) : (
                <XCircle className="w-5 h-5 text-white" />
              )}
              <span className="text-sm font-medium text-white">
                {database.status === 'available' ? 'Online' : 'Offline'}
              </span>
            </div>
          </div>
        </div>

        {/* Statistics */}
        <div className="p-6 border-b border-gray-100">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="flex items-center space-x-4">
              <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center">
                <Hash className="w-5 h-5 text-blue-600" />
              </div>
              <div>
                <p className="text-2xl font-bold text-gray-900">{database.total_records?.toLocaleString() || 0}</p>
                <p className="text-sm text-gray-500">Total Records</p>
              </div>
            </div>
            <div className="flex items-center space-x-4">
              <div className="w-10 h-10 bg-purple-100 rounded-lg flex items-center justify-center">
                <Users className="w-5 h-5 text-purple-600" />
              </div>
              <div>
                <p className="text-2xl font-bold text-gray-900">{database.distinct_users?.toLocaleString() || 0}</p>
                <p className="text-sm text-gray-500">Distinct Users</p>
              </div>
            </div>
            <div className="flex items-center space-x-4">
              <div className={cn(
                "w-10 h-10 rounded-lg flex items-center justify-center",
                getStatusColor(database.status)
              )}>
                <Database className="w-5 h-5" />
              </div>
              <div>
                <p className="text-2xl font-bold text-gray-900">{database.type || 'PostgreSQL'}</p>
                <p className="text-sm text-gray-500">Database Type</p>
              </div>
            </div>
          </div>
        </div>

        {/* Extract Data Section */}
        <div className="p-6 space-y-4 overflow-visible">
          <div className="flex items-center space-x-3 mb-4">
            <div className="w-8 h-8 bg-green-100 rounded-lg flex items-center justify-center">
              <Download className="w-4 h-4 text-green-600" />
            </div>
            <h4 className="text-lg font-semibold text-gray-900">Extract Data</h4>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 overflow-visible">
            {/* User Selection */}
            <div className="relative">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Select User (Optional)
              </label>
              <div>
                <button
                  onClick={() => setShowUserDropdown(!showUserDropdown)}
                  disabled={loadingUsers}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-left bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500 disabled:opacity-50"
                >
                  <div className="flex items-center justify-between">
                    <span className={cn(
                      "text-sm",
                      selectedUser ? "text-gray-900" : "text-gray-500"
                    )}>
                      {loadingUsers ? 'Loading...' : selectedUser || 'All Users'}
                    </span>
                    <ChevronDown className="w-4 h-4 text-gray-400" />
                  </div>
                </button>
                
                {showUserDropdown && (
                  <div 
                    className="absolute top-full left-0 right-auto z-[100] mt-1 bg-white border border-gray-200 rounded-lg shadow-lg max-h-48 overflow-y-auto"
                    style={{ minWidth: '200px' }}
                  >
                    <button
                      onClick={() => {
                        setSelectedUser('');
                        setShowUserDropdown(false);
                      }}
                      className="w-full px-3 py-2 text-left hover:bg-gray-50 text-sm text-gray-700 whitespace-nowrap"
                    >
                      All Users
                    </button>
                    {users.map((user) => (
                      <button
                        key={user}
                        onClick={() => {
                          setSelectedUser(user);
                          setShowUserDropdown(false);
                        }}
                        className="w-full px-3 py-2 text-left hover:bg-gray-50 text-sm text-gray-700 whitespace-nowrap"
                      >
                        {user}
                      </button>
                    ))}
                  </div>
                )}
              </div>
              {usersError && (
                <p className="mt-1 text-xs text-red-600">{usersError}</p>
              )}
            </div>

            {/* Limit Input */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Limit
              </label>
              <input
                type="number"
                value={limit}
                onChange={(e) => setLimit(parseInt(e.target.value) || 100)}
                min="1"
                max="10000"
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500"
                placeholder="100"
              />
            </div>

            {/* Extract Button */}
            <div className="flex items-end">
              <button
                onClick={handleExtractAndView}
                disabled={extractionState.isExtracting || database.status !== 'available'}
                className={cn(
                  "w-full flex items-center justify-center space-x-2 px-4 py-2 rounded-lg font-medium transition-colors",
                  extractionState.isExtracting || database.status !== 'available'
                    ? "bg-gray-100 text-gray-400 cursor-not-allowed"
                    : "bg-green-600 text-white hover:bg-green-700"
                )}
              >
                {extractionState.isExtracting ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>Extracting...</span>
                  </>
                ) : (
                  <>
                    <Eye className="w-4 h-4" />
                    <span>Extract & View</span>
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Last Extraction Info */}
          {extractionState.lastExtracted && (
            <div className="text-sm text-gray-500 mt-4">
              Last extracted: {formatTimeAgo(extractionState.lastExtracted)}
            </div>
          )}

          {/* Error Display */}
          {extractionState.error && (
            <div className="mt-4 bg-red-50 border border-red-200 rounded-lg p-3">
              <div className="flex items-center space-x-2">
                <AlertTriangle className="w-4 h-4 text-red-600" />
                <span className="text-sm font-medium text-red-800">Extraction Error</span>
              </div>
              <p className="text-sm text-red-700 mt-1">{extractionState.error}</p>
            </div>
          )}
        </div>

        {/* Clear Data Section */}
        <div className="p-6 border-t border-gray-100">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="w-8 h-8 bg-red-100 rounded-lg flex items-center justify-center">
                <Trash2 className="w-4 h-4 text-red-600" />
              </div>
              <div>
                <h4 className="text-lg font-semibold text-gray-900">Clear Database</h4>
                <p className="text-sm text-gray-500">Permanently delete all conversation data</p>
              </div>
            </div>
            <button
              onClick={() => onClearData('conversation', database)}
              disabled={clearState.isClearing || database.status !== 'available'}
              className={cn(
                "flex items-center space-x-2 px-4 py-2 rounded-lg font-medium transition-colors",
                clearState.isClearing || database.status !== 'available'
                  ? "bg-gray-100 text-gray-400 cursor-not-allowed"
                  : "bg-red-600 text-white hover:bg-red-700"
              )}
            >
              {clearState.isClearing ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  <span>Clearing...</span>
                </>
              ) : (
                <>
                  <Trash2 className="w-4 h-4" />
                  <span>Clear Data</span>
                </>
              )}
            </button>
          </div>

          {/* Clear Results */}
          {clearState.lastResult && (
            <div className={cn(
              "mt-4 rounded-lg p-3 border",
              clearState.lastResult.status === 'cleared'
                ? "bg-green-50 border-green-200"
                : "bg-red-50 border-red-200"
            )}>
              <div className="flex items-center space-x-2">
                {clearState.lastResult.status === 'cleared' ? (
                  <CheckCircle className="w-4 h-4 text-green-600" />
                ) : (
                  <XCircle className="w-4 h-4 text-red-600" />
                )}
                <span className={cn(
                  "text-sm font-medium",
                  clearState.lastResult.status === 'cleared' ? "text-green-800" : "text-red-800"
                )}>
                  {clearState.lastResult.status === 'cleared' ? 'Clear Successful' : 'Clear Failed'}
                </span>
              </div>
              <p className={cn(
                "text-sm mt-1",
                clearState.lastResult.status === 'cleared' ? "text-green-700" : "text-red-700"
              )}>
                {clearState.lastResult.message}
              </p>
              {clearState.lastResult.deleted_records && (
                <div className="mt-2 text-sm text-gray-600">
                  <strong>Deleted:</strong> {clearState.lastResult.deleted_records} records
                </div>
              )}
            </div>
          )}

          {/* Clear Error */}
          {clearState.error && (
            <div className="mt-4 bg-red-50 border border-red-200 rounded-lg p-3">
              <div className="flex items-center space-x-2">
                <AlertTriangle className="w-4 h-4 text-red-600" />
                <span className="text-sm font-medium text-red-800">Clear Error</span>
              </div>
              <p className="text-sm text-red-700 mt-1">{clearState.error}</p>
            </div>
          )}
        </div>
      </div>

      {/* User Statistics */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <UserStatisticsCard
          onViewDetails={(data) => {
            console.log('User Statistics Details:', data);
          }}
        />
      </div>

      {/* Quick Actions */}
      
    </div>
  );
};

const QdrantDetailSection: React.FC<{
  database: DatabaseInfo;
  extractionState: DatabaseExtractionState;
  clearState: {
    isClearing: boolean;
    error: string | null;
    lastResult: DatabaseClearResponse | null;
  };
  onExtractData: (type: string, options?: { limit?: number; user_id?: string; table?: string }) => Promise<DatabaseExtractionResponse | null>;
  onViewData: (data: DatabaseExtractionResponse) => void;
  onClearData: (type: string, info: DatabaseInfo) => void;
}> = ({ database, extractionState, clearState, onExtractData, onViewData, onClearData }) => {
  const [users, setUsers] = useState<string[]>([]);
  const [selectedUser, setSelectedUser] = useState<string>('');
  const [limit, setLimit] = useState<number>(100);
  const [loadingUsers, setLoadingUsers] = useState<boolean>(false);
  const [usersError, setUsersError] = useState<string | null>(null);
  const [showUserDropdown, setShowUserDropdown] = useState<boolean>(false);
  
  const { activeContainerId } = useContainerStore();

  // Fetch users when component mounts
  useEffect(() => {
    fetchUsers();
  }, []);

  const fetchUsers = async () => {
    if (!activeContainerId) return;
    
    setLoadingUsers(true);
    setUsersError(null);
    
    try {
      const data = await containerApi.call(activeContainerId, '/database/users');
      setUsers(data.users || []);
    } catch (err) {
      setUsersError(err instanceof Error ? err.message : 'Failed to fetch users');
    } finally {
      setLoadingUsers(false);
    }
  };

  const handleExtractAndView = async () => {
    const options = { 
      limit: limit,
      ...(selectedUser && { user_id: selectedUser })
    };
    
    // Extract data
    const data = await onExtractData('qdrant', options);
    if (data) {
      onViewData(data);
    }
  };

  // Auto-view data when extraction completes (only when extraction just finished)
  useEffect(() => {
    // This effect is being removed to prevent the off-canvas from automatically reopening.
    // The viewing logic is now handled directly in handleExtractAndView.
  }, []);

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'available':
        return 'text-purple-600 bg-purple-50';
      case 'unavailable':
        return 'text-red-600 bg-red-50';
      default:
        return 'text-gray-600 bg-gray-50';
    }
  };

  return (
    <div className="space-y-6">
      {/* Main Database Card */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200">
        {/* Header */}
        <div className="bg-gradient-to-r from-purple-500 to-purple-600 p-6 text-white rounded-t-xl">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <div className="w-12 h-12 bg-white bg-opacity-20 rounded-lg flex items-center justify-center">
                <Layers className="w-6 h-6 text-white" />
              </div>
              <div>
                <h3 className="text-xl font-bold text-white">Qdrant Database</h3>
                <p className="text-purple-100">{database.description}</p>
              </div>
            </div>
            <div className="flex items-center space-x-2">
              {database.status === 'available' ? (
                <CheckCircle className="w-5 h-5 text-white" />
              ) : (
                <XCircle className="w-5 h-5 text-white" />
              )}
              <span className="text-sm font-medium text-white">
                {database.status === 'available' ? 'Online' : 'Offline'}
              </span>
            </div>
          </div>
        </div>

        {/* Statistics */}
        <div className="p-6 border-b border-gray-100">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="flex items-center space-x-4">
              <div className="w-10 h-10 bg-purple-100 rounded-lg flex items-center justify-center">
                <Hash className="w-5 h-5 text-purple-600" />
              </div>
              <div>
                <p className="text-2xl font-bold text-gray-900">{database.total_records?.toLocaleString() || 0}</p>
                <p className="text-sm text-gray-500">Total Records</p>
              </div>
            </div>
            <div className="flex items-center space-x-4">
              <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center">
                <Users className="w-5 h-5 text-blue-600" />
              </div>
              <div>
                <p className="text-2xl font-bold text-gray-900">{database.distinct_users?.toLocaleString() || 0}</p>
                <p className="text-sm text-gray-500">Distinct Users</p>
              </div>
            </div>
            <div className="flex items-center space-x-4">
              <div className={cn(
                "w-10 h-10 rounded-lg flex items-center justify-center",
                getStatusColor(database.status)
              )}>
                <Layers className="w-5 h-5" />
              </div>
                             <div>
                 <p className="text-2xl font-bold text-gray-900">{database.tables?.length || 0}</p>
                 <p className="text-sm text-gray-500">Collections</p>
               </div>
            </div>
          </div>
        </div>

        {/* Collections Overview */}
        <div className="p-6 border-b border-gray-100">
          <h4 className="text-lg font-semibold text-gray-900 mb-4">Collections Overview</h4>
          <div className="bg-gradient-to-r from-purple-50 to-pink-50 rounded-lg p-6 border border-purple-200">
            <div className="flex items-center space-x-4 mb-4">
              <div className="w-12 h-12 bg-purple-100 rounded-lg flex items-center justify-center">
                <Layers className="w-6 h-6 text-purple-600" />
              </div>
              <div>
                <h5 className="text-lg font-semibold text-purple-900">Vector Collections</h5>
                <p className="text-purple-700">High-performance vector similarity search</p>
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-white rounded-lg p-4 border border-purple-200">
                <div className="flex items-center space-x-2 mb-2">
                  <div className="w-6 h-6 bg-purple-100 rounded flex items-center justify-center">
                    <Database className="w-3 h-3 text-purple-600" />
                  </div>
                  <span className="text-sm font-medium text-purple-900">User Collections</span>
                </div>
                <div className="text-xs text-purple-600">Per-user vector storage</div>
              </div>
              <div className="bg-white rounded-lg p-4 border border-purple-200">
                <div className="flex items-center space-x-2 mb-2">
                  <div className="w-6 h-6 bg-purple-100 rounded flex items-center justify-center">
                    <Zap className="w-3 h-3 text-purple-600" />
                  </div>
                  <span className="text-sm font-medium text-purple-900">Search Engine</span>
                </div>
                <div className="text-xs text-purple-600">Vector similarity queries</div>
              </div>
              <div className="bg-white rounded-lg p-4 border border-purple-200">
                <div className="flex items-center space-x-2 mb-2">
                  <div className="w-6 h-6 bg-purple-100 rounded flex items-center justify-center">
                    <BarChart3 className="w-3 h-3 text-purple-600" />
                  </div>
                  <span className="text-sm font-medium text-purple-900">Analytics</span>
                </div>
                <div className="text-xs text-purple-600">Performance metrics</div>
              </div>
            </div>
          </div>
        </div>

        {/* Extract Data Section */}
        <div className="p-6 space-y-4 overflow-visible">
          <div className="flex items-center space-x-3 mb-4">
            <div className="w-8 h-8 bg-purple-100 rounded-lg flex items-center justify-center">
              <Download className="w-4 h-4 text-purple-600" />
            </div>
            <h4 className="text-lg font-semibold text-gray-900">Extract Data</h4>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 overflow-visible">
            {/* User Selection */}
            <div className="relative">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Select User (Optional)
              </label>
              <div>
                <button
                  onClick={() => setShowUserDropdown(!showUserDropdown)}
                  disabled={loadingUsers}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-left bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-purple-500 disabled:opacity-50"
                >
                  <div className="flex items-center justify-between">
                    <span className={cn(
                      "text-sm",
                      selectedUser ? "text-gray-900" : "text-gray-500"
                    )}>
                      {loadingUsers ? 'Loading...' : selectedUser || 'All Users'}
                    </span>
                    <ChevronDown className="w-4 h-4 text-gray-400" />
                  </div>
                </button>
                
                {showUserDropdown && (
                  <div 
                    className="absolute top-full left-0 right-auto z-[100] mt-1 bg-white border border-gray-200 rounded-lg shadow-lg max-h-48 overflow-y-auto"
                    style={{ minWidth: '200px' }}
                  >
                    <button
                      onClick={() => {
                        setSelectedUser('');
                        setShowUserDropdown(false);
                      }}
                      className="w-full px-3 py-2 text-left hover:bg-gray-50 text-sm text-gray-700 whitespace-nowrap"
                    >
                      All Users
                    </button>
                    {users.map((user) => (
                      <button
                        key={user}
                        onClick={() => {
                          setSelectedUser(user);
                          setShowUserDropdown(false);
                        }}
                        className="w-full px-3 py-2 text-left hover:bg-gray-50 text-sm text-gray-700 whitespace-nowrap"
                      >
                        {user}
                      </button>
                    ))}
                  </div>
                )}
              </div>
              {usersError && (
                <p className="mt-1 text-xs text-red-600">{usersError}</p>
              )}
            </div>

            {/* Limit Input */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Limit
              </label>
              <input
                type="number"
                value={limit}
                onChange={(e) => setLimit(parseInt(e.target.value) || 100)}
                min="1"
                max="10000"
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-purple-500"
                placeholder="100"
              />
            </div>

            {/* Extract Button */}
            <div className="flex items-end">
              <button
                onClick={handleExtractAndView}
                disabled={extractionState.isExtracting || database.status !== 'available'}
                className={cn(
                  "w-full flex items-center justify-center space-x-2 px-4 py-2 rounded-lg font-medium transition-colors",
                  extractionState.isExtracting || database.status !== 'available'
                    ? "bg-gray-100 text-gray-400 cursor-not-allowed"
                    : "bg-purple-600 text-white hover:bg-purple-700"
                )}
              >
                {extractionState.isExtracting ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>Extracting...</span>
                  </>
                ) : (
                  <>
                    <Eye className="w-4 h-4" />
                    <span>Extract & View</span>
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Last Extraction Info */}
          {extractionState.lastExtracted && (
            <div className="text-sm text-gray-500 mt-4">
              Last extracted: {formatTimeAgo(extractionState.lastExtracted)}
            </div>
          )}

          {/* Error Display */}
          {extractionState.error && (
            <div className="mt-4 bg-red-50 border border-red-200 rounded-lg p-3">
              <div className="flex items-center space-x-2">
                <AlertTriangle className="w-4 h-4 text-red-600" />
                <span className="text-sm font-medium text-red-800">Extraction Error</span>
              </div>
              <p className="text-sm text-red-700 mt-1">{extractionState.error}</p>
            </div>
          )}
        </div>

        {/* Clear Data Section */}
        <div className="p-6 border-t border-gray-100">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="w-8 h-8 bg-red-100 rounded-lg flex items-center justify-center">
                <Trash2 className="w-4 h-4 text-red-600" />
              </div>
              <div>
                <h4 className="text-lg font-semibold text-gray-900">Clear Database</h4>
                <p className="text-sm text-gray-500">Permanently delete all collections and vectors</p>
              </div>
            </div>
            <button
              onClick={() => onClearData('qdrant', database)}
              disabled={clearState.isClearing || database.status !== 'available'}
              className={cn(
                "flex items-center space-x-2 px-4 py-2 rounded-lg font-medium transition-colors",
                clearState.isClearing || database.status !== 'available'
                  ? "bg-gray-100 text-gray-400 cursor-not-allowed"
                  : "bg-red-600 text-white hover:bg-red-700"
              )}
            >
              {clearState.isClearing ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  <span>Clearing...</span>
                </>
              ) : (
                <>
                  <Trash2 className="w-4 h-4" />
                  <span>Clear Data</span>
                </>
              )}
            </button>
          </div>

          {/* Clear Results */}
          {clearState.lastResult && (
            <div className={cn(
              "mt-4 rounded-lg p-3 border",
              clearState.lastResult.status === 'cleared'
                ? "bg-green-50 border-green-200"
                : "bg-red-50 border-red-200"
            )}>
              <div className="flex items-center space-x-2">
                {clearState.lastResult.status === 'cleared' ? (
                  <CheckCircle className="w-4 h-4 text-green-600" />
                ) : (
                  <XCircle className="w-4 h-4 text-red-600" />
                )}
                <span className={cn(
                  "text-sm font-medium",
                  clearState.lastResult.status === 'cleared' ? "text-green-800" : "text-red-800"
                )}>
                  {clearState.lastResult.status === 'cleared' ? 'Clear Successful' : 'Clear Failed'}
                </span>
              </div>
              <p className={cn(
                "text-sm mt-1",
                clearState.lastResult.status === 'cleared' ? "text-green-700" : "text-red-700"
              )}>
                {clearState.lastResult.message}
              </p>
              {clearState.lastResult.deleted_records && (
                <div className="mt-2 text-sm text-gray-600">
                  <strong>Deleted:</strong> {clearState.lastResult.deleted_records} records
                </div>
              )}
            </div>
          )}

          {/* Clear Error */}
          {clearState.error && (
            <div className="mt-4 bg-red-50 border border-red-200 rounded-lg p-3">
              <div className="flex items-center space-x-2">
                <AlertTriangle className="w-4 h-4 text-red-600" />
                <span className="text-sm font-medium text-red-800">Clear Error</span>
              </div>
              <p className="text-sm text-red-700 mt-1">{clearState.error}</p>
            </div>
          )}
        </div>
      </div>

      {/* Quick Actions */}
      
    </div>
  );
};

const MongoDBDetailSection: React.FC<{
  database: DatabaseInfo;
  extractionState: DatabaseExtractionState;
  clearState: {
    isClearing: boolean;
    error: string | null;
    lastResult: DatabaseClearResponse | null;
  };
  onExtractData: (type: string, options?: { limit?: number; user_id?: string; table?: string }) => Promise<DatabaseExtractionResponse | null>;
  onViewData: (data: DatabaseExtractionResponse) => void;
  onClearData: (type: string, info: DatabaseInfo) => void;
}> = ({ database, extractionState, clearState, onExtractData, onViewData, onClearData }) => {
  const [users, setUsers] = useState<string[]>([]);
  const [selectedUser, setSelectedUser] = useState<string>('');
  const [limit, setLimit] = useState<number>(100);
  const [loadingUsers, setLoadingUsers] = useState<boolean>(false);
  const [usersError, setUsersError] = useState<string | null>(null);
  const [showUserDropdown, setShowUserDropdown] = useState<boolean>(false);
  
  const { activeContainerId } = useContainerStore();

  // Fetch users when component mounts
  useEffect(() => {
    fetchUsers();
  }, []);

  const fetchUsers = async () => {
    if (!activeContainerId) return;
    
    setLoadingUsers(true);
    setUsersError(null);
    
    try {
      const data = await containerApi.call(activeContainerId, '/database/users');
      setUsers(data.users || []);
    } catch (err) {
      setUsersError(err instanceof Error ? err.message : 'Failed to fetch users');
    } finally {
      setLoadingUsers(false);
    }
  };

  const handleExtractAndView = async () => {
    if (!selectedUser) {
      alert('Please select a user to extract MongoDB task data');
      return;
    }
    
    const options = { 
      limit: limit,
      user_id: selectedUser
    };
    
    // Extract data
    const data = await onExtractData('mongodb', options);
    if (data) {
      onViewData(data);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'available':
        return 'text-amber-600 bg-amber-50';
      case 'unavailable':
        return 'text-red-600 bg-red-50';
      default:
        return 'text-gray-600 bg-gray-50';
    }
  };

  // Get task stats from database info
  const taskStats = (database as any).task_stats || { pending: 0, completed: 0, failed: 0, total: 0 };

  return (
    <div className="space-y-6">
      {/* Main Database Card */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200">
        {/* Header */}
        <div className="bg-gradient-to-r from-amber-500 to-amber-600 p-6 text-white rounded-t-xl">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <div className="w-12 h-12 bg-white bg-opacity-20 rounded-lg flex items-center justify-center">
                <Database className="w-6 h-6 text-white" />
              </div>
              <div>
                <h3 className="text-xl font-bold text-white">MongoDB Task Storage</h3>
                <p className="text-amber-100">{database.description}</p>
              </div>
            </div>
            <div className="flex items-center space-x-2">
              {database.status === 'available' ? (
                <CheckCircle className="w-5 h-5 text-white" />
              ) : (
                <XCircle className="w-5 h-5 text-white" />
              )}
              <span className="text-sm font-medium text-white">
                {database.status === 'available' ? 'Online' : 'Offline'}
              </span>
            </div>
          </div>
        </div>

        {/* Statistics */}
        <div className="p-6 border-b border-gray-100">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
            <div className="flex items-center space-x-4">
              <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center">
                <FileText className="w-5 h-5 text-blue-600" />
              </div>
              <div>
                <p className="text-2xl font-bold text-gray-900">{taskStats.total}</p>
                <p className="text-sm text-gray-500">Total Tasks</p>
              </div>
            </div>
            <div className="flex items-center space-x-4">
              <div className="w-10 h-10 bg-yellow-100 rounded-lg flex items-center justify-center">
                <RefreshCw className="w-5 h-5 text-yellow-600" />
              </div>
              <div>
                <p className="text-2xl font-bold text-gray-900">{taskStats.pending}</p>
                <p className="text-sm text-gray-500">Pending</p>
              </div>
            </div>
            <div className="flex items-center space-x-4">
              <div className="w-10 h-10 bg-green-100 rounded-lg flex items-center justify-center">
                <CheckCircle className="w-5 h-5 text-green-600" />
              </div>
              <div>
                <p className="text-2xl font-bold text-gray-900">{taskStats.completed}</p>
                <p className="text-sm text-gray-500">Completed</p>
              </div>
            </div>
            <div className="flex items-center space-x-4">
              <div className="w-10 h-10 bg-red-100 rounded-lg flex items-center justify-center">
                <XCircle className="w-5 h-5 text-red-600" />
              </div>
              <div>
                <p className="text-2xl font-bold text-gray-900">{taskStats.failed}</p>
                <p className="text-sm text-gray-500">Failed</p>
              </div>
            </div>
          </div>
        </div>

        {/* Extract Data Section */}
        <div className="p-6 space-y-4 overflow-visible">
          <div className="flex items-center space-x-3 mb-4">
            <div className="w-8 h-8 bg-amber-100 rounded-lg flex items-center justify-center">
              <Download className="w-4 h-4 text-amber-600" />
            </div>
            <h4 className="text-lg font-semibold text-gray-900">Extract Task Data</h4>
          </div>

          {/* User Selection (Required for MongoDB) */}
          <div className="relative">
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Select User <span className="text-red-500">*</span>
            </label>
            <button
              onClick={() => setShowUserDropdown(!showUserDropdown)}
              disabled={loadingUsers}
              className={cn(
                "w-full px-4 py-2 text-left bg-white border rounded-lg flex items-center justify-between",
                "hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-amber-500 focus:border-transparent",
                loadingUsers && "opacity-50 cursor-not-allowed",
                !selectedUser && "text-gray-400"
              )}
            >
              <span>{selectedUser || "Select a user..."}</span>
              <ChevronDown className="w-4 h-4 text-gray-500" />
            </button>
            
            {showUserDropdown && !loadingUsers && (
              <div className="absolute z-10 mt-2 w-full bg-white border border-gray-200 rounded-lg shadow-lg max-h-60 overflow-auto">
                {users.length > 0 ? (
                  users.map((user) => (
                    <button
                      key={user}
                      onClick={() => {
                        setSelectedUser(user);
                        setShowUserDropdown(false);
                      }}
                      className={cn(
                        "w-full px-4 py-2 text-left hover:bg-amber-50",
                        selectedUser === user && "bg-amber-100"
                      )}
                    >
                      {user}
                    </button>
                  ))
                ) : (
                  <div className="px-4 py-2 text-gray-500">No users found</div>
                )}
              </div>
            )}
          </div>

          {/* Limit Input */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Limit (optional)
            </label>
            <input
              type="number"
              min="1"
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-500 focus:border-transparent"
              placeholder="Enter limit (default: 100)"
            />
          </div>

          {/* Extract Button */}
          <button
            onClick={handleExtractAndView}
            disabled={extractionState.isExtracting || !selectedUser}
            className={cn(
              "w-full px-4 py-3 bg-amber-600 text-white rounded-lg font-medium",
              "hover:bg-amber-700 focus:outline-none focus:ring-2 focus:ring-amber-500 focus:ring-offset-2",
              "disabled:opacity-50 disabled:cursor-not-allowed",
              "flex items-center justify-center space-x-2"
            )}
          >
            {extractionState.isExtracting ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Extracting...</span>
              </>
            ) : (
              <>
                <Download className="w-4 h-4" />
                <span>Extract & View Data</span>
              </>
            )}
          </button>

          {/* Error Display */}
          {extractionState.error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-3">
              <div className="flex items-center space-x-2">
                <AlertTriangle className="w-4 h-4 text-red-600" />
                <span className="text-sm font-medium text-red-800">Extraction Error</span>
              </div>
              <p className="text-sm text-red-700 mt-1">{extractionState.error}</p>
            </div>
          )}

          {/* Last Extraction Info */}
          {extractionState.lastExtracted && (
            <div className="text-xs text-gray-500">
              Last extracted: {formatTimeAgo(extractionState.lastExtracted)}
            </div>
          )}
        </div>

        {/* Database Info */}
        <div className="p-6 bg-gray-50">
          <h4 className="text-sm font-semibold text-gray-900 mb-3">Database Information</h4>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-gray-500">Type:</span>
              <span className="font-medium text-gray-900">{database.type || 'MongoDB NoSQL'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">Collections:</span>
              <span className="font-medium text-gray-900">{database.total_collections || 0}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">Users:</span>
              <span className="font-medium text-gray-900">{database.distinct_users || 0}</span>
            </div>
            {database.connection && (
              <div className="flex justify-between">
                <span className="text-gray-500">Connection:</span>
                <span className="font-mono text-xs text-gray-700">
                  {database.connection.host}:{database.connection.port}/{database.connection.database}
                </span>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* User Statistics Card (if available) */}
      {activeContainerId && selectedUser && (
        <UserStatisticsCard />
      )}
    </div>
  );
};

const DatabaseDetailSection: React.FC<DatabaseDetailSectionProps> = ({
  selectedDatabase,
  databases,
  extractionStates,
  clearStates,
  onExtractData,
  onViewData,
  onClearData
}) => {
  const database = databases[selectedDatabase];
  const extractionState = extractionStates[selectedDatabase];
  const clearState = clearStates[selectedDatabase];

  if (!database) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <AlertTriangle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-gray-900 mb-2">Database Not Available</h3>
          <p className="text-gray-600">The selected database is not configured or available</p>
        </div>
      </div>
    );
  }

  switch (selectedDatabase) {
    case 'conversation':
      return (
        <ConversationDetailSection
          database={database}
          extractionState={extractionState}
          clearState={clearState}
          onExtractData={onExtractData}
          onViewData={onViewData}
          onClearData={onClearData}
        />
      );
    case 'qdrant':
      return (
        <QdrantDetailSection
          database={database}
          extractionState={extractionState}
          clearState={clearState}
          onExtractData={onExtractData}
          onViewData={onViewData}
          onClearData={onClearData}
        />
      );
    case 'mongodb':
      return database ? (
        <MongoDBDetailSection
          database={database}
          extractionState={extractionState}
          clearState={clearState}
          onExtractData={onExtractData}
          onViewData={onViewData}
          onClearData={onClearData}
        />
      ) : (
        <div className="text-center text-gray-500 py-8">MongoDB database information not available</div>
      );
    default:
      return <div>Select a database to view details</div>;
  }
};

export default DatabaseDetailSection; 