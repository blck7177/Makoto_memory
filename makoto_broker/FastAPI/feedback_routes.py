"""
Feedback Routes Module
用户反馈路由模块 - 处理对话反馈相关的API端点
"""

from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import Dict, Any, Optional
from datetime import datetime
import logging

# 导入本地模块
from database_manager_async import async_db_manager
from auth_related.auth_middleware import get_current_user
from feedback_models import (
    FeedbackSubmit,
    FeedbackUpdate,
    FeedbackResponse,
    FeedbackListResponse,
    FeedbackStatsResponse,
    FeedbackActionResponse
)

# 配置日志
logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter(prefix="/client/feedback", tags=["feedback"])


@router.post("/conversation", response_model=FeedbackActionResponse)
async def submit_feedback(
    feedback: FeedbackSubmit,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    提交或更新对话反馈

    如果用户已经对该对话提交过反馈，则更新现有反馈
    """
    try:
        user_id = str(current_user["user_id"])

        logger.info(f"User {user_id} submitting feedback for conversation {feedback.conversation_id}")

        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        # 保存反馈
        result = await async_db_manager.save_feedback(
            user_id=user_id,
            conversation_id=str(feedback.conversation_id),
            rating=feedback.rating,
            feedback_type=feedback.feedback_type,
            feedback_text=feedback.feedback_text,
            metadata=feedback.metadata
        )

        logger.info(f"Feedback saved successfully: {result['id']}")

        return FeedbackActionResponse(
            status="success",
            message="Feedback submitted successfully",
            feedback_id=result["id"],
            timestamp=datetime.now()
        )

    except Exception as e:
        logger.error(f"Error submitting feedback: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit feedback: {str(e)}"
        )


@router.get("/history", response_model=FeedbackListResponse)
async def get_feedback_history(
    limit: int = Query(20, ge=1, le=100, description="Number of feedbacks to return"),
    offset: int = Query(0, ge=0, description="Number of feedbacks to skip"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    获取用户的反馈历史

    支持分页，按创建时间倒序排列
    """
    try:
        user_id = str(current_user["user_id"])

        logger.info(f"Fetching feedback history for user {user_id} (limit={limit}, offset={offset})")

        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        # 获取反馈历史
        result = await async_db_manager.get_user_feedbacks(
            user_id=user_id,
            limit=limit,
            offset=offset
        )

        # 转换为响应模型
        feedbacks = []
        for fb in result["feedbacks"]:
            feedbacks.append(FeedbackResponse(**fb))

        return FeedbackListResponse(
            feedbacks=feedbacks,
            total=result["total"],
            limit=limit,
            offset=offset,
            has_more=result["has_more"]
        )

    except Exception as e:
        logger.error(f"Error fetching feedback history: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch feedback history: {str(e)}"
        )


@router.get("/conversation/{conversation_id}", response_model=Optional[FeedbackResponse])
async def get_conversation_feedback(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    获取特定对话的反馈

    如果用户还未对该对话提交反馈，返回null
    """
    try:
        user_id = str(current_user["user_id"])

        logger.info(f"Fetching feedback for conversation {conversation_id} by user {user_id}")

        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        # 获取反馈
        feedback = await async_db_manager.get_feedback_by_conversation(
            user_id=user_id,
            conversation_id=conversation_id
        )

        if feedback:
            return FeedbackResponse(**feedback)
        return None

    except Exception as e:
        logger.error(f"Error fetching conversation feedback: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch conversation feedback: {str(e)}"
        )


@router.get("/stats", response_model=FeedbackStatsResponse)
async def get_feedback_stats(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    获取用户的反馈统计信息

    包括总反馈数、平均评分、评分分布等
    """
    try:
        user_id = str(current_user["user_id"])

        logger.info(f"Fetching feedback stats for user {user_id}")

        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        # 获取统计信息
        stats = await async_db_manager.get_feedback_stats(user_id=user_id)

        return FeedbackStatsResponse(**stats)

    except Exception as e:
        logger.error(f"Error fetching feedback stats: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch feedback stats: {str(e)}"
        )


@router.put("/{feedback_id}", response_model=FeedbackActionResponse)
async def update_feedback(
    feedback_id: str,
    update: FeedbackUpdate,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    更新已有的反馈

    只能更新自己提交的反馈
    """
    try:
        user_id = str(current_user["user_id"])

        logger.info(f"User {user_id} updating feedback {feedback_id}")

        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        # 先获取原反馈确认所有权
        async with async_db_manager.get_connection() as conn:
            existing = await conn.fetchrow("""
                SELECT conversation_id FROM conversation_feedback
                WHERE id = $1 AND user_id = $2
            """, feedback_id, user_id)

            if not existing:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Feedback not found or you don't have permission to update it"
                )

            # 更新反馈
            update_data = {k: v for k, v in update.dict().items() if v is not None}
            if update_data:
                set_clause = ", ".join([f"{k} = ${i+3}" for i, k in enumerate(update_data.keys())])
                values = [feedback_id, user_id] + list(update_data.values())

                await conn.execute(f"""
                    UPDATE conversation_feedback
                    SET {set_clause}, updated_at = NOW()
                    WHERE id = $1 AND user_id = $2
                """, *values)

        logger.info(f"Feedback {feedback_id} updated successfully")

        return FeedbackActionResponse(
            status="success",
            message="Feedback updated successfully",
            feedback_id=feedback_id,
            timestamp=datetime.now()
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating feedback: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update feedback: {str(e)}"
        )


@router.delete("/{feedback_id}", response_model=FeedbackActionResponse)
async def delete_feedback(
    feedback_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    删除反馈

    只能删除自己提交的反馈
    """
    try:
        user_id = str(current_user["user_id"])

        logger.info(f"User {user_id} deleting feedback {feedback_id}")

        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        # 删除反馈
        deleted = await async_db_manager.delete_feedback(
            user_id=user_id,
            feedback_id=feedback_id
        )

        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Feedback not found or you don't have permission to delete it"
            )

        logger.info(f"Feedback {feedback_id} deleted successfully")

        return FeedbackActionResponse(
            status="success",
            message="Feedback deleted successfully",
            feedback_id=feedback_id,
            timestamp=datetime.now()
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting feedback: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete feedback: {str(e)}"
        )