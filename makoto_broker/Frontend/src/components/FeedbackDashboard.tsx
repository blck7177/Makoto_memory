import React, { useState, useEffect } from 'react';
import {
  MessageSquare,
  Star,
  User,
  Calendar,
  Filter,
  Download,
  RefreshCw,
  ChevronRight,
  ChevronLeft,
  Search,
  Trash2,
  Eye,
  TrendingUp,
  TrendingDown,
  Minus,
  ThumbsUp,
  ThumbsDown,
  Clock,
  AlertCircle,
  BarChart
} from 'lucide-react';
import { feedbackService, type FeedbackItem, type FeedbackFilters } from '../services/feedbackService';
import { FeedbackDetails } from './FeedbackDetails';
import { formatTimeAgoLocal } from '../utils/helpers';
import { cn } from '../utils/helpers';
import {
  PageLayout,
  PageHeader,
  Card,
  PageSection,
  StatCard,
  StatusBadge
} from './common';

export const FeedbackDashboard: React.FC = () => {
  const [feedbacks, setFeedbacks] = useState<FeedbackItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(20);
  const [hasMore, setHasMore] = useState(false);

  // Filters
  const [filters, setFilters] = useState<FeedbackFilters>({});
  const [showFilters, setShowFilters] = useState(false);
  const [searchConversationId, setSearchConversationId] = useState('');
  const [searchUserId, setSearchUserId] = useState('');
  const [selectedRating, setSelectedRating] = useState<number | null>(null);
  const [selectedType, setSelectedType] = useState<string>('');

  // Details modal
  const [selectedFeedback, setSelectedFeedback] = useState<FeedbackItem | null>(null);
  const [showDetails, setShowDetails] = useState(false);

  // Stats
  const [averageRating, setAverageRating] = useState(0);

  useEffect(() => {
    loadFeedbacks();
  }, [page, filters]);

  const loadFeedbacks = async () => {
    try {
      setLoading(true);
      setError(null);

      const offset = (page - 1) * pageSize;
      const response = await feedbackService.getFeedbackList(pageSize, offset, filters);

      setFeedbacks(response.feedbacks);
      setTotal(response.total);
      setHasMore(response.has_more);

      // Calculate average rating
      if (response.feedbacks.length > 0) {
        const avg = response.feedbacks.reduce((sum, fb) => sum + fb.rating, 0) / response.feedbacks.length;
        setAverageRating(avg);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load feedbacks');
    } finally {
      setLoading(false);
    }
  };

  const handleApplyFilters = () => {
    const newFilters: FeedbackFilters = {};

    if (searchConversationId) newFilters.conversation_id = searchConversationId;
    if (searchUserId) newFilters.user_id = searchUserId;
    if (selectedRating) {
      newFilters.min_rating = selectedRating;
      newFilters.max_rating = selectedRating;
    }
    if (selectedType) newFilters.feedback_type = selectedType;

    setFilters(newFilters);
    setPage(1);
  };

  const handleClearFilters = () => {
    setFilters({});
    setSearchConversationId('');
    setSearchUserId('');
    setSelectedRating(null);
    setSelectedType('');
    setPage(1);
  };

  const handleExport = async () => {
    try {
      const blob = await feedbackService.exportFeedbacks(filters);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `feedback_export_${new Date().toISOString().split('T')[0]}.csv`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      alert('Failed to export feedbacks');
    }
  };

  const handleDeleteFeedback = async (feedbackId: string) => {
    if (!confirm('Are you sure you want to delete this feedback?')) return;

    try {
      await feedbackService.deleteFeedback(feedbackId);
      loadFeedbacks();
    } catch (err) {
      alert('Failed to delete feedback');
    }
  };

  const handleShowDetails = (feedback: FeedbackItem) => {
    setSelectedFeedback(feedback);
    setShowDetails(true);
  };

  const getRatingIcon = (rating: number) => {
    if (rating >= 4) return TrendingUp;
    if (rating === 3) return Minus;
    return TrendingDown;
  };

  const getRatingColor = (rating: number) => {
    if (rating >= 4) return 'text-green-600 bg-green-50';
    if (rating === 3) return 'text-yellow-600 bg-yellow-50';
    return 'text-red-600 bg-red-50';
  };

  // Calculate statistics
  const stats = {
    total: total,
    positive: feedbacks.filter(f => f.rating >= 4).length,
    neutral: feedbacks.filter(f => f.rating === 3).length,
    negative: feedbacks.filter(f => f.rating <= 2).length,
  };

  const totalPages = Math.ceil(total / pageSize);

  return (
    <PageLayout>
      <PageHeader
        title="Feedback Management"
        subtitle="Monitor and analyze user feedback"
        icon={MessageSquare}
        iconGradient="from-green-500 to-teal-600"
        dataCount={`${total} feedbacks`}
        actions={
          <div className="flex items-center space-x-3">
            <button
              onClick={handleExport}
              className="flex items-center space-x-2 px-4 py-2 bg-white border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors"
            >
              <Download className="w-4 h-4" />
              <span>Export</span>
            </button>
            <button
              onClick={loadFeedbacks}
              disabled={loading}
              className="flex items-center space-x-2 px-4 py-2 bg-white border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 disabled:opacity-50 transition-colors"
            >
              <RefreshCw className={cn("w-4 h-4", loading && "animate-spin")} />
              <span>Refresh</span>
            </button>
          </div>
        }
      />

      {/* Statistics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-6">
        <StatCard
          title="Total Feedback"
          value={total}
          icon={MessageSquare}
          iconColor="text-blue-600"
          iconBgColor="bg-blue-50"
        />
        <StatCard
          title="Average Rating"
          value={averageRating.toFixed(1)}
          icon={Star}
          iconColor="text-yellow-600"
          iconBgColor="bg-yellow-50"
          subtitle="Out of 5"
        />
        <StatCard
          title="Positive"
          value={stats.positive}
          icon={ThumbsUp}
          iconColor="text-green-600"
          iconBgColor="bg-green-50"
          subtitle="4-5 stars"
        />
        <StatCard
          title="Neutral"
          value={stats.neutral}
          icon={Minus}
          iconColor="text-gray-600"
          iconBgColor="bg-gray-50"
          subtitle="3 stars"
        />
        <StatCard
          title="Negative"
          value={stats.negative}
          icon={ThumbsDown}
          iconColor="text-red-600"
          iconBgColor="bg-red-50"
          subtitle="1-2 stars"
        />
      </div>

      {/* Filters */}
      <Card>
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <button
              onClick={() => setShowFilters(!showFilters)}
              className="text-sm text-primary-600 hover:text-primary-700 ml-auto"
            >
              {showFilters ? 'Hide' : 'Show'} Filters
            </button>
          </div>

          {showFilters && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Conversation ID
                  </label>
                  <input
                    type="text"
                    value={searchConversationId}
                    onChange={(e) => setSearchConversationId(e.target.value)}
                    placeholder="Enter conversation ID"
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    User ID
                  </label>
                  <input
                    type="text"
                    value={searchUserId}
                    onChange={(e) => setSearchUserId(e.target.value)}
                    placeholder="Enter user ID"
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Rating
                  </label>
                  <select
                    value={selectedRating || ''}
                    onChange={(e) => setSelectedRating(e.target.value ? parseInt(e.target.value) : null)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  >
                    <option value="">All Ratings</option>
                    <option value="5">5 Stars</option>
                    <option value="4">4 Stars</option>
                    <option value="3">3 Stars</option>
                    <option value="2">2 Stars</option>
                    <option value="1">1 Star</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Type
                  </label>
                  <select
                    value={selectedType}
                    onChange={(e) => setSelectedType(e.target.value)}
                    className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  >
                    <option value="">All Types</option>
                    <option value="conversation">Conversation</option>
                    <option value="feature">Feature</option>
                    <option value="general">General</option>
                  </select>
                </div>
              </div>
              <div className="flex justify-end space-x-3">
                <button
                  onClick={handleClearFilters}
                  className="px-4 py-2 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors"
                >
                  Clear
                </button>
                <button
                  onClick={handleApplyFilters}
                  className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
                >
                  Apply Filters
                </button>
              </div>
            </div>
          )}
        </div>
      </Card>

      {/* Feedback List */}
      <PageSection>
        {loading && !feedbacks.length ? (
          <Card>
            <div className="text-center py-8">
              <RefreshCw className="w-8 h-8 animate-spin mx-auto mb-2 text-gray-400" />
              <p className="text-gray-500">Loading feedback...</p>
            </div>
          </Card>
        ) : error ? (
          <Card>
            <div className="text-center py-8">
              <AlertCircle className="w-8 h-8 text-red-500 mx-auto mb-2" />
              <p className="text-gray-900 font-medium">Error loading feedback</p>
              <p className="text-gray-500 text-sm mt-1">{error}</p>
            </div>
          </Card>
        ) : feedbacks.length === 0 ? (
          <Card>
            <div className="text-center py-8 text-gray-500">
              No feedback found
            </div>
          </Card>
        ) : (
          <div className="space-y-4">
            {feedbacks.map((feedback) => {
              const RatingIcon = getRatingIcon(feedback.rating);

              return (
                <Card key={feedback.feedback_id} className="hover:shadow-lg transition-shadow">
                  <div className="p-6">
                    <div className="flex items-start justify-between">
                      <div className="flex items-start space-x-4 flex-1">
                        <div className={cn(
                          "w-10 h-10 rounded-lg flex items-center justify-center",
                          getRatingColor(feedback.rating)
                        )}>
                          <RatingIcon className="w-5 h-5" />
                        </div>
                        <div className="flex-1">
                          <div className="flex items-center space-x-3 mb-2">
                            <div className="flex items-center space-x-1">
                              {[...Array(5)].map((_, i) => (
                                <Star
                                  key={i}
                                  className={cn(
                                    "w-4 h-4",
                                    i < feedback.rating
                                      ? "text-yellow-500 fill-yellow-500"
                                      : "text-gray-300"
                                  )}
                                />
                              ))}
                            </div>
                            <span className="text-sm font-medium text-gray-900">
                              {feedback.rating}/5
                            </span>
                            <StatusBadge
                              status={feedback.feedback_type as any}
                              label={feedback.feedback_type}
                              size="xs"
                            />
                          </div>

                          {feedback.feedback_text && (
                            <p className="text-sm text-gray-700 mb-3 line-clamp-2">
                              {feedback.feedback_text}
                            </p>
                          )}

                          <div className="flex items-center space-x-4 text-sm text-gray-500">
                            <div className="flex items-center space-x-1">
                              <User className="w-4 h-4" />
                              <span>{feedback.username}</span>
                            </div>
                            <div className="flex items-center space-x-1">
                              <MessageSquare className="w-4 h-4" />
                              <span className="font-mono text-xs">
                                {feedback.conversation_id.slice(0, 8)}...
                              </span>
                            </div>
                            <div className="flex items-center space-x-1">
                              <Clock className="w-4 h-4" />
                              <span>{formatTimeAgoLocal(feedback.created_at)}</span>
                            </div>
                          </div>

                          {feedback.metadata && Object.keys(feedback.metadata).length > 0 && (
                            <div className="mt-2 flex items-center space-x-2">
                              <BarChart className="w-4 h-4 text-gray-400" />
                              <span className="text-xs text-gray-500">
                                {Object.keys(feedback.metadata).length} metadata fields
                              </span>
                            </div>
                          )}
                        </div>
                      </div>

                      <div className="flex items-center space-x-2">
                        <button
                          onClick={() => handleShowDetails(feedback)}
                          className="p-2 text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
                          title="View Details"
                        >
                          <Eye className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleDeleteFeedback(feedback.feedback_id)}
                          className="p-2 text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                          title="Delete"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <Card className="mt-4">
            <div className="flex items-center justify-between px-4 py-3">
              <div className="text-sm text-gray-600">
                Showing {(page - 1) * pageSize + 1} to {Math.min(page * pageSize, total)} of {total} results
              </div>
              <div className="flex items-center space-x-2">
                <button
                  onClick={() => setPage(page - 1)}
                  disabled={page === 1}
                  className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <span className="px-3 py-1 text-sm font-medium">
                  Page {page} of {totalPages}
                </span>
                <button
                  onClick={() => setPage(page + 1)}
                  disabled={!hasMore}
                  className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          </Card>
        )}
      </PageSection>

      {/* Details Modal */}
      {showDetails && selectedFeedback && (
        <FeedbackDetails
          feedback={selectedFeedback}
          onClose={() => setShowDetails(false)}
        />
      )}
    </PageLayout>
  );
};