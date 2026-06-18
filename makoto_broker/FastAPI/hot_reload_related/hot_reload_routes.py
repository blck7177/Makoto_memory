"""
Hot Reload Routes Module
热重载路由模块 - 处理热重载数据的路由和代理逻辑
"""

from fastapi import APIRouter, HTTPException, status
import logging
import os
import sys
from typing import Dict, Any, Optional
from datetime import datetime
import aiohttp
from pydantic import BaseModel

# 导入本地模块
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager

# 配置日志
logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter(prefix="/hot-reload", tags=["hot-reload"])

# Docker网络配置
DOCKER_HOST_INTERNAL = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")


class HotReloadResponse(BaseModel):
    """热重载响应模型"""
    success: bool
    user_id: str
    hot_reload_data: Optional[Dict[str, Any]] = None
    message: str
    container_id: Optional[str] = None
    timestamp: datetime


async def forward_hot_reload_request(
    container_url: str,
    endpoint: str,
    user_id: str
) -> Dict[str, Any]:
    """
    转发热重载请求到容器
    
    Args:
        container_url: 容器URL
        endpoint: 端点路径 (/hot-reload/pull)
        user_id: 用户ID
        
    Returns:
        Dict: 容器响应
    """
    try:
        async with aiohttp.ClientSession() as session:
            url = f"{container_url}{endpoint}/{user_id}"
            
            logger.info(f"🔄 Forwarding hot-reload request to: {url}")
            
            async with session.get(url) as response:
                result = await response.json()
                result['_status_code'] = response.status
                return result
                
    except aiohttp.ClientError as e:
        logger.error(f"Failed to forward hot-reload request: {e}")
        raise


@router.get("/pull/{user_id}", response_model=HotReloadResponse)
async def pull_hot_reload(user_id: str) -> HotReloadResponse:
    """
    获取用户的热重载数据
    
    处理流程：
    1. 查找用户分配的容器
    2. 如果未分配，返回空数据
    3. 转发请求到对应容器
    4. 返回热重载数据
    
    Args:
        user_id: 用户ID
        
    Returns:
        HotReloadResponse: 热重载数据响应
    """
    try:
        logger.info(f"🔍 Retrieving hot-reload data for user: {user_id}")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.info(f"ℹ️ User {user_id} has no assigned container, returning empty hot-reload")
            return HotReloadResponse(
                success=True,
                user_id=user_id,
                hot_reload_data=None,
                message="No container assigned, no hot-reload data available",
                timestamp=datetime.now()
            )
        
        logger.info(f"📋 User {user_id} assigned to container: {assigned_container_id}")
        
        # 验证容器是否仍然可用
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration or not container_registration.get("confirmed") or container_registration.get("status") not in ["active", "confirmed"]:
            logger.warning(f"⚠️ Assigned container {assigned_container_id} is not available")
            return HotReloadResponse(
                success=False,
                user_id=user_id,
                message=f"User's assigned container {assigned_container_id} is not available",
                container_id=assigned_container_id,
                timestamp=datetime.now()
            )
        
        # 获取目标容器的连接信息
        original_ip = container_registration["internal_ip"]
        container_port = container_registration["port"]
        
        # 处理localhost到Docker主机的映射
        if original_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            container_ip = DOCKER_HOST_INTERNAL
            container_url = f"http://{container_ip}:{container_port}"
            logger.info(f"🚀 Routing hot-reload request to container: {container_url} (remapped from {original_ip})")
        else:
            container_ip = original_ip
            container_url = f"http://{container_ip}:{container_port}"
            logger.info(f"🚀 Routing hot-reload request to container: {container_url}")
        
        # 转发请求到容器
        try:
            result = await forward_hot_reload_request(container_url, "/hot-reload/pull", user_id)
            status_code = result.pop('_status_code', 200)
            
            if status_code == 200:
                logger.info(f"✅ Successfully retrieved hot-reload data for user {user_id}")
                
                # Debug: Log the actual result structure
                logger.debug(f"Container response for {user_id}: {result}")
                logger.debug(f"Container response keys: {list(result.keys()) if isinstance(result, dict) else 'Not a dict'}")
                
                # Extract the actual hot reload data from the container response
                # The container returns a structure with success, user_id, and the actual data
                if isinstance(result, dict) and result.get('success'):
                    # Remove the wrapper fields, keep only the actual hot reload data
                    hot_reload_data = {
                        'summary': result.get('summary'),
                        'keywords': result.get('keywords'),
                        'memory_content': result.get('memory_content'),
                        'node_count': result.get('node_count'),
                        'generated_at': result.get('generated_at'),
                        'retrieved_at': result.get('retrieved_at')
                    }
                else:
                    # If result structure is unexpected, pass it as-is
                    hot_reload_data = result
                
                logger.debug(f"Extracted hot_reload_data: {hot_reload_data}")
                
                # Pass through the extracted hot reload data
                return HotReloadResponse(
                    success=True,
                    user_id=user_id,
                    hot_reload_data=hot_reload_data,  # Pass the extracted data
                    message="Hot-reload data retrieved successfully",
                    container_id=assigned_container_id,
                    timestamp=datetime.now()
                )
            elif status_code == 404:
                logger.info(f"ℹ️ No hot-reload memory found for user {user_id}")
                return HotReloadResponse(
                    success=True,  # Still success, just no data
                    user_id=user_id,
                    hot_reload_data=None,
                    message="No hot-reload memory found for this user. Click 'Force Update' to generate.",
                    container_id=assigned_container_id,
                    timestamp=datetime.now()
                )
            else:
                logger.error(f"❌ Container returned error {status_code}")
                return HotReloadResponse(
                    success=False,
                    user_id=user_id,
                    message=f"Container error: {result.get('detail', 'Unknown error')}",
                    container_id=assigned_container_id,
                    timestamp=datetime.now()
                )
                
        except aiohttp.ClientError as e:
            logger.error(f"❌ Network error when retrieving hot-reload data: {str(e)}")
            return HotReloadResponse(
                success=False,
                user_id=user_id,
                message=f"Failed to connect to container: {str(e)}",
                container_id=assigned_container_id,
                timestamp=datetime.now()
            )
            
    except Exception as e:
        logger.error(f"❌ Unexpected error retrieving hot-reload for user {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/push/{user_id}")
async def push_hot_reload(user_id: str, data: Dict[str, Any]) -> HotReloadResponse:
    """
    推送热重载数据到用户的容器
    
    Args:
        user_id: 用户ID
        data: 热重载数据
        
    Returns:
        HotReloadResponse: 操作结果
    """
    # TODO: Implement push functionality if needed
    return HotReloadResponse(
        success=False,
        user_id=user_id,
        message="Push functionality not yet implemented",
        timestamp=datetime.now()
    )