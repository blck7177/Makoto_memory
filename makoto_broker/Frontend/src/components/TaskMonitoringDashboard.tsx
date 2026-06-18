import React, { useState, useEffect } from 'react';
import {
  Activity,
  Clock,
  Users,
  List,
  CheckCircle,
  XCircle,
  AlertCircle,
  RefreshCw,
  Play,
  Pause,
  Calendar,
  Server,
  BarChart3,
  Zap,
  AlertTriangle
} from 'lucide-react';
import { cn, formatTimeAgoLocal, getTimezoneInfo } from '../utils/helpers';
import { useContainerStore } from '../stores/containerStore';
import { containerApi } from '../services/api';
import { PageLayout, PageHeader, PageSection, Card, StatCard, StatusBadge, InfoItem } from './common';

interface TaskMonitoringSummary {
  timestamp: string;
  total_workers: number;
  active_tasks: number;
  scheduled_tasks: number;
  beat_tasks: number;
  queued_tasks: number;
  registered_tasks: number;
  healthy: boolean;
  status: string;
}

interface TaskInfo {
  task_id: string;
  task_name: string;
  worker: string;
  args: any[];
  kwargs: any;
  time_start?: string;
  eta?: string;
  acknowledged?: boolean;
  hostname?: string;
  pid?: number;
  priority?: number;
  queue?: string;
}

interface BeatTaskInfo {
  task_name: string;
  task_module: string;
  schedule: string;
  schedule_seconds: number | null;
  options: any;
  last_run: string | null;
  next_run: string | null;
  time_until_next: number | null;
  enabled: boolean;
  type: string;
}

interface WorkerStats {
  total_tasks: Record<string, number>;
  pool: Record<string, any>;
  clock: number;
  pid: number;
  broker: Record<string, any>;
  prefetch_count: number;
}

interface QueueInfo {
  count: number;
  tasks: TaskInfo[];
}

interface TaskMonitoringData {
  summary: TaskMonitoringSummary;
  active_tasks: {
    workers: number;
    total_tasks: number;
    tasks: TaskInfo[];
  };
  scheduled_tasks: {
    workers: number;
    total_tasks: number;
    tasks: TaskInfo[];
  };
  beat_tasks?: {
    count: number;
    tasks: BeatTaskInfo[];
    timestamp: string;
  };
  worker_stats: {
    workers: number;
    stats: Record<string, WorkerStats>;
  };
  queue_lengths: {
    total_queued: number;
    queues: Record<string, QueueInfo>;
  };
  registered_tasks: {
    workers: number;
    total_unique_tasks: number;
    tasks: string[];
  };
}

interface TaskMonitoringDashboardProps {
  // apiUrl prop is removed
}

const TaskStatusCard: React.FC<{
  title: string;
  count: number;
  icon: React.ElementType;
  iconColor: string;
  iconBgColor: string;
  description: string;
}> = ({ title, count, icon, iconColor, iconBgColor, description }) => (
  <StatCard
    title={title}
    value={count}
    icon={icon}
    iconColor={iconColor}
    iconBgColor={iconBgColor}
    subtitle={description}
  />
);

const TaskItem: React.FC<{
  task: TaskInfo;
  type: 'active' | 'scheduled' | 'queued';
}> = ({ task, type }) => {
  const typeColors = {
    active: 'bg-green-100 text-green-800',
    scheduled: 'bg-blue-100 text-blue-800',
    queued: 'bg-yellow-100 text-yellow-800'
  };

  const typeIcons = {
    active: Play,
    scheduled: Calendar,
    queued: List
  };

  const TypeIcon = typeIcons[type];

  return (
    <div className="bg-white rounded-lg shadow-soft p-4 border border-gray-200">
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center space-x-2">
          <TypeIcon className="w-4 h-4 text-gray-500" />
          <span className={cn("px-2 py-1 text-xs font-medium rounded-full", typeColors[type])}>
            {type}
          </span>
        </div>
        <div className="text-xs text-gray-500">
          {task.time_start ? formatTimeAgoLocal(task.time_start) : 
           task.eta ? `ETA: ${formatTimeAgoLocal(task.eta)}` : 
           'No timing info'}
        </div>
      </div>
      
      <div className="space-y-2">
        <div>
          <h4 className="font-medium text-gray-900 truncate">{task.task_name}</h4>
          <p className="text-xs text-gray-500 font-mono">{task.task_id}</p>
        </div>
        
        <div className="flex items-center space-x-4 text-xs text-gray-500">
          <span>Worker: {task.worker}</span>
          {task.hostname && <span>Host: {task.hostname}</span>}
          {task.pid && <span>PID: {task.pid}</span>}
          {task.priority !== undefined && <span>Priority: {task.priority}</span>}
        </div>
        
        {task.queue && (
          <div className="text-xs">
            <span className="text-gray-500">Queue: </span>
            <span className="font-mono bg-gray-100 px-1 py-0.5 rounded">{task.queue}</span>
          </div>
        )}
      </div>
    </div>
  );
};

const WorkerStatsCard: React.FC<{
  workerName: string;
  stats: WorkerStats;
}> = ({ workerName, stats }) => (
  <div className="bg-white rounded-lg shadow-soft p-4 border border-gray-200">
    <div className="flex items-center justify-between mb-3">
      <div className="flex items-center space-x-2">
        <Server className="w-4 h-4 text-gray-500" />
        <h4 className="font-medium text-gray-900">{workerName}</h4>
      </div>
      <div className="flex items-center space-x-1">
        <div className="w-2 h-2 bg-green-500 rounded-full"></div>
        <span className="text-xs text-gray-500">Active</span>
      </div>
    </div>
    
    <div className="space-y-2">
      <div className="flex justify-between text-sm">
        <span className="text-gray-500">PID:</span>
        <span className="font-mono">{stats.pid}</span>
      </div>
      <div className="flex justify-between text-sm">
        <span className="text-gray-500">Clock:</span>
        <span className="font-mono">{stats.clock}</span>
      </div>
      <div className="flex justify-between text-sm">
        <span className="text-gray-500">Prefetch:</span>
        <span className="font-mono">{stats.prefetch_count}</span>
      </div>
      {stats.total_tasks && Object.keys(stats.total_tasks).length > 0 && (
        <div className="pt-2 border-t">
          <div className="text-xs text-gray-500 mb-2">Total Tasks:</div>
          <div className="space-y-1">
            {Object.entries(stats.total_tasks).map(([key, value]) => (
              <div key={key} className="flex justify-between items-start text-xs">
                <span className="text-gray-600 break-all pr-2" style={{ maxWidth: '70%' }}>
                  {key}:
                </span>
                <span className="font-mono text-gray-900 font-medium flex-shrink-0">
                  {String(value)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  </div>
);

const BeatTaskItem: React.FC<{
  task: BeatTaskInfo;
}> = ({ task }) => {
  const formatNextRun = (nextRun: string | null, timeUntilNext: number | null) => {
    if (!nextRun) return 'No next run scheduled';
    if (timeUntilNext === null) return formatTimeAgoLocal(nextRun);
    
    if (timeUntilNext < 60) {
      return `in ${Math.round(timeUntilNext)}s`;
    } else if (timeUntilNext < 3600) {
      return `in ${Math.round(timeUntilNext / 60)}m`;
    } else {
      return `in ${Math.round(timeUntilNext / 3600)}h`;
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-soft p-4 border border-gray-200">
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center space-x-2">
          <Calendar className="w-4 h-4 text-gray-500" />
          <span className="px-2 py-1 text-xs font-medium rounded-full bg-indigo-100 text-indigo-800">
            periodic
          </span>
          {task.enabled && (
            <span className="px-2 py-1 text-xs font-medium rounded-full bg-green-100 text-green-800">
              enabled
            </span>
          )}
        </div>
        <div className="text-xs text-gray-500">
          {task.schedule}
        </div>
      </div>
      
      <div className="space-y-2">
        <div>
          <h4 className="font-medium text-gray-900">{task.task_name}</h4>
          <p className="text-xs text-gray-500 font-mono">{task.task_module}</p>
        </div>
        
        <div className="space-y-1 text-xs">
          <div className="flex justify-between">
            <span className="text-gray-500">Last run:</span>
            <span className={task.last_run ? "text-gray-700" : "text-gray-400"}>
              {task.last_run ? formatTimeAgoLocal(task.last_run) : 'Never'}
            </span>
          </div>
          <div className="flex justify-between">
            <span className="text-gray-500">Next run:</span>
            <span className="text-gray-700 font-medium">
              {formatNextRun(task.next_run, task.time_until_next)}
            </span>
          </div>
        </div>
        
        {task.options && Object.keys(task.options).length > 0 && (
          <div className="text-xs">
            <span className="text-gray-500">Options: </span>
            <span className="font-mono bg-gray-100 px-1 py-0.5 rounded">
              {JSON.stringify(task.options)}
            </span>
          </div>
        )}
      </div>
    </div>
  );
};

const QueueStatsCard: React.FC<{
  queueName: string;
  queueInfo: QueueInfo;
}> = ({ queueName, queueInfo }) => (
  <div className="bg-white rounded-lg shadow-soft p-4 border border-gray-200">
    <div className="flex items-center justify-between mb-3">
      <div className="flex items-center space-x-2">
        <List className="w-4 h-4 text-gray-500" />
        <h4 className="font-medium text-gray-900">{queueName}</h4>
      </div>
      <div className="text-right">
        <p className="text-lg font-bold text-gray-900">{queueInfo.count}</p>
        <p className="text-xs text-gray-500">tasks</p>
      </div>
    </div>
    
    {queueInfo.tasks.length > 0 && (
      <div className="space-y-1">
        <div className="text-xs text-gray-500 mb-2">Recent Tasks:</div>
        {queueInfo.tasks.slice(0, 3).map((task, index) => (
          <div key={`${task.task_id}-${index}`} className="text-xs bg-gray-50 p-2 rounded">
            <div className="font-mono text-gray-700 truncate">{task.task_name}</div>
            <div className="text-gray-500">Worker: {task.worker}</div>
          </div>
        ))}
        {queueInfo.tasks.length > 3 && (
          <div className="text-xs text-gray-500 text-center">
            +{queueInfo.tasks.length - 3} more...
          </div>
        )}
      </div>
    )}
  </div>
);

export const TaskMonitoringDashboard: React.FC<TaskMonitoringDashboardProps> = () => {
  const [taskData, setTaskData] = useState<TaskMonitoringData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [lastUpdated, setLastUpdated] = useState(new Date().toISOString());
  
  const { activeContainerId, selectedUserId } = useContainerStore();

  const fetchTaskData = async (showLoading = true) => {
    if (!selectedUserId) {
      setError("No user selected. Please select a container first.");
      setIsLoading(false);
      return;
    }

    try {
      console.log('[TaskMonitoring] Fetching data...', { showLoading, userId: selectedUserId, timestamp: new Date().toISOString() });
      
      if (showLoading) setIsLoading(true);
      setError(null);
      
      const result = await containerApi.getTaskMonitoringByUser(selectedUserId);
      if (result.status === 'success' && result.data) {
        // Handle nested data structure from broker response
        const taskMonitoringData = result.data?.data || result.data;
        setTaskData(taskMonitoringData);
        setLastUpdated(new Date().toISOString());
        console.log('[TaskMonitoring] Data fetched successfully', { 
          beatTasks: taskMonitoringData?.beat_tasks?.count || 0,
          activeTasks: taskMonitoringData?.summary?.active_tasks || 0,
          timestamp: new Date().toISOString() 
        });
      } else {
        throw new Error(result.message || 'Failed to fetch task data');
      }
    } catch (err) {
      console.error('[TaskMonitoring] Fetch error:', err);
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      if (showLoading) setIsLoading(false);
    }
  };

  const handleRefresh = async () => {
    console.log('[TaskMonitoring] Manual refresh triggered');
    setIsRefreshing(true);
    await fetchTaskData(false);
    setIsRefreshing(false);
  };

  useEffect(() => {
    fetchTaskData();
  }, [selectedUserId]);

  useEffect(() => {
    if (!autoRefresh) {
      console.log('[TaskMonitoring] Auto-refresh disabled');
      return;
    }

    console.log('[TaskMonitoring] Auto-refresh enabled - will refresh every 15 seconds');
    const interval = setInterval(() => {
      console.log('[TaskMonitoring] Auto-refresh triggered');
      fetchTaskData(false);
    }, 15000); // Refresh every 15 seconds

    return () => {
      console.log('[TaskMonitoring] Clearing auto-refresh interval');
      clearInterval(interval);
    };
  }, [autoRefresh, selectedUserId]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <RefreshCw className="w-8 h-8 animate-spin text-primary-500 mx-auto mb-2" />
          <p className="text-gray-500">Loading task monitoring data...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <AlertTriangle className="w-8 h-8 text-red-500 mx-auto mb-2" />
          <p className="text-red-600 mb-2">Error loading task data</p>
          <p className="text-gray-500 text-sm mb-4">{error}</p>
          <button
            onClick={() => fetchTaskData()}
            className="px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!taskData) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <AlertCircle className="w-8 h-8 text-gray-400 mx-auto mb-2" />
          <p className="text-gray-500">No task monitoring data available</p>
        </div>
      </div>
    );
  }

  const { 
    summary = { 
      healthy: false, 
      total_workers: 0, 
      active_tasks: 0, 
      scheduled_tasks: 0, 
      beat_tasks: 0, 
      queued_tasks: 0, 
      registered_tasks: 0 
    }, 
    active_tasks = { tasks: [], total_tasks: 0, workers: 0 }, 
    scheduled_tasks = { tasks: [], total_tasks: 0, workers: 0 }, 
    worker_stats = { stats: {}, workers: 0 }, 
    queue_lengths = { queues: {}, total_queued: 0 }, 
    registered_tasks = { total_unique_tasks: 0, tasks: [], workers: 0 } 
  } = taskData || {};

  return (
    <PageLayout>
      <PageHeader
        title="Task Monitoring"
        subtitle={`Real-time Celery task and worker monitoring • ${getTimezoneInfo().name} (${getTimezoneInfo().abbreviation})`}
        icon={Activity}
        iconGradient="from-blue-500 to-indigo-600"
        lastUpdate={formatTimeAgoLocal(lastUpdated)}
        containerId={activeContainerId}
        actions={
          <div className="flex items-center space-x-2">
            <button
              onClick={() => {
                console.log('[TaskMonitoring] Toggling auto-refresh:', !autoRefresh);
                setAutoRefresh(!autoRefresh);
              }}
              className={cn(
                "flex items-center space-x-2 px-3 py-2 rounded-lg font-medium transition-colors",
                autoRefresh
                  ? "bg-green-100 text-green-700 hover:bg-green-200"
                  : "bg-gray-100 text-gray-700 hover:bg-gray-200"
              )}
            >
              {autoRefresh ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
              <span>{autoRefresh ? 'Auto-refresh On' : 'Auto-refresh Off'}</span>
            </button>
            <button
              onClick={handleRefresh}
              disabled={isRefreshing}
              className="flex items-center space-x-2 px-3 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:opacity-50"
            >
              <RefreshCw className={cn("w-4 h-4", isRefreshing && "animate-spin")} />
              <span>Refresh</span>
            </button>
          </div>
        }
      />

      <PageSection>
        <Card>
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <StatusBadge
                status={summary.healthy ? 'success' : 'error'}
                label={summary.healthy ? 'Healthy' : 'Unhealthy'}
                size="md"
              />
              <div className="text-sm text-gray-500">
                * All times displayed in your local timezone ({getTimezoneInfo().abbreviation})
              </div>
            </div>
          </div>
        </Card>
      </PageSection>

      <PageSection>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
          <TaskStatusCard
            title="Active Workers"
            count={summary.total_workers || 0}
            icon={Users}
            iconColor="text-blue-600"
            iconBgColor="bg-blue-100"
            description="Currently running workers"
          />
          <TaskStatusCard
            title="Active Tasks"
            count={summary.active_tasks || 0}
            icon={Activity}
            iconColor="text-green-600"
            iconBgColor="bg-green-100"
            description="Currently executing tasks"
          />
          <TaskStatusCard
            title="Scheduled Tasks"
            count={summary.scheduled_tasks || 0}
            icon={Clock}
            iconColor="text-purple-600"
            iconBgColor="bg-purple-100"
            description="Tasks scheduled for execution"
          />
          <TaskStatusCard
            title="Beat Tasks"
            count={summary.beat_tasks || 0}
            icon={Zap}
            iconColor="text-indigo-600"
            iconBgColor="bg-indigo-100"
            description="Periodic scheduled tasks"
          />
          <TaskStatusCard
            title="Queued Tasks"
            count={summary.queued_tasks || 0}
            icon={List}
            iconColor="text-yellow-600"
            iconBgColor="bg-yellow-100"
            description="Tasks waiting in queues"
          />
        </div>
      </PageSection>

      <PageSection>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Active Tasks */}
          <Card
            header={
              <div className="flex items-center space-x-2">
                <Activity className="w-5 h-5 text-green-600" />
                <h3 className="text-lg font-semibold text-gray-900">Active Tasks</h3>
              </div>
            }
          >
            {active_tasks.tasks && active_tasks.tasks.length > 0 ? (
              <div className="space-y-3 max-h-96 overflow-y-auto">
                {active_tasks.tasks.map((task, index) => (
                  <TaskItem key={`${task.task_id}-${task.time_start}`} task={task} type="active" />
                ))}
              </div>
            ) : (
              <div className="text-center py-8 text-gray-500">
                <Activity className="w-8 h-8 mx-auto mb-2 text-gray-400" />
                <p>No active tasks</p>
              </div>
            )}
          </Card>

          {/* Scheduled Tasks */}
          <Card
            header={
              <div className="flex items-center space-x-2">
                <Clock className="w-5 h-5 text-purple-600" />
                <h3 className="text-lg font-semibold text-gray-900">Scheduled Tasks</h3>
              </div>
            }
          >
            {scheduled_tasks.tasks && scheduled_tasks.tasks.length > 0 ? (
              <div className="space-y-3 max-h-96 overflow-y-auto">
                {scheduled_tasks.tasks.map((task, index) => (
                  <TaskItem key={`${task.task_id}-${task.eta || index}`} task={task} type="scheduled" />
                ))}
              </div>
            ) : (
              <div className="text-center py-8 text-gray-500">
                <Clock className="w-8 h-8 mx-auto mb-2 text-gray-400" />
                <p>No scheduled tasks</p>
              </div>
            )}
          </Card>
        </div>
      </PageSection>

      <PageSection>
        {worker_stats.stats && Object.keys(worker_stats.stats).length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {Object.entries(worker_stats.stats).map(([workerName, stats]) => (
              <WorkerStatsCard key={workerName} workerName={workerName} stats={stats} />
            ))}
          </div>
        ) : (
          <Card>
            <div className="text-center py-8 text-gray-500">
              <Users className="w-8 h-8 mx-auto mb-2 text-gray-400" />
              <p>No worker statistics available</p>
            </div>
          </Card>
        )}
      </PageSection>

      <PageSection>
        <Card
          header={
            <h3 className="text-lg font-semibold text-gray-900">Queue Information</h3>
          }
        >
          {queue_lengths.queues && Object.keys(queue_lengths.queues).length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {Object.entries(queue_lengths.queues).map(([queueName, queueInfo]) => (
                <QueueStatsCard key={queueName} queueName={queueName} queueInfo={queueInfo} />
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-gray-500">
              <List className="w-8 h-8 mx-auto mb-2 text-gray-400" />
              <p>No queue information available</p>
            </div>
          )}
        </Card>
      </PageSection>

      {taskData.beat_tasks && (
        <PageSection>
          {taskData.beat_tasks.tasks && taskData.beat_tasks.tasks.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {taskData.beat_tasks.tasks.map((task, index) => (
                <BeatTaskItem key={`${task.task_module}-${task.task_name}`} task={task} />
              ))}
            </div>
          ) : (
            <Card>
              <div className="text-center py-8 text-gray-500">
                <Zap className="w-8 h-8 mx-auto mb-2 text-gray-400" />
                <p>No beat periodic tasks configured</p>
              </div>
            </Card>
          )}
        </PageSection>
      )}

      <PageSection>
        <Card>
          <div className="mb-4">
            <InfoItem
              label="Total Registered Tasks"
              value={registered_tasks.total_unique_tasks || 0}
              icon={BarChart3}
            />
          </div>
          {registered_tasks.tasks && registered_tasks.tasks.length > 0 ? (
            <div className="space-y-1">
              {registered_tasks.tasks.map((taskName, index) => (
                <div key={taskName} className="text-sm font-mono bg-gray-50 p-2 rounded">
                  {taskName}
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-4 text-gray-500">
              <BarChart3 className="w-6 h-6 mx-auto mb-2 text-gray-400" />
              <p>No registered tasks</p>
            </div>
          )}
        </Card>
      </PageSection>
    </PageLayout>
  );
}; 