import React from 'react'
import { Bell } from 'lucide-react'
import { useBroadcast } from '../../contexts/BroadcastContext'
import { cn } from '../../utils/cn'

interface BroadcastBellProps {
  onClick: () => void
  className?: string
}

export function BroadcastBell({ onClick, className }: BroadcastBellProps) {
  const { unreadCount } = useBroadcast()

  return (
    <button
      onClick={onClick}
      className={cn(
        'relative p-2 rounded-lg hover:bg-accent transition-colors',
        className
      )}
      title={`Broadcasts (${unreadCount} unread)`}
    >
      <Bell className="h-5 w-5" />
      {unreadCount > 0 && (
        <span className="absolute -top-1 -right-1 flex items-center justify-center h-5 w-5 rounded-full bg-red-500 text-white text-xs font-bold">
          {unreadCount > 99 ? '99+' : unreadCount}
        </span>
      )}
    </button>
  )
}