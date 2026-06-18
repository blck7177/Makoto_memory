"""
Entity Search Routes Module
实体搜索路由处理
"""

from fastapi import APIRouter, HTTPException, status
from typing import Dict, Any
import logging
import aiohttp
from datetime import datetime
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager
from entity_search_related.entity_search_models import EntitySearchRequest, EntitySearchResponse

# Configure logging
logger = logging.getLogger(__name__)

# Create router with prefix
router = APIRouter(prefix="/search", tags=["entity-search"])


async def forward_entity_search_request(
    container_url: str,
    request: EntitySearchRequest
) -> Dict[str, Any]:
    """
    转发实体搜索请求到容器
    
    Args:
        container_url: 容器URL
        request: 搜索请求
        
    Returns:
        Dict: 容器响应
    """
    target_url = f"{container_url}/search/entities"
    request_data = request.dict()
    
    timeout = aiohttp.ClientTimeout(total=10.0)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(target_url, json=request_data) as response:
            response_data = await response.json()
            response_data['_status_code'] = response.status
            return response_data


@router.post("/entities", response_model=EntitySearchResponse)
async def search_entities(request: EntitySearchRequest) -> EntitySearchResponse:
    """
    实体搜索端点
    
    处理流程：
    1. 验证请求参数
    2. 查找用户分配的容器
    3. 如果未分配，自动分配容器
    4. 转发请求到容器
    5. 返回搜索结果
    
    Args:
        request: 实体搜索请求
        
    Returns:
        EntitySearchResponse: 搜索结果
    """
    user_id = request.user_id
    keywords = request.keywords
    
    logger.info(f"📝 Processing entity search request for user {user_id} with keywords: {keywords}")
    
    try:
        # Initialize database connection
        await async_db_manager.init_pool()
        
        # Step 1: Find user's assigned container
        logger.info(f"🔍 Looking up container assignment for user {user_id}")
        assigned_container_id = await async_db_manager.get_user_container(user_id)
        
        if assigned_container_id:
            logger.info(f"✅ User {user_id} is assigned to container: {assigned_container_id}")
        else:
            # Return error if user not assigned to any container
            logger.info(f"❌ User {user_id} not assigned to any container")
            return EntitySearchResponse(
                success=False,
                user_id=user_id,
                keywords=keywords,
                nodes=[],
                node_count=0,
                message="User not assigned to any container. Please send conversation data first.",
                timestamp=datetime.now()
            )
        
        # Step 2: Get container details
        container_info = await async_db_manager.get_container_registration(assigned_container_id)
        if not container_info:
            logger.error(f"❌ Container {assigned_container_id} not found in registry")
            return EntitySearchResponse(
                success=False,
                user_id=user_id,
                keywords=keywords,
                nodes=[],
                node_count=0,
                message=f"Container {assigned_container_id} not found",
                timestamp=datetime.now()
            )
        
        # Build container URL
        container_ip = container_info['internal_ip']
        container_port = container_info['port']
        
        # Handle localhost mapping for Docker environment
        if container_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            # In Docker environment, remap localhost to host.docker.internal
            container_ip = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")
            logger.info(f"🐳 Remapped localhost to {container_ip} for Docker environment")
        
        container_url = f"http://{container_ip}:{container_port}"
        logger.info(f"📡 Container URL: {container_url}")
        
        # Step 3: Forward request to container
        start_time = datetime.now()
        try:
            result = await forward_entity_search_request(container_url, request)
            status_code = result.pop('_status_code', 200)
            
            # Calculate search time
            search_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            
            if status_code == 200:
                logger.info(f"✅ Successfully completed entity search for user {user_id}")
                
                # Build response
                response_data = EntitySearchResponse(
                    success=result.get("success", True),
                    user_id=user_id,
                    keywords=keywords,
                    nodes=result.get("nodes", []),
                    node_count=len(result.get("nodes", [])),
                    container_id=assigned_container_id,
                    container_url=container_url,
                    search_time_ms=search_time_ms,
                    message=result.get("message", "Search completed successfully"),
                    timestamp=datetime.now()
                )
                
                logger.info(f"📊 Returned {response_data.node_count} nodes for keywords: {keywords}")
                return response_data
            else:
                # Container returned error
                logger.error(f"❌ Container returned error status {status_code}")
                return EntitySearchResponse(
                    success=False,
                    user_id=user_id,
                    keywords=keywords,
                    nodes=[],
                    node_count=0,
                    container_id=assigned_container_id,
                    container_url=container_url,
                    search_time_ms=search_time_ms,
                    message=f"Container error: {result.get('detail', 'Unknown error')}",
                    timestamp=datetime.now()
                )
                
        except aiohttp.ClientError as e:
            logger.error(f"❌ Failed to connect to container: {e}")
            return EntitySearchResponse(
                success=False,
                user_id=user_id,
                keywords=keywords,
                nodes=[],
                node_count=0,
                container_id=assigned_container_id,
                container_url=container_url,
                message=f"Container connection error: {str(e)}",
                timestamp=datetime.now()
            )
        except Exception as e:
            logger.error(f"❌ Error forwarding request: {e}")
            return EntitySearchResponse(
                success=False,
                user_id=user_id,
                keywords=keywords,
                nodes=[],
                node_count=0,
                container_id=assigned_container_id,
                container_url=container_url,
                message=f"Forward error: {str(e)}",
                timestamp=datetime.now()
            )
            
    except Exception as e:
        logger.error(f"❌ Unexpected error in entity search: {e}")
        return EntitySearchResponse(
            success=False,
            user_id=user_id,
            keywords=keywords,
            nodes=[],
            node_count=0,
            message=f"Unexpected error: {str(e)}",
            timestamp=datetime.now()
        )