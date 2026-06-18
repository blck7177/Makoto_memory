"""
Container Proxy Module
容器代理模块 - 处理请求转发逻辑
"""

import aiohttp
import logging
import os
from typing import Dict, Any
from fastapi import HTTPException
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager

# 配置日志
logger = logging.getLogger(__name__)

# Docker网络配置
DOCKER_HOST_INTERNAL = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")

class ContainerProxy:
    """容器代理类 - 支持基于Header的容器路由"""
    
    def __init__(self):
        # Default container logic will be handled inside get_target_container
        pass
        
    async def get_target_container(self, headers: Dict[str, str], path: str = "") -> str:
        """根据请求头确定目标容器或Object Service URL"""
        
        # Check for Object Service routing first (for /object/* paths)
        object_service_target_id = headers.get('x-object-service-target', '').strip()
        if object_service_target_id and path.startswith("object/"):
            logger.info(f"Attempting to route to object service ID: {object_service_target_id}")
            service_info = await async_db_manager.get_object_service_registration(object_service_target_id)
            
            if service_info:
                # 处理localhost到Docker主机的映射
                internal_ip = service_info['internal_ip']
                port = service_info['port']
                
                # 如果是localhost，重新映射到Docker主机
                if internal_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
                    # 在Docker环境中，将localhost重映射为host.docker.internal
                    remapped_ip = DOCKER_HOST_INTERNAL
                    target_url = f"http://{remapped_ip}:{port}"
                    logger.info(f"Found object service in DB: {object_service_target_id} -> {target_url} (remapped from localhost)")
                else:
                    target_url = f"http://{internal_ip}:{port}"
                    logger.info(f"Found object service in DB: {object_service_target_id} -> {target_url}")
                
                return target_url
            else:
                logger.warning(f"Object Service ID '{object_service_target_id}' not found in the database.")
                raise HTTPException(status_code=404, detail=f"Object Service '{object_service_target_id}' not found")
        
        # Check for Container routing
        container_target_id = headers.get('x-container-target', '').strip()
        
        if container_target_id:
            logger.info(f"Attempting to route to container ID: {container_target_id}")
            container_info = await async_db_manager.get_container_registration(container_target_id)
            
            if container_info:
                # 处理localhost到Docker主机的映射
                internal_ip = container_info['internal_ip']
                port = container_info['port']
                
                # 如果是localhost，重新映射到Docker主机
                if internal_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
                    # 在Docker环境中，将localhost重映射为host.docker.internal
                    remapped_ip = DOCKER_HOST_INTERNAL
                    target_url = f"http://{remapped_ip}:{port}"
                    logger.info(f"Found container in DB: {container_target_id} -> {target_url} (remapped from localhost)")
                else:
                    target_url = f"http://{internal_ip}:{port}"
                    logger.info(f"Found container in DB: {container_target_id} -> {target_url}")
                
                return target_url
            else:
                logger.warning(f"Container ID '{container_target_id}' not found in the database.")
                raise HTTPException(status_code=404, detail=f"Container '{container_target_id}' not found")
        
        # Check if this is an admin/auth path that shouldn't be proxied
        if path and (path.startswith("admin/") or path.startswith("auth/") or path.startswith("users/")):
            logger.info(f"Path /{path} appears to be a broker endpoint, not a container endpoint")
            raise HTTPException(status_code=404, detail=f"Endpoint /{path} not found")
        
        # For object service paths without header
        if path and path.startswith("object/"):
            logger.warning(f"No X-Object-Service-Target header found in request to object service path: /{path}")
            logger.debug(f"Request headers: {dict(headers)}")
            raise HTTPException(status_code=400, detail="X-Object-Service-Target header is required for object service routing.")
        
        # For container paths without header
        logger.warning(f"No X-Container-Target header found in request to path: /{path}")
        logger.debug(f"Request headers: {dict(headers)}")
        raise HTTPException(status_code=400, detail="X-Container-Target header is required for routing.")
        
    async def forward_request(
        self, 
        method: str, 
        path: str, 
        headers: Dict[str, str], 
        params: Dict[str, Any], 
        body: bytes
    ) -> Dict[str, Any]:
        """转发请求到指定容器"""
        
        # 确定目标容器
        container_base_url = await self.get_target_container(headers, path)
        target_url = f"{container_base_url}/{path}"
        
        # 清理headers，移除可能导致问题的headers和我们的路由headers
        clean_headers = {}
        for key, value in headers.items():
            if key.lower() not in ['host', 'content-length', 'connection', 'x-container-target', 'x-container-url', 'x-object-service-target']:
                clean_headers[key] = value
        
        try:
            logger.info(f"Forwarding {method} /{path} to: {target_url}")
            
            # 使用aiohttp发送异步HTTP请求
            timeout = aiohttp.ClientTimeout(total=30.0)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.request(
                    method=method,
                    url=target_url,
                    headers=clean_headers,
                    params=params,
                    data=body if body else None
                ) as response:
                    # 检查响应状态码，如果不是成功状态码，抛出对应的HTTP异常
                    if response.status >= 400:
                        response_text = await response.text()
                        logger.error(f"Container returned error {response.status}: {response_text}")
                        raise HTTPException(
                            status_code=response.status,
                            detail=f"Container error: {response_text}"
                        )
                    
                    # 返回成功响应
                    content_type = response.headers.get('content-type', '')
                    if content_type.startswith('application/json'):
                        return await response.json()
                    else:
                        response_text = await response.text()
                        return {"data": response_text, "status_code": response.status}
                
        except aiohttp.ClientError as e:
            if isinstance(e, aiohttp.ServerTimeoutError):
                logger.error(f"Timeout when forwarding to {target_url}")
                raise HTTPException(status_code=504, detail="Container request timeout")
            elif isinstance(e, aiohttp.ClientConnectorError):
                logger.error(f"Connection error when forwarding to {target_url}")
                raise HTTPException(status_code=503, detail="Container unavailable")
            else:
                logger.error(f"Client error when forwarding to {target_url}: {str(e)}")
                raise HTTPException(status_code=500, detail=f"Proxy error: {str(e)}")
        except Exception as e:
            logger.error(f"Error forwarding request: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Proxy error: {str(e)}")

async def get_container_config():
    """获取容器配置 - Now fetches from the database"""
    try:
        await async_db_manager.init_pool()
        containers = await async_db_manager.get_all_registered_containers()
        return {
            "default": None, # No longer a static default
            "containers": {c['container_id']: f"http://{c['internal_ip']}:{c['port']}" for c in containers}
        }
    except Exception as e:
        logger.error(f"Could not fetch container configuration from database: {e}")
        return {"default": None, "containers": {}} 