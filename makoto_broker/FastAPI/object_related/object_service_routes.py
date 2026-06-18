"""
Object Service Registration Routes
处理 Object Service 的注册、确认和报告
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
import logging
from typing import Dict, Any, Optional
from datetime import datetime

# 导入数据库管理器
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager

# 配置日志
logger = logging.getLogger(__name__)

# 数据模型定义
class ObjectServiceRegistration(BaseModel):
    """Object Service注册信息"""
    object_service_id: str
    service_name: str
    internal_ip: str
    port: int
    service_description: Optional[str] = None
    storage_type: Optional[str] = None  # "minio" or "local"
    minio_endpoint: Optional[str] = None
    capabilities: Optional[Dict[str, Any]] = None
    timestamp: Optional[str] = None

class ObjectServiceReport(BaseModel):
    """Object Service报告信息"""
    object_service_id: str
    uptime_seconds: int
    total_objects: int
    total_users: int
    total_conversations: int
    total_size_bytes: int
    storage_stats: Optional[Dict[str, Any]] = None
    timestamp: Optional[str] = None

# 创建路由器
router = APIRouter(prefix="/object-services", tags=["object-services"])

@router.post("/register")
async def register_object_service(
    registration: ObjectServiceRegistration,
    request: Request
):
    """
    Object Service注册端点
    处理新服务注册和已有服务的重新注册
    """
    # Verify HMAC authentication
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "object", registration)
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        service_data = await async_db_manager.register_object_service(
            registration.object_service_id,
            registration.service_name,
            registration.internal_ip,
            registration.port,
            registration.service_description,
            registration.storage_type,
            registration.minio_endpoint,
            registration.capabilities
        )
        
        is_new = service_data.get("is_new_registration", False)
        was_confirmed = service_data.get("was_confirmed", False)
        
        if is_new:
            # 新服务注册
            logger.info(f"New object service registered: {registration.object_service_id} at {registration.internal_ip}:{registration.port}")
            message = f"Object service {registration.object_service_id} registered successfully"
            next_step = "Please call /object-services/confirm to confirm registration"
        else:
            # 重新注册
            if was_confirmed:
                logger.info(f"Previously confirmed object service re-registered: {registration.object_service_id}")
                message = f"Object service {registration.object_service_id} already registered and confirmed, information updated"
                next_step = "Registration is already complete, no further action needed"
            else:
                logger.info(f"Unconfirmed object service re-registered: {registration.object_service_id}")
                message = f"Object service {registration.object_service_id} was already registered but not confirmed, information updated"
                next_step = "Please call /object-services/confirm to confirm registration"
        
        return {
            "status": "success",
            "message": message,
            "object_service_id": registration.object_service_id,
            "registered_at": service_data["registered_at"],
            "last_seen": service_data["last_seen"],
            "is_new_registration": is_new,
            "was_confirmed": was_confirmed,
            "current_confirmed": service_data.get("confirmed", False),
            "next_step": next_step
        }
        
    except Exception as e:
        logger.error(f"Error registering object service: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Registration failed: {str(e)}")

@router.post("/confirm")
async def confirm_object_service_registration(
    object_service_id: str,
    request: Request
):
    """
    Object Service注册确认端点
    服务启动后调用此端点确认已经完成注册流程
    """
    # Verify HMAC authentication
    # Note: Since this uses query parameters, we need to pass None for body
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "object", None)
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 检查服务是否已注册
        registration = await async_db_manager.get_object_service_registration(object_service_id)
        if not registration:
            raise HTTPException(status_code=404, detail=f"Object service {object_service_id} not found in registration")
        
        # 确认注册
        confirmed = await async_db_manager.confirm_object_service_registration(object_service_id)
        if not confirmed:
            raise HTTPException(status_code=500, detail=f"Failed to confirm registration for object service {object_service_id}")
        
        logger.info(f"Object service registration confirmed: {object_service_id}")
        
        return {
            "status": "success",
            "message": f"Object service {object_service_id} registration confirmed successfully",
            "object_service_id": object_service_id,
            "confirmed_at": datetime.now().isoformat(),
            "registration_complete": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error confirming object service registration: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Confirmation failed: {str(e)}")

@router.post("/report")
async def receive_object_service_report(
    report: ObjectServiceReport,
    request: Request
):
    """
    Object Service报告端点
    服务周期性向此端点发送运行状态信息
    """
    # Verify HMAC authentication
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "object", report)
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 检查服务是否已注册
        registration = await async_db_manager.get_object_service_registration(report.object_service_id)
        if not registration:
            raise HTTPException(status_code=404, detail=f"Object service {report.object_service_id} not registered")
        
        # 保存报告数据
        report_data = await async_db_manager.save_object_service_report(
            report.object_service_id,
            report.uptime_seconds,
            report.total_objects,
            report.total_users,
            report.total_conversations,
            report.total_size_bytes,
            report.storage_stats
        )
        
        logger.info(f"Report received from object service {report.object_service_id}: {report.total_objects} objects, {report.total_size_bytes} bytes")
        
        return {
            "status": "success",
            "message": f"Report from {report.object_service_id} received successfully",
            "object_service_id": report.object_service_id,
            "processed_at": report_data["reported_at"]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing object service report: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Report processing failed: {str(e)}")

@router.get("/status")
async def get_object_services_status():
    """
    获取所有Object Service的状态信息
    包括注册信息和最新报告信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 获取所有注册的服务
        registered_services = await async_db_manager.get_all_registered_object_services()
        
        # 构建状态信息
        services_status = {}
        for registration in registered_services:
            service_id = registration["object_service_id"]
            
            # 获取最新的报告
            report = await async_db_manager.get_object_service_report(service_id)
            
            services_status[service_id] = {
                "registration": registration,
                "report": report,
                "is_confirmed": registration.get("confirmed", False)
            }
        
        # 获取汇总信息
        summary = await async_db_manager.get_object_services_summary()
        
        return {
            "services": services_status,
            "summary": summary,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting object services status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")

@router.get("/{object_service_id}/status")
async def get_object_service_status(object_service_id: str):
    """
    获取特定Object Service的状态信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 获取注册信息
        registration = await async_db_manager.get_object_service_registration(object_service_id)
        if not registration:
            raise HTTPException(status_code=404, detail=f"Object service {object_service_id} not found")
        
        # 获取最新报告
        report = await async_db_manager.get_object_service_report(object_service_id)
        
        return {
            "registration": registration,
            "report": report,
            "is_confirmed": registration.get("confirmed", False),
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting object service status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")

@router.get("/summary")
async def get_object_services_summary():
    """
    获取Object Service汇总统计信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        summary = await async_db_manager.get_object_services_summary()
        return summary
        
    except Exception as e:
        logger.error(f"Error getting object services summary: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get summary: {str(e)}")