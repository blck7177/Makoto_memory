import React from 'react'
import { useChatStore } from '../../store/chatStore'

export const StreamingIndicator: React.FC = () => {
  const streaming = useChatStore(state => state.streaming)
  
  if (!streaming.isStreaming) {
    return null
  }
  
  const formatDuration = () => {
    if (!streaming.streamStartTime) return ''
    const duration = new Date().getTime() - new Date(streaming.streamStartTime).getTime()
    return `${(duration / 1000).toFixed(1)}s`
  }
  
  return (
    <div className="flex items-center gap-2 px-4 py-2 bg-blue-50 dark:bg-blue-900/20 border-t border-blue-200 dark:border-blue-800">
      <div className="flex items-center gap-2">
        {/* Animated dots indicator */}
        <div className="flex gap-1">
          <div className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
          <div className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
          <div className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
        </div>
        
        <span className="text-sm text-blue-700 dark:text-blue-300 font-medium">
          Streaming
        </span>
      </div>
      
      {/* Streaming metrics */}
      <div className="flex items-center gap-4 ml-auto text-xs text-blue-600 dark:text-blue-400">
        {streaming.executionId && (
          <span title="Execution ID">
            ID: {streaming.executionId.slice(0, 8)}...
          </span>
        )}
        
        {streaming.tokenCount > 0 && (
          <span title="Tokens processed">
            {streaming.tokenCount} tokens
          </span>
        )}
        
        {streaming.nodeProgress.length > 0 && (
          <span title="Nodes completed">
            {streaming.nodeProgress.length} nodes
          </span>
        )}
        
        {streaming.streamStartTime && (
          <span title="Duration">
            {formatDuration()}
          </span>
        )}
      </div>
    </div>
  )
}

// Node progress badge component
export const NodeProgressBadge: React.FC = () => {
  const streaming = useChatStore(state => state.streaming)
  const nodeProgress = streaming.nodeProgress
  
  if (!nodeProgress || nodeProgress.length === 0) {
    return null
  }
  
  const latestNode = nodeProgress[nodeProgress.length - 1]
  
  if (!latestNode) {
    return null
  }
  
  const nodeIcons: Record<string, string> = {
    'memory': '🧠',
    'judge': '⚖️',
    'ego': '💭',
    'superego': '👁️',
    'task': '⚡',
    'tool': '🔧'
  }
  
  const getNodeIcon = (nodeName: string) => {
    if (!nodeName) return '📍'
    
    for (const [key, icon] of Object.entries(nodeIcons)) {
      if (nodeName.toLowerCase().includes(key)) {
        return icon
      }
    }
    return '📍'
  }
  
  return (
    <div className="inline-flex items-center gap-2 px-3 py-1 bg-green-50 dark:bg-green-900/20 rounded-full">
      <span className="text-lg">{getNodeIcon(latestNode)}</span>
      <span className="text-sm text-green-700 dark:text-green-300">
        {latestNode}
      </span>
      {nodeProgress.length > 1 && (
        <span className="text-xs text-green-600 dark:text-green-400">
          +{nodeProgress.length - 1}
        </span>
      )}
    </div>
  )
}