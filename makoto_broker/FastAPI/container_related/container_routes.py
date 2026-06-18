"""
Container Routes Module
容器路由模块 - 处理容器注册、汇报相关的路由逻辑
"""

from fastapi import APIRouter, HTTPException, Depends, Request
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
class ContainerRegistration(BaseModel):
    """容器注册信息"""
    container_id: str
    internal_ip: str
    port: int
    container_name: Optional[str] = None
    container_description: Optional[str] = None
    ecs_id: Optional[str] = None
    timestamp: Optional[str] = None

class DatabaseStats(BaseModel):
    """数据库统计信息"""
    conversation_database: int
    vector_database: Dict[str, int]  # 三个table的数据量
    qdrant_database: int

class ContainerReport(BaseModel):
    """容器汇报信息"""
    container_id: str
    uptime_seconds: int  # 运行时间（秒）
    user_count: int      # 负责的用户数量
    database_stats: DatabaseStats
    timestamp: Optional[str] = None  # 容器发送的时间戳（可选）

# 创建路由器
router = APIRouter()

@router.post("/register")
async def register_container(
    registration: ContainerRegistration,
    request: Request
):
    """
    容器注册端点
    处理新容器注册和已有容器的重新注册
    """
    # 验证HMAC认证
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "container", registration)
    
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        container_data = await async_db_manager.register_container(
            registration.container_id,
            registration.internal_ip,
            registration.port,
            registration.container_name,
            registration.container_description,
            registration.ecs_id
        )
        
        is_new = container_data.get("is_new_registration", False)
        was_confirmed = container_data.get("was_confirmed", False)
        
        if is_new:
            # 新容器注册
            logger.info(f"New container registered: {registration.container_id} at {registration.internal_ip}:{registration.port}")
            message = f"Container {registration.container_id} registered successfully"
            next_step = "Please call /registration_confirmation to confirm registration"
        else:
            # 重新注册
            if was_confirmed:
                logger.info(f"Previously confirmed container re-registered: {registration.container_id}")
                message = f"Container {registration.container_id} already registered and confirmed, information updated"
                next_step = "Registration is already complete, no further action needed"
            else:
                logger.info(f"Unconfirmed container re-registered: {registration.container_id}")
                message = f"Container {registration.container_id} was already registered but not confirmed, information updated"
                next_step = "Please call /registration_confirmation to confirm registration"
        
        return {
            "status": "success",
            "message": message,
            "container_id": registration.container_id,
            "registered_at": container_data["registered_at"],
            "last_seen": container_data["last_seen"],
            "is_new_registration": is_new,
            "was_confirmed": was_confirmed,
            "current_confirmed": container_data.get("confirmed", False),
            "next_step": next_step
        }
        
    except Exception as e:
        logger.error(f"Error registering container: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Registration failed: {str(e)}")

@router.post("/registration_confirmation")
async def confirm_container_registration(container_id: str):
    """
    容器注册确认端点
    container启动后调用此端点确认已经完成注册流程
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 检查容器是否已注册
        registration = await async_db_manager.get_container_registration(container_id)
        if not registration:
            raise HTTPException(status_code=404, detail=f"Container {container_id} not found in registration")
        
        # 确认注册
        confirmed = await async_db_manager.confirm_registration(container_id)
        if not confirmed:
            raise HTTPException(status_code=500, detail=f"Failed to confirm registration for container {container_id}")
        
        logger.info(f"Container registration confirmed: {container_id}")
        
        return {
            "status": "success",
            "message": f"Container {container_id} registration confirmed successfully",
            "container_id": container_id,
            "confirmed_at": datetime.now().isoformat(),
            "registration_complete": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error confirming container registration: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Confirmation failed: {str(e)}")

@router.post("/report")
async def receive_container_report(
    report: ContainerReport,
    request: Request
):
    """
    容器汇报端点
    container周期性向此端点发送运行状态信息
    """
    # 验证HMAC认证
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "container", report)
    
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 检查容器是否已注册
        registration = await async_db_manager.get_container_registration(report.container_id)
        if not registration:
            raise HTTPException(status_code=404, detail=f"Container {report.container_id} not registered")
        
        # 保存汇报数据
        database_stats = {
            "conversation_database": report.database_stats.conversation_database,
            "vector_database": report.database_stats.vector_database,
            "qdrant_database": report.database_stats.qdrant_database
        }
        
        report_data = await async_db_manager.save_container_report(
            report.container_id,
            report.uptime_seconds,
            report.user_count,
            database_stats
        )
        
        # 更新容器最后见到时间 (这会自动将状态设置为active)
        await async_db_manager.update_container_last_seen(report.container_id)
        
        logger.info(f"Report received from container {report.container_id}: {report.user_count} users, uptime: {report.uptime_seconds}s")
        
        return {
            "status": "success",
            "message": f"Report from {report.container_id} received successfully",
            "container_id": report.container_id,
            "processed_at": report_data["reported_at"]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing container report: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Report processing failed: {str(e)}")

@router.get("/containers/status")
async def get_containers_status():
    """
    获取所有容器的状态信息
    包括注册信息和最新汇报信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 获取所有注册的容器
        registered_containers = await async_db_manager.get_all_registered_containers()
        
        # 构建状态信息
        containers_status = {}
        for registration in registered_containers:
            container_id = registration["container_id"]
            latest_report = await async_db_manager.get_container_report(container_id)
            
            containers_status[container_id] = {
                "registration": registration,
                "latest_report": latest_report
            }
        
        # 获取汇总统计
        summary = await async_db_manager.get_containers_summary()
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "summary": summary,
            "containers": containers_status
        }
        
    except Exception as e:
        logger.error(f"Error getting container status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Status retrieval failed: {str(e)}")

@router.get("/containers/{container_id}/status")
async def get_container_status(container_id: str):
    """
    获取特定容器的详细状态信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 获取注册信息
        registration = await async_db_manager.get_container_registration(container_id)
        if not registration:
            raise HTTPException(status_code=404, detail=f"Container {container_id} not found")
        
        # 获取最新汇报
        latest_report = await async_db_manager.get_container_report(container_id)
        
        return {
            "status": "success",
            "container_id": container_id,
            "registration": registration,
            "latest_report": latest_report,
            "is_reporting": latest_report is not None,
            "is_confirmed": registration.get("confirmed", False)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting status for container {container_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Status retrieval failed: {str(e)}")

# 提供访问存储数据的函数（供其他模块使用）
async def get_registered_containers():
    """获取所有注册的容器"""
    await async_db_manager.init_pool()
    return await async_db_manager.get_all_registered_containers()

async def get_container_reports():
    """获取所有容器汇报"""
    await async_db_manager.init_pool()
    return await async_db_manager.get_all_container_reports()

async def get_containers_summary():
    """获取容器状态汇总"""
    await async_db_manager.init_pool()
    return await async_db_manager.get_containers_summary() 