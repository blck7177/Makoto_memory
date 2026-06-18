"""
Profile Routes Module
用户画像路由模块 - 处理用户画像的生成和检索请求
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
from profile_related.profile_models import ProfileRequest, ProfileResponse, ProfileData

# 配置日志
logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter(prefix="/profile", tags=["profile"])

# Docker网络配置
DOCKER_HOST_INTERNAL = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")


async def forward_profile_request(container_url: str, endpoint: str, user_id: str) -> Dict[str, Any]:
    """
    转发画像请求到容器
    
    Args:
        container_url: 容器URL
        endpoint: 端点路径 (/profile/generate 或 /profile/retrieve)
        user_id: 用户ID
        
    Returns:
        Dict: 容器响应
    """
    target_url = f"{container_url}{endpoint}"
    request_data = {"user_id": user_id}
    
    timeout = aiohttp.ClientTimeout(total=30.0)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(target_url, json=request_data) as response:
            response_data = await response.json()
            response_data['_status_code'] = response.status
            return response_data


@router.post("/generate", response_model=ProfileResponse)
async def generate_user_profile(request: ProfileRequest):
    """
    生成用户画像
    
    核心逻辑：
    1. 从请求中提取用户ID
    2. 查找用户是否已分配容器
    3. 如果未分配，返回错误
    4. 转发请求到容器的profile/generate端点
    5. 返回生成结果
    
    Args:
        request (ProfileRequest): 画像生成请求
        
    Returns:
        ProfileResponse: 画像生成结果
    """
    user_id = request.user_id
    
    try:
        logger.info(f"📝 Generating profile for user: {user_id}")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.info(f"❌ User {user_id} not assigned to any container")
            return ProfileResponse(
                success=False,
                user_id=user_id,
                message=f"User {user_id} has not been assigned to any container. Please send conversation data first.",
                timestamp=datetime.now()
            )
        
        logger.info(f"📋 User {user_id} assigned to container: {assigned_container_id}")
        
        # 验证容器是否仍然可用
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration or not container_registration.get("confirmed") or container_registration.get("status") not in ["active", "confirmed"]:
            logger.warning(f"⚠️ Assigned container {assigned_container_id} is not available")
            return ProfileResponse(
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
            logger.info(f"🚀 Routing profile generation to container: {container_url} (remapped from {original_ip})")
        else:
            container_ip = original_ip
            container_url = f"http://{container_ip}:{container_port}"
            logger.info(f"🚀 Routing profile generation to container: {container_url}")
        
        # 转发请求到容器
        try:
            result = await forward_profile_request(container_url, "/profile/generate", user_id)
            status_code = result.pop('_status_code', 200)
            
            if status_code == 200:
                logger.info(f"✅ Successfully forwarded profile generation for user {user_id}")
                return ProfileResponse(
                    success=result.get("success", False),
                    user_id=user_id,
                    message=result.get("message", "Profile generation initiated"),
                    task_id=result.get("task_id"),
                    container_id=assigned_container_id,
                    container_url=container_url,
                    generated_at=result.get("generated_at"),
                    timestamp=datetime.now()
                )
            else:
                logger.error(f"❌ Container returned error {status_code}")
                return ProfileResponse(
                    success=False,
                    user_id=user_id,
                    message=f"Container error: {result.get('detail', 'Unknown error')}",
                    container_id=assigned_container_id,
                    container_url=container_url,
                    timestamp=datetime.now()
                )
                
        except aiohttp.ClientError as e:
            logger.error(f"❌ Network error when generating profile: {str(e)}")
            return ProfileResponse(
                success=False,
                user_id=user_id,
                message=f"Failed to connect to container: {str(e)}",
                container_id=assigned_container_id,
                timestamp=datetime.now()
            )
            
    except Exception as e:
        logger.error(f"❌ Unexpected error generating profile for user {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error during profile generation: {str(e)}"
        )


@router.post("/retrieve", response_model=ProfileResponse)
async def retrieve_user_profile(request: ProfileRequest):
    """
    检索用户画像
    
    核心逻辑：
    1. 从请求中提取用户ID
    2. 查找用户是否已分配容器
    3. 如果未分配，返回错误
    4. 转发请求到容器的profile/retrieve端点
    5. 返回检索结果
    
    Args:
        request (ProfileRequest): 画像检索请求
        
    Returns:
        ProfileResponse: 画像检索结果
    """
    user_id = request.user_id
    
    try:
        logger.info(f"🔍 Retrieving profile for user: {user_id}")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.info(f"❌ User {user_id} not assigned to any container")
            return ProfileResponse(
                success=False,
                user_id=user_id,
                message=f"User {user_id} has not been assigned to any container. No profile available.",
                timestamp=datetime.now()
            )
        
        logger.info(f"📋 User {user_id} assigned to container: {assigned_container_id}")
        
        # 验证容器是否仍然可用
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration or not container_registration.get("confirmed") or container_registration.get("status") not in ["active", "confirmed"]:
            logger.warning(f"⚠️ Assigned container {assigned_container_id} is not available")
            return ProfileResponse(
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
            logger.info(f"🚀 Routing profile retrieval to container: {container_url} (remapped from {original_ip})")
        else:
            container_ip = original_ip
            container_url = f"http://{container_ip}:{container_port}"
            logger.info(f"🚀 Routing profile retrieval to container: {container_url}")
        
        # 转发请求到容器
        try:
            result = await forward_profile_request(container_url, "/profile/retrieve", user_id)
            status_code = result.pop('_status_code', 200)
            
            if status_code == 200:
                logger.info(f"✅ Successfully retrieved profile for user {user_id}")
                
                # 构建响应，包含画像数据
                response_data = ProfileResponse(
                    success=result.get("success", False),
                    user_id=user_id,
                    message=result.get("message", "Profile retrieved"),
                    container_id=assigned_container_id,
                    container_url=container_url,
                    retrieved_at=result.get("retrieved_at"),
                    timestamp=datetime.now()
                )
                
                # 如果有画像数据，添加到响应中
                if result.get("profile"):
                    response_data.profile = ProfileData(**result["profile"])
                
                return response_data
            else:
                logger.error(f"❌ Container returned error {status_code}")
                return ProfileResponse(
                    success=False,
                    user_id=user_id,
                    message=f"Container error: {result.get('detail', 'Unknown error')}",
                    container_id=assigned_container_id,
                    container_url=container_url,
                    timestamp=datetime.now()
                )
                
        except aiohttp.ClientError as e:
            logger.error(f"❌ Network error when retrieving profile: {str(e)}")
            return ProfileResponse(
                success=False,
                user_id=user_id,
                message=f"Failed to connect to container: {str(e)}",
                container_id=assigned_container_id,
                timestamp=datetime.now()
            )
            
    except Exception as e:
        logger.error(f"❌ Unexpected error retrieving profile for user {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error during profile retrieval: {str(e)}"
        )