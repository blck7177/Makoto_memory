"""
Client Routes Module
客户端路由模块 - 统一的客户端HTTP端点，使用JWT认证
"""

from fastapi import APIRouter, HTTPException, Request, Response, status, Depends
from fastapi.responses import StreamingResponse
import aiohttp
import logging
from typing import Dict, Any
from datetime import datetime
import json
import os

# 导入本地模块
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager
from redis_connection_manager import get_redis_manager
from auth_related.auth_middleware import get_current_user

# 配置日志
logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter(prefix="/client", tags=["client"])

# Docker网络配置
DOCKER_HOST_INTERNAL = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")


# ==================== Podcast Endpoints ====================

@router.post("/podcast/generate")
async def generate_podcast(
    request: Request,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    生成播客端点

    接收关键词，转发到 Makoto v5 容器进行处理

    Request Body:
    {
        "user_id": "user123",
        "keywords": ["AI", "科技", "金融"]
    }
    """
    try:
        # 获取请求数据
        data = await request.json()
        user_id = data.get("user_id")
        keywords = data.get("keywords", [])

        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="user_id is required"
            )

        # 验证用户只能为自己生成播客
        if str(current_user["user_id"]) != str(user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only generate podcasts for yourself"
            )

        if not keywords or not isinstance(keywords, list):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="keywords must be a non-empty list"
            )

        logger.info(f"Podcast generation request - User: {user_id}, Keywords: {keywords}")

        # 使用 Redis manager 获取可用的 agents（负载均衡）
        manager = get_redis_manager()
        available_agents = await manager.get_available_agents()

        if not available_agents:
            logger.error("No available agents found for podcast generation")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No available agents to process podcast request"
            )

        # 选择负载最小的 agent（第一个，因为已经按 session 数排序）
        selected_agent = available_agents[0]
        agent_id = selected_agent['agent_id']
        internal_ip = selected_agent['internal_ip']
        port = selected_agent['port']
        active_sessions = selected_agent.get('active_sessions', 0)

        logger.info(f"Selected agent {agent_id} for podcast generation (sessions: {active_sessions})")

        # 处理localhost到Docker主机的映射
        if internal_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            target_host = DOCKER_HOST_INTERNAL
        else:
            target_host = internal_ip

        target_url = f"http://{target_host}:{port}/podcast/generate"
        logger.info(f"Forwarding podcast request to: {target_url} (agent: {agent_id})")

        # 转发请求到选中的 agent
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
            async with session.post(
                target_url,
                json={
                    "user_id": user_id,
                    "keywords": keywords
                },
                headers={
                    "Content-Type": "application/json"
                }
            ) as response:
                # 检查响应
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Agent {agent_id} returned error: {response.status}")
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Podcast service error: {error_text}"
                    )

                # 返回响应
                result = await response.json()
                logger.info(f"Podcast task initiated - Task ID: {result.get('task_id')} via agent: {agent_id}")

                return {
                    "status": "success",
                    "task_id": result.get("task_id"),
                    "message": "Podcast generation started",
                    "user_id": user_id,
                    "keywords": keywords,
                    "agent_id": agent_id,  # 返回处理的 agent ID
                    "timestamp": datetime.now().isoformat()
                }

    except aiohttp.ClientError as e:
        logger.error(f"Failed to connect to agent: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Failed to connect to agent"
        )
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in request: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid request format"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in podcast generation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/podcast/keywords/{user_id}")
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
        {
            "success": true,
            "keywords": [...],
            "source_distribution": {...},
            "generated_at": "..."
        }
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
                detail=f"No container assigned for user {user_id}"
            )

        # 获取容器配置
        container_info = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_info:
            logger.error(f"❌ Container {assigned_container_id} not found")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Container {assigned_container_id} not found"
            )

        # 获取容器的URL
        original_ip = container_info.get('internal_ip', 'localhost')
        container_port = container_info.get('port', 8090)

        # 处理localhost到Docker主机的映射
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
                        detail=f"Container service error: {response_text}"
                    )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error fetching podcast keywords: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/podcast/recent")
async def get_recent_podcasts(
    request: Request,
    user_id: str,
    limit: int = 5,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    获取用户最近完成的播客

    转发到Container服务获取MongoDB中的数据
    """
    try:
        # 验证用户只能访问自己的播客
        if str(current_user["user_id"]) != str(user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only access your own podcasts"
            )

        # Container服务地址
        container_host = os.getenv("CONTAINER_HOST", "host.docker.internal")
        container_port = os.getenv("CONTAINER_PORT", "9000")

        # 处理localhost到Docker主机的映射
        if container_host in ['localhost', '127.0.0.1', '0.0.0.0']:
            target_host = DOCKER_HOST_INTERNAL
        else:
            target_host = container_host

        target_url = f"http://{target_host}:{container_port}/podcast/recent"

        logger.info(f"Forwarding recent podcasts request to Container: {target_url}")

        # 转发请求到Container
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            async with session.get(
                target_url,
                params={"user_id": user_id, "limit": limit}
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Container returned error: {response.status} - {error_text}")
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Container service error: {error_text}"
                    )

                result = await response.json()
                return result

    except aiohttp.ClientError as e:
        logger.error(f"Failed to connect to Container service: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to connect to Container service"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in get_recent_podcasts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/podcast/task/{execution_id}")
async def get_podcast_task(
    request: Request,
    execution_id: str,
    user_id: str,
    include_audio_url: bool = False,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    获取特定播客任务的详细信息

    转发到Container服务获取MongoDB中的完整数据
    """
    try:
        # 验证用户只能访问自己的播客任务
        if str(current_user["user_id"]) != str(user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only access your own podcast tasks"
            )

        # Container服务地址
        container_host = os.getenv("CONTAINER_HOST", "host.docker.internal")
        container_port = os.getenv("CONTAINER_PORT", "9000")

        # 处理localhost到Docker主机的映射
        if container_host in ['localhost', '127.0.0.1', '0.0.0.0']:
            target_host = DOCKER_HOST_INTERNAL
        else:
            target_host = container_host

        target_url = f"http://{target_host}:{container_port}/podcast/task/{execution_id}"

        logger.info(f"Forwarding podcast task request to Container: {target_url}")

        # 转发请求到Container
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
            async with session.get(
                target_url,
                params={
                    "user_id": user_id,
                    "include_audio_url": str(include_audio_url).lower()
                }
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Container returned error: {response.status} - {error_text}")
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Container service error: {error_text}"
                    )

                result = await response.json()
                return result

    except aiohttp.ClientError as e:
        logger.error(f"Failed to connect to Container service: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to connect to Container service"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in get_podcast_task: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/podcast/audio/{object_id}")
async def get_podcast_audio(
    object_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    代理音频流请求到 Object Service

    将客户端的音频请求转发到 Object Service，避免跨域问题
    支持流式传输大文件音频
    """
    try:
        # Object Service 地址配置
        object_service_host = os.getenv("OBJECT_SERVICE_HOST", "host.docker.internal")
        object_service_port = os.getenv("OBJECT_SERVICE_PORT", "9002")

        # 处理 localhost 到 Docker 主机的映射
        if object_service_host in ['localhost', '127.0.0.1', '0.0.0.0']:
            target_host = DOCKER_HOST_INTERNAL
        else:
            target_host = object_service_host

        # 构建目标 URL
        target_url = f"http://{target_host}:{object_service_port}/binary/{object_id}"

        logger.info(f"Proxying audio request for object_id: {object_id} to {target_url}")

        # 简单直接 - 一次性获取整个音频文件
        timeout = aiohttp.ClientTimeout(total=60)  # 60秒超时

        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                # 检查响应状态
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Object Service returned error: {response.status} - {error_text}")
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Failed to retrieve audio: {error_text}"
                    )

                # 一次性读取整个音频文件
                audio_data = await response.read()

                # 获取响应头信息
                headers = {
                    'Content-Type': response.headers.get('Content-Type', 'audio/mpeg'),
                    'Content-Length': str(len(audio_data)),
                    'Cache-Control': 'public, max-age=3600',
                    'Accept-Ranges': 'bytes'
                }

                logger.info(f"Audio proxy successful - size: {len(audio_data)} bytes")

                # 直接返回 Response，不用 StreamingResponse
                return Response(
                    content=audio_data,
                    media_type=headers['Content-Type'],
                    headers=headers
                )

    except aiohttp.ClientError as e:
        logger.error(f"Failed to connect to Object Service: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to connect to Object Service"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in audio proxy: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )