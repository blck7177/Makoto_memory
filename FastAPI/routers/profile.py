# =============================================================================
# Memory Management Container - Profile Router
# =============================================================================

import logging
import sys
import os
from datetime import datetime
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel, Field

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from FastAPI.tasks.profile_tasks import (
    generate_user_profile_task,
    get_user_profile_task
)

# Setup logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(
    prefix="/profile",
    tags=["profile"],
    responses={404: {"description": "Not found"}},
)

# =============================================================================
# Request/Response Models
# =============================================================================

class UserProfileRequest(BaseModel):
    """Request model for user profile operations"""
    user_id: str = Field(..., description="User ID to generate or retrieve profile for")

class ProfileData(BaseModel):
    """User profile data structure"""
    identity: str = Field("暂无相关信息", description="身份特征")
    education: str = Field("暂无相关信息", description="教育背景")
    work_and_skill: str = Field("暂无相关信息", description="职业经历与技能")
    location: str = Field("暂无相关信息", description="地理背景")
    relationship: str = Field("暂无相关信息", description="长期社会关系")
    interest: str = Field("暂无相关信息", description="稳定兴趣偏好")
    lifestyle: str = Field("暂无相关信息", description="生活方式")
    health: str = Field("暂无相关信息", description="健康状况")
    finance: str = Field("暂无相关信息", description="财务状况")
    digital_behavior: str = Field("暂无相关信息", description="数字行为")
    values_beliefs: str = Field("暂无相关信息", description="价值观与信念")
    aspirations: str = Field("暂无相关信息", description="人生目标与规划")
    generated_at: str = Field(..., description="Profile generation timestamp")

class UserProfileResponse(BaseModel):
    """Response model for user profile operations"""
    success: bool = Field(..., description="Whether the operation was successful")
    user_id: str = Field(..., description="User ID")
    profile: Optional[ProfileData] = Field(None, description="User profile data")
    message: str = Field(..., description="Operation message")
    task_id: Optional[str] = Field(None, description="Celery task ID")
    generated_at: Optional[str] = Field(None, description="When the profile was generated")
    retrieved_at: Optional[str] = Field(None, description="When the profile was retrieved")

class TaskSubmittedResponse(BaseModel):
    """Response model for task submission"""
    success: bool = Field(..., description="Whether task was submitted successfully")
    task_id: str = Field(..., description="Celery task ID")
    message: str = Field(..., description="Task submission message")

# =============================================================================
# Profile Endpoints
# =============================================================================

@router.post("/generate", response_model=UserProfileResponse)
async def generate_user_profile(request: UserProfileRequest):
    """
    Generate a new user profile based on memory nodes.
    
    This endpoint triggers profile generation which:
    - Retrieves fact-based memory nodes from Qdrant
    - Analyzes them using LLM to extract user characteristics
    - Saves the profile to Redis (replacing any existing one)
    
    Args:
        request: UserProfileRequest containing user_id
        
    Returns:
        UserProfileResponse with generated profile data
    """
    try:
        logger.info(f"Generating profile for user: {request.user_id}")
        
        # Submit the task and wait for result
        task = generate_user_profile_task.apply_async(
            args=[request.user_id],
            queue='search_queue'
        )
        
        # Wait for task completion (with timeout)
        result = task.get(timeout=60)  # 60 second timeout
        
        # Check if task succeeded
        if result.get("status") == "SUCCESS":
            profile_data = result.get("profile")
            
            return UserProfileResponse(
                success=True,
                user_id=request.user_id,
                profile=ProfileData(**profile_data) if profile_data else None,
                message=result.get("message", "Profile generated successfully"),
                task_id=result.get("task_id"),
                generated_at=profile_data.get("generated_at") if profile_data else None,
                retrieved_at=None
            )
        else:
            # Task failed
            raise HTTPException(
                status_code=500,
                detail=f"Profile generation failed: {result.get('error', 'Unknown error')}"
            )
            
    except Exception as e:
        logger.error(f"Error generating profile: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate profile: {str(e)}"
        )

@router.post("/generate/async", response_model=TaskSubmittedResponse)
async def generate_user_profile_async(request: UserProfileRequest):
    """
    Generate a new user profile asynchronously.
    
    This endpoint submits a profile generation task and returns immediately.
    Use the task_id to check the status of the generation.
    
    Args:
        request: UserProfileRequest containing user_id
        
    Returns:
        TaskSubmittedResponse with task_id
    """
    try:
        logger.info(f"Submitting async profile generation for user: {request.user_id}")
        
        # Submit the task
        task = generate_user_profile_task.apply_async(
            args=[request.user_id],
            queue='search_queue'
        )
        
        return TaskSubmittedResponse(
            success=True,
            task_id=task.id,
            message=f"Profile generation task submitted for user {request.user_id}"
        )
        
    except Exception as e:
        logger.error(f"Error submitting profile generation task: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to submit profile generation task: {str(e)}"
        )

@router.post("/retrieve", response_model=UserProfileResponse)
async def retrieve_user_profile(request: UserProfileRequest):
    """
    Retrieve an existing user profile from cache.
    
    This endpoint retrieves a previously generated profile from Redis cache.
    If no profile exists, it returns a not found response.
    
    Args:
        request: UserProfileRequest containing user_id
        
    Returns:
        UserProfileResponse with cached profile data or not found message
    """
    try:
        logger.info(f"Retrieving profile for user: {request.user_id}")
        
        # Submit the task and wait for result
        task = get_user_profile_task.apply_async(
            args=[request.user_id],
            queue='search_queue'
        )
        
        # Wait for task completion (with timeout)
        result = task.get(timeout=10)  # 10 second timeout for retrieval
        
        # Check if task succeeded
        if result.get("status") == "SUCCESS":
            profile_data = result.get("profile")
            found = result.get("found", False)
            
            if found and profile_data:
                return UserProfileResponse(
                    success=True,
                    user_id=request.user_id,
                    profile=ProfileData(**profile_data),
                    message="Profile retrieved successfully",
                    task_id=result.get("task_id"),
                    generated_at=profile_data.get("generated_at"),
                    retrieved_at=result.get("retrieved_at")
                )
            else:
                return UserProfileResponse(
                    success=False,
                    user_id=request.user_id,
                    profile=None,
                    message="No profile found for this user",
                    task_id=result.get("task_id"),
                    generated_at=None,
                    retrieved_at=result.get("retrieved_at")
                )
        else:
            # Task failed
            raise HTTPException(
                status_code=500,
                detail=f"Profile retrieval failed: {result.get('error', 'Unknown error')}"
            )
            
    except Exception as e:
        logger.error(f"Error retrieving profile: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve profile: {str(e)}"
        )

@router.get("/status/{task_id}")
async def get_task_status(task_id: str):
    """
    Get the status of a profile generation task.
    
    Args:
        task_id: The Celery task ID
        
    Returns:
        Task status and result if completed
    """
    try:
        from celery.result import AsyncResult
        
        task = AsyncResult(task_id)
        
        if task.state == 'PENDING':
            response = {
                'state': task.state,
                'current': 0,
                'total': 1,
                'status': 'Pending...'
            }
        elif task.state != 'FAILURE':
            response = {
                'state': task.state,
                'current': task.info.get('current', 0),
                'total': task.info.get('total', 1),
                'status': task.info.get('status', '')
            }
            if task.state == 'SUCCESS':
                response['result'] = task.info
        else:
            # Task failed
            response = {
                'state': task.state,
                'current': 1,
                'total': 1,
                'status': str(task.info),  # Exception message
            }
            
        return response
        
    except Exception as e:
        logger.error(f"Error checking task status: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to check task status: {str(e)}"
        )

# =============================================================================
# Debug Endpoints
# =============================================================================

@router.get("/debug/fact-status/{user_id}")
async def get_user_fact_status(user_id: str):
    """
    Get current fact accumulation status for a user.
    
    Returns:
        - Current facts in Qdrant
        - Last known total
        - Accumulated increment
        - Whether threshold will trigger
    """
    import redis
    from database.qdrant_client import QdrantLocalClient
    from database.qdrant_model import QdrantModel
    
    # Initialize Redis client
    REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
    REDIS_PORT = int(os.getenv('REDIS_PORT', '6379'))
    REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', '')
    REDIS_DB = int(os.getenv('REDIS_DB', '0'))
    
    if REDIS_PASSWORD:
        redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            password=REDIS_PASSWORD,
            db=REDIS_DB,
            decode_responses=True
        )
    else:
        redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            db=REDIS_DB,
            decode_responses=True
        )
    
    try:
        # Get current Qdrant count
        client = QdrantLocalClient(host='qdrant', port=6334)
        qdrant_model = QdrantModel(client, user_id)
        current_qdrant_facts = qdrant_model.get_fact_nodes_count()
        
        # Get Redis counters
        last_total = int(redis_client.get(f"user_fact_total:{user_id}") or 0)
        accumulated = int(redis_client.get(f"user_fact_increment:{user_id}") or 0)
        profile_last_generated = redis_client.get(f"user_profile_last_generated:{user_id}")
        
        threshold = int(os.getenv('PROFILE_FACT_THRESHOLD', '10'))
        
        return {
            "user_id": user_id,
            "current_facts_in_qdrant": current_qdrant_facts,
            "last_known_total": last_total,
            "accumulated_increment": accumulated,
            "threshold": threshold,
            "will_trigger": accumulated >= threshold,
            "profile_last_generated": profile_last_generated,
            "facts_until_trigger": max(0, threshold - accumulated) if accumulated < threshold else 0
        }
    except Exception as e:
        logger.error(f"Error getting fact status for user {user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get fact status: {str(e)}"
        )

# =============================================================================
# Health Check
# =============================================================================

@router.get("/health")
async def profile_health_check():
    """Check if the profile service is healthy"""
    return {
        "status": "healthy",
        "service": "profile",
        "timestamp": datetime.now().isoformat()
    }