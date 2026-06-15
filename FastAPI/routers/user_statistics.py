from datetime import datetime
from fastapi import APIRouter, HTTPException, status, Query
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
import logging

try:
    # Relative imports for when used as a package
    from ..tasks.monitoring_tasks import get_latest_user_statistics, get_user_statistics_history
except ImportError:
    # Absolute imports for direct execution
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from tasks.monitoring_tasks import get_latest_user_statistics, get_user_statistics_history

# Setup logging
logger = logging.getLogger(__name__)

# =============================================================================
# Pydantic Models for Request/Response Validation
# =============================================================================

class UserStatistics(BaseModel):
    """Pydantic model for user statistics"""
    user_id: str = Field(..., description="User ID")
    conversation_count: int = Field(..., description="Number of conversations")
    processed_conversations: int = Field(..., description="Number of processed conversations")
    unprocessed_conversations: int = Field(..., description="Number of unprocessed conversations")
    first_conversation: Optional[datetime] = Field(None, description="First conversation timestamp")
    last_conversation: Optional[datetime] = Field(None, description="Last conversation timestamp")
    avg_conversation_length: float = Field(..., description="Average conversation length")

class UserStatisticsData(BaseModel):
    """Pydantic model for user statistics data"""
    total_users: int = Field(..., description="Total number of users")
    total_conversations: int = Field(..., description="Total number of conversations")
    user_stats: List[UserStatistics] = Field(..., description="Per-user statistics")
    last_updated: datetime = Field(..., description="Last update timestamp")

class UserStatisticsResponse(BaseModel):
    """Pydantic model for user statistics response"""
    task_id: str = Field(..., description="Task ID")
    timestamp: datetime = Field(..., description="Response timestamp")
    response_time: float = Field(..., description="Response time in seconds")
    status: str = Field(..., description="Task status")
    statistics: UserStatisticsData = Field(..., description="User statistics data")

class UserStatisticsHistoryResponse(BaseModel):
    """Pydantic model for user statistics history response"""
    count: int = Field(..., description="Number of history entries")
    history: List[UserStatisticsResponse] = Field(..., description="Historical user statistics")

# =============================================================================
# Router Definition
# =============================================================================

router = APIRouter(tags=["user-statistics"], prefix="/user-statistics")

@router.get("/", response_model=UserStatisticsResponse)
async def get_user_statistics():
    """
    Get the latest user conversation statistics
    
    Returns:
        UserStatisticsResponse: Latest user statistics data
    """
    try:
        # Get latest statistics from Redis
        latest_stats = get_latest_user_statistics()
        
        if not latest_stats:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No user statistics available yet. Please wait for the next scan."
            )
        
        # Check if there was an error in the statistics
        if latest_stats.get("status") == "failed":
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"User statistics scan failed: {latest_stats.get('error', 'Unknown error')}"
            )
        
        logger.info(f"Retrieved user statistics with {latest_stats.get('statistics', {}).get('total_users', 0)} users")
        
        return UserStatisticsResponse(**latest_stats)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving user statistics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve user statistics: {str(e)}"
        )

@router.get("/history", response_model=UserStatisticsHistoryResponse)
async def get_user_statistics_history(
    hours: int = Query(default=24, ge=1, le=168, description="Number of hours to look back (1-168)")
):
    """
    Get user statistics history for the specified number of hours
    
    Args:
        hours (int): Number of hours to look back (1-168, default: 24)
        
    Returns:
        UserStatisticsHistoryResponse: Historical user statistics data
    """
    try:
        # Get statistics history from Redis
        history = get_user_statistics_history(hours=hours)
        
        # Convert to response format
        history_responses = []
        for entry in history:
            if entry.get("status") == "completed" and "statistics" in entry:
                try:
                    history_responses.append(UserStatisticsResponse(**entry))
                except Exception as e:
                    logger.warning(f"Skipping invalid history entry: {e}")
                    continue
        
        logger.info(f"Retrieved {len(history_responses)} user statistics history entries for {hours} hours")
        
        return UserStatisticsHistoryResponse(
            count=len(history_responses),
            history=history_responses
        )
        
    except Exception as e:
        logger.error(f"Error retrieving user statistics history: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve user statistics history: {str(e)}"
        )

@router.get("/summary")
async def get_user_statistics_summary():
    """
    Get a summary of user statistics
    
    Returns:
        Dict: Summary statistics
    """
    try:
        # Get latest statistics from Redis
        latest_stats = get_latest_user_statistics()
        
        if not latest_stats:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No user statistics available yet. Please wait for the next scan."
            )
        
        # Check if there was an error in the statistics
        if latest_stats.get("status") == "failed":
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"User statistics scan failed: {latest_stats.get('error', 'Unknown error')}"
            )
        
        statistics = latest_stats.get("statistics", {})
        user_stats = statistics.get("user_stats", [])
        
        # Calculate summary metrics
        summary = {
            "total_users": statistics.get("total_users", 0),
            "total_conversations": statistics.get("total_conversations", 0),
            "last_updated": statistics.get("last_updated"),
            "response_time": latest_stats.get("response_time", 0),
            "active_users": len([u for u in user_stats if u.get("conversation_count", 0) > 0]),
            "avg_conversations_per_user": 0,
            "most_active_user": None,
            "least_active_user": None
        }
        
        if user_stats:
            # Calculate average conversations per user
            total_conversations = sum(u.get("conversation_count", 0) for u in user_stats)
            if len(user_stats) > 0:
                summary["avg_conversations_per_user"] = total_conversations / len(user_stats)
            
            # Find most and least active users
            if user_stats:
                most_active = max(user_stats, key=lambda u: u.get("conversation_count", 0))
                least_active = min(user_stats, key=lambda u: u.get("conversation_count", 0))
                
                summary["most_active_user"] = {
                    "user_id": most_active.get("user_id"),
                    "conversation_count": most_active.get("conversation_count", 0)
                }
                
                summary["least_active_user"] = {
                    "user_id": least_active.get("user_id"),
                    "conversation_count": least_active.get("conversation_count", 0)
                }
        
        logger.info(f"Generated user statistics summary for {summary['total_users']} users")
        
        return summary
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating user statistics summary: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate user statistics summary: {str(e)}"
        )

@router.get("/health")
async def user_statistics_health_check():
    """Health check endpoint for user statistics service"""
    try:
        # Check if we can retrieve statistics from Redis
        latest_stats = get_latest_user_statistics()
        
        if latest_stats:
            status_check = "healthy"
            message = "User statistics service is running and data is available"
        else:
            status_check = "healthy_no_data"
            message = "User statistics service is running but no data is available yet"
        
        return {
            "status": status_check,
            "timestamp": datetime.now().isoformat(),
            "message": message
        }
        
    except Exception as e:
        logger.error(f"User statistics health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": datetime.now().isoformat(),
            "message": f"User statistics service error: {str(e)}"
        } 