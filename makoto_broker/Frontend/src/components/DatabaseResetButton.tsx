import React, { useState } from 'react';
import { Trash2, AlertTriangle, X } from 'lucide-react';
import { brokerApi } from '../services/api';

interface DatabaseResetButtonProps {
  onReset?: () => void;
}

export const DatabaseResetButton: React.FC<DatabaseResetButtonProps> = ({ onReset }) => {
  const [showModal, setShowModal] = useState(false);
  const [confirmText, setConfirmText] = useState('');
  const [isResetting, setIsResetting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<{ user_mappings: number; containers: number } | null>(null);

  const handleReset = async () => {
    if (confirmText !== 'RESET ALL DATABASES') {
      setError('Please type the confirmation text exactly as shown');
      return;
    }

    try {
      setIsResetting(true);
      setError(null);
      
      // TODO: Implement resetDatabases method in brokerApi
      throw new Error('resetDatabases method not implemented');

      // Unreachable code - will be fixed when resetDatabases is implemented
      // const result = await brokerApi.resetDatabases();
      // setSuccess(result.deleted);
      
      // Call the onReset callback after a short delay to show success message
      setTimeout(() => {
        setShowModal(false);
        setConfirmText('');
        setSuccess(null);
        if (onReset) {
          onReset();
        }
      }, 2000);
      
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reset databases');
    } finally {
      setIsResetting(false);
    }
  };

  const closeModal = () => {
    if (!isResetting) {
      setShowModal(false);
      setConfirmText('');
      setError(null);
      setSuccess(null);
    }
  };

  return (
    <>
      <button
        onClick={() => setShowModal(true)}
        className="px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700 transition-colors flex items-center gap-2"
      >
        <Trash2 className="h-4 w-4" />
        Reset All Databases
      </button>

      {showModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl max-w-md w-full mx-4">
            <div className="p-6">
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-3">
                  <div className="p-2 bg-red-100 rounded-full">
                    <AlertTriangle className="h-6 w-6 text-red-600" />
                  </div>
                  <h3 className="text-xl font-bold text-gray-900">Reset All Databases</h3>
                </div>
                <button
                  onClick={closeModal}
                  disabled={isResetting}
                  className="text-gray-400 hover:text-gray-600 disabled:opacity-50"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>

              {!success ? (
                <>
                  <div className="mb-6">
                    <p className="text-gray-700 mb-4">
                      This action will permanently delete:
                    </p>
                    <ul className="list-disc list-inside space-y-1 text-gray-600 mb-4">
                      <li>All user-container mappings</li>
                      <li>All container registrations</li>
                      <li>All container reports</li>
                    </ul>
                    <div className="p-3 bg-red-50 border border-red-200 rounded-md">
                      <p className="text-red-800 font-semibold text-sm">
                        ⚠️ This action cannot be undone!
                      </p>
                    </div>
                  </div>

                  <div className="mb-6">
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      To confirm, type: <span className="font-mono font-bold">RESET ALL DATABASES</span>
                    </label>
                    <input
                      type="text"
                      value={confirmText}
                      onChange={(e) => setConfirmText(e.target.value)}
                      disabled={isResetting}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-red-500 focus:border-red-500 disabled:opacity-50"
                      placeholder="Type confirmation text here"
                    />
                  </div>

                  {error && (
                    <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-md">
                      <p className="text-red-800 text-sm">{error}</p>
                    </div>
                  )}

                  <div className="flex gap-3">
                    <button
                      onClick={closeModal}
                      disabled={isResetting}
                      className="flex-1 px-4 py-2 bg-gray-200 text-gray-800 rounded hover:bg-gray-300 transition-colors disabled:opacity-50"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleReset}
                      disabled={isResetting || confirmText !== 'RESET ALL DATABASES'}
                      className="flex-1 px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {isResetting ? 'Resetting...' : 'Reset Databases'}
                    </button>
                  </div>
                </>
              ) : (
                <div className="text-center py-4">
                  <div className="mb-4">
                    <div className="inline-flex items-center justify-center w-12 h-12 bg-green-100 rounded-full mb-3">
                      <svg className="w-6 h-6 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                      </svg>
                    </div>
                    <h4 className="text-lg font-semibold text-gray-900 mb-2">Reset Successful!</h4>
                    <p className="text-gray-600">
                      Deleted {success.user_mappings} user mappings and {success.containers} containers.
                    </p>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
};