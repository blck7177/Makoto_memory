import { type Task } from '../../store/chatStore'
import { CheckCircle, XCircle, Loader2 } from 'lucide-react'
import { cn } from '../../utils/cn'

interface TaskProgressProps {
  tasks: Record<string, Task>
}

export function TaskProgress({ tasks }: TaskProgressProps) {
  const taskList = Object.values(tasks)
  
  if (taskList.length === 0) return null

  return (
    <div className="border rounded-lg p-4 space-y-3 bg-card">
      <h3 className="font-semibold text-sm">Background Tasks</h3>
      {taskList.map((task) => {
        const isDone = 'summary' in task
        const isError = isDone && !task.ok

        return (
          <div key={task.taskId} className="flex items-center gap-3">
            {isDone ? (
              isError ? (
                <XCircle className="h-4 w-4 text-destructive" />
              ) : (
                <CheckCircle className="h-4 w-4 text-primary" />
              )
            ) : (
              <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
            )}
            
            <div className="flex-1">
              <div className="flex items-center justify-between mb-1">
                <span className="text-sm font-medium">
                  {isDone ? task.summary : task.toolName}
                </span>
                {!isDone && (
                  <span className="text-xs text-muted-foreground">
                    {task.progress}%
                  </span>
                )}
              </div>
              
              {!isDone && task.message && (
                <p className="text-xs text-muted-foreground">{task.message}</p>
              )}
              
              {!isDone && (
                <div className="w-full bg-secondary rounded-full h-1.5 mt-1">
                  <div
                    className={cn(
                      'bg-primary h-1.5 rounded-full transition-all duration-300',
                    )}
                    style={{ width: `${task.progress}%` }}
                  />
                </div>
              )}
            </div>
          </div>
        )
      })}
    </div>
  )
}