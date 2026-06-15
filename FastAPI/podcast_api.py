"""
Podcast API Module
Handles task creation, status updates, and result retrieval for podcast generation
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, Path
from pydantic import BaseModel, Field
import uuid

from .mongodb_manager import get_mongodb_manager

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/podcast", tags=["podcast"])


# Pydantic models for request/response
class CreateTaskRequest(BaseModel):
    """Request model for creating a podcast task"""
    user_id: str = Field(..., description="User ID")
    keywords: List[str] = Field(..., description="Keywords for podcast generation")
    voice_response: bool = Field(default=True, description="Whether to generate audio")
    agent_id: Optional[str] = Field(None, description="Agent handling the request")
    broker_task_id: Optional[str] = Field(None, description="Broker task ID")
    celery_task_id: Optional[str] = Field(None, description="Celery task ID")


class UpdateTaskStatusRequest(BaseModel):
    """Request model for updating task status"""
    state: str = Field(..., description="Task state: pending|processing|completed|failed")
    progress: Optional[float] = Field(None, ge=0.0, le=1.0, description="Progress (0-1)")
    current_step: Optional[str] = Field(None, description="Current processing step")


class UpdateTaskResultsRequest(BaseModel):
    """Request model for updating task results"""
    search_results: Optional[List[Dict[str, Any]]] = Field(None, description="Search results")
    final_content: Optional[str] = Field(None, description="Generated podcast content")
    audio_segments: Optional[List[Dict[str, Any]]] = Field(None, description="Audio segment information")
    audio_metadata: Optional[Dict[str, Any]] = Field(None, description="Audio metadata")


class TaskResponse(BaseModel):
    """Response model for task information"""
    execution_id: str
    user_id: str
    service: str
    status: Dict[str, Any]
    request_data: Dict[str, Any]
    results: Optional[Dict[str, Any]]
    error: Optional[str]
    metadata: Dict[str, Any]


@router.post("/task", response_model=TaskResponse)
async def create_task(request: CreateTaskRequest):
    """
    Create a new podcast task
    
    This endpoint is called when a podcast generation request is initiated
    """
    try:
        # Generate execution ID if not provided
        execution_id = request.celery_task_id or f"podcast_{uuid.uuid4().hex}"
        
        # Get MongoDB manager
        mongo = await get_mongodb_manager()
        
        # Prepare request data
        request_data = {
            "keywords": request.keywords,
            "voice_response": request.voice_response,
            "thread_id": f"podcast_{request.user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "agent_id": request.agent_id,
            "broker_task_id": request.broker_task_id,
            "celery_task_id": request.celery_task_id
        }
        
        # Create task in MongoDB
        task = await mongo.create_task(
            user_id=request.user_id,
            service="podcast",
            execution_id=execution_id,
            request_data=request_data
        )
        
        # Convert datetime objects for response
        if task:
            return TaskResponse(
                execution_id=task["execution_id"],
                user_id=request.user_id,
                service=task["service"],
                status=task["status"],
                request_data=task["request_data"],
                results=task.get("results"),
                error=task.get("error"),
                metadata=task.get("metadata", {})
            )
        else:
            raise HTTPException(status_code=500, detail="Failed to create task")
            
    except Exception as e:
        logger.error(f"Error creating task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/task/{execution_id}")
async def get_task(
    execution_id: str = Path(..., description="Execution ID"),
    user_id: str = Query(..., description="User ID"),
    include_audio_url: bool = Query(False, description="Include audio URL if available")
):
    """
    Get complete task information by execution ID
    
    Returns the current status and results of a podcast task.
    This is used for specific task retrieval after completion notification.
    """
    try:
        # Get MongoDB manager
        mongo = await get_mongodb_manager()
        
        # Get task
        task = await mongo.get_task(user_id=user_id, execution_id=execution_id)
        
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        
        # Build comprehensive response
        response = {
            "execution_id": task["execution_id"],
            "user_id": user_id,
            "service": task["service"],
            "status": task["status"],
            "request_data": task["request_data"],
            "error": task.get("error"),
            "metadata": task.get("metadata", {})
        }
        
        # Process results for better structure
        if task.get("results"):
            results = task["results"]
            
            # Structure the results for client consumption
            structured_results = {
                "search_results": results.get("search_results", []),
                "final_content": results.get("final_content"),
                "audio_segments": results.get("audio_segments", []),
                "audio_metadata": results.get("audio_metadata", {}),
                "audio_upload": results.get("audio_upload")  # Include the raw audio_upload data
            }
            
            # Add audio information if available
            if results.get("audio_upload"):
                audio_info = results["audio_upload"]
                structured_results["audio"] = {
                    "object_id": audio_info.get("object_id"),
                    "container_id": audio_info.get("container_id"),
                    "bucket": audio_info.get("bucket"),
                    "status": audio_info.get("upload_status"),
                    "format": "mp3"
                }
                
                # Generate audio URL if requested and available
                if include_audio_url and audio_info.get("object_id"):
                    # This URL would be handled by another endpoint that retrieves from Object Service
                    structured_results["audio"]["url"] = f"/podcast/audio/{audio_info['object_id']}"
                    structured_results["audio"]["download_url"] = f"/podcast/download/{audio_info['object_id']}"
            
            response["results"] = structured_results
        else:
            response["results"] = None
        
        return response
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/task/{execution_id}/status")
async def update_task_status(
    execution_id: str,
    request: UpdateTaskStatusRequest,
    user_id: str = Query(..., description="User ID")
):
    """
    Update task status
    
    Used by Makoto_v5 to update task progress
    """
    try:
        # Get MongoDB manager
        mongo = await get_mongodb_manager()
        
        # Update status
        success = await mongo.update_task_status(
            user_id=user_id,
            execution_id=execution_id,
            state=request.state,
            progress=request.progress,
            current_step=request.current_step
        )
        
        if success:
            return {"status": "success", "message": "Task status updated"}
        else:
            raise HTTPException(status_code=404, detail="Task not found")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating task status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/task/{execution_id}/results")
async def update_task_results(
    execution_id: str,
    request: UpdateTaskResultsRequest,
    user_id: str = Query(..., description="User ID")
):
    """
    Update task results
    
    Used by Makoto_v5 to store podcast generation results
    """
    try:
        # Get MongoDB manager
        mongo = await get_mongodb_manager()
        
        # Prepare results
        results = {
            "search_results": request.search_results,
            "final_content": request.final_content,
            "audio_segments": request.audio_segments,
            "audio_metadata": request.audio_metadata,
            "updated_at": datetime.utcnow().isoformat()
        }
        
        # Update results
        success = await mongo.update_task_results(
            user_id=user_id,
            execution_id=execution_id,
            results=results
        )
        
        if success:
            # Also update status to completed if results are provided
            await mongo.update_task_status(
                user_id=user_id,
                execution_id=execution_id,
                state="completed",
                progress=1.0,
                current_step="completed"
            )
            return {"status": "success", "message": "Task results updated"}
        else:
            raise HTTPException(status_code=404, detail="Task not found")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating task results: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/task/{execution_id}/error")
async def update_task_error(
    execution_id: str,
    user_id: str = Query(..., description="User ID"),
    error: str = Query(..., description="Error message")
):
    """
    Update task with error information
    
    Used when podcast generation fails
    """
    try:
        # Get MongoDB manager
        mongo = await get_mongodb_manager()
        
        # Update error
        success = await mongo.update_task_error(
            user_id=user_id,
            execution_id=execution_id,
            error=error
        )
        
        if success:
            return {"status": "success", "message": "Task error updated"}
        else:
            raise HTTPException(status_code=404, detail="Task not found")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating task error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/user/{user_id}/tasks")
async def get_user_tasks(
    user_id: str = Path(..., description="User ID"),
    service: Optional[str] = Query(None, description="Filter by service"),
    state: Optional[str] = Query(None, description="Filter by state"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of tasks"),
    skip: int = Query(0, ge=0, description="Number of tasks to skip")
):
    """
    Get all tasks for a user
    
    Returns a list of tasks with optional filtering
    """
    try:
        # Get MongoDB manager
        mongo = await get_mongodb_manager()
        
        # Get tasks
        tasks = await mongo.get_user_tasks(
            user_id=user_id,
            service=service,
            state=state,
            limit=limit,
            skip=skip
        )
        
        return {
            "user_id": user_id,
            "tasks": tasks,
            "count": len(tasks),
            "filters": {
                "service": service,
                "state": state,
                "limit": limit,
                "skip": skip
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting user tasks: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/user/{user_id}/stats")
async def get_user_task_stats(user_id: str = Path(..., description="User ID")):
    """
    Get task statistics for a user
    
    Returns counts of tasks by state
    """
    try:
        # Get MongoDB manager
        mongo = await get_mongodb_manager()
        
        # Get stats
        stats = await mongo.get_task_stats(user_id=user_id)
        
        return {
            "user_id": user_id,
            "stats": stats,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting task stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/task/{execution_id}")
async def delete_task(
    execution_id: str = Path(..., description="Execution ID"),
    user_id: str = Query(..., description="User ID")
):
    """
    Delete a task
    
    Removes a task from the database
    """
    try:
        # Get MongoDB manager
        mongo = await get_mongodb_manager()
        
        # Delete task
        success = await mongo.delete_task(
            user_id=user_id,
            execution_id=execution_id
        )
        
        if success:
            return {"status": "success", "message": "Task deleted"}
        else:
            raise HTTPException(status_code=404, detail="Task not found")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/recent")
async def get_recent_podcasts(
    user_id: str = Query(..., description="User ID"),
    limit: int = Query(5, ge=1, le=20, description="Number of podcasts to retrieve")
):
    """
    Get recent completed podcasts for a user
    
    This endpoint is used when user first enters the podcast interface
    Returns the most recent completed podcasts sorted by creation time
    """
    try:
        # Get MongoDB manager
        mongo = await get_mongodb_manager()
        
        # Get recent completed tasks
        tasks = await mongo.get_recent_completed_tasks(
            user_id=user_id,
            service="podcast",
            limit=limit
        )
        
        return {
            "status": "success",
            "user_id": user_id,
            "podcasts": tasks,
            "count": len(tasks),
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting recent podcasts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status/{task_id}")
async def get_podcast_status(task_id: str):
    """
    Legacy endpoint for backward compatibility
    Redirects to the new task endpoint
    """
    # This is a placeholder for backward compatibility
    # In production, you'd want to extract user_id from the task_id or session
    return {
        "message": "Please use /podcast/task/{execution_id} endpoint with user_id parameter",
        "task_id": task_id,
        "status": "deprecated"
    }