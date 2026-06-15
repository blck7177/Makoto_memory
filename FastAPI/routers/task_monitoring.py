# =============================================================================
# Memory Management Container - Task Monitoring API Router
# =============================================================================

from fastapi import APIRouter, HTTPException, Query
from typing import Dict, Any, List, Optional
import logging
from datetime import datetime

# Import our task monitoring service
from FastAPI.tasks.task_monitoring import (
    get_latest_task_monitoring,
    get_task_monitoring_history,
    get_task_monitoring_service
)

# Setup logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(
    prefix="/task-monitoring",
    tags=["Task Monitoring"],
    responses={404: {"description": "Not found"}},
)

# =============================================================================
# Task Monitoring Endpoints
# =============================================================================

@router.get("/health")
async def task_monitoring_health():
    """
    Health check for task monitoring system
    """
    try:
        monitoring_service = get_task_monitoring_service()
        summary = monitoring_service.get_comprehensive_status()
        
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "message": "Task monitoring system is operational",
            "workers": summary.get("summary", {}).get("total_workers", 0),
            "system_healthy": summary.get("summary", {}).get("healthy", False)
        }
    except Exception as e:
        logger.error(f"Task monitoring health check failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/")
async def get_task_monitoring_overview():
    """
    Get comprehensive task monitoring overview
    """
    try:
        # Try to get latest cached data first
        cached_data = get_latest_task_monitoring()
        if cached_data:
            return {
                "status": "success",
                "data": cached_data,
                "source": "cache",
                "message": "Latest task monitoring data retrieved from cache"
            }
        
        # If no cached data, get fresh data
        monitoring_service = get_task_monitoring_service()
        fresh_data = monitoring_service.get_comprehensive_status()
        
        return {
            "status": "success",
            "data": fresh_data,
            "source": "live",
            "message": "Fresh task monitoring data retrieved"
        }
        
    except Exception as e:
        logger.error(f"Failed to get task monitoring overview: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/summary")
async def get_task_monitoring_summary():
    """
    Get task monitoring summary with key metrics
    """
    try:
        # Get latest monitoring data
        cached_data = get_latest_task_monitoring()
        if cached_data:
            summary = cached_data.get("summary", {})
        else:
            monitoring_service = get_task_monitoring_service()
            data = monitoring_service.get_comprehensive_status()
            summary = data.get("summary", {})
        
        return {
            "status": "success",
            "data": summary,
            "message": "Task monitoring summary retrieved successfully"
        }
        
    except Exception as e:
        logger.error(f"Failed to get task monitoring summary: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/workers")
async def get_worker_stats():
    """
    Get detailed worker statistics
    """
    try:
        monitoring_service = get_task_monitoring_service()
        worker_stats = monitoring_service.get_worker_stats()
        
        return {
            "status": "success",
            "data": worker_stats,
            "message": "Worker statistics retrieved successfully"
        }
        
    except Exception as e:
        logger.error(f"Failed to get worker stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/tasks/active")
async def get_active_tasks():
    """
    Get all currently active tasks
    """
    try:
        monitoring_service = get_task_monitoring_service()
        active_tasks = monitoring_service.get_active_tasks()
        
        return {
            "status": "success",
            "data": active_tasks,
            "message": "Active tasks retrieved successfully"
        }
        
    except Exception as e:
        logger.error(f"Failed to get active tasks: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/tasks/scheduled")
async def get_scheduled_tasks():
    """
    Get all scheduled tasks
    """
    try:
        monitoring_service = get_task_monitoring_service()
        scheduled_tasks = monitoring_service.get_scheduled_tasks()
        
        return {
            "status": "success",
            "data": scheduled_tasks,
            "message": "Scheduled tasks retrieved successfully"
        }
        
    except Exception as e:
        logger.error(f"Failed to get scheduled tasks: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/tasks/registered")
async def get_registered_tasks():
    """
    Get all registered tasks
    """
    try:
        monitoring_service = get_task_monitoring_service()
        registered_tasks = monitoring_service.get_registered_tasks()
        
        return {
            "status": "success",
            "data": registered_tasks,
            "message": "Registered tasks retrieved successfully"
        }
        
    except Exception as e:
        logger.error(f"Failed to get registered tasks: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/queues")
async def get_queue_info():
    """
    Get queue information and lengths
    """
    try:
        monitoring_service = get_task_monitoring_service()
        queue_info = monitoring_service.get_queue_lengths()
        
        return {
            "status": "success",
            "data": queue_info,
            "message": "Queue information retrieved successfully"
        }
        
    except Exception as e:
        logger.error(f"Failed to get queue info: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/history")
async def get_task_monitoring_history_endpoint(
    hours: int = Query(default=24, description="Number of hours of history to retrieve", ge=1, le=168)
):
    """
    Get task monitoring history for the specified number of hours
    """
    try:
        history = get_task_monitoring_history(hours=hours)
        
        return {
            "status": "success",
            "data": {
                "history": history,
                "count": len(history),
                "hours": hours,
                "start_time": datetime.utcnow().isoformat() if history else None,
                "end_time": datetime.utcnow().isoformat() if history else None
            },
            "message": f"Task monitoring history for {hours} hours retrieved successfully"
        }
        
    except Exception as e:
        logger.error(f"Failed to get task monitoring history: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/beat")
async def get_beat_schedule():
    """
    Get information about scheduled beat tasks
    """
    try:
        monitoring_service = get_task_monitoring_service()
        beat_tasks = monitoring_service.get_beat_scheduled_tasks()
        
        if "error" in beat_tasks:
            raise HTTPException(status_code=500, detail=beat_tasks["error"])
        
        return {
            "status": "success",
            "data": beat_tasks,
            "message": "Beat schedule retrieved successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get beat schedule: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/status")
async def get_comprehensive_status():
    """
    Get comprehensive task monitoring status (alias for main endpoint)
    """
    return await get_task_monitoring_overview()

@router.post("/refresh")
async def refresh_task_monitoring():
    """
    Force refresh of task monitoring data
    """
    try:
        monitoring_service = get_task_monitoring_service()
        fresh_data = monitoring_service.get_comprehensive_status()
        
        return {
            "status": "success",
            "data": fresh_data,
            "message": "Task monitoring data refreshed successfully",
            "refreshed_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to refresh task monitoring: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/tasks/{task_id}")
async def get_task_details(task_id: str):
    """
    Get details for a specific task ID
    """
    try:
        monitoring_service = get_task_monitoring_service()
        
        # Get all task data
        comprehensive_data = monitoring_service.get_comprehensive_status()
        
        # Search for the task in active tasks
        for task in comprehensive_data.get("active_tasks", {}).get("tasks", []):
            if task.get("task_id") == task_id:
                return {
                    "status": "success",
                    "data": {
                        "task": task,
                        "state": "active",
                        "found": True
                    },
                    "message": f"Task {task_id} found in active tasks"
                }
        
        # Search for the task in scheduled tasks
        for task in comprehensive_data.get("scheduled_tasks", {}).get("tasks", []):
            if task.get("task_id") == task_id:
                return {
                    "status": "success",
                    "data": {
                        "task": task,
                        "state": "scheduled",
                        "found": True
                    },
                    "message": f"Task {task_id} found in scheduled tasks"
                }
        
        # Task not found
        return {
            "status": "success",
            "data": {
                "task": None,
                "state": "not_found",
                "found": False
            },
            "message": f"Task {task_id} not found in current active or scheduled tasks"
        }
        
    except Exception as e:
        logger.error(f"Failed to get task details for {task_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# =============================================================================
# Error Handlers
# =============================================================================

# Note: Exception handlers are implemented at the individual endpoint level
# using try/catch blocks, as APIRouter doesn't support exception_handler decorators. 