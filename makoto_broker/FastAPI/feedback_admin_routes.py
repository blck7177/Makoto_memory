"""
Feedback Admin Routes Module
管理员反馈路由模块 - 处理反馈管理相关的API端点
"""

from fastapi import APIRouter, HTTPException, status, Query
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
import logging
from uuid import UUID

# 导入本地模块
from database_manager_async import async_db_manager
from feedback_models import (
    FeedbackResponse,
    FeedbackListResponse,
    FeedbackStatsResponse
)

# 配置日志
logger = logging.getLogger(__name__)

# 创建路由器 - 注意这里没有前缀，会在main.py中添加/admin前缀
router = APIRouter(tags=["admin-feedback"])


@router.get("/feedback/list", response_model=FeedbackListResponse)
async def get_all_feedbacks(
    limit: int = Query(50, ge=1, le=200, description="Number of feedbacks to return"),
    offset: int = Query(0, ge=0, description="Number of feedbacks to skip"),
    conversation_id: Optional[str] = Query(None, description="Filter by conversation ID"),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    min_rating: Optional[int] = Query(None, ge=1, le=5, description="Minimum rating"),
    max_rating: Optional[int] = Query(None, ge=1, le=5, description="Maximum rating"),
    feedback_type: Optional[str] = Query(None, description="Filter by feedback type"),
    start_date: Optional[str] = Query(None, description="Start date filter in ISO format"),
    end_date: Optional[str] = Query(None, description="End date filter in ISO format")
):
    """
    获取所有用户的反馈（管理员端点）

    支持多种过滤条件
    """
    try:
        logger.info(f"Admin fetching feedbacks (limit={limit}, offset={offset})")

        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        # 构建查询条件
        conditions = []
        params = []
        param_count = 1

        if conversation_id:
            conditions.append(f"conversation_id = ${param_count}")
            params.append(conversation_id)
            param_count += 1

        if user_id:
            conditions.append(f"user_id = ${param_count}")
            params.append(user_id)
            param_count += 1

        if min_rating is not None:
            conditions.append(f"rating >= ${param_count}")
            params.append(min_rating)
            param_count += 1

        if max_rating is not None:
            conditions.append(f"rating <= ${param_count}")
            params.append(max_rating)
            param_count += 1

        if feedback_type:
            conditions.append(f"feedback_type = ${param_count}")
            params.append(feedback_type)
            param_count += 1

        if start_date:
            try:
                # 解析ISO格式的日期字符串
                start_dt = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
                conditions.append(f"created_at >= ${param_count}")
                params.append(start_dt)
                param_count += 1
            except ValueError:
                logger.warning(f"Invalid start_date format: {start_date}")

        if end_date:
            try:
                # 解析ISO格式的日期字符串
                end_dt = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
                conditions.append(f"created_at <= ${param_count}")
                params.append(end_dt)
                param_count += 1
            except ValueError:
                logger.warning(f"Invalid end_date format: {end_date}")

        where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""

        # 添加分页参数
        params.extend([limit, offset])

        async with async_db_manager.get_connection() as conn:
            # 获取总数
            count_query = f"SELECT COUNT(*) FROM conversation_feedback{where_clause}"
            # 只传递过滤参数，不包括分页参数
            count_params = params[:-2] if len(params) > 2 else []
            if count_params:
                total = await conn.fetchval(count_query, *count_params)
            else:
                total = await conn.fetchval(count_query)

            # 获取反馈列表
            query = f"""
                SELECT
                    cf.*,
                    u.username,
                    u.email
                FROM conversation_feedback cf
                LEFT JOIN users u ON cf.user_id = u.id
                {where_clause}
                ORDER BY cf.created_at DESC
                LIMIT ${param_count} OFFSET ${param_count + 1}
            """

            if params:
                rows = await conn.fetch(query, *params)
            else:
                rows = await conn.fetch(query)

            feedbacks = []
            for row in rows:
                feedback_dict = dict(row)
                # 添加用户信息
                feedback = FeedbackResponse(
                    id=str(feedback_dict['id']),
                    conversation_id=str(feedback_dict['conversation_id']),
                    user_id=str(feedback_dict['user_id']),
                    rating=feedback_dict['rating'],
                    feedback_type=feedback_dict.get('feedback_type'),
                    feedback_text=feedback_dict.get('feedback_text'),
                    metadata=feedback_dict.get('metadata'),
                    created_at=feedback_dict['created_at'],
                    updated_at=feedback_dict['updated_at']
                )
                # 附加用户信息到metadata
                if not feedback.metadata:
                    feedback.metadata = {}
                feedback.metadata['username'] = feedback_dict.get('username')
                feedback.metadata['user_email'] = feedback_dict.get('email')
                feedbacks.append(feedback)

            return FeedbackListResponse(
                feedbacks=feedbacks,
                total=total,
                limit=limit,
                offset=offset,
                has_more=(offset + limit) < total
            )

    except Exception as e:
        logger.error(f"Error fetching admin feedbacks: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch feedbacks: {str(e)}"
        )


@router.get("/feedback/stats")
async def get_feedback_statistics(
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    start_date: Optional[str] = Query(None, description="Start date in ISO format"),
    end_date: Optional[str] = Query(None, description="End date in ISO format")
):
    """
    获取反馈统计信息（管理员端点）
    """
    try:
        logger.info("Admin fetching feedback statistics")

        await async_db_manager.init_pool()

        # 构建时间条件
        conditions = []
        params = []
        param_count = 1

        if user_id:
            conditions.append(f"user_id = ${param_count}")
            params.append(user_id)
            param_count += 1

        if start_date:
            try:
                # 解析ISO格式的日期字符串
                start_dt = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
                conditions.append(f"created_at >= ${param_count}")
                params.append(start_dt)
                param_count += 1
            except ValueError:
                logger.warning(f"Invalid start_date format: {start_date}")

        if end_date:
            try:
                # 解析ISO格式的日期字符串
                end_dt = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
                conditions.append(f"created_at <= ${param_count}")
                params.append(end_dt)
                param_count += 1
            except ValueError:
                logger.warning(f"Invalid end_date format: {end_date}")

        where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""

        async with async_db_manager.get_connection() as conn:
            # 获取总体统计
            stats_query = f"""
                SELECT
                    COUNT(*) as total_feedbacks,
                    AVG(rating) as average_rating,
                    COUNT(DISTINCT user_id) as unique_users,
                    COUNT(DISTINCT conversation_id) as unique_conversations
                FROM conversation_feedback
                {where_clause}
            """

            if params:
                stats = await conn.fetchrow(stats_query, *params)
            else:
                stats = await conn.fetchrow(stats_query)

            # 获取评分分布
            rating_query = f"""
                SELECT
                    rating,
                    COUNT(*) as count
                FROM conversation_feedback
                {where_clause}
                GROUP BY rating
                ORDER BY rating
            """

            if params:
                rating_rows = await conn.fetch(rating_query, *params)
            else:
                rating_rows = await conn.fetch(rating_query)
            rating_distribution = {str(row['rating']): row['count'] for row in rating_rows}

            # 获取反馈类型分布
            type_query = f"""
                SELECT
                    feedback_type,
                    COUNT(*) as count
                FROM conversation_feedback
                {where_clause}
                {"AND" if where_clause else "WHERE"} feedback_type IS NOT NULL
                GROUP BY feedback_type
            """

            if params:
                type_rows = await conn.fetch(type_query, *params)
            else:
                type_rows = await conn.fetch(type_query)
            type_distribution = {row['feedback_type']: row['count'] for row in type_rows}

            # 获取时间趋势（最近7天）
            trend_query = f"""
                SELECT
                    DATE(created_at) as date,
                    COUNT(*) as count,
                    AVG(rating) as avg_rating
                FROM conversation_feedback
                WHERE created_at >= NOW() - INTERVAL '7 days'
                {f"AND {' AND '.join(conditions)}" if conditions else ""}
                GROUP BY DATE(created_at)
                ORDER BY date DESC
            """

            if params:
                trend_rows = await conn.fetch(trend_query, *params)
            else:
                trend_rows = await conn.fetch(trend_query)
            daily_trend = [
                {
                    'date': row['date'].isoformat(),
                    'count': row['count'],
                    'average_rating': float(row['avg_rating']) if row['avg_rating'] else 0
                }
                for row in trend_rows
            ]

            # 获取最活跃用户
            active_users_query = f"""
                SELECT
                    cf.user_id,
                    u.username,
                    COUNT(*) as feedback_count,
                    AVG(rating) as avg_rating
                FROM conversation_feedback cf
                LEFT JOIN users u ON cf.user_id = u.id
                {where_clause}
                GROUP BY cf.user_id, u.username
                ORDER BY feedback_count DESC
                LIMIT 10
            """

            if params:
                active_rows = await conn.fetch(active_users_query, *params)
            else:
                active_rows = await conn.fetch(active_users_query)
            top_users = [
                {
                    'user_id': str(row['user_id']),
                    'username': row['username'],
                    'feedback_count': row['feedback_count'],
                    'average_rating': float(row['avg_rating']) if row['avg_rating'] else 0
                }
                for row in active_rows
            ]

            return {
                'total_feedbacks': stats['total_feedbacks'],
                'average_rating': float(stats['average_rating']) if stats['average_rating'] else 0,
                'unique_users': stats['unique_users'],
                'unique_conversations': stats['unique_conversations'],
                'rating_distribution': rating_distribution,
                'feedback_types': type_distribution,
                'daily_trend': daily_trend,
                'top_users': top_users,
                'generated_at': datetime.now().isoformat()
            }

    except Exception as e:
        logger.error(f"Error fetching feedback statistics: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch statistics: {str(e)}"
        )


@router.get("/feedback/{feedback_id}")
async def get_feedback_detail(feedback_id: str):
    """
    获取特定反馈的详细信息（管理员端点）
    """
    try:
        logger.info(f"Admin fetching feedback detail for {feedback_id}")

        await async_db_manager.init_pool()

        async with async_db_manager.get_connection() as conn:
            # 获取反馈详情及用户信息
            feedback = await conn.fetchrow("""
                SELECT
                    cf.*,
                    u.username,
                    u.email,
                    u.created_at as user_created_at
                FROM conversation_feedback cf
                LEFT JOIN users u ON cf.user_id = u.id
                WHERE cf.id = $1
            """, feedback_id)

            if not feedback:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Feedback not found"
                )

            # 获取该用户的其他反馈（最近5条）
            other_feedbacks = await conn.fetch("""
                SELECT
                    id,
                    conversation_id,
                    rating,
                    feedback_type,
                    created_at
                FROM conversation_feedback
                WHERE user_id = $1 AND id != $2
                ORDER BY created_at DESC
                LIMIT 5
            """, feedback['user_id'], feedback_id)

            return {
                'feedback': {
                    'id': str(feedback['id']),
                    'conversation_id': str(feedback['conversation_id']),
                    'user_id': str(feedback['user_id']),
                    'rating': feedback['rating'],
                    'feedback_type': feedback['feedback_type'],
                    'feedback_text': feedback['feedback_text'],
                    'metadata': feedback['metadata'],
                    'created_at': feedback['created_at'].isoformat(),
                    'updated_at': feedback['updated_at'].isoformat()
                },
                'user': {
                    'user_id': str(feedback['user_id']),
                    'username': feedback['username'],
                    'email': feedback['email'],
                    'member_since': feedback['user_created_at'].isoformat() if feedback['user_created_at'] else None
                },
                'user_recent_feedbacks': [
                    {
                        'id': str(fb['id']),
                        'conversation_id': str(fb['conversation_id']),
                        'rating': fb['rating'],
                        'feedback_type': fb['feedback_type'],
                        'created_at': fb['created_at'].isoformat()
                    }
                    for fb in other_feedbacks
                ]
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching feedback detail: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch feedback detail: {str(e)}"
        )


@router.get("/feedback/user/{user_id}")
async def get_user_feedbacks(
    user_id: str,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """
    获取特定用户的所有反馈（管理员端点）
    """
    try:
        logger.info(f"Admin fetching feedbacks for user {user_id}")

        await async_db_manager.init_pool()

        # 使用现有的方法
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
        logger.error(f"Error fetching user feedbacks: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch user feedbacks: {str(e)}"
        )


@router.delete("/feedback/{feedback_id}")
async def delete_feedback(feedback_id: str):
    """
    删除反馈（管理员端点）

    谨慎使用此端点
    """
    try:
        logger.info(f"Admin deleting feedback {feedback_id}")

        await async_db_manager.init_pool()

        async with async_db_manager.get_connection() as conn:
            # 先检查反馈是否存在
            exists = await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM conversation_feedback WHERE id = $1)",
                feedback_id
            )

            if not exists:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Feedback not found"
                )

            # 删除反馈
            await conn.execute(
                "DELETE FROM conversation_feedback WHERE id = $1",
                feedback_id
            )

            logger.info(f"Feedback {feedback_id} deleted successfully")

            return {
                "status": "success",
                "message": "Feedback deleted successfully",
                "feedback_id": feedback_id,
                "timestamp": datetime.now().isoformat()
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting feedback: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete feedback: {str(e)}"
        )