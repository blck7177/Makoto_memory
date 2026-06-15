"""
Service Management Routes
API endpoints for service result storage and retrieval
"""

from fastapi import APIRouter, HTTPException, status
from typing import Dict, Any, Optional
import logging
import sys
import os
import json
import redis
from celery.result import AsyncResult

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.mongodb_service_manager import mongodb_service_manager
from FastAPI.celery_app import app as celery_app

# Configure logging
logger = logging.getLogger(__name__)

# Redis client for keyword recommendations
def get_redis_client():
    """Get Redis client instance"""
    return redis.Redis(
        host=os.getenv('REDIS_HOST', 'redis'),
        port=int(os.getenv('REDIS_PORT', 6379)),
        db=int(os.getenv('REDIS_DB', 0)),
        decode_responses=True
    )

# Create router
router = APIRouter(prefix="/service", tags=["service-management"])


@router.post("/store")
async def store_service_result(request: Dict[str, Any]):
    """
    Store service execution result in MongoDB
    
    Request Body:
    {
        "user_id": "user_123",
        "service": "podcast",
        "execution_id": "exec_20240901_123456",
        "status": {
            "state": "completed",
            "error": null
        },
        "results": {...},
        "completed_at": "2024-09-01T12:40:00Z"
    }
    """
    try:
        # Extract required fields
        user_id = request.get("user_id")
        service = request.get("service")
        execution_id = request.get("execution_id")
        
        if not all([user_id, service, execution_id]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing required fields: user_id, service, execution_id"
            )
        
        logger.info(f"📦 Storing service result - User: {user_id}, Service: {service}, Execution: {execution_id}")
        
        # Save to MongoDB
        success = mongodb_service_manager.save_service_result(user_id, request)
        
        if success:
            logger.info(f"✅ Service result stored successfully: {execution_id}")
            return {
                "status": "success",
                "message": "Service result stored successfully",
                "execution_id": execution_id
            }
        else:
            logger.error(f"❌ Failed to store service result: {execution_id}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to store service result in database"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error storing service result: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.post("/error")
async def store_service_error(request: Dict[str, Any]):
    """
    Store service execution error in MongoDB
    
    Request Body:
    {
        "user_id": "user_123",
        "service": "podcast",
        "execution_id": "exec_20240901_123456",
        "status": {
            "state": "failed",
            "error": "Error message",
            "error_details": {...}
        },
        "completed_at": "2024-09-01T12:40:00Z"
    }
    """
    try:
        # Extract required fields
        user_id = request.get("user_id")
        service = request.get("service")
        execution_id = request.get("execution_id")
        
        if not all([user_id, service, execution_id]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing required fields: user_id, service, execution_id"
            )
        
        logger.info(f"❌ Storing service error - User: {user_id}, Service: {service}, Execution: {execution_id}")
        
        # Save to MongoDB
        success = mongodb_service_manager.save_service_error(user_id, request)
        
        if success:
            logger.info(f"✅ Service error stored successfully: {execution_id}")
            return {
                "status": "success",
                "message": "Service error stored successfully",
                "execution_id": execution_id
            }
        else:
            logger.error(f"❌ Failed to store service error: {execution_id}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to store service error in database"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error storing service error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/history/{user_id}/{service}")
async def get_service_history(
    user_id: str,
    service: str,
    limit: int = 20,
    offset: int = 0
):
    """
    Get historical service executions for a user/service
    
    Args:
        user_id: User identifier
        service: Service name
        limit: Maximum number of results (default: 20)
        offset: Number of results to skip (default: 0)
        
    Returns:
        List of service executions with pagination info
    """
    try:
        logger.info(f"📜 Retrieving service history - User: {user_id}, Service: {service}, Limit: {limit}, Offset: {offset}")
        
        # Get from MongoDB
        result = mongodb_service_manager.get_user_service_history(user_id, service, limit, offset)
        
        logger.info(f"✅ Retrieved {len(result.get('executions', []))} executions for {user_id}/{service}")
        return result
        
    except Exception as e:
        logger.error(f"❌ Error retrieving service history: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve service history: {str(e)}"
        )


@router.get("/podcast/titles/{user_id}")
async def get_podcast_titles(
    user_id: str,
    count: int = 3
):
    """
    Get unique titles from recent podcast executions (optimized for deduplication)
    
    Args:
        user_id: User identifier
        count: Number of recent executions to scan (default: 3)
        
    Returns:
        Unique titles from recent podcast executions
    """
    try:
        service = "podcast"  # Service-specific endpoint
        logger.info(f"📝 Retrieving recent podcast titles - User: {user_id}, Count: {count}")
        
        # Validate count parameter
        if count < 1 or count > 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Count must be between 1 and 10"
            )
        
        # Get titles from MongoDB
        result = mongodb_service_manager.get_recent_titles(user_id, service, count)
        
        if result.get("status") == "error":
            logger.error(f"❌ Error from MongoDB: {result.get('error')}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Database error: {result.get('error')}"
            )
        
        logger.info(f"✅ Retrieved {result.get('count', 0)} unique titles from {result.get('executions_scanned', 0)} executions")
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error retrieving podcast titles: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve podcast titles: {str(e)}"
        )


@router.get("/podcast/{user_id}/keywords")
async def get_podcast_keywords(user_id: str):
    """
    Get podcast keyword recommendations for a user
    
    Args:
        user_id: User identifier
    
    Returns:
        Keyword recommendations or generation status
    """
    try:
        logger.info(f"🎯 Getting podcast keyword recommendations for user: {user_id}")
        
        # Get Redis client
        redis_client = get_redis_client()
        
        # Check for cached recommendations
        key = f"podcast_keyword_recommendation:{user_id}"
        recommendation_json = redis_client.get(key)
        
        if recommendation_json:
            # Parse and return cached recommendations
            recommendation_data = json.loads(recommendation_json)
            
            # Add status and freshness info
            last_update_key = f"keyword_recommendation_last_update:{user_id}"
            last_update = redis_client.get(last_update_key)
            
            if last_update:
                # Calculate age of recommendations
                from datetime import datetime
                last_time = datetime.fromisoformat(last_update)
                hours_old = (datetime.now() - last_time).total_seconds() / 3600
                recommendation_data['age_hours'] = round(hours_old, 2)
            
            recommendation_data['status'] = 'ready'
            logger.info(f"✅ Found cached recommendations for user {user_id}")
            return recommendation_data
        else:
            # No cached recommendations, trigger generation
            logger.info(f"⚠️ No cached recommendations for user {user_id}, triggering generation")
            
            # Trigger async task in search queue
            task = celery_app.send_task(
                'monitoring_tasks.generate_podcast_keyword_recommendation',
                args=[user_id],
                queue='search_queue'
            )
            
            return {
                "status": "generating",
                "task_id": task.id,
                "message": "Keyword recommendations are being generated. Please check back in a few seconds.",
                "user_id": user_id
            }
            
    except Exception as e:
        logger.error(f"❌ Error getting podcast keywords for {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get podcast keywords: {str(e)}"
        )


@router.post("/podcast/{user_id}/keywords/refresh")
async def refresh_podcast_keywords(user_id: str):
    """
    Force refresh podcast keyword recommendations for a user
    
    Args:
        user_id: User identifier
    
    Returns:
        Task status information
    """
    try:
        logger.info(f"🔄 Force refreshing podcast keywords for user {user_id}")
        
        # Trigger async task in search queue
        task = celery_app.send_task(
            'monitoring_tasks.generate_podcast_keyword_recommendation',
            args=[user_id],
            queue='search_queue'
        )
        
        logger.info(f"✅ Refresh task triggered: {task.id}")
        
        return {
            "status": "refreshing",
            "task_id": task.id,
            "message": "Keyword recommendations refresh has been triggered.",
            "user_id": user_id
        }
        
    except Exception as e:
        logger.error(f"❌ Error refreshing podcast keywords for {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to refresh podcast keywords: {str(e)}"
        )


@router.get("/podcast/{user_id}/keywords/status/{task_id}")
async def get_podcast_keywords_task_status(user_id: str, task_id: str):
    """
    Check the status of a keyword recommendation generation task
    
    Args:
        user_id: User identifier
        task_id: Celery task ID
    
    Returns:
        Task status and result if available
    """
    try:
        logger.info(f"📊 Checking task status {task_id} for user {user_id}")
        
        # Get task result
        result = AsyncResult(task_id, app=celery_app)
        
        if result.ready():
            if result.successful():
                # Task completed successfully
                task_result = result.get()
                
                # Also try to get the cached result
                redis_client = get_redis_client()
                key = f"podcast_keyword_recommendation:{user_id}"
                recommendation_json = redis_client.get(key)
                
                if recommendation_json:
                    recommendation_data = json.loads(recommendation_json)
                    recommendation_data['status'] = 'ready'
                    recommendation_data['task_status'] = 'SUCCESS'
                    logger.info(f"✅ Task {task_id} completed successfully")
                    return recommendation_data
                else:
                    return {
                        "status": "completed",
                        "task_status": "SUCCESS",
                        "result": task_result,
                        "user_id": user_id
                    }
            else:
                # Task failed
                logger.error(f"❌ Task {task_id} failed: {result.info}")
                return {
                    "status": "failed",
                    "task_status": "FAILURE",
                    "error": str(result.info),
                    "user_id": user_id
                }
        else:
            # Task still pending
            return {
                "status": "processing",
                "task_status": result.state,
                "task_id": task_id,
                "user_id": user_id
            }
            
    except Exception as e:
        logger.error(f"❌ Error checking task status {task_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to check task status: {str(e)}"
        )


@router.delete("/cleanup/{user_id}")
async def cleanup_old_executions(
    user_id: str,
    days_to_keep: int = 30
):
    """
    Clean up old service executions for a user
    
    Args:
        user_id: User identifier
        days_to_keep: Number of days to keep executions (default: 30)
        
    Returns:
        Number of documents deleted
    """
    try:
        logger.info(f"🗑️ Cleaning up old executions - User: {user_id}, Days to keep: {days_to_keep}")
        
        # Clean up in MongoDB
        deleted_count = mongodb_service_manager.cleanup_old_executions(user_id, days_to_keep)
        
        logger.info(f"✅ Cleaned up {deleted_count} old executions for user {user_id}")
        return {
            "status": "success",
            "message": f"Cleaned up {deleted_count} old executions",
            "user_id": user_id,
            "deleted_count": deleted_count
        }
        
    except Exception as e:
        logger.error(f"❌ Error cleaning up old executions: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clean up old executions: {str(e)}"
        )


@router.get("/{user_id}/{service}/{execution_id}")
async def get_service_execution(
    user_id: str,
    service: str,
    execution_id: str
):
    """
    Retrieve specific service execution from MongoDB
    
    NOTE: This is a catch-all route and must be defined last
    
    Args:
        user_id: User identifier
        service: Service name
        execution_id: Execution identifier
        
    Returns:
        Complete service execution record
    """
    try:
        logger.info(f"📜 Retrieving service execution - User: {user_id}, Service: {service}, Execution: {execution_id}")
        
        # Get from MongoDB
        document = mongodb_service_manager.get_service_execution(user_id, service, execution_id)
        
        if document:
            logger.info(f"✅ Service execution found: {execution_id}")
            return document
        else:
            logger.warning(f"⚠️ Service execution not found: {execution_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Service execution not found: {execution_id}"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error retrieving service execution: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve service execution: {str(e)}"
        )