import React from 'react'
import { BroadcastService } from '../../utils/broadcast'
import type { Broadcast } from '../../utils/broadcast'
import { cn } from '../../utils/cn'
import { AlertCircle, AlertTriangle, Info, Lightbulb } from 'lucide-react'

interface BroadcastItemProps {
  broadcast: Broadcast
  onMarkAsRead: (broadcastId: string) => void
}

export function BroadcastItem({ broadcast, onMarkAsRead }: BroadcastItemProps) {
  const isUnread = broadcast.delivery_status !== 'read'

  const handleClick = () => {
    if (isUnread) {
      onMarkAsRead(broadcast.broadcast_id)
    }
  }

  const getPriorityIcon = () => {
    switch (broadcast.priority) {
      case 'urgent':
        return <AlertCircle className="h-5 w-5 text-red-500" />
      case 'high':
        return <AlertTriangle className="h-5 w-5 text-orange-500" />
      case 'normal':
        return <Info className="h-5 w-5 text-blue-500" />
      case 'low':
        return <Lightbulb className="h-5 w-5 text-gray-400" />
    }
  }

  return (
    <div
      onClick={handleClick}
      className={cn(
        'p-4 border-b last:border-b-0 cursor-pointer transition-colors',
        isUnread ? 'bg-blue-50 dark:bg-blue-950/20 hover:bg-blue-100 dark:hover:bg-blue-950/30' : 'hover:bg-gray-50 dark:hover:bg-gray-800'
      )}
    >
      <div className="flex items-start gap-3">
        <div className="flex-shrink-0 mt-1">
          {getPriorityIcon()}
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-2">
            <h4 className={cn(
              'text-sm font-medium truncate',
              isUnread ? 'text-gray-900 dark:text-gray-100' : 'text-gray-600 dark:text-gray-400'
            )}>
              {broadcast.title}
            </h4>
            {isUnread && (
              <span className="flex-shrink-0 inline-block w-2 h-2 bg-blue-500 rounded-full mt-1.5" />
            )}
          </div>
          <p className={cn(
            'text-sm mt-1 line-clamp-2',
            isUnread ? 'text-gray-700 dark:text-gray-300' : 'text-gray-500 dark:text-gray-500'
          )}>
            {broadcast.content}
          </p>
          <p className="text-xs text-gray-400 dark:text-gray-600 mt-2">
            {BroadcastService.formatDate(broadcast.delivered_at)}
            {broadcast.expires_at && (
              <span className="ml-2">
                • Expires: {new Date(broadcast.expires_at).toLocaleDateString()}
              </span>
            )}
          </p>
        </div>
      </div>
    </div>
  )
}