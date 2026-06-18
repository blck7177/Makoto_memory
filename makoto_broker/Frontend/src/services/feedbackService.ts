/**
 * Feedback Service for Admin
 * Handles all feedback-related API calls with HMAC authentication
 */

import { useAdminAuthStore } from '../stores/adminAuthStore';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080';

// Types
export interface FeedbackItem {
  id: string;
  conversation_id: string;
  user_id: string;
  rating: number;
  feedback_type?: string;
  feedback_text?: string;
  metadata?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface FeedbackListResponse {
  feedbacks: FeedbackItem[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface FeedbackStats {
  total_feedbacks: number;
  average_rating: number;
  unique_users: number;
  unique_conversations: number;
  rating_distribution: Record<string, number>;
  feedback_types: Record<string, number>;
  daily_trend: Array<{
    date: string;
    count: number;
    average_rating: number;
  }>;
  top_users: Array<{
    user_id: string;
    username: string;
    feedback_count: number;
    average_rating: number;
  }>;
  generated_at: string;
}

export interface FeedbackDetail {
  feedback: FeedbackItem;
  user: {
    user_id: string;
    username: string;
    email?: string;
    member_since?: string;
  };
  user_recent_feedbacks: Array<{
    id: string;
    conversation_id: string;
    rating: number;
    feedback_type?: string;
    created_at: string;
  }>;
}

export interface FeedbackFilters {
  conversation_id?: string;
  user_id?: string;
  min_rating?: number;
  max_rating?: number;
  feedback_type?: string;
  start_date?: string;
  end_date?: string;
}

class FeedbackService {
  private getHeaders(method: string, path: string, body?: any): HeadersInit {
    const authHeaders = useAdminAuthStore.getState().getAuthHeaders(method, path, body);
    return {
      'Content-Type': 'application/json',
      ...authHeaders
    };
  }

  /**
   * Get list of feedbacks with filters
   */
  async getFeedbackList(
    limit: number = 50,
    offset: number = 0,
    filters?: FeedbackFilters
  ): Promise<FeedbackListResponse> {
    const params = new URLSearchParams({
      limit: limit.toString(),
      offset: offset.toString()
    });

    // Add filters to params
    if (filters) {
      if (filters.conversation_id) params.append('conversation_id', filters.conversation_id);
      if (filters.user_id) params.append('user_id', filters.user_id);
      if (filters.min_rating) params.append('min_rating', filters.min_rating.toString());
      if (filters.max_rating) params.append('max_rating', filters.max_rating.toString());
      if (filters.feedback_type) params.append('feedback_type', filters.feedback_type);
      if (filters.start_date) params.append('start_date', filters.start_date);
      if (filters.end_date) params.append('end_date', filters.end_date);
    }

    const path = `/admin/feedback/list?${params}`;
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'GET',
      headers: this.getHeaders('GET', path)
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Failed to fetch feedbacks' }));
      throw new Error(error.detail || 'Failed to fetch feedbacks');
    }

    return response.json();
  }

  /**
   * Get feedback statistics
   */
  async getFeedbackStats(filters?: {
    user_id?: string;
    start_date?: string;
    end_date?: string;
  }): Promise<FeedbackStats> {
    const params = new URLSearchParams();

    if (filters) {
      if (filters.user_id) params.append('user_id', filters.user_id);
      if (filters.start_date) params.append('start_date', filters.start_date);
      if (filters.end_date) params.append('end_date', filters.end_date);
    }

    const path = `/admin/feedback/stats?${params}`;
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'GET',
      headers: this.getHeaders('GET', path)
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Failed to fetch statistics' }));
      throw new Error(error.detail || 'Failed to fetch statistics');
    }

    return response.json();
  }

  /**
   * Get detailed feedback information
   */
  async getFeedbackDetail(feedbackId: string): Promise<FeedbackDetail> {
    const path = `/admin/feedback/${feedbackId}`;
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'GET',
      headers: this.getHeaders('GET', path)
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Failed to fetch feedback detail' }));
      throw new Error(error.detail || 'Failed to fetch feedback detail');
    }

    return response.json();
  }

  /**
   * Get all feedbacks from a specific user
   */
  async getUserFeedbacks(
    userId: string,
    limit: number = 20,
    offset: number = 0
  ): Promise<FeedbackListResponse> {
    const params = new URLSearchParams({
      limit: limit.toString(),
      offset: offset.toString()
    });

    const path = `/admin/feedback/user/${userId}?${params}`;
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'GET',
      headers: this.getHeaders('GET', path)
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Failed to fetch user feedbacks' }));
      throw new Error(error.detail || 'Failed to fetch user feedbacks');
    }

    return response.json();
  }

  /**
   * Delete a feedback (use with caution)
   */
  async deleteFeedback(feedbackId: string): Promise<{ status: string; message: string }> {
    const path = `/admin/feedback/${feedbackId}`;
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'DELETE',
      headers: this.getHeaders('DELETE', path)
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Failed to delete feedback' }));
      throw new Error(error.detail || 'Failed to delete feedback');
    }

    return response.json();
  }

  /**
   * Export feedbacks as CSV
   */
  async exportFeedbacks(filters?: FeedbackFilters): Promise<Blob> {
    // First get all feedbacks
    const allFeedbacks: FeedbackItem[] = [];
    let offset = 0;
    const limit = 100;
    let hasMore = true;

    while (hasMore) {
      const response = await this.getFeedbackList(limit, offset, filters);
      allFeedbacks.push(...response.feedbacks);
      hasMore = response.has_more;
      offset += limit;
    }

    // Convert to CSV
    const headers = ['ID', 'User ID', 'Conversation ID', 'Rating', 'Type', 'Text', 'Created At', 'Updated At'];
    const csvContent = [
      headers.join(','),
      ...allFeedbacks.map(fb => [
        fb.id,
        fb.user_id,
        fb.conversation_id,
        fb.rating.toString(),
        fb.feedback_type || '',
        `"${(fb.feedback_text || '').replace(/"/g, '""')}"`,
        fb.created_at,
        fb.updated_at
      ].join(','))
    ].join('\n');

    return new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  }
}

export const feedbackService = new FeedbackService();