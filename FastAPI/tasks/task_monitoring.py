# =============================================================================
# Memory Management Container - Task Monitoring Service
# =============================================================================

import logging
import redis
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Union
from celery import current_task
from celery.app.control import Inspect
from ..celery_app import app

# Setup logging
logger = logging.getLogger(__name__)

# Redis client for storing task monitoring results
redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)

# =============================================================================
# Task Monitoring Service
# =============================================================================

class TaskMonitoringService:
    """Service for monitoring Celery tasks, workers, and queues"""
    
    def __init__(self, celery_app=None):
        self.celery_app = celery_app or app
        # Add timeout to prevent hanging Inspector calls
        self.inspector = Inspect(app=self.celery_app, timeout=1.5)
    
    async def _run_inspector_call(self, method_name: str, default_value: Any) -> Any:
        """Run an inspector method in a thread pool to avoid blocking"""
        try:
            loop = asyncio.get_event_loop()
            method = getattr(self.inspector, method_name)
            return await loop.run_in_executor(None, method)
        except Exception as e:
            logger.error(f"Failed to call inspector.{method_name}: {e}")
            return default_value
        
    async def get_active_tasks(self) -> Dict[str, Any]:
        """Get all currently active tasks across all workers"""
        try:
            active_tasks = await self._run_inspector_call('active', None)
            if not active_tasks:
                return {"workers": 0, "total_tasks": 0, "tasks": []}
            
            total_tasks = 0
            formatted_tasks = []
            
            for worker_name, tasks in active_tasks.items():
                for task in tasks:
                    # Skip the monitoring task itself to avoid self-reference
                    if task.get("name") == "task_monitoring.collect_task_metrics":
                        continue
                        
                    total_tasks += 1
                    formatted_tasks.append({
                        "worker": worker_name,
                        "task_id": task.get("id"),
                        "task_name": task.get("name"),
                        "args": task.get("args", []),
                        "kwargs": task.get("kwargs", {}),
                        "time_start": task.get("time_start"),
                        "acknowledged": task.get("acknowledged", False),
                        "delivery_info": task.get("delivery_info", {}),
                        "hostname": task.get("hostname"),
                        "pid": task.get("worker_pid")
                    })
            
            return {
                "workers": len(active_tasks),
                "total_tasks": total_tasks,
                "tasks": formatted_tasks,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get active tasks: {e}")
            return {"error": str(e), "workers": 0, "total_tasks": 0, "tasks": []}
    
    async def get_scheduled_tasks(self) -> Dict[str, Any]:
        """Get all scheduled (reserved) tasks"""
        try:
            scheduled_tasks = await self._run_inspector_call('scheduled', None)
            if not scheduled_tasks:
                return {"workers": 0, "total_tasks": 0, "tasks": []}
            
            total_tasks = 0
            formatted_tasks = []
            
            for worker_name, tasks in scheduled_tasks.items():
                total_tasks += len(tasks)
                for task in tasks:
                    formatted_tasks.append({
                        "worker": worker_name,
                        "task_id": task.get("request", {}).get("id"),
                        "task_name": task.get("request", {}).get("task"),
                        "args": task.get("request", {}).get("args", []),
                        "kwargs": task.get("request", {}).get("kwargs", {}),
                        "eta": task.get("eta"),
                        "priority": task.get("priority", 0),
                        "queue": task.get("request", {}).get("delivery_info", {}).get("routing_key")
                    })
            
            return {
                "workers": len(scheduled_tasks),
                "total_tasks": total_tasks,
                "tasks": formatted_tasks,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get scheduled tasks: {e}")
            return {"error": str(e), "workers": 0, "total_tasks": 0, "tasks": []}
    
    async def get_worker_stats(self) -> Dict[str, Any]:
        """Get worker statistics"""
        try:
            worker_stats = await self._run_inspector_call('stats', None)
            if not worker_stats:
                return {"workers": 0, "stats": {}}
            
            formatted_stats = {}
            for worker_name, stats in worker_stats.items():
                formatted_stats[worker_name] = {
                    "total_tasks": stats.get("total", {}),
                    "pool": stats.get("pool", {}),
                    "rusage": stats.get("rusage", {}),
                    "clock": stats.get("clock", 0),
                    "pid": stats.get("pid"),
                    "broker": stats.get("broker", {}),
                    "prefetch_count": stats.get("prefetch_count", 0)
                }
            
            return {
                "workers": len(worker_stats),
                "stats": formatted_stats,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get worker stats: {e}")
            return {"error": str(e), "workers": 0, "stats": {}}
    
    async def get_queue_lengths(self) -> Dict[str, Any]:
        """Get queue lengths and information"""
        try:
            # Get reserved tasks (tasks in queues)
            reserved_tasks = await self._run_inspector_call('reserved', None)
            
            queue_info = {}
            total_queued = 0
            
            if reserved_tasks:
                for worker_name, tasks in reserved_tasks.items():
                    for task in tasks:
                        queue_name = task.get("delivery_info", {}).get("routing_key", "default")
                        if queue_name not in queue_info:
                            queue_info[queue_name] = {
                                "count": 0,
                                "tasks": []
                            }
                        queue_info[queue_name]["count"] += 1
                        queue_info[queue_name]["tasks"].append({
                            "task_id": task.get("id"),
                            "task_name": task.get("task"),
                            "worker": worker_name,
                            "priority": task.get("priority", 0)
                        })
                        total_queued += 1
            
            return {
                "total_queued": total_queued,
                "queues": queue_info,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get queue lengths: {e}")
            return {"error": str(e), "total_queued": 0, "queues": {}}
    
    async def get_registered_tasks(self) -> Dict[str, Any]:
        """Get all registered tasks"""
        try:
            registered_tasks = await self._run_inspector_call('registered', None)
            if not registered_tasks:
                return {"workers": 0, "tasks": []}
            
            all_tasks = set()
            worker_tasks = {}
            
            for worker_name, tasks in registered_tasks.items():
                worker_tasks[worker_name] = sorted(tasks)
                all_tasks.update(tasks)
            
            return {
                "workers": len(registered_tasks),
                "total_unique_tasks": len(all_tasks),
                "tasks": sorted(list(all_tasks)),
                "worker_tasks": worker_tasks,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get registered tasks: {e}")
            return {"error": str(e), "workers": 0, "tasks": []}
    
    async def get_beat_scheduled_tasks(self) -> Dict[str, Any]:
        """Get Beat scheduled periodic tasks with last and next run times"""
        try:
            from ..celery_app import app
            from celery.schedules import crontab, solar, schedule as base_schedule
            
            beat_schedule = app.conf.beat_schedule
            formatted_tasks = []
            
            for task_name, config in beat_schedule.items():
                # Get schedule info
                schedule = config.get("schedule")
                
                # Handle different types of schedule objects
                if isinstance(schedule, (int, float)):
                    # Simple numeric interval in seconds
                    schedule_seconds = float(schedule)
                    schedule_str = f"every {schedule_seconds} seconds"
                    next_run = datetime.utcnow() + timedelta(seconds=schedule_seconds)
                elif hasattr(schedule, 'seconds'):
                    # Schedule object with seconds attribute
                    schedule_seconds = schedule.seconds
                    schedule_str = f"every {schedule_seconds} seconds"
                    next_run = datetime.utcnow() + timedelta(seconds=schedule_seconds)
                elif hasattr(schedule, 'remaining_estimate'):
                    # For crontab and solar schedules
                    schedule_seconds = None
                    schedule_str = str(schedule)
                    remaining = schedule.remaining_estimate(datetime.utcnow())
                    next_run = datetime.utcnow() + remaining
                else:
                    # Unknown schedule type
                    schedule_seconds = None
                    schedule_str = str(schedule)
                    next_run = None
                
                # Try to get last run time from Redis
                task_module_name = config.get("task")
                last_run_key = f"beat_task_last_run:{task_module_name}"
                last_run_str = redis_client.get(last_run_key)
                last_run = datetime.fromisoformat(last_run_str) if last_run_str else None
                
                # Calculate time until next run
                time_until_next = None
                if next_run:
                    delta = next_run - datetime.utcnow()
                    time_until_next = delta.total_seconds()
                
                formatted_tasks.append({
                    "task_name": task_name,
                    "task_module": task_module_name,
                    "schedule": schedule_str,
                    "schedule_seconds": schedule_seconds,
                    "options": config.get("options", {}),
                    "last_run": last_run.isoformat() if last_run else None,
                    "next_run": next_run.isoformat() if next_run else None,
                    "time_until_next": time_until_next,
                    "enabled": True,  # All configured tasks are enabled
                    "type": "beat_periodic"
                })
            
            return {
                "count": len(formatted_tasks),
                "tasks": formatted_tasks,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get beat scheduled tasks: {e}")
            return {"error": str(e), "count": 0, "tasks": []}
    
    async def get_comprehensive_status(self) -> Dict[str, Any]:
        """Get comprehensive task monitoring status - runs all checks in parallel"""
        try:
            # Run all inspector calls in parallel
            results = await asyncio.gather(
                self.get_active_tasks(),
                self.get_scheduled_tasks(),
                self.get_worker_stats(),
                self.get_queue_lengths(),
                self.get_registered_tasks(),
                self.get_beat_scheduled_tasks(),
                return_exceptions=True
            )
            
            # Handle results
            active_tasks = results[0] if not isinstance(results[0], Exception) else {"workers": 0, "total_tasks": 0}
            scheduled_tasks = results[1] if not isinstance(results[1], Exception) else {"workers": 0, "total_tasks": 0}
            worker_stats = results[2] if not isinstance(results[2], Exception) else {"workers": 0, "stats": {}}
            queue_lengths = results[3] if not isinstance(results[3], Exception) else {"total_queued": 0, "queues": {}}
            registered_tasks = results[4] if not isinstance(results[4], Exception) else {"workers": 0, "tasks": []}
            beat_tasks = results[5] if not isinstance(results[5], Exception) else {"count": 0, "tasks": []}
            
            # Calculate summary metrics
            total_workers = max(
                active_tasks.get("workers", 0),
                scheduled_tasks.get("workers", 0),
                worker_stats.get("workers", 0)
            )
            
            summary = {
                "timestamp": datetime.utcnow().isoformat(),
                "total_workers": total_workers,
                "active_tasks": active_tasks.get("total_tasks", 0),
                "scheduled_tasks": scheduled_tasks.get("total_tasks", 0),
                "beat_tasks": beat_tasks.get("count", 0),
                "queued_tasks": queue_lengths.get("total_queued", 0),
                "registered_tasks": registered_tasks.get("total_unique_tasks", 0),
                "healthy": total_workers > 0,
                "status": "healthy" if total_workers > 0 else "no_workers"
            }
            
            return {
                "summary": summary,
                "active_tasks": active_tasks,
                "scheduled_tasks": scheduled_tasks,
                "beat_tasks": beat_tasks,
                "worker_stats": worker_stats,
                "queue_lengths": queue_lengths,
                "registered_tasks": registered_tasks
            }
            
        except Exception as e:
            logger.error(f"Failed to get comprehensive status: {e}")
            return {
                "error": str(e),
                "summary": {
                    "timestamp": datetime.utcnow().isoformat(),
                    "total_workers": 0,
                    "healthy": False,
                    "status": "error"
                }
            }

# =============================================================================
# Celery Task for Monitoring
# =============================================================================

@app.task(bind=True, name='task_monitoring.collect_task_metrics', soft_time_limit=5, time_limit=10)
def collect_task_metrics(self) -> Dict[str, Any]:
    """
    Periodic task to collect and cache task monitoring metrics
    Now runs much faster with async parallel execution
    """
    from celery.exceptions import SoftTimeLimitExceeded
    
    try:
        logger.info("Starting task metrics collection...")
        
        task_id = self.request.id
        
        # Record last run time for Beat scheduling
        redis_client.set(f"beat_task_last_run:{self.name}", datetime.utcnow().isoformat())
        
        monitoring_service = TaskMonitoringService()
        
        # Get comprehensive task monitoring data using asyncio
        monitoring_data = asyncio.run(monitoring_service.get_comprehensive_status())
        monitoring_data["task_id"] = task_id
        
        # Store in Redis with expiration
        redis_key = "task_monitoring:latest"
        redis_client.setex(
            redis_key,
            300,  # 5 minutes expiration
            json.dumps(monitoring_data)
        )
        
        # Store in history (last 24 hours)
        history_key = f"task_monitoring:history:{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        redis_client.setex(
            history_key,
            86400,  # 24 hours
            json.dumps(monitoring_data)
        )
        
        logger.info(f"Task metrics collected successfully: {monitoring_data['summary']}")
        
        return monitoring_data
        
    except SoftTimeLimitExceeded:
        logger.warning("Task metrics collection exceeded soft time limit (5s)")
        # Return partial data if available
        return {"error": "timeout", "message": "Task monitoring collection timed out"}
        
    except Exception as e:
        logger.error(f"Task metrics collection failed: {e}")
        self.retry(countdown=60, max_retries=3)
        raise

# =============================================================================
# Helper Functions
# =============================================================================

def get_latest_task_monitoring() -> Optional[Dict[str, Any]]:
    """Get the latest task monitoring data from Redis"""
    try:
        data = redis_client.get("task_monitoring:latest")
        if data:
            return json.loads(data)
        return None
    except Exception as e:
        logger.error(f"Failed to get latest task monitoring: {e}")
        return None

def get_task_monitoring_history(hours: int = 24) -> List[Dict[str, Any]]:
    """Get task monitoring history from Redis"""
    try:
        # Get all history keys for the specified hours
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)
        
        pattern = "task_monitoring:history:*"
        keys = redis_client.keys(pattern)
        
        history = []
        for key in keys:
            # Extract timestamp from key
            timestamp_str = key.split(":")[-1]
            try:
                timestamp = datetime.strptime(timestamp_str, '%Y%m%d%H%M%S')
                if start_time <= timestamp <= end_time:
                    data = redis_client.get(key)
                    if data:
                        history.append(json.loads(data))
            except ValueError:
                continue
        
        # Sort by timestamp
        history.sort(key=lambda x: x.get("summary", {}).get("timestamp", ""))
        
        return history
        
    except Exception as e:
        logger.error(f"Failed to get task monitoring history: {e}")
        return []

def get_task_monitoring_service() -> TaskMonitoringService:
    """Get a new instance of the task monitoring service"""
    return TaskMonitoringService() 