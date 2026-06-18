import React, { useState, useEffect } from 'react';
import { X, User, Star, Calendar, MessageSquare, Clock, Mail } from 'lucide-react';
import { feedbackService, type FeedbackDetail } from '../services/feedbackService';

interface FeedbackDetailsProps {
  feedbackId: string;
  onClose: () => void;
}

export const FeedbackDetails: React.FC<FeedbackDetailsProps> = ({ feedbackId, onClose }) => {
  const [detail, setDetail] = useState<FeedbackDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadDetail();
  }, [feedbackId]);

  const loadDetail = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await feedbackService.getFeedbackDetail(feedbackId);
      setDetail(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load feedback details');
    } finally {
      setLoading(false);
    }
  };

  const getFeedbackTypeLabel = (type?: string) => {
    if (!type) return 'N/A';
    const labels: Record<string, string> = {
      helpful: 'Helpful',
      not_helpful: 'Not Helpful',
      wrong: 'Incorrect',
      incomplete: 'Incomplete',
      other: 'Other'
    };
    return labels[type] || type;
  };

  const getFeedbackTypeColor = (type?: string) => {
    if (!type) return 'bg-gray-100 text-gray-800';
    const colors: Record<string, string> = {
      helpful: 'bg-green-100 text-green-800',
      not_helpful: 'bg-red-100 text-red-800',
      wrong: 'bg-orange-100 text-orange-800',
      incomplete: 'bg-yellow-100 text-yellow-800',
      other: 'bg-gray-100 text-gray-800'
    };
    return colors[type] || 'bg-gray-100 text-gray-800';
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-lg shadow-xl max-w-4xl w-full max-h-[90vh] overflow-hidden">
        {/* Header */}
        <div className="bg-gray-50 px-6 py-4 border-b border-gray-200 flex items-center justify-between">
          <h2 className="text-xl font-semibold text-gray-900">Feedback Details</h2>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-500"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        {/* Content */}
        <div className="overflow-y-auto" style={{ maxHeight: 'calc(90vh - 80px)' }}>
          {loading ? (
            <div className="flex items-center justify-center h-64">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
            </div>
          ) : error ? (
            <div className="flex items-center justify-center h-64">
              <div className="text-center">
                <p className="text-red-500 mb-4">{error}</p>
                <button
                  onClick={loadDetail}
                  className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700"
                >
                  Retry
                </button>
              </div>
            </div>
          ) : detail ? (
            <div className="p-6 space-y-6">
              {/* Main Feedback Info */}
              <div className="bg-white border border-gray-200 rounded-lg p-6">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">Feedback Information</h3>

                <div className="grid grid-cols-2 gap-6">
                  <div>
                    <label className="block text-sm font-medium text-gray-500 mb-1">
                      Feedback ID
                    </label>
                    <p className="text-sm text-gray-900 font-mono">
                      {detail.feedback.id}
                    </p>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-500 mb-1">
                      Conversation ID
                    </label>
                    <p className="text-sm text-gray-900 font-mono">
                      {detail.feedback.conversation_id}
                    </p>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-500 mb-1">
                      Rating
                    </label>
                    <div className="flex items-center space-x-2">
                      <span className="text-2xl font-bold text-gray-900">
                        {detail.feedback.rating}
                      </span>
                      <div className="flex">
                        {[...Array(5)].map((_, i) => (
                          <Star
                            key={i}
                            className={`w-5 h-5 ${
                              i < detail.feedback.rating
                                ? 'text-yellow-400 fill-current'
                                : 'text-gray-300'
                            }`}
                          />
                        ))}
                      </div>
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-500 mb-1">
                      Feedback Type
                    </label>
                    <span className={`inline-block px-3 py-1 text-sm font-medium rounded-full ${
                      getFeedbackTypeColor(detail.feedback.feedback_type)
                    }`}>
                      {getFeedbackTypeLabel(detail.feedback.feedback_type)}
                    </span>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-500 mb-1">
                      Created At
                    </label>
                    <div className="flex items-center text-sm text-gray-900">
                      <Calendar className="w-4 h-4 mr-1 text-gray-400" />
                      {new Date(detail.feedback.created_at).toLocaleString()}
                    </div>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-500 mb-1">
                      Updated At
                    </label>
                    <div className="flex items-center text-sm text-gray-900">
                      <Clock className="w-4 h-4 mr-1 text-gray-400" />
                      {new Date(detail.feedback.updated_at).toLocaleString()}
                    </div>
                  </div>
                </div>

                {detail.feedback.feedback_text && (
                  <div className="mt-4">
                    <label className="block text-sm font-medium text-gray-500 mb-1">
                      Feedback Text
                    </label>
                    <div className="bg-gray-50 rounded-lg p-4">
                      <p className="text-sm text-gray-900 whitespace-pre-wrap">
                        {detail.feedback.feedback_text}
                      </p>
                    </div>
                  </div>
                )}

                {detail.feedback.metadata && Object.keys(detail.feedback.metadata).length > 0 && (
                  <div className="mt-4">
                    <label className="block text-sm font-medium text-gray-500 mb-1">
                      Metadata
                    </label>
                    <div className="bg-gray-50 rounded-lg p-4">
                      <pre className="text-xs text-gray-900 overflow-x-auto">
                        {JSON.stringify(detail.feedback.metadata, null, 2)}
                      </pre>
                    </div>
                  </div>
                )}
              </div>

              {/* User Information */}
              <div className="bg-white border border-gray-200 rounded-lg p-6">
                <h3 className="text-lg font-semibold text-gray-900 mb-4">User Information</h3>

                <div className="grid grid-cols-2 gap-6">
                  <div>
                    <label className="block text-sm font-medium text-gray-500 mb-1">
                      User ID
                    </label>
                    <p className="text-sm text-gray-900 font-mono">
                      {detail.user.user_id}
                    </p>
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-500 mb-1">
                      Username
                    </label>
                    <div className="flex items-center text-sm text-gray-900">
                      <User className="w-4 h-4 mr-1 text-gray-400" />
                      {detail.user.username}
                    </div>
                  </div>

                  {detail.user.email && (
                    <div>
                      <label className="block text-sm font-medium text-gray-500 mb-1">
                        Email
                      </label>
                      <div className="flex items-center text-sm text-gray-900">
                        <Mail className="w-4 h-4 mr-1 text-gray-400" />
                        {detail.user.email}
                      </div>
                    </div>
                  )}

                  {detail.user.member_since && (
                    <div>
                      <label className="block text-sm font-medium text-gray-500 mb-1">
                        Member Since
                      </label>
                      <div className="flex items-center text-sm text-gray-900">
                        <Calendar className="w-4 h-4 mr-1 text-gray-400" />
                        {new Date(detail.user.member_since).toLocaleDateString()}
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Recent Feedbacks */}
              {detail.user_recent_feedbacks.length > 0 && (
                <div className="bg-white border border-gray-200 rounded-lg p-6">
                  <h3 className="text-lg font-semibold text-gray-900 mb-4">
                    Recent Feedbacks from This User
                  </h3>

                  <div className="space-y-3">
                    {detail.user_recent_feedbacks.map((fb) => (
                      <div
                        key={fb.id}
                        className="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
                      >
                        <div className="flex items-center space-x-4">
                          <div className="flex items-center">
                            <span className="text-lg font-bold text-gray-900 mr-2">
                              {fb.rating}
                            </span>
                            <div className="flex">
                              {[...Array(5)].map((_, i) => (
                                <Star
                                  key={i}
                                  className={`w-4 h-4 ${
                                    i < fb.rating
                                      ? 'text-yellow-400 fill-current'
                                      : 'text-gray-300'
                                  }`}
                                />
                              ))}
                            </div>
                          </div>

                          {fb.feedback_type && (
                            <span className={`px-2 py-1 text-xs font-medium rounded-full ${
                              getFeedbackTypeColor(fb.feedback_type)
                            }`}>
                              {getFeedbackTypeLabel(fb.feedback_type)}
                            </span>
                          )}
                        </div>

                        <div className="text-sm text-gray-500">
                          {new Date(fb.created_at).toLocaleDateString()}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};