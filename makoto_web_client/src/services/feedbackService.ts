/**
 * Feedback Service
 * Handles all feedback-related API calls to the broker
 */

import { AuthService } from '../utils/auth'
import { API_CONFIG } from '../config/api.config'

const API_BASE_URL = API_CONFIG.FEEDBACK.BASE

export interface FeedbackSubmit {
  conversation_id: string
  rating: number  // 1-5
  feedback_type?: 'helpful' | 'not_helpful' | 'wrong' | 'incomplete' | 'other'
  feedback_text?: string
  metadata?: Record<string, any>
}

export interface FeedbackResponse {
  id: string
  conversation_id: string
  user_id: string
  rating: number
  feedback_type?: string
  feedback_text?: string
  metadata?: Record<string, any>
  created_at: string
  updated_at: string
}

export interface FeedbackStats {
  user_id: string
  total_feedbacks: number
  average_rating?: number
  rating_distribution: Record<string, number>
  feedback_types: Record<string, number>
  last_feedback_date?: string
}

class FeedbackService {
  private getAuthHeaders(): HeadersInit {
    const token = AuthService.getAccessToken()
    if (!token) {
      throw new Error('No authentication token available')
    }

    return {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`
    }
  }

  /**
   * Submit or update feedback for a conversation
   */
  async submitFeedback(feedback: FeedbackSubmit): Promise<{ status: string; message: string; feedback_id?: string }> {
    const response = await fetch(`${API_CONFIG.FEEDBACK.BASE}/client/feedback/conversation`, {
      method: 'POST',
      headers: this.getAuthHeaders(),
      body: JSON.stringify(feedback)
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Failed to submit feedback' }))
      throw new Error(error.detail || 'Failed to submit feedback')
    }

    return response.json()
  }

  /**
   * Get feedback for a specific conversation
   */
  async getConversationFeedback(conversationId: string): Promise<FeedbackResponse | null> {
    const response = await fetch(`${API_CONFIG.FEEDBACK.BASE}/client/feedback/conversation/${conversationId}`, {
      method: 'GET',
      headers: this.getAuthHeaders()
    })

    if (!response.ok) {
      if (response.status === 404) {
        return null  // No feedback exists yet
      }
      const error = await response.json().catch(() => ({ detail: 'Failed to fetch feedback' }))
      throw new Error(error.detail || 'Failed to fetch feedback')
    }

    const data = await response.json()
    return data || null
  }

  /**
   * Get user's feedback history
   */
  async getFeedbackHistory(limit: number = 20, offset: number = 0): Promise<{
    feedbacks: FeedbackResponse[]
    total: number
    has_more: boolean
  }> {
    const params = new URLSearchParams({
      limit: limit.toString(),
      offset: offset.toString()
    })

    const response = await fetch(`${API_CONFIG.FEEDBACK.BASE}/client/feedback/history?${params}`, {
      method: 'GET',
      headers: this.getAuthHeaders()
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Failed to fetch feedback history' }))
      throw new Error(error.detail || 'Failed to fetch feedback history')
    }

    return response.json()
  }

  /**
   * Get user's feedback statistics
   */
  async getFeedbackStats(): Promise<FeedbackStats> {
    const response = await fetch(`${API_CONFIG.FEEDBACK.BASE}/client/feedback/stats`, {
      method: 'GET',
      headers: this.getAuthHeaders()
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Failed to fetch feedback stats' }))
      throw new Error(error.detail || 'Failed to fetch feedback stats')
    }

    return response.json()
  }

  /**
   * Update existing feedback
   */
  async updateFeedback(feedbackId: string, update: Partial<FeedbackSubmit>): Promise<{ status: string; message: string }> {
    const response = await fetch(`${API_CONFIG.FEEDBACK.BASE}/client/feedback/${feedbackId}`, {
      method: 'PUT',
      headers: this.getAuthHeaders(),
      body: JSON.stringify(update)
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Failed to update feedback' }))
      throw new Error(error.detail || 'Failed to update feedback')
    }

    return response.json()
  }

  /**
   * Delete feedback
   */
  async deleteFeedback(feedbackId: string): Promise<{ status: string; message: string }> {
    const response = await fetch(`${API_CONFIG.FEEDBACK.BASE}/client/feedback/${feedbackId}`, {
      method: 'DELETE',
      headers: this.getAuthHeaders()
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Failed to delete feedback' }))
      throw new Error(error.detail || 'Failed to delete feedback')
    }

    return response.json()
  }
}

export const feedbackService = new FeedbackService()