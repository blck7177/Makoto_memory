"""
Service Routes Module
服务管理路由模块 - 处理服务结果的存储和查询
"""

from fastapi import APIRouter, HTTPException, status, Depends
import logging
from typing import Dict, Any, Optional
from datetime import datetime
import aiohttp
import os

# 导入本地模块
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager
from auth_related.auth_middleware import get_current_user

# 配置日志
logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter(prefix="/service", tags=["service-management"])

# Docker网络配置
DOCKER_HOST_INTERNAL = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")


@router.post("/result")
async def store_service_result(request: Dict[str, Any]):
    """
    接收服务执行结果并路由到对应的container存储
    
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
        # 提取必要字段
        user_id = request.get("user_id")
        service = request.get("service")
        execution_id = request.get("execution_id")
        
        if not all([user_id, service, execution_id]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing required fields: user_id, service, execution_id"
            )
        
        logger.info(f"📦 Storing service result - User: {user_id}, Service: {service}, Execution: {execution_id}")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.error(f"❌ No container assigned for user {user_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No container assigned for user {user_id}. User must send conversation data first."
            )
        
        logger.info(f"📋 User {user_id} assigned to container: {assigned_container_id}")
        
        # 获取容器连接信息
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Container registration not found for {assigned_container_id}"
            )
        
        # 处理localhost到Docker主机的映射
        original_ip = container_registration["internal_ip"]
        container_port = container_registration["port"]
        
        if original_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            container_ip = DOCKER_HOST_INTERNAL
        else:
            container_ip = original_ip
        
        container_url = f"http://{container_ip}:{container_port}/service/store"
        logger.info(f"🚀 Forwarding service result to container: {container_url}")
        
        # 转发请求到容器
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            async with session.post(
                container_url,
                json=request,
                headers={"Content-Type": "application/json"}
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"✅ Service result stored successfully for execution {execution_id}")
                    return {
                        "status": "success",
                        "message": f"Service result stored successfully",
                        "container_id": assigned_container_id,
                        "execution_id": execution_id
                    }
                else:
                    response_text = await response.text()
                    logger.error(f"❌ Container returned error {response.status}: {response_text}")
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Container error: {response_text}"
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
    接收服务执行错误并路由到对应的container存储
    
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
        # 提取必要字段
        user_id = request.get("user_id")
        service = request.get("service")
        execution_id = request.get("execution_id")
        
        if not all([user_id, service, execution_id]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing required fields: user_id, service, execution_id"
            )
        
        logger.info(f"❌ Storing service error - User: {user_id}, Service: {service}, Execution: {execution_id}")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.error(f"❌ No container assigned for user {user_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No container assigned for user {user_id}. User must send conversation data first."
            )
        
        # 获取容器连接信息
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Container registration not found for {assigned_container_id}"
            )
        
        # 处理localhost到Docker主机的映射
        original_ip = container_registration["internal_ip"]
        container_port = container_registration["port"]
        
        if original_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            container_ip = DOCKER_HOST_INTERNAL
        else:
            container_ip = original_ip
        
        container_url = f"http://{container_ip}:{container_port}/service/error"
        logger.info(f"🚀 Forwarding service error to container: {container_url}")
        
        # 转发请求到容器
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            async with session.post(
                container_url,
                json=request,
                headers={"Content-Type": "application/json"}
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"✅ Service error stored successfully for execution {execution_id}")
                    return {
                        "status": "success",
                        "message": f"Service error stored successfully",
                        "container_id": assigned_container_id,
                        "execution_id": execution_id
                    }
                else:
                    response_text = await response.text()
                    logger.error(f"❌ Container returned error {response.status}: {response_text}")
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Container error: {response_text}"
                    )
                    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error storing service error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/podcast/titles/{user_id}")
async def get_podcast_titles(
    user_id: str,
    count: int = 3
):
    """
    获取用户最近的 podcast 标题（用于去重）
    专门为 podcast 服务优化的端点
    
    Args:
        user_id: 用户ID
        count: 要扫描的最近执行数量（默认3条）
        
    Returns:
        去重后的标题列表及元数据
    """
    try:
        logger.info(f"📝 Fetching recent podcast titles - User: {user_id}, Count: {count}")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.warning(f"⚠️ User {user_id} has no assigned container")
            return {
                "status": "error",
                "message": f"User {user_id} has no assigned container",
                "titles": [],
                "count": 0,
                "executions_scanned": 0
            }
        
        # 获取容器连接信息
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Container registration not found for {assigned_container_id}"
            )
        
        # 处理localhost到Docker主机的映射
        original_ip = container_registration["internal_ip"]
        container_port = container_registration["port"]
        
        if original_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            container_ip = DOCKER_HOST_INTERNAL
        else:
            container_ip = original_ip
        
        # 构建容器URL - 使用新的路径结构
        container_url = f"http://{container_ip}:{container_port}/service/podcast/titles/{user_id}"
        if count != 3:  # 只在非默认值时添加参数
            container_url += f"?count={count}"
        
        logger.info(f"🚀 Proxying titles request to: {container_url}")
        
        # 请求容器获取数据
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            async with session.get(container_url) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"✅ Retrieved {result.get('count', 0)} unique titles from {result.get('executions_scanned', 0)} executions")
                    return result
                else:
                    response_text = await response.text()
                    logger.error(f"❌ Container returned error {response.status}: {response_text}")
                    return {
                        "status": "error",
                        "message": f"Container error: {response_text}",
                        "titles": [],
                        "count": 0,
                        "executions_scanned": 0
                    }
                    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error fetching podcast titles: {str(e)}")
        return {
            "status": "error",
            "message": f"Internal error: {str(e)}",
            "titles": [],
            "count": 0,
            "executions_scanned": 0
        }


@router.get("/podcast/{user_id}/keywords")
async def get_podcast_keywords(
    user_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    获取用户的推荐关键词（用于 podcast 生成）
    路由到用户分配的容器以获取个性化关键词
    
    Args:
        user_id: 用户ID
        
    Returns:
        关键词列表及其来源分布
    """
    try:
        # 验证用户只能访问自己的关键词
        if str(current_user["user_id"]) != str(user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only access your own keywords"
            )
        
        logger.info(f"🔑 Fetching podcast keywords for user: {user_id}")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.error(f"❌ No container assigned for user {user_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No container assigned for user {user_id}. User must send conversation data first."
            )
        
        logger.info(f"📋 User {user_id} assigned to container: {assigned_container_id}")
        
        # 获取容器连接信息
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Container registration not found for {assigned_container_id}"
            )
        
        # 处理localhost到Docker主机的映射
        original_ip = container_registration["internal_ip"]
        container_port = container_registration["port"]
        
        if original_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            container_ip = DOCKER_HOST_INTERNAL
        else:
            container_ip = original_ip
        
        container_url = f"http://{container_ip}:{container_port}/service/podcast/{user_id}/keywords"
        logger.info(f"🚀 Forwarding keywords request to container: {container_url}")
        
        # 转发请求到容器
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            async with session.get(container_url) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"✅ Successfully retrieved keywords for user {user_id}")
                    return result
                elif response.status == 404:
                    response_text = await response.text()
                    logger.warning(f"⚠️ Container returned 404: {response_text}")
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=response_text
                    )
                else:
                    response_text = await response.text()
                    logger.error(f"❌ Container returned error {response.status}: {response_text}")
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Container error: {response_text}"
                    )
                    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error fetching podcast keywords: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/{user_id}/{service}/{execution_id}")
async def get_service_execution(
    user_id: str,
    service: str,
    execution_id: str
):
    """
    获取特定的服务执行记录
    注意：这是一个通配路由，必须放在具体路由之后
    
    Args:
        user_id: 用户ID
        service: 服务名称
        execution_id: 执行ID
        
    Returns:
        完整的服务执行记录
    """
    try:
        logger.info(f"📜 Fetching service execution - User: {user_id}, Service: {service}, Execution: {execution_id}")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.warning(f"⚠️ User {user_id} has no assigned container")
            return {
                "status": "not_found",
                "message": f"User {user_id} has no assigned container",
                "user_id": user_id,
                "service": service,
                "execution_id": execution_id
            }
        
        # 获取容器连接信息
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Container registration not found for {assigned_container_id}"
            )
        
        # 处理localhost到Docker主机的映射
        original_ip = container_registration["internal_ip"]
        container_port = container_registration["port"]
        
        if original_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            container_ip = DOCKER_HOST_INTERNAL
        else:
            container_ip = original_ip
        
        container_url = f"http://{container_ip}:{container_port}/service/{user_id}/{service}/{execution_id}"
        logger.info(f"🚀 Proxying request to: {container_url}")
        
        # 请求容器获取数据
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            async with session.get(container_url) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"✅ Successfully retrieved service execution {execution_id}")
                    return result
                elif response.status == 404:
                    logger.warning(f"⚠️ Service execution not found: {execution_id}")
                    return {
                        "status": "not_found",
                        "message": f"Service execution not found",
                        "user_id": user_id,
                        "service": service,
                        "execution_id": execution_id
                    }
                else:
                    response_text = await response.text()
                    logger.error(f"❌ Container returned error {response.status}: {response_text}")
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Container error: {response_text}"
                    )
                    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error fetching service execution: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch service execution: {str(e)}"
        )


@router.get("/history/{user_id}/{service}")
async def get_service_history(
    user_id: str,
    service: str,
    limit: int = 20,
    offset: int = 0,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    获取用户某个服务的历史执行记录
    
    Args:
        user_id: 用户ID
        service: 服务名称
        limit: 返回数量限制
        offset: 偏移量（用于分页）
        
    Returns:
        服务执行历史列表
    """
    try:
        # 验证用户只能访问自己的历史
        if str(current_user["user_id"]) != str(user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only access your own service history"
            )
        
        logger.info(f"📜 Fetching service history - User: {user_id}, Service: {service}")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.warning(f"⚠️ User {user_id} has no assigned container")
            return {
                "status": "success",
                "user_id": user_id,
                "service": service,
                "executions": [],
                "pagination": {
                    "total": 0,
                    "limit": limit,
                    "offset": offset,
                    "has_more": False
                },
                "message": "User has no assigned container"
            }
        
        # 获取容器连接信息
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Container registration not found for {assigned_container_id}"
            )
        
        # 处理localhost到Docker主机的映射
        original_ip = container_registration["internal_ip"]
        container_port = container_registration["port"]
        
        if original_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            container_ip = DOCKER_HOST_INTERNAL
        else:
            container_ip = original_ip
        
        container_url = f"http://{container_ip}:{container_port}/service/history/{user_id}/{service}"
        logger.info(f"🚀 Proxying history request to: {container_url}")
        
        # 请求容器获取历史数据
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            params = {"limit": limit, "offset": offset}
            async with session.get(container_url, params=params) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"✅ Successfully retrieved service history for {user_id}/{service}")
                    return result
                else:
                    response_text = await response.text()
                    logger.error(f"❌ Container returned error {response.status}: {response_text}")
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Container error: {response_text}"
                    )
                    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error fetching service history: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch service history: {str(e)}"
        )