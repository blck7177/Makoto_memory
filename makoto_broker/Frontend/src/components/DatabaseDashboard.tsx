import React, { useState, useEffect, useCallback } from 'react';
import {
  Database,
  Server,
  Download,
  RefreshCw,
  Eye,
  Users,
  Hash,
  CheckCircle,
  XCircle,
  AlertCircle,
  ChevronDown,
  ChevronUp,
  Trash2,
  AlertTriangle,
} from 'lucide-react';
import { cn, formatTimeAgo } from '../utils/helpers';
import { useContainerStore } from '../stores/containerStore';
import { DataViewer } from './DataViewer';
import { ClearDatabaseModal } from './ClearDatabaseModal';
import { containerApi } from '../services/api';
import { PageLayout, PageHeader, PageSection, Card } from './common';
import type {
  DatabaseInfoResponse,
  DatabaseExtractionResponse,
  DatabaseInfo,
  DatabaseExtractionState,
  DatabaseClearResponse,
} from '../types';
import DatabaseTab from './DatabaseTab';
import DatabaseDetailSection from './DatabaseDetailSection';

interface DatabaseCardProps {
  type: 'conversation' | 'qdrant';
  displayName: string;
  info: DatabaseInfo;
  onExtractData: (type: string, options?: { limit?: number; user_id?: string; table?: string }) => void;
  extractionState: DatabaseExtractionState;
  onViewData: (data: DatabaseExtractionResponse) => void;
  onClearData: (type: string, info: DatabaseInfo) => void;
  clearState: {
    isClearing: boolean;
    error: string | null;
    lastResult: DatabaseClearResponse | null;
  };
}

const DatabaseCard: React.FC<DatabaseCardProps> = ({
  type,
  displayName,
  info,
  onExtractData,
  extractionState,
  onViewData,
  onClearData,
  clearState
}) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [showExtractForm, setShowExtractForm] = useState(false);
  const [extractOptions, setExtractOptions] = useState({ limit: 100, user_id: '' });

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'available':
        return 'text-success-600 bg-success-50 border-success-200';
      case 'unavailable':
        return 'text-error-600 bg-error-50 border-error-200';
      default:
        return 'text-gray-600 bg-gray-50 border-gray-200';
    }
  };

  const getRecordCount = () => {
    return info.total_records ?? 0;
  };

  const getDistinctUsers = () => {
    return info.distinct_users ?? 0;
  };

  const handleExtract = () => {
    if (type === 'qdrant') {
      if (!extractOptions.user_id) {
        alert('Please enter a User ID for Qdrant extraction');
        return;
      }
      onExtractData(type, extractOptions);
    } else {
      onExtractData(type, { limit: extractOptions.limit });
    }
    setShowExtractForm(false);
  };

  return (
    <div className="bg-white rounded-xl shadow-soft border border-gray-200 overflow-hidden">
      {/* Header */}
      <div className="p-6 border-b border-gray-100">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className={cn(
              "w-12 h-12 rounded-lg flex items-center justify-center",
              getStatusColor(info.status)
            )}>
              <Database className="w-6 h-6" />
            </div>
            <div>
              <h3 className="text-xl font-semibold text-gray-900">{displayName}</h3>
              <p className="text-sm text-gray-500">{info.description}</p>
            </div>
          </div>
          <div className="flex items-center space-x-2">
            <div className="flex items-center space-x-2">
              {info.status === 'available' ? (
                <CheckCircle className="w-5 h-5 text-success-500" />
              ) : (
                <XCircle className="w-5 h-5 text-error-500" />
              )}
              <span className={cn(
                "text-sm font-medium",
                info.status === 'available' ? "text-success-600" : "text-error-600"
              )}>
                {info.status}
              </span>
            </div>
            <button
              onClick={() => setIsExpanded(!isExpanded)}
              className="p-2 rounded-lg hover:bg-gray-100 transition-colors"
            >
              {isExpanded ? (
                <ChevronUp className="w-5 h-5 text-gray-500" />
              ) : (
                <ChevronDown className="w-5 h-5 text-gray-500" />
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Basic Info */}
      <div className="p-6 border-b border-gray-100">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 bg-blue-100 rounded-lg flex items-center justify-center">
              <Server className="w-4 h-4 text-blue-600" />
            </div>
            <div>
              <p className="text-sm font-medium text-gray-900">{info.type}</p>
              <p className="text-xs text-gray-500">Database Type</p>
            </div>
          </div>
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 bg-green-100 rounded-lg flex items-center justify-center">
              <Hash className="w-4 h-4 text-green-600" />
            </div>
            <div>
              <p className="text-sm font-medium text-gray-900">{getRecordCount()}</p>
              <p className="text-xs text-gray-500">Records/Collections</p>
            </div>
          </div>
          <div className="flex items-center space-x-3">
            <div className="w-8 h-8 bg-purple-100 rounded-lg flex items-center justify-center">
              <Users className="w-4 h-4 text-purple-600" />
            </div>
            <div>
              <p className="text-sm font-medium text-gray-900">{getDistinctUsers()}</p>
              <p className="text-xs text-gray-500">Distinct Users</p>
            </div>
          </div>
        </div>
      </div>

      {/* Expanded Details */}
      {isExpanded && (
        <div className="p-6 bg-gray-50 border-b border-gray-100">
          <div className="space-y-4">
            <div>
              <h4 className="text-sm font-semibold text-gray-900 mb-2">Schema Information</h4>
              <div className="bg-white rounded-lg p-3 border border-gray-200">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
                  <div>
                    <span className="text-gray-500">Model Class:</span>
                    <span className="ml-2 font-mono text-gray-900">{info.model_class}</span>
                  </div>
                  {info.table && (
                    <div>
                      <span className="text-gray-500">Table:</span>
                      <span className="ml-2 font-mono text-gray-900">{info.table}</span>
                    </div>
                  )}
                  {info.connection && (
                    <div className="md:col-span-2">
                      <span className="text-gray-500">Connection:</span>
                      <span className="ml-2 font-mono text-gray-900">
                        {info.connection.host}:{info.connection.port}/{info.connection.database}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Fields */}
            {info.fields && info.fields.length > 0 && (
              <div>
                <h4 className="text-sm font-semibold text-gray-900 mb-2">Fields</h4>
                <div className="bg-white rounded-lg p-3 border border-gray-200">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-1 text-sm">
                    {info.fields.map((field, index) => (
                      <div key={index} className="font-mono text-gray-700">
                        {field}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* Qdrant Collections */}
            {type === 'qdrant' && info.collection_details && (
              <div>
                <h4 className="text-sm font-semibold text-gray-900 mb-2">Collections</h4>
                <div className="bg-white rounded-lg p-3 border border-gray-200">
                  <div className="space-y-2">
                    {info.collection_details.slice(0, 5).map((collection, index) => (
                      <div key={index} className="flex justify-between items-center text-sm">
                        <span className="font-mono text-gray-700">{collection.name}</span>
                        <span className="text-gray-500">{collection.points} points</span>
                      </div>
                    ))}
                    {info.collection_details.length > 5 && (
                      <div className="text-sm text-gray-500">
                        ... and {info.collection_details.length - 5} more collections
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* Error Display */}
            {info.status === 'unavailable' && (
              <div className="bg-error-50 border border-error-200 rounded-lg p-3">
                <div className="flex items-center space-x-2">
                  <AlertTriangle className="w-4 h-4 text-error-600" />
                  <span className="text-sm font-medium text-error-800">Connection Error</span>
                </div>
                <p className="text-sm text-error-700 mt-1">Database is currently unavailable</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Actions */}
      <div className="p-6 space-y-3">
        {/* Extract Form */}
        {showExtractForm && (
          <div className="bg-gray-50 rounded-lg p-4 border border-gray-200">
            <h4 className="text-sm font-semibold text-gray-900 mb-3">Extract Options</h4>
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-gray-700 mb-1">
                  Limit (optional)
                </label>
                <input
                  type="number"
                  value={extractOptions.limit}
                  onChange={(e) => setExtractOptions(prev => ({ ...prev, limit: parseInt(e.target.value) || 100 }))}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm"
                  placeholder="100"
                />
              </div>
              {type === 'qdrant' && (
                <div>
                  <label className="block text-xs font-medium text-gray-700 mb-1">
                    User ID (required for Qdrant)
                  </label>
                  <input
                    type="text"
                    value={extractOptions.user_id}
                    onChange={(e) => setExtractOptions(prev => ({ ...prev, user_id: e.target.value }))}
                    className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm"
                    placeholder="Enter user ID"
                  />
                </div>
              )}
              <div className="flex items-center space-x-2">
                <button
                  onClick={handleExtract}
                  disabled={extractionState.isExtracting}
                  className="flex items-center space-x-2 px-3 py-1.5 bg-primary-600 text-white rounded-md hover:bg-primary-700 disabled:opacity-50 text-sm"
                >
                  <Download className="w-4 h-4" />
                  <span>Extract</span>
                </button>
                <button
                  onClick={() => setShowExtractForm(false)}
                  className="px-3 py-1.5 border border-gray-300 text-gray-700 rounded-md hover:bg-gray-50 text-sm"
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Action Buttons */}
        <div className="flex items-center space-x-2">
          <button
            onClick={() => setShowExtractForm(!showExtractForm)}
            disabled={extractionState.isExtracting}
            className={cn(
              "flex items-center space-x-2 px-4 py-2 rounded-lg transition-colors text-sm",
              extractionState.isExtracting
                ? "bg-gray-100 text-gray-400 cursor-not-allowed"
                : "bg-primary-600 text-white hover:bg-primary-700"
            )}
          >
            {extractionState.isExtracting ? (
              <RefreshCw className="w-4 h-4 animate-spin" />
            ) : (
              <Download className="w-4 h-4" />
            )}
            <span>Extract Data</span>
          </button>

          {extractionState.data && (
            <button
              onClick={() => onViewData(extractionState.data!)}
              className="flex items-center space-x-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors text-sm"
            >
              <Eye className="w-4 h-4" />
              <span>View Data</span>
            </button>
          )}

          {info.status === 'available' && (
            <button
              onClick={() => onClearData(type, info)}
              disabled={clearState.isClearing}
              className={cn(
                "flex items-center space-x-2 px-4 py-2 rounded-lg transition-colors text-sm",
                clearState.isClearing
                  ? "bg-gray-100 text-gray-400 cursor-not-allowed"
                  : "bg-error-600 text-white hover:bg-error-700"
              )}
            >
              {clearState.isClearing ? (
                <RefreshCw className="w-4 h-4 animate-spin" />
              ) : (
                <Trash2 className="w-4 h-4" />
              )}
              <span>Clear Data</span>
            </button>
          )}
        </div>

        {/* Last Extraction Info */}
        {extractionState.lastExtracted && (
          <div className="text-xs text-gray-500">
            Last extracted: {formatTimeAgo(extractionState.lastExtracted)}
          </div>
        )}

        {/* Error Display */}
        {extractionState.error && (
          <div className="bg-error-50 border border-error-200 rounded-lg p-3">
            <div className="flex items-center space-x-2">
              <AlertTriangle className="w-4 h-4 text-error-600" />
              <span className="text-sm font-medium text-error-800">Extraction Error</span>
            </div>
            <p className="text-sm text-error-700 mt-1">{extractionState.error}</p>
          </div>
        )}

        {/* Clear Results */}
        {clearState.lastResult && (
          <div className={cn(
            "rounded-lg p-3 border",
            clearState.lastResult.status === 'cleared'
              ? "bg-success-50 border-success-200"
              : "bg-error-50 border-error-200"
          )}>
            <div className="flex items-center space-x-2">
              {clearState.lastResult.status === 'cleared' ? (
                <CheckCircle className="w-4 h-4 text-success-600" />
              ) : (
                <XCircle className="w-4 h-4 text-error-600" />
              )}
              <span className={cn(
                "text-sm font-medium",
                clearState.lastResult.status === 'cleared' ? "text-success-800" : "text-error-800"
              )}>
                {clearState.lastResult.status === 'cleared' ? 'Clear Successful' : 'Clear Failed'}
              </span>
            </div>
                         <p className={cn(
               "text-sm mt-1",
               clearState.lastResult.status === 'cleared' ? "text-success-700" : "text-error-700"
             )}>
               {clearState.lastResult.message}
             </p>
             {clearState.lastResult.deleted_records && (
               <div className="mt-2 text-sm text-gray-600">
                 <strong>Deleted:</strong> {clearState.lastResult.deleted_records} records
               </div>
             )}
             {clearState.lastResult.deleted_points && (
               <div className="mt-2 text-sm text-gray-600">
                 <strong>Deleted:</strong> {clearState.lastResult.deleted_points} points
               </div>
             )}
          </div>
        )}

        {/* Clear Error */}
        {clearState.error && (
          <div className="bg-error-50 border border-error-200 rounded-lg p-3">
            <div className="flex items-center space-x-2">
              <AlertTriangle className="w-4 h-4 text-error-600" />
              <span className="text-sm font-medium text-error-800">Clear Error</span>
            </div>
            <p className="text-sm text-error-700 mt-1">{clearState.error}</p>
          </div>
        )}
      </div>
    </div>
  );
};

export const DatabaseDashboard: React.FC = () => {
  const [databaseInfo, setDatabaseInfo] = useState<DatabaseInfoResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedDatabase, setSelectedDatabase] = useState<'conversation' | 'qdrant' | 'mongodb'>('conversation');
  const [extractionStates, setExtractionStates] = useState<Record<string, DatabaseExtractionState>>({
    conversation: { isLoading: false, isExtracting: false, error: null, data: null, lastExtracted: null },
    qdrant: { isLoading: false, isExtracting: false, error: null, data: null, lastExtracted: null },
    mongodb: { isLoading: false, isExtracting: false, error: null, data: null, lastExtracted: null },
  });
  const [clearStates, setClearStates] = useState<Record<string, {
    isClearing: boolean;
    error: string | null;
    lastResult: DatabaseClearResponse | null;
  }>>({
    conversation: { isClearing: false, error: null, lastResult: null },
    qdrant: { isClearing: false, error: null, lastResult: null },
    mongodb: { isClearing: false, error: null, lastResult: null },
  });
  const [dataViewerOpen, setDataViewerOpen] = useState(false);
  const [selectedData, setSelectedData] = useState<DatabaseExtractionResponse | null>(null);
  const [clearModalOpen, setClearModalOpen] = useState(false);
  const [clearModalData, setClearModalData] = useState<{
    type: 'conversation' | 'qdrant' | 'mongodb';
    info: DatabaseInfo;
  } | null>(null);

  const { activeContainerId, selectedUserId } = useContainerStore();

  // Reset off-canvas state when switching database tabs
  const handleDatabaseChange = (newDatabase: 'conversation' | 'qdrant' | 'mongodb') => {
    // Close any open off-canvas/modal before switching
    setDataViewerOpen(false);
    setSelectedData(null);
    setSelectedDatabase(newDatabase);
  };

  const fetchDatabaseInfo = useCallback(async () => {
    if (!selectedUserId) {
      setError('No user selected. Please select a container first.');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const response = await containerApi.getDatabaseInfoByUser(selectedUserId);
      if (response.status === 'success' && response.data) {
        setDatabaseInfo(response.data);
      } else {
        throw new Error(response.message || 'Failed to fetch database info');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch database info');
    } finally {
      setLoading(false);
    }
  }, [selectedUserId]);

  const handleExtractData = useCallback(async (
    databaseType: string,
    options: { limit?: number; user_id?: string; table?: string } = {}
  ): Promise<DatabaseExtractionResponse | null> => {
    if (!selectedUserId) {
      setError('No user selected. Please select a container first.');
      return null;
    }

    setExtractionStates(prev => ({
      ...prev,
      [databaseType]: { ...prev[databaseType], isExtracting: true, error: null }
    }));

    try {
      const response = await containerApi.extractDatabaseByUser(
        selectedUserId,
        databaseType,
        {
          limit: options.limit,
          extract_user_id: options.user_id,
          table: options.table
        }
      );
      
      const data = response.data || response;
      
      setExtractionStates(prev => ({
        ...prev,
        [databaseType]: {
          ...prev[databaseType],
          isLoading: false,
          isExtracting: false,
          data: data,
          lastExtracted: new Date().toISOString(),
          error: null
        }
      }));
      return data;
    } catch (err) {
      setExtractionStates(prev => ({
        ...prev,
        [databaseType]: {
          ...prev[databaseType],
          isLoading: false,
          isExtracting: false,
          error: err instanceof Error ? err.message : 'Failed to extract data',
        }
      }));
      return null;
    }
  }, [selectedUserId]);

  const handleViewData = useCallback((data: DatabaseExtractionResponse) => {
    setSelectedData(data);
    setDataViewerOpen(true);
  }, []);

  const handleClearData = useCallback(async (
    databaseType: string,
    options: { confirm: string; force?: boolean; user_id?: string }
  ) => {
    if (!selectedUserId) return;

    setClearStates(prev => ({
      ...prev,
      [databaseType]: { isClearing: true, error: null, lastResult: null }
    }));

    try {
      const result = await containerApi.clearDatabaseByUser(
        selectedUserId,
        databaseType,
        {
          force: options.force,
          clear_user_id: options.user_id
        }
      );

      setClearStates(prev => ({
        ...prev,
        [databaseType]: {
          isClearing: false,
          lastResult: result,
          error: null
        }
      }));
    } catch (err) {
      setClearStates(prev => ({
        ...prev,
        [databaseType]: {
          ...prev[databaseType],
          isClearing: false,
          error: err instanceof Error ? err.message : 'Failed to clear data',
        }
      }));
    }
  }, [selectedUserId]);
  
  const openClearModal = (type: string, info: DatabaseInfo) => {
    setClearModalData({ type: type as 'conversation' | 'qdrant', info });
    setClearModalOpen(true);
  };

  const handleClearConfirm = useCallback(async (force: boolean = false, userId?: string) => {
    if (!clearModalData) return;
    const { type } = clearModalData;
    await handleClearData(type, { confirm: 'DELETE_ALL_DATA', force, user_id: userId });
    setClearModalOpen(false);
    setClearModalData(null);
  }, [clearModalData, handleClearData]);
  
  useEffect(() => {
    if (selectedUserId) {
      fetchDatabaseInfo();
    }
  }, [fetchDatabaseInfo, selectedUserId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="flex items-center space-x-2">
          <RefreshCw className="w-5 h-5 animate-spin text-primary-600" />
          <span className="text-gray-600">Loading database information...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <XCircle className="w-12 h-12 text-error-500 mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-gray-900 mb-2">Failed to Load</h3>
          <p className="text-gray-600 mb-4">{error}</p>
          <button
            onClick={fetchDatabaseInfo}
            className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!databaseInfo) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
          <h3 className="text-lg font-semibold text-gray-900 mb-2">No Database Information</h3>
          <p className="text-gray-600">Unable to load database information</p>
        </div>
      </div>
    );
  }

  const databases = [
    {
      type: 'conversation' as const,
      displayName: 'Conversation Database',
      info: databaseInfo.available_databases.conversation,
    },
    {
      type: 'qdrant' as const,
      displayName: 'Qdrant Database',
      info: databaseInfo.available_databases.qdrant,
    },
    ...(databaseInfo.available_databases.mongodb ? [{
      type: 'mongodb' as const,
      displayName: 'MongoDB Task Storage',
      info: databaseInfo.available_databases.mongodb,
    }] : []),
  ];

  const formatLastUpdate = () => {
    return new Date().toLocaleTimeString();
  };

  const headerActions = (
    <button
      onClick={fetchDatabaseInfo}
      disabled={loading}
      className="flex items-center space-x-2 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50 transition-colors"
    >
      <RefreshCw className={cn("w-4 h-4", loading && "animate-spin")} />
      <span>Refresh</span>
    </button>
  );

  return (
    <PageLayout>
      {/* Page Header */}
      <PageHeader
        title="Database Management"
        subtitle="Monitor, analyze, and manage your databases with advanced tools"
        icon={Database}
        iconGradient="from-blue-500 to-indigo-600"
        lastUpdate={formatLastUpdate()}
        dataCount={databases ? `${databases.length} databases` : undefined}
        actions={headerActions}
        containerId={activeContainerId}
      />

      {/* Database Selection */}
      <PageSection>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {databases.map((db) => (
            <DatabaseTab
              key={db.type}
              type={db.type}
              displayName={db.displayName}
              info={db.info}
              isSelected={selectedDatabase === db.type}
              onClick={() => handleDatabaseChange(db.type)}
            />
          ))}
        </div>
      </PageSection>

      {/* Database Details */}
      <PageSection>
        <Card>

          <div className="min-h-[600px]">
            <DatabaseDetailSection
              selectedDatabase={selectedDatabase}
              databases={{
                conversation: databaseInfo.available_databases.conversation,
                qdrant: databaseInfo.available_databases.qdrant,
                ...(databaseInfo.available_databases.mongodb && { mongodb: databaseInfo.available_databases.mongodb }),
              }}
              extractionStates={extractionStates}
              clearStates={clearStates}
              onExtractData={handleExtractData}
              onViewData={handleViewData}
              onClearData={openClearModal}
            />
          </div>
        </Card>
      </PageSection>

      {/* API Usage Information */}
      <PageSection>
        <Card>
          <div className="space-y-3">
            <div>
              <span className="text-sm text-gray-500">Extract endpoint:</span>
              <code className="ml-2 bg-gray-100 px-2 py-1 rounded text-sm">
                {activeContainerId}/database/extract/{selectedDatabase}
              </code>
            </div>
            <div>
              <span className="text-sm text-gray-500">Examples:</span>
              <ul className="ml-2 mt-1 space-y-1">
                {databaseInfo.usage.examples.map((example, index) => (
                  <li key={index} className="text-sm">
                    <code className="bg-gray-100 px-2 py-1 rounded">{example}</code>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </Card>
      </PageSection>

      {/* Data Viewer Modal */}
      {selectedData && (
        <DataViewer
          data={selectedData}
          isOpen={dataViewerOpen}
          onClose={() => setDataViewerOpen(false)}
        />
      )}

      {/* Clear Database Modal */}
      {clearModalData && (
        <ClearDatabaseModal
          isOpen={clearModalOpen}
          onClose={() => {
            setClearModalOpen(false);
            setClearModalData(null);
          }}
          onConfirm={handleClearConfirm}
          databaseType={clearModalData.type}
          databaseInfo={clearModalData.info}
          isClearing={clearStates[clearModalData.type].isClearing}
          error={clearStates[clearModalData.type].error}
          lastResult={clearStates[clearModalData.type].lastResult}
        />
      )}
    </PageLayout>
  );
}; 