# =============================================================================
# Hot Reload Memory API Router
# =============================================================================

from fastapi import APIRouter, HTTPException, Depends, Query
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging

# Import Hot Reload tasks and utilities
from FastAPI.tasks.hot_reload_tasks import (
    process_hot_reload_memory,
    get_hot_reload_status,
    get_hot_reload_memory
)
from core.Hot_Reload_Generation.hot_reload_log_writer import get_hot_reload_logs

# Setup logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(
    prefix="/hot-reload",
    tags=["hot-reload"]
)

# =============================================================================
# Hot Reload Memory Endpoints
# =============================================================================

@router.get("/pull/{user_id}")
async def pull_hot_reload_memory(user_id: str) -> Dict[str, Any]:
    """
    Pull (retrieve) the latest Hot Reload memory for a user.
    
    Args:
        user_id: The user ID to retrieve Hot Reload memory for
        
    Returns:
        Dict containing Hot Reload memory summary
        
    Raises:
        HTTPException: If memory not found or error occurs
    """
    try:
        logger.info(f"Pulling Hot Reload memory for user {user_id}")
        
        # Get Hot Reload memory from Redis
        memory = get_hot_reload_memory(user_id)
        
        if not memory:
            logger.warning(f"No Hot Reload memory found in Redis for user {user_id}")
            raise HTTPException(
                status_code=404,
                detail=f"No Hot Reload memory found for user {user_id}"
            )
        
        logger.info(f"Retrieved memory from Redis for user {user_id}: {list(memory.keys())}")
        
        # Get the latest hot reload result to include context
        import redis
        import json
        redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
        latest_result_key = f"hot_reload:{user_id}:latest"
        latest_result = redis_client.get(latest_result_key)
        
        memory_content = None
        if latest_result:
            try:
                result_data = json.loads(latest_result)
                # Get the actual memory content from the result
                memory_content = result_data.get("memory_content")
                logger.info(f"Found memory_content in latest result: {memory_content is not None}")
            except Exception as e:
                logger.warning(f"Failed to parse latest result: {e}")
        else:
            logger.warning(f"No latest result found for key: {latest_result_key}")
        
        # Parse node_count to ensure it's an integer
        node_count = memory.get("node_count", 0)
        if isinstance(node_count, str):
            try:
                node_count = int(node_count)
            except:
                node_count = 0
        
        # Return complete information including context
        response_data = {
            "success": True,
            "user_id": user_id,
            "summary": memory.get("summary", ""),
            "generated_at": memory.get("generated_at", ""),
            "node_count": node_count,
            "keywords": memory.get("keywords", []),
            "memory_content": memory_content,  # Include actual content
            "retrieved_at": datetime.utcnow().isoformat()
        }
        
        logger.info(f"Returning response with keys: {list(response_data.keys())}, has_content: {memory_content is not None}")
        return response_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error pulling Hot Reload memory for user {user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve Hot Reload memory: {str(e)}"
        )


@router.post("/force-update/{user_id}")
async def force_update_hot_reload(user_id: str) -> Dict[str, Any]:
    """
    Force update Hot Reload memory for a user, bypassing the keyword check.
    
    Args:
        user_id: The user ID to force update Hot Reload memory for
        
    Returns:
        Dict containing task information
        
    Raises:
        HTTPException: If task fails to start
    """
    try:
        logger.info(f"Force updating Hot Reload memory for user {user_id}")
        
        # Check if already processing
        status = get_hot_reload_status(user_id)
        if status and status.get("current_status") == "processing":
            raise HTTPException(
                status_code=409,
                detail=f"Hot Reload already processing for user {user_id}"
            )
        
        # Trigger Hot Reload processing with force flag
        task = process_hot_reload_memory.apply_async(
            args=[user_id, True],  # True for force mode
            queue='conversation_queue'
        )
        
        logger.info(f"Force update triggered for user {user_id}, task ID: {task.id}")
        
        return {
            "success": True,
            "user_id": user_id,
            "task_id": task.id,
            "status": "triggered",
            "force_mode": True,
            "triggered_at": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error forcing Hot Reload update for user {user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to trigger force update: {str(e)}"
        )


@router.get("/logs/{user_id}")
async def get_hot_reload_logs_endpoint(
    user_id: str,
    limit: int = Query(default=10, ge=1, le=100, description="Maximum number of log sessions to return")
) -> Dict[str, Any]:
    """
    Get Hot Reload processing logs for a user.
    
    Args:
        user_id: The user ID to get logs for
        limit: Maximum number of log sessions to return (1-100)
        
    Returns:
        Dict containing log entries
        
    Raises:
        HTTPException: If error occurs
    """
    try:
        logger.info(f"Getting Hot Reload logs for user {user_id} (limit={limit})")
        
        # Get logs from file system
        logs = get_hot_reload_logs(user_id, limit)
        
        if not logs:
            return {
                "success": True,
                "user_id": user_id,
                "logs": [],
                "message": "No logs found",
                "retrieved_at": datetime.utcnow().isoformat()
            }
        
        # Group logs by session
        sessions = {}
        for entry in logs:
            session_id = entry.get("session_id", "unknown")
            if session_id not in sessions:
                sessions[session_id] = {
                    "session_id": session_id,
                    "task_id": entry.get("task_id"),
                    "start_time": None,
                    "end_time": None,
                    "success": None,
                    "events": []
                }
            
            # Track session times
            if entry.get("event") == "session_start":
                sessions[session_id]["start_time"] = entry.get("timestamp")
            elif entry.get("event") == "session_complete":
                sessions[session_id]["end_time"] = entry.get("timestamp")
                sessions[session_id]["success"] = entry.get("success", False)
            
            sessions[session_id]["events"].append(entry)
        
        # Convert to list and sort by start time
        session_list = list(sessions.values())
        session_list.sort(key=lambda x: x.get("start_time", ""), reverse=True)
        
        return {
            "success": True,
            "user_id": user_id,
            "total_sessions": len(session_list),
            "sessions": session_list,
            "retrieved_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting Hot Reload logs for user {user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve logs: {str(e)}"
        )


@router.get("/status/{user_id}")
async def get_hot_reload_status_endpoint(user_id: str) -> Dict[str, Any]:
    """
    Get the current Hot Reload processing status for a user.
    
    Args:
        user_id: The user ID to check status for
        
    Returns:
        Dict containing status information
        
    Raises:
        HTTPException: If error occurs
    """
    try:
        logger.info(f"Getting Hot Reload status for user {user_id}")
        
        # Get status from Redis
        status = get_hot_reload_status(user_id)
        
        if not status:
            return {
                "success": True,
                "user_id": user_id,
                "status": "no_data",
                "message": "No Hot Reload processing history found",
                "checked_at": datetime.utcnow().isoformat()
            }
        
        return {
            "success": True,
            "user_id": user_id,
            "status_data": status,
            "checked_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting Hot Reload status for user {user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve status: {str(e)}"
        )


@router.delete("/clear/{user_id}")
async def clear_hot_reload_data(user_id: str) -> Dict[str, Any]:
    """
    Clear Hot Reload memory and related data for a user.
    This is mainly for testing and debugging purposes.
    
    Args:
        user_id: The user ID to clear data for
        
    Returns:
        Dict containing clear operation result
        
    Raises:
        HTTPException: If error occurs
    """
    try:
        logger.info(f"Clearing Hot Reload data for user {user_id}")
        
        import redis
        redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
        
        # Clear all Hot Reload related keys for this user
        keys_to_delete = [
            f"hot_reload:memory:{user_id}",
            f"hot_reload:{user_id}:status",
            f"hot_reload:{user_id}:task_id",
            f"hot_reload:{user_id}:start_time",
            f"hot_reload:{user_id}:latest",
            f"hot_reload:conversation_increment:{user_id}",
            f"hot_reload:stepx_history:{user_id}"
        ]
        
        deleted_count = 0
        for key in keys_to_delete:
            if redis_client.delete(key):
                deleted_count += 1
        
        logger.info(f"Cleared {deleted_count} Hot Reload keys for user {user_id}")
        
        return {
            "success": True,
            "user_id": user_id,
            "keys_deleted": deleted_count,
            "cleared_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error clearing Hot Reload data for user {user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to clear data: {str(e)}"
        )