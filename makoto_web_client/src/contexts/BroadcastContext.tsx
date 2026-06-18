import React, { createContext, useContext, useState, useCallback, useEffect } from 'react'
import { BroadcastService } from '../utils/broadcast'
import type { Broadcast, BroadcastListResponse } from '../utils/broadcast'
import { useAuth } from './AuthContext'

interface BroadcastContextType {
  broadcasts: Broadcast[]
  unreadCount: number
  loading: boolean
  error: string | null
  fetchBroadcasts: () => Promise<void>
  markAsRead: (broadcastId: string) => Promise<void>
  markAllAsRead: () => Promise<void>
  refreshUnreadCount: () => Promise<void>
}

const BroadcastContext = createContext<BroadcastContextType | undefined>(undefined)

export function BroadcastProvider({ children }: { children: React.ReactNode }) {
  const [broadcasts, setBroadcasts] = useState<Broadcast[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const { isAuthenticated } = useAuth()

  // Fetch broadcasts from server
  const fetchBroadcasts = useCallback(async () => {
    if (!isAuthenticated) {
      setBroadcasts([])
      setUnreadCount(0)
      return
    }

    setLoading(true)
    setError(null)

    try {
      const response: BroadcastListResponse = await BroadcastService.fetchBroadcasts()
      setBroadcasts(response.broadcasts)
      setUnreadCount(response.unread_count)
      console.log(`[BroadcastContext] Fetched ${response.broadcasts.length} broadcasts, ${response.unread_count} unread`)
    } catch (err) {
      console.error('[BroadcastContext] Failed to fetch broadcasts:', err)
      setError(err instanceof Error ? err.message : 'Failed to fetch broadcasts')
      setBroadcasts([])
      setUnreadCount(0)
    } finally {
      setLoading(false)
    }
  }, [isAuthenticated])

  // Refresh just the unread count
  const refreshUnreadCount = useCallback(async () => {
    if (!isAuthenticated) {
      setUnreadCount(0)
      return
    }

    try {
      const count = await BroadcastService.getUnreadCount()
      setUnreadCount(count)
    } catch (err) {
      console.error('[BroadcastContext] Failed to refresh unread count:', err)
    }
  }, [isAuthenticated])

  // Mark single broadcast as read
  const markAsRead = useCallback(async (broadcastId: string) => {
    try {
      const success = await BroadcastService.markAsRead(broadcastId)
      if (success) {
        // Update local state
        setBroadcasts(prev =>
          prev.map(b =>
            b.broadcast_id === broadcastId
              ? { ...b, delivery_status: 'read' as const, read_at: new Date().toISOString() }
              : b
          )
        )

        // Update unread count
        setUnreadCount(prev => Math.max(0, prev - 1))
        console.log(`[BroadcastContext] Marked broadcast ${broadcastId} as read`)
      }
    } catch (err) {
      console.error('[BroadcastContext] Failed to mark as read:', err)
      setError('Failed to mark broadcast as read')
    }
  }, [])

  // Mark all broadcasts as read
  const markAllAsRead = useCallback(async () => {
    try {
      const result = await BroadcastService.markAllAsRead()

      // Update local state
      setBroadcasts(prev =>
        prev.map(b => ({
          ...b,
          delivery_status: 'read' as const,
          read_at: b.read_at || new Date().toISOString()
        }))
      )

      setUnreadCount(0)
      console.log(`[BroadcastContext] Marked ${result.marked_count} broadcasts as read`)
    } catch (err) {
      console.error('[BroadcastContext] Failed to mark all as read:', err)
      setError('Failed to mark all broadcasts as read')
    }
  }, [])

  // Fetch broadcasts when authentication changes
  useEffect(() => {
    if (isAuthenticated) {
      console.log('[BroadcastContext] User authenticated, fetching broadcasts')
      fetchBroadcasts()
    } else {
      console.log('[BroadcastContext] User not authenticated, clearing broadcasts')
      setBroadcasts([])
      setUnreadCount(0)
    }
  }, [isAuthenticated, fetchBroadcasts])

  // Listen for auth changes from other components
  useEffect(() => {
    const handleAuthChange = () => {
      if (isAuthenticated) {
        fetchBroadcasts()
      }
    }

    window.addEventListener('auth-change', handleAuthChange)
    return () => {
      window.removeEventListener('auth-change', handleAuthChange)
    }
  }, [isAuthenticated, fetchBroadcasts])

  const value = {
    broadcasts,
    unreadCount,
    loading,
    error,
    fetchBroadcasts,
    markAsRead,
    markAllAsRead,
    refreshUnreadCount
  }

  return (
    <BroadcastContext.Provider value={value}>
      {children}
    </BroadcastContext.Provider>
  )
}

export function useBroadcast() {
  const context = useContext(BroadcastContext)
  if (context === undefined) {
    throw new Error('useBroadcast must be used within a BroadcastProvider')
  }
  return context
}