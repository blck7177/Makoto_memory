"""
Agent Unified Routes Module
统一的 Agent 路由模块 - 所有 Agent 请求的唯一入口
使用统一的 HMAC 认证机制
"""

from fastapi import APIRouter, HTTPException, Request, Depends, UploadFile, File, Form, status
from fastapi.responses import JSONResponse, StreamingResponse
from typing import Dict, Any, Optional, List
import logging
import json
import aiohttp
import os
from datetime import datetime

# 导入认证相关
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from auth_related.service_auth import verify_service_request
from auth_related.hmac_utils import extract_signature_headers

# 导入数据库管理器
from database_manager_async import async_db_manager

# 导入 Redis 管理器
from redis_connection_manager import get_redis_manager

# 导入模型
from conversation_related.conversation_models import (
    ConversationDataRequest,
    ConversationRoutingResponse,
    TaskResponseUpdateRequest,
    TaskResponseUpdateResponse
)
from profile_related.profile_models import ProfileRequest, ProfileResponse

# 配置日志
logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter(prefix="/agent", tags=["agent-unified"])

# Docker网络配置
DOCKER_HOST_INTERNAL = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")


# ==================== 统一的 HMAC 认证 ====================

async def verify_agent_hmac(request: Request) -> str:
    """
    统一的 Agent HMAC 认证依赖
    
    Returns:
        agent_id: 认证成功的 Agent ID
        
    Raises:
        HTTPException: 认证失败时抛出 401
    """
    # 提取 Agent ID
    agent_id = request.headers.get("X-Agent-ID") or request.headers.get("X-Service-ID")
    if not agent_id:
        logger.warning("Missing Agent ID in request headers")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Agent ID"
        )
    
    # 验证 HMAC 签名
    try:
        # verify_service_request 会自动处理 HMAC 验证
        await verify_service_request(request, "agent", None)
        logger.info(f"✅ Agent {agent_id} authenticated successfully")
        return agent_id
    except HTTPException as e:
        logger.warning(f"❌ Agent {agent_id} authentication failed: {e.detail}")
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error during agent authentication: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication error"
        )


# ==================== 辅助函数 ====================

async def get_container_url_for_user(user_id: str) -> str:
    """
    获取用户对应的容器 URL
    
    Args:
        user_id: 用户ID
        
    Returns:
        容器的基础 URL
        
    Raises:
        HTTPException: 如果用户未分配容器或容器不可用
    """
    # 确保数据库连接池已初始化
    await async_db_manager.init_pool()
    
    # 查找用户已分配的容器
    assigned_container_id = await async_db_manager.get_user_container(user_id)
    
    if not assigned_container_id:
        logger.error(f"❌ No container assigned for user {user_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No container assigned for user {user_id}"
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
    
    return f"http://{container_ip}:{container_port}"


async def forward_to_container(
    container_url: str,
    endpoint: str,
    method: str = "POST",
    data: Optional[Any] = None,
    headers: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    转发请求到容器
    
    Args:
        container_url: 容器基础 URL
        endpoint: 目标端点路径
        method: HTTP 方法
        data: 请求数据
        headers: 额外的请求头
        
    Returns:
        容器的响应数据
    """
    target_url = f"{container_url}{endpoint}"
    timeout = aiohttp.ClientTimeout(total=30.0)
    
    async with aiohttp.ClientSession(timeout=timeout) as session:
        kwargs = {
            "headers": headers or {"Content-Type": "application/json"}
        }
        
        if data is not None:
            if isinstance(data, dict):
                kwargs["json"] = data
            else:
                kwargs["data"] = data
        
        async with session.request(method, target_url, **kwargs) as response:
            if response.status >= 400:
                error_text = await response.text()
                logger.error(f"Container returned error {response.status}: {error_text}")
                raise HTTPException(
                    status_code=response.status,
                    detail=f"Container error: {error_text}"
                )
            
            return await response.json()


# ==================== 对话路由 ====================

@router.get("/conversation/history/{user_id}", 
            dependencies=[Depends(verify_agent_hmac)])
async def agent_conversation_history(
    user_id: str, 
    limit: int = 10,
    offset: int = 0
):
    """
    Agent 获取对话历史端点
    
    供内部服务（如 memory_node）使用，通过 HMAC 认证获取用户对话历史
    """
    try:
        logger.info(f"📜 [Agent] Fetching conversation history for user: {user_id} (limit: {limit}, offset: {offset})")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找用户分配的容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if not assigned_container_id:
            logger.warning(f"⚠️ [Agent] User {user_id} has no assigned container")
            # 返回空历史如果用户没有容器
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
        
        # 获取容器URL并转发请求
        container_url = await get_container_url_for_user(user_id)
        
        # 构建带查询参数的完整URL
        endpoint_with_params = f"/conversation/history/{user_id}?limit={limit}&offset={offset}"
        
        # 转发到容器的 conversation/history 端点
        result = await forward_to_container(
            container_url=container_url,
            endpoint=endpoint_with_params,
            method="GET",
            data=None,
            headers={"X-Agent-Request": "true"}  # 标记为 Agent 请求
        )
        
        logger.info(f"✅ [Agent] Successfully retrieved history for user {user_id}")
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error fetching conversation history: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/conversation/route", 
             response_model=ConversationRoutingResponse,
             dependencies=[Depends(verify_agent_hmac)])
async def agent_conversation_route(request: ConversationDataRequest):
    """
    Agent 对话数据路由端点
    
    将对话数据路由到用户对应的容器进行存储
    """
    try:
        if not request.data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No conversation data provided"
            )
        
        user_id = request.data[0].user_id
        conversation_id = request.data[0].conversation_id
        
        logger.info(f"🎯 [Agent] Processing conversation routing for user: {user_id}")
        if conversation_id:
            logger.info(f"🔑 [Agent] Conversation ID: {conversation_id}")
        
        # 验证所有对话条目都来自同一用户
        for entry in request.data:
            if entry.user_id != user_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="All conversation entries must belong to the same user"
                )
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 查找或分配容器
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        is_new_assignment = False
        
        if not assigned_container_id:
            # 分配新容器 - 使用 get_available_containers 方法
            max_users = int(os.getenv("MAX_USERS_PER_CONTAINER", "5"))
            available_containers = await async_db_manager.get_available_containers(max_users_per_container=max_users)
            
            if not available_containers:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="No available containers for new user assignment"
                )
            
            # 选择用户数最少的容器（get_available_containers 已经按用户数排序）
            selected_container = available_containers[0]
            assigned_container_id = selected_container['container_id']
            
            # 分配用户到容器
            await async_db_manager.assign_user_to_container(user_id, assigned_container_id)
            is_new_assignment = True
            logger.info(f"✅ [Agent] Assigned user {user_id} to container {assigned_container_id}")
        
        # 获取容器URL并转发
        container_url = await get_container_url_for_user(user_id)
        
        # 转发到容器的 conversation/store 端点
        # 使用 json_encoders 参数来处理 datetime 序列化
        request_data = request.dict()
        # 手动转换所有 datetime 对象为 ISO 格式字符串
        for entry in request_data['data']:
            if isinstance(entry.get('timestamp'), datetime):
                entry['timestamp'] = entry['timestamp'].isoformat()
        
        result = await forward_to_container(
            container_url=container_url,
            endpoint="/conversation/add",
            method="POST",
            data=request_data
        )
        
        return ConversationRoutingResponse(
            status="success",
            message="Conversation data routed successfully",
            user_id=user_id,
            container_id=assigned_container_id,
            container_url=container_url,
            is_new_assignment=is_new_assignment,
            timestamp=datetime.now(),
            proxy_result=result
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error in conversation routing: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# ==================== 服务结果管理 ====================

@router.post("/service/result", dependencies=[Depends(verify_agent_hmac)])
async def agent_service_result(request: Dict[str, Any]):
    """
    Agent 服务执行结果存储
    
    接收服务执行结果并路由到对应的container存储
    """
    try:
        user_id = request.get("user_id")
        service = request.get("service")
        execution_id = request.get("execution_id")
        
        if not all([user_id, service, execution_id]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing required fields: user_id, service, execution_id"
            )
        
        logger.info(f"📦 [Agent] Storing service result - User: {user_id}, Service: {service}, Execution: {execution_id}")
        
        # 获取容器URL并转发
        container_url = await get_container_url_for_user(user_id)
        
        result = await forward_to_container(
            container_url=container_url,
            endpoint="/service/store",
            method="POST",
            data=request
        )
        
        logger.info(f"✅ [Agent] Service result stored successfully for execution {execution_id}")
        return {
            "status": "success",
            "message": "Service result stored successfully",
            "execution_id": execution_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error storing service result: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/service/error", dependencies=[Depends(verify_agent_hmac)])
async def agent_service_error(request: Dict[str, Any]):
    """
    Agent 服务执行错误存储
    
    接收服务执行错误并路由到对应的container存储
    """
    try:
        user_id = request.get("user_id")
        service = request.get("service")
        execution_id = request.get("execution_id")
        
        if not all([user_id, service, execution_id]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing required fields: user_id, service, execution_id"
            )
        
        logger.info(f"⚠️ [Agent] Storing service error - User: {user_id}, Service: {service}, Execution: {execution_id}")
        
        # 获取容器URL并转发
        container_url = await get_container_url_for_user(user_id)
        
        result = await forward_to_container(
            container_url=container_url,
            endpoint="/service/error",  # 修正为正确的端点路径
            method="POST",
            data=request
        )
        
        logger.info(f"✅ [Agent] Service error stored successfully for execution {execution_id}")
        return {
            "status": "success",
            "message": "Service error stored successfully",
            "execution_id": execution_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error storing service error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/service/podcast/titles/{user_id}", dependencies=[Depends(verify_agent_hmac)])
async def agent_podcast_titles(user_id: str, count: int = 30):
    """
    Agent 获取用户的播客标题列表（用于去重）
    """
    try:
        logger.info(f"📚 [Agent] Getting podcast titles for user {user_id}, count: {count}")
        
        # 获取容器URL并转发
        container_url = await get_container_url_for_user(user_id)
        
        result = await forward_to_container(
            container_url=container_url,
            endpoint=f"/service/podcast/titles/{user_id}?count={count}",
            method="GET"
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error getting podcast titles: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# ==================== 播客进度报告 ====================

@router.post("/podcast/progress", dependencies=[Depends(verify_agent_hmac)])
async def agent_podcast_progress(request: Request):
    """
    Agent 播客生成进度报告
    
    接收播客生成进度并通过 Redis 发布供客户端订阅
    """
    try:
        data = await request.json()
        user_id = data.get("user_id")
        execution_id = data.get("execution_id")
        node = data.get("node")
        status = data.get("status")
        progress = data.get("progress", 0)
        
        if not all([user_id, execution_id]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing required fields: user_id, execution_id"
            )
        
        logger.info(f"📊 [Agent] Podcast progress - User: {user_id}, Execution: {execution_id}, Node: {node}, Progress: {progress}%")
        
        # 使用 Redis 发布进度
        manager = get_redis_manager()
        channel = f"podcast:progress:{user_id}"

        # 确保 Redis 连接已建立
        await manager.connect()

        progress_message = {
            "execution_id": execution_id,
            "node": node,
            "status": status,
            "progress": progress,
            "message": data.get("message", ""),
            "timestamp": datetime.now().isoformat()
        }

        # 使用正确的 Redis 属性名
        await manager._redis.publish(channel, json.dumps(progress_message))

        logger.info(f"✅ [Agent] Progress published to channel: {channel}")

        # 同时通过 WebSocket 直接发送给客户端
        ws_message = {
            "type": "podcast_progress",  # 使用下划线，前端WebSocket客户端会转换为 podcast-progress 事件
            "execution_id": execution_id,
            "node": node,
            "status": status,
            "data": data.get("data", {}),
            "progress": progress,
            "message": data.get("message", ""),
            "timestamp": datetime.now().isoformat()
        }

        # 通过 WebSocket 发送给用户
        await manager.route_to_client_by_user(user_id, ws_message)
        logger.info(f"✅ [Agent] Progress also sent via WebSocket to user {user_id}")

        return {
            "status": "success",
            "message": "Progress reported successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error reporting podcast progress: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# ==================== 文件上传 ====================

@router.post("/object/upload/audio", dependencies=[Depends(verify_agent_hmac)])
async def agent_upload_audio(
    file: UploadFile = File(...),
    user_id: str = Form(...),
    object_id: str = Form(...),
    conversation_id: Optional[str] = Form(None),
    sentence_index: int = Form(0)
):
    """
    Agent 音频文件上传
    
    自动选择最优的Object Service并上传音频文件
    """
    try:
        logger.info(f"🎵 [Agent] Uploading audio for user {user_id}, object_id: {object_id}")
        
        # 导入负载均衡器
        from object_related.load_balancer import load_balancer, LoadBalanceStrategy
        
        # 选择最优的服务
        selected_service = await load_balancer.select_service(strategy=LoadBalanceStrategy.LEAST_STORAGE)
        
        if not selected_service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No available Object Service"
            )
        
        # 构建目标URL
        internal_ip = selected_service['internal_ip']
        port = selected_service['port']
        
        if internal_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            internal_ip = DOCKER_HOST_INTERNAL
        
        target_url = f"http://{internal_ip}:{port}/upload/audio/binary"
        
        # 准备multipart数据
        file_content = await file.read()
        
        # 使用aiohttp转发请求
        timeout = aiohttp.ClientTimeout(total=30.0)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            data = aiohttp.FormData()
            data.add_field('file', file_content, filename=file.filename, content_type=file.content_type)
            data.add_field('user_id', user_id)
            data.add_field('object_id', object_id)
            if conversation_id:
                data.add_field('conversation_id', conversation_id)
            data.add_field('sentence_index', str(sentence_index))
            
            logger.info(f"🚀 [Agent] Forwarding audio to {selected_service['object_service_id']}")
            
            async with session.post(target_url, data=data) as response:
                if response.status >= 400:
                    error_text = await response.text()
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Upload failed: {error_text}"
                    )
                
                result = await response.json()
                logger.info(f"✅ [Agent] Audio uploaded successfully: {object_id}")
                return result
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error uploading audio: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# ==================== 用户画像和内存管理 ====================

@router.post("/profile/retrieve", 
             response_model=ProfileResponse,
             dependencies=[Depends(verify_agent_hmac)])
async def agent_profile_retrieve(request: ProfileRequest):
    """
    Agent 获取用户画像
    
    转发到用户对应容器的 profile/retrieve 端点
    """
    try:
        user_id = request.user_id
        logger.info(f"👤 [Agent] Retrieving profile for user: {user_id}")
        
        # 获取容器URL并转发
        container_url = await get_container_url_for_user(user_id)
        
        result = await forward_to_container(
            container_url=container_url,
            endpoint="/profile/retrieve",
            method="POST",
            data={"user_id": user_id}
        )
        
        # 构造响应
        if result.get("success"):
            return ProfileResponse(
                success=True,
                user_id=user_id,
                profile=result.get("profile"),
                message="Profile retrieved successfully",
                timestamp=datetime.now()
            )
        else:
            return ProfileResponse(
                success=False,
                user_id=user_id,
                message=result.get("message", "Failed to retrieve profile"),
                timestamp=datetime.now()
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error retrieving profile: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/memory/hot-reload/{user_id}", dependencies=[Depends(verify_agent_hmac)])
async def agent_hot_reload_pull(user_id: str):
    """
    Agent 获取热重载内存数据
    
    转发到用户对应容器的 hot-reload/pull 端点
    """
    try:
        logger.info(f"🔄 [Agent] Pulling hot-reload data for user: {user_id}")
        
        # 获取容器URL并转发
        container_url = await get_container_url_for_user(user_id)
        
        result = await forward_to_container(
            container_url=container_url,
            endpoint=f"/hot-reload/pull/{user_id}",
            method="GET"
        )
        
        logger.info(f"✅ [Agent] Hot-reload data retrieved for user {user_id}")
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error pulling hot-reload data: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# ==================== 实体搜索 ====================

@router.post("/search/entities", dependencies=[Depends(verify_agent_hmac)])
async def agent_entity_search(request: Dict[str, Any]):
    """
    Agent 实体搜索端点
    
    在用户的记忆库中搜索相关实体
    转发到用户对应容器的 entity-search 端点
    """
    try:
        user_id = request.get("user_id")
        keywords = request.get("keywords", [])
        
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="user_id is required"
            )
        
        if not keywords or not isinstance(keywords, list):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="keywords must be a non-empty list"
            )
        
        logger.info(f"🔍 [Agent] Entity search for user {user_id}, keywords: {keywords}")
        
        # 获取容器URL并转发
        container_url = await get_container_url_for_user(user_id)
        
        # 转发到容器的 search/entities 端点
        result = await forward_to_container(
            container_url=container_url,
            endpoint="/search/entities",
            method="POST",
            data=request
        )
        
        logger.info(f"✅ [Agent] Entity search completed for user {user_id}, found {len(result.get('nodes', []))} nodes")
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error in entity search: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# ==================== 任务响应更新 ====================

@router.patch("/conversation/task/update",
              response_model=TaskResponseUpdateResponse,
              dependencies=[Depends(verify_agent_hmac)])
async def agent_task_response_update(request: TaskResponseUpdateRequest):
    """
    Agent 任务响应更新端点

    将任务完成后的响应更新到原始对话记录
    用于 task followup 完成后更新数据库

    Args:
        request: 包含 conversation_id, user_id, task_response 和可选 tag

    Returns:
        TaskResponseUpdateResponse: 更新状态响应
    """
    try:
        logger.info(f"📝 [Agent] Updating task response for conversation: {request.conversation_id}")
        logger.info(f"    User: {request.user_id}, Has tag: {request.tag is not None}")

        # 获取用户对应的容器URL
        container_url = await get_container_url_for_user(request.user_id)

        # 准备转发数据
        forward_data = {
            "conversation_id": request.conversation_id,
            "user_id": request.user_id,
            "task_response": request.task_response,
            "tag": request.tag
        }

        # 转发到容器的 /conversation/task/update 端点
        # 注意：使用 PATCH 方法
        result = await forward_to_container(
            container_url=container_url,
            endpoint="/conversation/task/update",
            method="PATCH",  # 重要：必须是 PATCH
            data=forward_data
        )

        logger.info(f"✅ [Agent] Task response updated successfully for conversation {request.conversation_id}")

        return TaskResponseUpdateResponse(
            status="success",
            message=f"Task response updated for conversation {request.conversation_id}",
            conversation_id=request.conversation_id,
            timestamp=datetime.now()
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [Agent] Error updating task response: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# ==================== 健康检查 ====================

@router.get("/health")
async def agent_health():
    """Agent 路由健康检查"""
    return {
        "status": "healthy",
        "service": "agent-unified-routes",
        "timestamp": datetime.now().isoformat()
    }