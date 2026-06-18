"""
Provider Service Registration Routes
处理 Provider Service 的注册、确认和报告
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime

# 导入数据库管理器
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager

# 配置日志
logger = logging.getLogger(__name__)

# 数据模型定义
class ProviderRegistration(BaseModel):
    """Provider Service注册信息"""
    provider_id: str
    provider_name: str
    internal_ip: str
    port: int
    provider_description: Optional[str] = None
    capabilities: Optional[Dict[str, Any]] = None  # {"tts": true, "embedding": true}
    models: Optional[Dict[str, Any]] = None  # {"tts": [...], "embedding": [...]}
    timestamp: Optional[str] = None

class ProviderReport(BaseModel):
    """Provider Service报告信息"""
    provider_id: str
    uptime_seconds: int
    cpu_usage: Optional[float] = None
    memory_usage: Optional[float] = None
    service_stats: Optional[Dict[str, Any]] = None  # tts_requests, embedding_requests等
    timestamp: Optional[str] = None

class EnhancedProviderReport(BaseModel):
    """增强的Provider Service报告信息（包含容器级别数据）"""
    provider_id: str
    containers: List[Dict[str, Any]]  # 容器级别的详细报告
    timestamp: Optional[str] = None
    total_containers: Optional[int] = None
    active_containers: Optional[int] = None
    total_requests: Optional[int] = None
    total_errors: Optional[int] = None

class ProviderConfirmation(BaseModel):
    """Provider Service确认信息"""
    provider_id: str

# 创建路由器
router = APIRouter(prefix="/provider", tags=["provider"])

@router.post("/register")
async def register_provider(
    registration: ProviderRegistration,
    request: Request
):
    """
    Provider Service注册端点
    处理新服务注册和已有服务的重新注册
    """
    # Verify HMAC authentication
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "provider", registration)

    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        provider_data = await async_db_manager.register_provider(
            registration.provider_id,
            registration.provider_name,
            registration.internal_ip,
            registration.port,
            registration.provider_description,
            registration.capabilities,
            registration.models
        )

        is_new = provider_data.get("is_new_registration", False)
        was_confirmed = provider_data.get("was_confirmed", False)

        if is_new:
            # 新服务注册
            logger.info(f"New provider service registered: {registration.provider_id} at {registration.internal_ip}:{registration.port}")
            message = f"Provider service {registration.provider_id} registered successfully"
            next_step = "Please call /provider/confirm to confirm registration"
        else:
            # 重新注册
            if was_confirmed:
                logger.info(f"Previously confirmed provider service re-registered: {registration.provider_id}")
                message = f"Provider service {registration.provider_id} already registered and confirmed, information updated"
                next_step = "Registration is already complete, no further action needed"
            else:
                logger.info(f"Unconfirmed provider service re-registered: {registration.provider_id}")
                message = f"Provider service {registration.provider_id} was already registered but not confirmed, information updated"
                next_step = "Please call /provider/confirm to confirm registration"

        return {
            "status": "success",
            "message": message,
            "provider_id": registration.provider_id,
            "registered_at": provider_data["registered_at"],
            "last_seen": provider_data["last_seen"],
            "is_new_registration": is_new,
            "was_confirmed": was_confirmed,
            "confirmed": provider_data.get("confirmed", False),
            "next_step": next_step
        }

    except Exception as e:
        logger.error(f"Error in provider registration: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Registration failed: {str(e)}")

@router.post("/confirm")
async def confirm_provider_registration(
    confirmation: ProviderConfirmation,
    request: Request
):
    """
    确认Provider Service注册
    完成服务注册流程，标记为已确认
    """
    # Verify HMAC authentication
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "provider", confirmation)

    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        result = await async_db_manager.confirm_provider_registration(confirmation.provider_id)

        logger.info(f"Provider service {confirmation.provider_id} registration confirmed")

        return {
            "status": "success",
            "message": f"Provider service {confirmation.provider_id} registration confirmed",
            "provider_id": result["provider_id"],
            "confirmed": result["confirmed"],
            "confirmed_at": result["confirmed_at"]
        }

    except ValueError as e:
        # 服务不存在
        logger.error(f"Provider service not found: {confirmation.provider_id}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error confirming provider registration: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Confirmation failed: {str(e)}")

@router.post("/report")
async def report_provider_health(
    report: ProviderReport,
    request: Request
):
    """
    Provider Service健康报告端点
    接收并记录服务的运行状态信息
    """
    # Verify HMAC authentication
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "provider", report)

    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        result = await async_db_manager.save_provider_report(
            report.provider_id,
            report.uptime_seconds,
            report.cpu_usage,
            report.memory_usage,
            report.service_stats
        )

        logger.debug(f"Provider service {report.provider_id} health report received")

        return {
            "status": "success",
            "message": f"Health report received for {report.provider_id}",
            "provider_id": result["provider_id"],
            "reported_at": result["reported_at"]
        }

    except ValueError as e:
        # 服务未注册
        logger.error(f"Unregistered provider service attempted to report: {report.provider_id}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing provider health report: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Report processing failed: {str(e)}")

@router.get("/list")
async def list_providers():
    """
    列出所有注册的Provider Services
    返回所有提供者服务的状态和信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        providers = await async_db_manager.list_all_providers()

        return {
            "status": "success",
            "count": len(providers),
            "providers": providers
        }

    except Exception as e:
        logger.error(f"Error listing provider services: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to list providers: {str(e)}")

@router.get("/{provider_id}")
async def get_provider_info(provider_id: str):
    """
    获取特定Provider Service的详细信息
    包括注册信息、最近报告和运行状态
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        provider_info = await async_db_manager.get_provider_info(provider_id)

        if not provider_info:
            raise HTTPException(status_code=404, detail=f"Provider service {provider_id} not found")

        return {
            "status": "success",
            "provider": provider_info
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting provider info for {provider_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get provider info: {str(e)}")

@router.delete("/{provider_id}")
async def unregister_provider(
    provider_id: str,
    request: Request
):
    """
    注销Provider Service
    从系统中移除提供者服务（需要HMAC认证）
    """
    # Verify HMAC authentication - 使用简化的验证，只需要provider_id
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "provider", {"provider_id": provider_id})

    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        # 这里可以添加实际的删除逻辑
        # 为了安全起见，通常我们不直接删除，而是标记为inactive
        async with async_db_manager.get_connection() as conn:
            result = await conn.execute("""
                UPDATE registered_providers
                SET status = 'inactive', last_seen = $1
                WHERE provider_id = $2
                RETURNING provider_id
            """, datetime.now(), provider_id)

            if not result:
                raise HTTPException(status_code=404, detail=f"Provider service {provider_id} not found")

        logger.info(f"Provider service {provider_id} marked as inactive")

        return {
            "status": "success",
            "message": f"Provider service {provider_id} unregistered successfully"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error unregistering provider {provider_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to unregister provider: {str(e)}")

@router.post("/report/enhanced")
async def report_provider_health_enhanced(
    report: EnhancedProviderReport,
    request: Request
):
    """
    增强的Provider Service健康报告端点
    接收并记录容器级别的详细运行状态信息
    """
    # Verify HMAC authentication
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "provider", report)

    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        result = await async_db_manager.save_enhanced_provider_report(
            report.provider_id,
            report.containers
        )

        logger.info(f"Enhanced report received for {report.provider_id} with {len(report.containers)} containers")

        return {
            "status": "success",
            "message": f"Enhanced health report received for {report.provider_id}",
            "provider_id": result["provider_id"],
            "containers_reported": result["containers_reported"],
            "reported_at": result["reported_at"]
        }

    except ValueError as e:
        # 服务未注册
        logger.error(f"Unregistered provider service attempted to report: {report.provider_id}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing enhanced provider health report: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Enhanced report processing failed: {str(e)}")

@router.get("/provider/{provider_id}/containers")
async def get_provider_containers(provider_id: str):
    """
    获取Provider的所有容器信息
    返回该Provider下所有容器的状态和信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        containers = await async_db_manager.get_provider_containers(provider_id)

        return {
            "status": "success",
            "provider_id": provider_id,
            "containers": containers,
            "count": len(containers)
        }

    except Exception as e:
        logger.error(f"Error getting containers for provider {provider_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get containers: {str(e)}")

@router.get("/provider/{provider_id}/metrics")
async def get_provider_metrics(
    provider_id: str,
    time_range: str = "1h"
):
    """
    获取Provider的性能指标历史数据
    支持的时间范围：1h, 6h, 24h, 7d
    """
    try:
        # 解析时间范围
        time_map = {
            "1h": 1,
            "6h": 6,
            "24h": 24,
            "7d": 168
        }
        hours = time_map.get(time_range, 1)

        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        metrics = await async_db_manager.get_provider_metrics(provider_id, hours)

        # 按容器分组
        containers_metrics = {}
        for metric in metrics:
            container_id = metric.get("container_id", "unknown")
            if container_id not in containers_metrics:
                containers_metrics[container_id] = []
            containers_metrics[container_id].append(metric)

        return {
            "status": "success",
            "provider_id": provider_id,
            "time_range": time_range,
            "containers": containers_metrics,
            "total_data_points": len(metrics)
        }

    except Exception as e:
        logger.error(f"Error getting metrics for provider {provider_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get metrics: {str(e)}")

@router.get("/status/summary")
async def get_providers_summary():
    """
    获取Provider Services状态汇总
    返回所有提供者服务的统计信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()

        providers = await async_db_manager.list_all_providers()

        # 计算统计信息
        total_count = len(providers)
        active_count = sum(1 for p in providers if p.get("status") == "active")
        confirmed_count = sum(1 for p in providers if p.get("confirmed"))

        # 收集所有支持的模型
        all_tts_models = set()
        all_embedding_models = set()

        for provider in providers:
            if provider.get("models"):
                if "tts" in provider["models"]:
                    all_tts_models.update(provider["models"]["tts"])
                if "embedding" in provider["models"]:
                    all_embedding_models.update(provider["models"]["embedding"])

        return {
            "status": "success",
            "summary": {
                "total_registered": total_count,
                "active_providers": active_count,
                "confirmed_providers": confirmed_count,
                "inactive_providers": total_count - active_count,
                "available_tts_models": list(all_tts_models),
                "available_embedding_models": list(all_embedding_models)
            },
            "providers": providers
        }

    except Exception as e:
        logger.error(f"Error getting providers summary: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get providers summary: {str(e)}")