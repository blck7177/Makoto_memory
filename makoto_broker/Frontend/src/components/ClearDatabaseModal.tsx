import React, { useState } from 'react';
import { 
  X, 
  AlertTriangle, 
  Trash2, 
  RefreshCw,
  CheckCircle,
  XCircle,
  Database
} from 'lucide-react';
import { cn } from '../utils/helpers';
import type { DatabaseInfo, DatabaseClearResponse } from '../types';

interface ClearDatabaseModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: (force: boolean, userId?: string) => Promise<void>;
  databaseType: 'conversation' | 'vector' | 'qdrant' | 'mongodb';
  databaseInfo: DatabaseInfo;
  isClearing: boolean;
  error: string | null;
  lastResult: DatabaseClearResponse | null;
}

export const ClearDatabaseModal: React.FC<ClearDatabaseModalProps> = ({
  isOpen,
  onClose,
  onConfirm,
  databaseType,
  databaseInfo,
  isClearing,
  error,
  lastResult
}) => {
  const [confirmationStep, setConfirmationStep] = useState(1);
  const [confirmationText, setConfirmationText] = useState('');
  const [selectedUserId, setSelectedUserId] = useState('');
  const [forceDelete, setForceDelete] = useState(false);

  if (!isOpen) return null;

  const resetModal = () => {
    setConfirmationStep(1);
    setConfirmationText('');
    setSelectedUserId('');
    setForceDelete(false);
  };

  const handleClose = () => {
    resetModal();
    onClose();
  };

  const getDatabaseDisplayName = () => {
    switch (databaseType) {
      case 'conversation': return 'Conversation Database';
      case 'vector': return 'Vector Database';
      case 'qdrant': return 'Qdrant Database';
      default: return 'Database';
    }
  };

  const getWarningText = () => {
    switch (databaseType) {
      case 'conversation':
        return 'This will permanently delete ALL conversation data including user inputs, AI responses, and timestamps.';
      case 'vector':
        return 'This will permanently delete ALL vector embeddings, subnodes, labels, and metadata.';
      case 'qdrant':
        return `This will permanently delete the entire collection "${selectedUserId}" including all vector points and payloads.`;
      default:
        return 'This will permanently delete all data in this database.';
    }
  };

  const handleConfirmClick = async () => {
    if (confirmationStep === 1) {
      // Move to step 2 - text confirmation
      setConfirmationStep(2);
    } else if (confirmationStep === 2) {
      // Validate confirmation text
      if (confirmationText !== 'DELETE_ALL_DATA') {
        return; // Don't proceed if text doesn't match
      }
      
      // Proceed with deletion
      try {
        await onConfirm(forceDelete, databaseType === 'qdrant' ? selectedUserId : undefined);
        setConfirmationStep(3); // Success step
      } catch (err) {
        // Error will be shown via the error prop
      }
    } else if (confirmationStep === 3) {
      // Close after success
      handleClose();
    }
  };

  const isStep2Valid = () => {
    if (databaseType === 'qdrant' && !selectedUserId) return false;
    return confirmationText === 'DELETE_ALL_DATA';
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-xl shadow-xl w-full max-w-md">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 bg-red-100 rounded-lg flex items-center justify-center">
              <AlertTriangle className="w-5 h-5 text-red-600" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-gray-900">Clear Database</h2>
              <p className="text-sm text-gray-500">{getDatabaseDisplayName()}</p>
            </div>
          </div>
          <button
            onClick={handleClose}
            className="p-2 rounded-lg border border-gray-300 hover:bg-gray-50 transition-colors"
          >
            <X className="w-4 h-4 text-gray-500" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6">
          {confirmationStep === 1 && (
            <div className="space-y-4">
              {/* Warning */}
              <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                <div className="flex items-start space-x-3">
                  <AlertTriangle className="w-5 h-5 text-red-500 mt-0.5" />
                  <div>
                    <h3 className="text-sm font-medium text-red-800">Warning: Irreversible Action</h3>
                    <p className="text-sm text-red-700 mt-1">
                      {getWarningText()}
                    </p>
                  </div>
                </div>
              </div>

              {/* Database Info */}
              <div className="bg-gray-50 rounded-lg p-4">
                <h4 className="text-sm font-medium text-gray-900 mb-2">Database Information</h4>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-gray-600">Type:</span>
                    <span className="font-medium">{databaseInfo.type}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">Status:</span>
                    <span className={cn(
                      "font-medium",
                      databaseInfo.status === 'available' ? "text-green-600" : "text-red-600"
                    )}>
                      {databaseInfo.status}
                    </span>
                  </div>
                  {databaseType === 'qdrant' && databaseInfo.collection_names && (
                    <div className="flex justify-between">
                      <span className="text-gray-600">Collections:</span>
                      <span className="font-medium">{databaseInfo.collection_names.length}</span>
                    </div>
                  )}
                </div>
              </div>

              {/* Qdrant Collection Selection */}
              {databaseType === 'qdrant' && databaseInfo.collection_names && (
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Select Collection to Delete:
                  </label>
                  <select
                    value={selectedUserId}
                    onChange={(e) => setSelectedUserId(e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-red-500 focus:border-transparent"
                    required
                  >
                    <option value="">Choose a collection...</option>
                    {databaseInfo.collection_names.map((collection) => (
                      <option key={collection} value={collection}>
                        {collection}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Force Delete Option */}
              <div className="flex items-center space-x-2">
                <input
                  type="checkbox"
                  id="force-delete"
                  checked={forceDelete}
                  onChange={(e) => setForceDelete(e.target.checked)}
                  className="rounded border-gray-300 text-red-600 focus:ring-red-500"
                />
                <label htmlFor="force-delete" className="text-sm text-gray-700">
                  Force delete (skip size checks for large datasets)
                </label>
              </div>
            </div>
          )}

          {confirmationStep === 2 && (
            <div className="space-y-4">
              <div className="bg-orange-50 border border-orange-200 rounded-lg p-4">
                <div className="flex items-start space-x-3">
                  <AlertTriangle className="w-5 h-5 text-orange-500 mt-0.5" />
                  <div>
                    <h3 className="text-sm font-medium text-orange-800">Final Confirmation Required</h3>
                    <p className="text-sm text-orange-700 mt-1">
                      Type <code className="bg-orange-100 px-1 rounded">DELETE_ALL_DATA</code> to confirm deletion.
                    </p>
                  </div>
                </div>
              </div>

              {databaseType === 'qdrant' && (
                <div className="bg-gray-50 rounded-lg p-3">
                  <p className="text-sm text-gray-700">
                    <strong>Selected Collection:</strong> {selectedUserId}
                  </p>
                </div>
              )}

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Confirmation Text:
                </label>
                <input
                  type="text"
                  value={confirmationText}
                  onChange={(e) => setConfirmationText(e.target.value)}
                  placeholder="Type DELETE_ALL_DATA"
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-red-500 focus:border-transparent"
                  autoComplete="off"
                />
              </div>
            </div>
          )}

          {confirmationStep === 3 && lastResult && (
            <div className="space-y-4">
              {lastResult.status === 'cleared' ? (
                <div className="bg-green-50 border border-green-200 rounded-lg p-4">
                  <div className="flex items-start space-x-3">
                    <CheckCircle className="w-5 h-5 text-green-500 mt-0.5" />
                    <div>
                      <h3 className="text-sm font-medium text-green-800">Database Cleared Successfully</h3>
                      <p className="text-sm text-green-700 mt-1">{lastResult.message}</p>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                  <div className="flex items-start space-x-3">
                    <Database className="w-5 h-5 text-blue-500 mt-0.5" />
                    <div>
                      <h3 className="text-sm font-medium text-blue-800">No Data Found</h3>
                      <p className="text-sm text-blue-700 mt-1">{lastResult.message}</p>
                    </div>
                  </div>
                </div>
              )}

              <div className="bg-gray-50 rounded-lg p-3">
                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div>
                    <span className="text-gray-600">Records Deleted:</span>
                    <span className="ml-2 font-medium">
                      {lastResult.deleted_records || lastResult.deleted_points || 0}
                    </span>
                  </div>
                  <div>
                    <span className="text-gray-600">Total Before:</span>
                    <span className="ml-2 font-medium">{lastResult.total_before || 0}</span>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Error Display */}
          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-4 mt-4">
              <div className="flex items-start space-x-3">
                <XCircle className="w-5 h-5 text-red-500 mt-0.5" />
                <div>
                  <h3 className="text-sm font-medium text-red-800">Error</h3>
                  <p className="text-sm text-red-700 mt-1">{error}</p>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end space-x-2 p-6 border-t border-gray-200">
          {confirmationStep === 1 && (
            <>
              <button
                onClick={handleClose}
                className="px-4 py-2 text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmClick}
                disabled={databaseType === 'qdrant' && !selectedUserId}
                className="px-4 py-2 bg-orange-600 text-white rounded-lg hover:bg-orange-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                Continue
              </button>
            </>
          )}

          {confirmationStep === 2 && (
            <>
              <button
                onClick={() => setConfirmationStep(1)}
                className="px-4 py-2 text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
                disabled={isClearing}
              >
                Back
              </button>
              <button
                onClick={handleConfirmClick}
                disabled={!isStep2Valid() || isClearing}
                className="flex items-center space-x-2 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {isClearing ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>Clearing...</span>
                  </>
                ) : (
                  <>
                    <Trash2 className="w-4 h-4" />
                    <span>Clear Database</span>
                  </>
                )}
              </button>
            </>
          )}

          {confirmationStep === 3 && (
            <button
              onClick={handleClose}
              className="px-4 py-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition-colors"
            >
              Close
            </button>
          )}
        </div>
      </div>
    </div>
  );
}; 