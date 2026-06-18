"""
Token Usage API Routes
Token使用跟踪的API路由定义
"""

from fastapi import APIRouter, HTTPException, Request, Query, Depends
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import logging
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database_manager_async import async_db_manager
from auth_related.service_auth import verify_service_request
from .token_usage_models import (
    TokenUsageReport,
    TokenUsageResponse,
    TokenUsageSummary,
    ProviderStatistics,
    CleanupResponse
)

# Configure logging
logger = logging.getLogger(__name__)

# Create routers
report_router = APIRouter(
    prefix="/report",
    tags=["Token Usage Report"],
)

admin_router = APIRouter(
    prefix="/admin/token-usage",
    tags=["Token Usage Admin"],
)


# ================== Report Endpoint (Service HMAC Protected) ==================

@report_router.post("/token-usage", response_model=Dict[str, Any])
async def report_token_usage(
    report: TokenUsageReport,
    request: Request
):
    """
    接收Token使用报告
    供服务（agents, containers）报告token使用情况
    需要Service HMAC认证
    """
    # 验证Service HMAC认证
    # 这里使用"agent"作为默认服务类型，因为大部分token使用来自agent
    # 可以根据需要修改为支持多种服务类型
    try:
        await verify_service_request(request, "agent", report)
    except HTTPException as agent_error:
        # 如果agent认证失败，尝试container认证
        if agent_error.status_code == 401:
            try:
                await verify_service_request(request, "container", report)
            except HTTPException as container_error:
                # 如果两种认证都失败，抛出container的错误信息（更准确）
                logger.error(f"Both agent and container auth failed. Agent: {agent_error.detail}, Container: {container_error.detail}")
                raise container_error
        else:
            raise agent_error
    
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 保存Token使用记录
        result = await async_db_manager.save_token_usage(
            task_id=report.task_id,
            worker_id=report.worker_id,
            provider=report.provider,
            model=report.model,
            input_tokens=report.input_tokens,
            output_tokens=report.output_tokens,
            success=report.success,
            key_used=report.key_used,
            user_id=report.user_id,
            request_type=report.request_type,
            response_time_ms=report.response_time_ms,
            error_message=report.error_message,
            metadata=report.metadata
        )
        
        logger.info(f"Token usage reported: task={report.task_id}, "
                   f"total={report.input_tokens + report.output_tokens} tokens, "
                   f"provider={report.provider}/{report.model}")
        
        return {
            "status": "success",
            "message": "Token usage reported successfully",
            "id": result["id"],
            "task_id": result["task_id"],
            "total_tokens": result["total_tokens"],
            "timestamp": result["timestamp"]
        }
        
    except Exception as e:
        logger.error(f"Error saving token usage report: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to save token usage: {str(e)}")


# ================== Admin Endpoints (Admin HMAC Protected) ==================

@admin_router.get("/raw", response_model=List[TokenUsageResponse])
async def get_raw_token_usage(
    request: Request,
    limit: int = Query(100, ge=1, le=1000, description="返回记录数限制"),
    offset: int = Query(0, ge=0, description="偏移量"),
    user_id: Optional[str] = Query(None, description="用户ID过滤"),
    provider: Optional[str] = Query(None, description="提供商过滤"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期")
):
    """
    获取原始Token使用数据
    Protected admin endpoint for monitoring
    """
    try:
        admin_user = request.state.admin_user  # Set by AdminAuthMiddleware
        logger.info(f"Admin {admin_user} fetching raw token usage data")
        
        await async_db_manager.init_pool()
        
        # 如果指定了日期范围
        if start_date and end_date:
            records = await async_db_manager.get_token_usage_by_date_range(
                start_date=start_date,
                end_date=end_date,
                user_id=user_id,
                provider=provider,
                limit=limit
            )
        # 如果只指定了用户
        elif user_id and not start_date:
            records = await async_db_manager.get_token_usage_by_user(
                user_id=user_id,
                limit=limit,
                offset=offset
            )
        else:
            # 默认获取最近的记录
            if not end_date:
                end_date = datetime.now()
            if not start_date:
                start_date = end_date - timedelta(days=7)  # 默认最近7天
            
            records = await async_db_manager.get_token_usage_by_date_range(
                start_date=start_date,
                end_date=end_date,
                user_id=user_id,
                provider=provider,
                limit=limit
            )
        
        logger.info(f"Admin {admin_user} retrieved {len(records)} token usage records")
        
        # 转换为响应模型
        return [TokenUsageResponse(**record) for record in records]
        
    except Exception as e:
        logger.error(f"Error fetching raw token usage: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching token usage")


@admin_router.get("/task/{task_id}", response_model=Optional[TokenUsageResponse])
async def get_token_usage_by_task(
    task_id: str,
    request: Request
):
    """
    获取特定任务的Token使用记录
    Protected admin endpoint
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching token usage for task: {task_id}")
        
        await async_db_manager.init_pool()
        
        record = await async_db_manager.get_token_usage_by_task(task_id)
        
        if not record:
            raise HTTPException(status_code=404, detail=f"Token usage for task {task_id} not found")
        
        return TokenUsageResponse(**record)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching token usage for task: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@admin_router.get("/user/{user_id}", response_model=List[TokenUsageResponse])
async def get_token_usage_by_user(
    user_id: str,
    request: Request,
    limit: int = Query(100, ge=1, le=1000, description="返回记录数限制"),
    offset: int = Query(0, ge=0, description="偏移量")
):
    """
    获取特定用户的Token使用记录
    Protected admin endpoint
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching token usage for user: {user_id}")
        
        await async_db_manager.init_pool()
        
        records = await async_db_manager.get_token_usage_by_user(
            user_id=user_id,
            limit=limit,
            offset=offset
        )
        
        logger.info(f"Admin {admin_user} retrieved {len(records)} records for user {user_id}")
        
        return [TokenUsageResponse(**record) for record in records]
        
    except Exception as e:
        logger.error(f"Error fetching user token usage: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@admin_router.get("/summary", response_model=TokenUsageSummary)
async def get_token_usage_summary(
    request: Request,
    user_id: Optional[str] = Query(None, description="用户ID过滤"),
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期")
):
    """
    获取Token使用汇总统计
    Protected admin endpoint
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching token usage summary")
        
        await async_db_manager.init_pool()
        
        summary = await async_db_manager.get_token_usage_summary(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date
        )
        
        return TokenUsageSummary(**summary)
        
    except Exception as e:
        logger.error(f"Error fetching token usage summary: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@admin_router.get("/range", response_model=List[TokenUsageResponse])
async def get_token_usage_by_range(
    request: Request,
    start_date: datetime = Query(..., description="开始日期"),
    end_date: datetime = Query(..., description="结束日期"),
    user_id: Optional[str] = Query(None, description="用户ID过滤"),
    provider: Optional[str] = Query(None, description="提供商过滤"),
    limit: int = Query(1000, ge=1, le=10000, description="返回记录数限制")
):
    """
    获取指定时间范围内的Token使用记录
    用于账单和成本分析
    Protected admin endpoint
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching token usage for range: {start_date} to {end_date}")
        
        await async_db_manager.init_pool()
        
        records = await async_db_manager.get_token_usage_by_date_range(
            start_date=start_date,
            end_date=end_date,
            user_id=user_id,
            provider=provider,
            limit=limit
        )
        
        logger.info(f"Admin {admin_user} retrieved {len(records)} records for date range")
        
        return [TokenUsageResponse(**record) for record in records]
        
    except Exception as e:
        logger.error(f"Error fetching token usage by range: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@admin_router.get("/providers", response_model=List[ProviderStatistics])
async def get_provider_statistics(
    request: Request,
    start_date: Optional[datetime] = Query(None, description="开始日期"),
    end_date: Optional[datetime] = Query(None, description="结束日期")
):
    """
    获取提供商和模型的使用统计
    显示最常用的模型和成本分布
    Protected admin endpoint
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching provider statistics")
        
        await async_db_manager.init_pool()
        
        # 获取汇总统计
        summary = await async_db_manager.get_token_usage_summary(
            start_date=start_date,
            end_date=end_date
        )
        
        # 转换为ProviderStatistics格式
        provider_stats = []
        for provider_data in summary.get("by_provider", []):
            # 计算额外的统计信息
            async with async_db_manager.get_connection() as conn:
                # 构建查询条件
                conditions = ["provider = $1", "model = $2"]
                params = [provider_data["provider"], provider_data["model"]]
                
                if start_date:
                    conditions.append(f"timestamp >= ${len(params) + 1}")
                    params.append(start_date)
                
                if end_date:
                    conditions.append(f"timestamp <= ${len(params) + 1}")
                    params.append(end_date)
                
                where_clause = " WHERE " + " AND ".join(conditions)
                
                # 获取成功率和平均响应时间
                stats_row = await conn.fetchrow(f"""
                    SELECT 
                        COUNT(CASE WHEN success = TRUE THEN 1 END)::float / COUNT(*)::float as success_rate,
                        AVG(response_time_ms) as avg_response_time_ms,
                        AVG(total_tokens) as avg_tokens_per_request
                    FROM token_usage
                    {where_clause}
                """, *params)
                
                provider_stats.append(ProviderStatistics(
                    provider=provider_data["provider"],
                    model=provider_data["model"],
                    request_count=provider_data["request_count"],
                    total_tokens=provider_data["total_tokens"],
                    avg_tokens_per_request=float(stats_row["avg_tokens_per_request"] or 0),
                    success_rate=float(stats_row["success_rate"] or 0) * 100,
                    avg_response_time_ms=float(stats_row["avg_response_time_ms"]) if stats_row["avg_response_time_ms"] else None
                ))
        
        # 按total_tokens降序排序
        provider_stats.sort(key=lambda x: x.total_tokens, reverse=True)
        
        logger.info(f"Admin {admin_user} retrieved statistics for {len(provider_stats)} provider/model combinations")
        
        return provider_stats
        
    except Exception as e:
        logger.error(f"Error fetching provider statistics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@admin_router.delete("/cleanup", response_model=CleanupResponse)
async def cleanup_old_token_usage(
    request: Request,
    days_to_keep: int = Query(90, ge=1, le=365, description="保留最近N天的记录")
):
    """
    清理旧的Token使用记录
    默认保留最近90天的数据
    Protected admin endpoint
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} initiating token usage cleanup (keeping {days_to_keep} days)")
        
        await async_db_manager.init_pool()
        
        # 计算截止日期
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)
        
        # 执行清理
        deleted_count = await async_db_manager.delete_old_token_usage(days_to_keep)
        
        logger.info(f"Admin {admin_user} cleaned up {deleted_count} old token usage records")
        
        return CleanupResponse(
            deleted_count=deleted_count,
            cutoff_date=cutoff_date.isoformat(),
            message=f"Successfully deleted {deleted_count} token usage records older than {cutoff_date.date()}"
        )
        
    except Exception as e:
        logger.error(f"Error cleaning up token usage: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error during cleanup")