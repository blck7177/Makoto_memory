"""
Conversation Routes Module
对话路由模块 - 处理对话数据的路由和代理逻辑
"""

from fastapi import APIRouter, HTTPException, status, Depends
import logging
import os
from typing import Dict, Any
from datetime import datetime

# 导入本地模块
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager
from auth_related.auth_middleware import get_current_user, verify_user_access
from conversation_related.conversation_models import (
    ConversationDataRequest, 
    ConversationRoutingResponse
)
from conversation_related.conversation_proxy import proxy_conversation_to_container

# 配置日志
logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter(prefix="/conversation", tags=["conversation"])

# 配置常量
MAX_USERS_PER_CONTAINER = int(os.getenv("MAX_USERS_PER_CONTAINER", "5"))

# Docker网络配置
DOCKER_HOST_INTERNAL = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")


@router.post("/route", response_model=ConversationRoutingResponse)
async def route_conversation_data(request: ConversationDataRequest):
    """
    对话数据路由端点
    
    核心逻辑：
    1. 从请求中提取用户ID
    2. 查找用户是否已分配容器
    3. 如果未分配，则分配到用户数最少的可用容器
    4. 异步代理对话数据到目标容器
    5. 返回路由结果
    
    Args:
        request (ConversationDataRequest): 包含对话数据的请求
        
    Returns:
        ConversationRoutingResponse: 路由处理结果
    """
    try:
        # 提取用户ID（假设同一请求中的所有对话都来自同一用户）
        if not request.data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No conversation data provided"
            )
        
        user_id = request.data[0].user_id
        conversation_id = request.data[0].conversation_id
        logger.info(f"🎯 Processing conversation routing for user: {user_id}")
        if conversation_id:
            logger.info(f"🔑 Pre-generated conversation_id received: {conversation_id}")
        
        # Log audio data presence in incoming request
        first_entry = request.data[0]
        if first_entry.response_audio or first_entry.user_input_audio:
            logger.info(f"🎵 Incoming request contains audio data")
            if first_entry.response_audio:
                if isinstance(first_entry.response_audio, list):
                    logger.info(f"  - Response audio: {len(first_entry.response_audio)} segments")
                else:
                    logger.info(f"  - Response audio: Base64 string")
            if first_entry.audio_metadata:
                logger.info(f"  - Audio metadata present: {first_entry.audio_metadata}")
        
        # 验证所有对话条目都来自同一用户
        for entry in request.data:
            if entry.user_id != user_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="All conversation entries must belong to the same user"
                )
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户已分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        is_new_assignment = False
        
        logger.info(f"🔍 Looking up container for user: {user_id}")
        logger.info(f"🔍 Current assigned_container_id: {assigned_container_id}")
        
        if assigned_container_id:
            logger.info(f"📋 User {user_id} already assigned to container: {assigned_container_id}")
            
            # 验证容器是否仍然可用
            container_registration = await async_db_manager.get_container_registration(assigned_container_id)
            if not container_registration or not container_registration.get("confirmed") or container_registration.get("status") not in ["active", "confirmed"]:
                logger.warning(f"⚠️ Assigned container {assigned_container_id} is not available, reassigning...")
                assigned_container_id = None
        
        # 如果用户未分配容器或原容器不可用，进行分配
        if not assigned_container_id:
            logger.info(f"🔄 Assigning new container for user: {user_id}")
            
            # 找到最适合的容器
            try:
                best_container_id = await async_db_manager.find_best_container_for_assignment(MAX_USERS_PER_CONTAINER)
                logger.info(f"🔍 Best container ID returned: {best_container_id}")
            except Exception as e:
                logger.error(f"❌ Error finding best container: {str(e)}")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"Error finding available container: {str(e)}"
                )
            
            if not best_container_id:
                logger.error("❌ No container ID returned from find_best_container_for_assignment")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="No available containers for assignment. All containers are at capacity or offline."
                )
            
            # 分配用户到容器
            assignment_success = await async_db_manager.assign_user_to_container(user_id, best_container_id)
            
            if not assignment_success:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to assign user {user_id} to container {best_container_id}"
                )
            
            assigned_container_id = best_container_id
            is_new_assignment = True
            logger.info(f"✅ Successfully assigned user {user_id} to container: {assigned_container_id}")
        
        # 获取目标容器的连接信息
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Container registration not found for {assigned_container_id}"
            )
        
        # 处理localhost到Docker主机的映射
        original_ip = container_registration["internal_ip"]
        container_port = container_registration["port"]
        
        # 如果是localhost，重新映射到Docker主机
        if original_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            # 在Docker环境中，将localhost重映射为host.docker.internal
            container_ip = DOCKER_HOST_INTERNAL
            container_url = f"http://{container_ip}:{container_port}"
            logger.info(f"🚀 Proxying conversation data to container: {container_url} (remapped from {original_ip})")
        else:
            container_ip = original_ip
            container_url = f"http://{container_ip}:{container_port}"
            logger.info(f"🚀 Proxying conversation data to container: {container_url}")
        
        # 转换对话数据为字典格式以便代理
        conversation_data = []
        for entry in request.data:
            data_dict = {
                'conversation_id': entry.conversation_id,  # 新增：转发conversation_id
                'user_id': entry.user_id,
                'user_input': entry.user_input,
                'response': entry.response,
                'timestamp': entry.timestamp.isoformat()
            }
            
            # Include audio fields if present
            if entry.user_input_audio is not None:
                data_dict['user_input_audio'] = entry.user_input_audio
            if entry.response_audio is not None:
                data_dict['response_audio'] = entry.response_audio
            if entry.audio_metadata is not None:
                data_dict['audio_metadata'] = entry.audio_metadata
                
            conversation_data.append(data_dict)
        
        # 异步代理对话数据到目标容器
        proxy_result = await proxy_conversation_to_container(
            container_ip=container_ip,
            container_port=container_port,
            conversation_data=conversation_data,
            timeout=30
        )
        
        # 检查代理结果
        if not proxy_result.get("success"):
            logger.error(f"❌ Failed to proxy conversation data to container {assigned_container_id}")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to forward conversation data to container: {proxy_result.get('error', 'Unknown error')}"
            )
        
        logger.info(f"✅ Successfully routed and proxied conversation data for user {user_id}")
        
        # 构建响应
        return ConversationRoutingResponse(
            status="success",
            message=f"Conversation data successfully routed to container {assigned_container_id}",
            user_id=user_id,
            container_id=assigned_container_id,
            container_url=container_url,
            is_new_assignment=is_new_assignment,
            timestamp=datetime.now(),
            proxy_result=proxy_result
        )
        
    except HTTPException:
        # 重新抛出HTTP异常
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error in conversation routing: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error during conversation routing: {str(e)}"
        )


@router.get("/user/{user_id}/container")
async def get_user_container_info(user_id: str):
    """
    获取用户分配的容器信息
    
    Args:
        user_id (str): 用户ID
        
    Returns:
        Dict: 用户容器分配信息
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
                "container_info": None
            }
        
        # 获取容器详细信息
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        
        return {
            "status": "assigned",
            "message": f"User {user_id} is assigned to container {assigned_container_id}",
            "user_id": user_id,
            "container_id": assigned_container_id,
            "container_info": container_registration
        }
        
    except Exception as e:
        logger.error(f"Error getting user container info for {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user container info: {str(e)}"
        )


@router.get("/history/{user_id}")
async def get_conversation_history(
    user_id: str,
    limit: int = 20,
    offset: int = 0,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Get paginated conversation history for a specific user
    Proxies the request to the appropriate container
    
    Args:
        user_id (str): User ID
        limit (int): Number of conversations to return (default: 20)
        offset (int): Number of conversations to skip for pagination (default: 0)
        
    Returns:
        Dict containing paginated conversation history from the container
    """
    try:
        # 验证用户只能访问自己的历史
        if str(current_user["user_id"]) != str(user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only access your own conversation history"
            )
        
        logger.info(f"📜 Fetching conversation history for user: {user_id} (limit: {limit}, offset: {offset})")
        
        # Ensure database connection pool is initialized
        await async_db_manager.init_pool()
        
        # Find the container assigned to this user
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.warning(f"⚠️ User {user_id} has no assigned container")
            # Return empty history if user has no container
            return {
                "status": "success",
                "user_id": user_id,
                "conversations": [],
                "pagination": {
                    "total": 0,
                    "limit": limit,
                    "offset": offset,
                    "has_more": False
                },
                "message": "User has no assigned container"
            }
        
        # Get container connection information
        container_registration = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_registration:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Container registration not found for {assigned_container_id}"
            )
        
        # Build container URL
        original_ip = container_registration["internal_ip"]
        container_port = container_registration["port"]
        
        # Handle localhost mapping for Docker
        if original_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            container_ip = DOCKER_HOST_INTERNAL
        else:
            container_ip = original_ip
        
        # Make request to container
        container_url = f"http://{container_ip}:{container_port}/conversation/history/{user_id}"
        
        logger.info(f"🚀 Proxying history request to: {container_url}")
        
        # Use aiohttp to make the request
        import aiohttp
        timeout = aiohttp.ClientTimeout(total=10)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            params = {"limit": limit, "offset": offset}
            async with session.get(container_url, params=params) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"✅ Successfully retrieved history for user {user_id}")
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
        logger.error(f"❌ Error fetching conversation history: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch conversation history: {str(e)}"
        )

@router.get("/containers/load")
async def get_containers_load():
    """
    获取所有容器的负载信息
    
    Returns:
        Dict: 容器负载统计信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 获取容器用户数统计
        user_counts = await async_db_manager.get_container_user_counts()
        
        # 获取所有注册的容器
        registered_containers = await async_db_manager.get_all_registered_containers()
        
        # 构建负载信息
        container_loads = []
        for container in registered_containers:
            container_id = container["container_id"]
            current_users = user_counts.get(container_id, 0)
            
            container_loads.append({
                "container_id": container_id,
                "container_name": container.get("container_name", "Unknown"),
                "internal_ip": container["internal_ip"],
                "port": container["port"],
                "current_users": current_users,
                "max_users": MAX_USERS_PER_CONTAINER,
                "utilization_rate": current_users / MAX_USERS_PER_CONTAINER,
                "is_available": current_users < MAX_USERS_PER_CONTAINER,
                "status": container["status"],
                "confirmed": container.get("confirmed", False)
            })
        
        # 按利用率排序
        container_loads.sort(key=lambda x: x["utilization_rate"])
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "total_containers": len(container_loads),
            "available_containers": len([c for c in container_loads if c["is_available"]]),
            "total_users": sum(user_counts.values()),
            "max_capacity": len(registered_containers) * MAX_USERS_PER_CONTAINER,
            "container_loads": container_loads
        }
        
    except Exception as e:
        logger.error(f"Error getting container loads: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get container loads: {str(e)}"
        )


 