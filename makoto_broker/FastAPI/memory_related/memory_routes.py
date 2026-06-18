"""
Memory Routes Module
记忆路由模块 - 处理MCP工具的记忆检查请求
"""

from fastapi import APIRouter, HTTPException, status
import logging
import os
import aiohttp
from datetime import datetime
from typing import Dict, Any

# 导入本地模块
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager
from memory_related.memory_models import MemoryCheckRequest, MemoryCheckResponse

# 配置日志
logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter(prefix="/memory", tags=["memory"])

# Docker网络配置
DOCKER_HOST_INTERNAL = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")


@router.post("/check", response_model=MemoryCheckResponse)
async def check_user_memory(request: MemoryCheckRequest):
    """
    检查用户是否有记忆条目
    
    核心逻辑：
    1. 从请求中提取用户ID
    2. 查找用户是否已分配容器
    3. 如果未分配，则返回无记忆
    4. 如果已分配，则转发到容器的centroids-gate端点
    5. 解析结果并返回记忆存在状态
    
    Args:
        request (MemoryCheckRequest): 记忆检查请求
        
    Returns:
        MemoryCheckResponse: 记忆检查结果
    """
    start_time = datetime.now()
    user_id = request.user_id
    
    try:
        logger.info(f"🔍 Checking memory for user: {user_id}")
        logger.info(f"🔧 DEBUG: auto_search value received: {request.auto_search} (type: {type(request.auto_search)})")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.info(f"❌ User {user_id} not assigned to any container - no memory")
            return MemoryCheckResponse(
                has_memory=False,
                user_id=user_id,
                reason="user_not_assigned",
                message=f"User {user_id} has not been assigned to any container, therefore has no memory entries",
                query=request.query,
                search_type=request.search_type,
                timestamp=datetime.now()
            )
        
        logger.info(f"📋 User {user_id} assigned to container: {assigned_container_id}")
        
        # 验证容器是否仍然可用
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration or not container_registration.get("confirmed") or container_registration.get("status") not in ["active", "confirmed"]:
            logger.warning(f"⚠️ Assigned container {assigned_container_id} is not available")
            return MemoryCheckResponse(
                has_memory=False,
                user_id=user_id,
                reason="container_unavailable",
                message=f"User's assigned container {assigned_container_id} is not available",
                container_id=assigned_container_id,
                query=request.query,
                search_type=request.search_type,
                timestamp=datetime.now()
            )
        
        # 获取目标容器的连接信息
        original_ip = container_registration["internal_ip"]
        container_port = container_registration["port"]
        
        # 处理localhost到Docker主机的映射
        if original_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            container_ip = DOCKER_HOST_INTERNAL
            container_url = f"http://{container_ip}:{container_port}"
            logger.info(f"🚀 Routing memory check to container: {container_url} (remapped from {original_ip})")
        else:
            container_ip = original_ip
            container_url = f"http://{container_ip}:{container_port}"
            logger.info(f"🚀 Routing memory check to container: {container_url}")
        
        # 构建目标URL
        target_url = f"{container_url}/search/centroids-gate"
        
        # 转发请求到容器的centroids-gate端点
        logger.info(f"🔗 Forwarding centroids-gate request to: {target_url}")
        
        # 调试：记录转发的数据
        forwarded_data = request.dict()
        logger.info(f"🔧 DEBUG: Forwarding data auto_search = {forwarded_data.get('auto_search')} (full data: {forwarded_data})")
        
        timeout = aiohttp.ClientTimeout(total=30.0)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(target_url, json=forwarded_data) as response:
                if response.status == 200:
                    result = await response.json()
                    
                    # 解析centroids-gate结果确定是否有记忆
                    has_memory = (
                        result.get("success", False) and 
                        result.get("filtered_results", 0) > 0
                    )
                    
                    execution_time = (datetime.now() - start_time).total_seconds()
                    
                    if has_memory:
                        logger.info(f"✅ User {user_id} has memory: {result.get('filtered_results', 0)} entries found")
                        message = f"User {user_id} has {result.get('filtered_results', 0)} memory entries matching the query"
                    else:
                        logger.info(f"❌ User {user_id} has no matching memory entries")
                        message = f"User {user_id} has no memory entries matching the query (threshold: {request.threshold})"
                    
                    return MemoryCheckResponse(
                        has_memory=has_memory,
                        user_id=user_id,
                        message=message,
                        container_id=assigned_container_id,
                        container_url=container_url,
                        results=result.get("results"),
                        total_results=result.get("total_results"),
                        filtered_results=result.get("filtered_results"),
                        threshold=result.get("threshold"),
                        clustering_info=result.get("clustering_info"),
                        node_search_results=result.get("node_search_results"),
                        node_search_count=result.get("node_search_count"),
                        node_search_config=result.get("node_search_config"),
                        query=request.query,
                        search_type=request.search_type,
                        execution_time=f"{execution_time:.2f}s",
                        timestamp=datetime.now()
                    )
                    
                else:
                    response_text = await response.text()
                    logger.error(f"❌ Container returned error {response.status}: {response_text}")
                    return MemoryCheckResponse(
                        has_memory=False,
                        user_id=user_id,
                        reason="container_error",
                        message=f"Container returned error {response.status}",
                        container_id=assigned_container_id,
                        container_url=container_url,
                        error=f"HTTP {response.status}: {response_text}",
                        query=request.query,
                        search_type=request.search_type,
                        timestamp=datetime.now()
                    )
                    
    except aiohttp.ClientError as e:
        logger.error(f"❌ Network error when checking memory for user {user_id}: {str(e)}")
        return MemoryCheckResponse(
            has_memory=False,
            user_id=user_id,
            reason="network_error",
            message=f"Failed to connect to container",
            container_id=assigned_container_id if 'assigned_container_id' in locals() else None,
            error=str(e),
            query=request.query,
            search_type=request.search_type,
            timestamp=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"❌ Unexpected error checking memory for user {user_id}: {str(e)}")
        return MemoryCheckResponse(
            has_memory=False,
            user_id=user_id,
            reason="broker_error",
            message="Internal broker error during memory check",
            error=str(e),
            query=request.query,
            search_type=request.search_type,
            timestamp=datetime.now()
        )


@router.get("/user/{user_id}/container")
async def get_user_memory_container(user_id: str):
    """
    获取用户的记忆容器分配信息
    
    Args:
        user_id (str): 用户ID
        
    Returns:
        Dict: 用户记忆容器分配信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            return {
                "status": "not_assigned",
                "message": f"User {user_id} has not been assigned to any container",
                "user_id": user_id,
                "container_id": None,
                "container_info": None,
                "can_have_memory": False
            }
        
        # 获取容器详细信息
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        
        is_available = (
            container_registration and 
            container_registration.get("confirmed") and 
            container_registration.get("status") in ["active", "confirmed"]
        )
        
        return {
            "status": "assigned",
            "message": f"User {user_id} is assigned to container {assigned_container_id}",
            "user_id": user_id,
            "container_id": assigned_container_id,
            "container_info": container_registration,
            "can_have_memory": is_available
        }
        
    except Exception as e:
        logger.error(f"Error getting user memory container info for {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user memory container info: {str(e)}"
        ) 