import { cn } from '../../utils/cn'
import { X } from 'lucide-react'
import { Button } from '../ui/Button'
import { createPortal } from 'react-dom'
import { useEffect, useState } from 'react'
import { API_CONFIG } from '../../config/api.config'

interface ToolPanelProps {
  isOpen: boolean
  isLoading: boolean
  onClose: () => void
  userId?: string
  className?: string
}

interface TaskResult {
  task_id: string
  timestamp: string
  summary: string
  structured_result: any
}

export function ToolPanel({ isOpen, isLoading, onClose, userId, className }: ToolPanelProps) {
  const [mounted, setMounted] = useState(false)
  const [taskResults, setTaskResults] = useState<TaskResult[]>([])

  useEffect(() => {
    setMounted(true)
    return () => setMounted(false)
  }, [])

  // Fetch task results when panel opens
  useEffect(() => {
    if (isOpen && userId) {
      fetchTaskResults()
    }
  }, [isOpen, userId])

  const fetchTaskResults = async () => {
    try {
      const response = await fetch(
        API_CONFIG.TASK.RECENT_RESULTS(userId!, 5)
      )
      if (response.ok) {
        const data = await response.json()
        setTaskResults(data.results || [])
      }
    } catch (error) {
      console.error('Failed to fetch task results:', error)
    }
  }

  if (!mounted) return null

  const panel = (
    <div
      className={cn(
        'fixed z-[70] bg-card shadow-lg transition-transform duration-300',
        isLoading && 'gradient-border-loading',
        className
      )}
      style={{
        position: 'fixed',
        right: 0,
        top: 0,
        height: '100vh',
        width: window.innerWidth < 640 ? '100%' : '320px',
        transform: isOpen ? 'translateX(0)' : 'translateX(100%)',
        borderLeft: isOpen && window.innerWidth >= 640 ? '1px solid var(--border)' : 'none'
      }}
    >
      <div className="p-4 border-b flex items-center justify-between">
        <h3 className="font-semibold">Tool Results</h3>
        <Button
          variant="ghost"
          size="icon"
          onClick={onClose}
          className="h-8 w-8"
        >
          <X className="h-4 w-4" />
        </Button>
      </div>

      <div className="p-4 overflow-y-auto" style={{ height: 'calc(100vh - 80px)' }}>
        {isLoading ? (
          <div className="flex items-center justify-center h-32">
            <div className="text-muted-foreground">
              <div className="flex items-center gap-2">
                <div className="w-2 h-2 bg-primary rounded-full animate-pulse" />
                <div className="w-2 h-2 bg-primary rounded-full animate-pulse delay-75" />
                <div className="w-2 h-2 bg-primary rounded-full animate-pulse delay-150" />
              </div>
              <p className="text-sm mt-2">Executing tool...</p>
            </div>
          </div>
        ) : taskResults.length > 0 ? (
          <div className="space-y-4">
            {taskResults.map((result) => (
              <div key={result.task_id} className="border rounded-lg p-3 bg-muted/30">
                <div className="text-xs text-muted-foreground mb-1">
                  {new Date(result.timestamp).toLocaleString()}
                </div>
                <div className="text-sm font-medium mb-2">{result.summary}</div>
                {result.structured_result && (
                  <div className="mt-2">
                    <details className="cursor-pointer">
                      <summary className="text-xs text-muted-foreground hover:text-foreground">
                        View structured data
                      </summary>
                      <pre className="mt-2 text-xs bg-background rounded p-2 overflow-x-auto">
                        {JSON.stringify(result.structured_result, null, 2)}
                      </pre>
                    </details>
                  </div>
                )}
              </div>
            ))}
          </div>
        ) : (
          <div className="text-muted-foreground text-sm">
            Tool results will appear here
          </div>
        )}
      </div>
    </div>
  )

  return createPortal(panel, document.body)
}