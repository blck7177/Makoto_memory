import React, { useEffect, useRef } from 'react'
import { X, CheckCheck, RefreshCw, Bell } from 'lucide-react'
import { useBroadcast } from '../../contexts/BroadcastContext'
import { BroadcastItem } from './BroadcastItem'
import { useTranslation } from 'react-i18next'
import { cn } from '../../utils/cn'

interface BroadcastDropdownProps {
  isOpen: boolean
  onClose: () => void
  anchorRef: React.RefObject<HTMLElement | null>
}

export function BroadcastDropdown({ isOpen, onClose, anchorRef }: BroadcastDropdownProps) {
  const { t } = useTranslation()
  const { broadcasts, unreadCount, loading, error, fetchBroadcasts, markAsRead, markAllAsRead } = useBroadcast()
  const dropdownRef = useRef<HTMLDivElement>(null)

  // Close dropdown when clicking outside
  useEffect(() => {
    if (!isOpen) return

    const handleClickOutside = (event: MouseEvent) => {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target as Node) &&
        anchorRef.current &&
        !anchorRef.current.contains(event.target as Node)
      ) {
        onClose()
      }
    }

    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [isOpen, onClose, anchorRef])

  // Position dropdown
  useEffect(() => {
    if (!isOpen || !dropdownRef.current || !anchorRef.current) return

    const updatePosition = () => {
      const anchor = anchorRef.current
      const dropdown = dropdownRef.current
      if (!anchor || !dropdown) return

      const anchorRect = anchor.getBoundingClientRect()
      const dropdownRect = dropdown.getBoundingClientRect()

      // Position below the bell icon
      dropdown.style.top = `${anchorRect.bottom + 8}px`

      // Align to the right edge of the bell, but ensure it doesn't go off-screen
      const rightPos = window.innerWidth - anchorRect.right
      const leftPos = anchorRect.left

      if (rightPos + dropdownRect.width > window.innerWidth) {
        // If dropdown would go off right edge, align to left
        dropdown.style.left = `${Math.max(8, leftPos)}px`
        dropdown.style.right = 'auto'
      } else {
        // Default: align to right edge of bell
        dropdown.style.right = `${rightPos}px`
        dropdown.style.left = 'auto'
      }
    }

    updatePosition()
    window.addEventListener('resize', updatePosition)
    return () => window.removeEventListener('resize', updatePosition)
  }, [isOpen, anchorRef])

  if (!isOpen) return null

  const handleRefresh = async () => {
    await fetchBroadcasts()
  }

  const handleMarkAllAsRead = async () => {
    if (unreadCount > 0) {
      await markAllAsRead()
    }
  }

  return (
    <div
      ref={dropdownRef}
      className={cn(
        'fixed z-50 w-96 max-h-[600px] bg-white dark:bg-gray-900',
        'rounded-lg shadow-lg border border-gray-200 dark:border-gray-700',
        'flex flex-col overflow-hidden'
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b dark:border-gray-700">
        <div className="flex items-center gap-2">
          <Bell className="h-5 w-5" />
          <h3 className="font-semibold">
            {t('broadcast.title', 'Broadcasts')}
            {unreadCount > 0 && (
              <span className="ml-2 text-sm text-gray-500">
                ({unreadCount} {t('broadcast.unread', 'unread')})
              </span>
            )}
          </h3>
        </div>
        <div className="flex items-center gap-1">
          <button
            onClick={handleRefresh}
            className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
            title={t('broadcast.refresh', 'Refresh')}
            disabled={loading}
          >
            <RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} />
          </button>
          {unreadCount > 0 && (
            <button
              onClick={handleMarkAllAsRead}
              className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
              title={t('broadcast.markAllAsRead', 'Mark all as read')}
            >
              <CheckCheck className="h-4 w-4" />
            </button>
          )}
          <button
            onClick={onClose}
            className="p-1.5 rounded hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto">
        {loading && broadcasts.length === 0 ? (
          <div className="flex items-center justify-center p-8">
            <div className="text-center">
              <RefreshCw className="h-8 w-8 animate-spin mx-auto mb-2 text-gray-400" />
              <p className="text-sm text-gray-500">{t('broadcast.loading', 'Loading broadcasts...')}</p>
            </div>
          </div>
        ) : error ? (
          <div className="p-8 text-center">
            <p className="text-sm text-red-500">{error}</p>
            <button
              onClick={handleRefresh}
              className="mt-2 text-sm text-blue-500 hover:underline"
            >
              {t('broadcast.tryAgain', 'Try again')}
            </button>
          </div>
        ) : broadcasts.length === 0 ? (
          <div className="p-8 text-center">
            <Bell className="h-12 w-12 text-gray-300 mx-auto mb-3" />
            <p className="text-sm text-gray-500">{t('broadcast.empty', 'No broadcasts')}</p>
          </div>
        ) : (
          <div>
            {broadcasts.map((broadcast) => (
              <BroadcastItem
                key={broadcast.broadcast_id}
                broadcast={broadcast}
                onMarkAsRead={markAsRead}
              />
            ))}
          </div>
        )}
      </div>

      {/* Footer */}
      {broadcasts.length > 0 && (
        <div className="p-3 border-t dark:border-gray-700 text-center">
          <p className="text-xs text-gray-500">
            {t('broadcast.showing', 'Showing')} {broadcasts.length} {t('broadcast.broadcasts', 'broadcasts')}
          </p>
        </div>
      )}
    </div>
  )
}