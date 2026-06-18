// Broadcast service for client API calls
import { AuthService } from './auth'
import { API_CONFIG } from '../config/api.config'

const API_BASE = API_CONFIG.BROADCAST.BASE

export interface Broadcast {
  broadcast_id: string
  title: string
  content: string
  priority: 'low' | 'normal' | 'high' | 'urgent'
  created_at: string
  expires_at?: string
  delivery_status: 'delivered' | 'read'
  delivered_at: string
  read_at?: string
  metadata: Record<string, any>
}

export interface BroadcastListResponse {
  broadcasts: Broadcast[]
  total_count: number
  unread_count: number
}

export class BroadcastService {
  /**
   * Fetch user's broadcasts
   */
  static async fetchBroadcasts(status?: 'delivered' | 'read'): Promise<BroadcastListResponse> {
    const headers = AuthService.getAuthHeaders()

    if (!headers.Authorization) {
      throw new Error('Not authenticated')
    }

    const params = new URLSearchParams()
    if (status) params.append('status', status)

    const url = `${API_BASE}/client/broadcasts${params.toString() ? `?${params.toString()}` : ''}`

    const response = await fetch(url, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
        ...headers
      }
    })

    if (!response.ok) {
      if (response.status === 401) {
        throw new Error('Authentication expired')
      }
      const error = await response.json().catch(() => ({}))
      throw new Error(error.detail || 'Failed to fetch broadcasts')
    }

    return response.json()
  }

  /**
   * Get unread broadcast count
   */
  static async getUnreadCount(): Promise<number> {
    const headers = AuthService.getAuthHeaders()

    if (!headers.Authorization) {
      return 0
    }

    try {
      const response = await fetch(`${API_CONFIG.BROADCAST.BASE}/client/broadcasts/unread/count`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          ...headers
        }
      })

      if (!response.ok) {
        console.error('Failed to fetch unread count')
        return 0
      }

      const data = await response.json()
      return data.unread_count || 0
    } catch (error) {
      console.error('Error fetching unread count:', error)
      return 0
    }
  }

  /**
   * Get single broadcast detail
   */
  static async getBroadcast(broadcastId: string): Promise<Broadcast> {
    const headers = AuthService.getAuthHeaders()

    if (!headers.Authorization) {
      throw new Error('Not authenticated')
    }

    const response = await fetch(`${API_CONFIG.BROADCAST.BASE}/client/broadcasts/${broadcastId}`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
        ...headers
      }
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({}))
      throw new Error(error.detail || 'Failed to fetch broadcast')
    }

    return response.json()
  }

  /**
   * Mark broadcast as read
   */
  static async markAsRead(broadcastId: string): Promise<boolean> {
    const headers = AuthService.getAuthHeaders()

    if (!headers.Authorization) {
      return false
    }

    try {
      const response = await fetch(`${API_CONFIG.BROADCAST.BASE}/client/broadcasts/${broadcastId}/read`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...headers
        }
      })

      return response.ok
    } catch (error) {
      console.error('Error marking broadcast as read:', error)
      return false
    }
  }

  /**
   * Mark all broadcasts as read
   */
  static async markAllAsRead(): Promise<{ marked_count: number }> {
    const headers = AuthService.getAuthHeaders()

    if (!headers.Authorization) {
      throw new Error('Not authenticated')
    }

    const response = await fetch(`${API_CONFIG.BROADCAST.BASE}/client/broadcasts/mark-all-read`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...headers
      }
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({}))
      throw new Error(error.detail || 'Failed to mark all as read')
    }

    return response.json()
  }

  /**
   * Get priority color class
   */
  static getPriorityColor(priority: string): string {
    switch (priority) {
      case 'urgent': return 'text-red-500'
      case 'high': return 'text-orange-500'
      case 'normal': return 'text-blue-500'
      case 'low': return 'text-gray-400'
      default: return 'text-gray-500'
    }
  }

  /**
   * Get priority icon
   */
  static getPriorityIcon(priority: string): string {
    switch (priority) {
      case 'urgent': return '🚨'
      case 'high': return '⚠️'
      case 'normal': return 'ℹ️'
      case 'low': return '💡'
      default: return '📢'
    }
  }

  /**
   * Format broadcast date
   */
  static formatDate(dateString: string): string {
    const date = new Date(dateString)
    const now = new Date()
    const diffMs = now.getTime() - date.getTime()
    const diffMins = Math.floor(diffMs / 60000)
    const diffHours = Math.floor(diffMs / 3600000)
    const diffDays = Math.floor(diffMs / 86400000)

    if (diffMins < 1) return 'Just now'
    if (diffMins < 60) return `${diffMins}m ago`
    if (diffHours < 24) return `${diffHours}h ago`
    if (diffDays < 7) return `${diffDays}d ago`

    return date.toLocaleDateString()
  }
}