"""
Service Authentication Middleware
服务间通信的认证中间件
"""

import os
import json
import logging
from typing import Optional, Dict, Any
from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer
from .hmac_utils import verify_signature, is_timestamp_valid, extract_signature_headers

logger = logging.getLogger(__name__)


class ServiceAuthConfig:
    """
    服务认证配置类
    管理服务密钥和认证设置
    """
    
    def __init__(self):
        self._load_config()
    
    def _load_config(self):
        """从环境变量加载配置"""
        # 是否启用服务认证（默认启用）
        self.enabled = os.getenv('SERVICE_AUTH_ENABLED', 'true').lower() == 'true'
        
        # 时间戳最大有效期（秒）
        self.max_timestamp_age = int(os.getenv('SERVICE_AUTH_MAX_AGE', '300'))  # 默认5分钟
        
        # 加载多实例密钥配置 - 使用单独的环境变量
        self.agent_secrets = {}
        self.container_secrets = {}
        self.object_secrets = {}
        self.provider_secrets = {}

        # Agent 服务密钥 - 支持最多 10 个实例
        for i in range(1, 11):
            agent_id = os.getenv(f'AGENT_{i}_ID')
            agent_secret = os.getenv(f'AGENT_{i}_SECRET')
            if agent_id and agent_secret:
                self.agent_secrets[agent_id] = agent_secret
                logger.info(f"Loaded secret for agent: {agent_id}")

        # Container 服务密钥 - 支持最多 10 个实例
        for i in range(1, 11):
            container_id = os.getenv(f'CONTAINER_{i}_ID')
            container_secret = os.getenv(f'CONTAINER_{i}_SECRET')
            if container_id and container_secret:
                self.container_secrets[container_id] = container_secret
                logger.info(f"Loaded secret for container: {container_id}")

        # Object 服务密钥 - 支持最多 10 个实例
        for i in range(1, 11):
            object_id = os.getenv(f'OBJECT_{i}_ID')
            object_secret = os.getenv(f'OBJECT_{i}_SECRET')
            if object_id and object_secret:
                self.object_secrets[object_id] = object_secret
                logger.info(f"Loaded secret for object service: {object_id}")

        # Provider 服务密钥 - 支持最多 10 个实例
        for i in range(1, 11):
            provider_id = os.getenv(f'PROVIDER_{i}_ID')
            provider_secret = os.getenv(f'PROVIDER_{i}_SECRET')
            if provider_id and provider_secret:
                self.provider_secrets[provider_id] = provider_secret
                logger.info(f"Loaded secret for provider: {provider_id}")

        # 检查是否有配置任何密钥
        if self.enabled:
            total_secrets = len(self.agent_secrets) + len(self.container_secrets) + len(self.object_secrets) + len(self.provider_secrets)
            if total_secrets == 0:
                logger.error("Service authentication is enabled but NO secrets configured!")
            else:
                logger.info(f"Loaded {total_secrets} service secrets total")
    
    def get_secret_for_service(self, service_type: str, service_id: str) -> Optional[str]:
        """
        获取特定服务实例的密钥
        
        Args:
            service_type: 服务类型 (container, agent, object)
            service_id: 具体的服务实例ID (agent1, container1, etc.) - 必需
        
        Returns:
            密钥字符串，如果不存在则返回None
        """
        if not service_id:
            logger.error(f"No service_id provided for service type: {service_type}")
            return None
        
        # 根据服务类型查找对应的密钥
        if service_type == "agent":
            return self.agent_secrets.get(service_id)
        elif service_type == "container":
            return self.container_secrets.get(service_id)
        elif service_type == "object":
            return self.object_secrets.get(service_id)
        elif service_type == "provider":
            return self.provider_secrets.get(service_id)
        else:
            logger.error(f"Unknown service type: {service_type}")
            return None
    
    def is_enabled(self) -> bool:
        """检查服务认证是否启用"""
        return self.enabled


# 全局配置实例
service_auth_config = ServiceAuthConfig()


async def verify_service_request(
    request: Request,
    service_type: str,
    body_data: Any = None
) -> bool:
    """
    验证服务请求的HMAC签名
    
    Args:
        request: FastAPI请求对象
        service_type: 期望的服务类型
        body_data: 已解析的请求体数据（可选）
    
    Returns:
        验证是否成功
    
    Raises:
        HTTPException: 认证失败时抛出
    """
    # 如果认证未启用，直接通过
    if not service_auth_config.is_enabled():
        logger.debug("Service authentication is disabled")
        return True
    
    # 提取签名相关的头
    headers = dict(request.headers)
    auth_headers = extract_signature_headers(headers)
    
    if not auth_headers:
        logger.warning(f"Missing required authentication headers from {request.client.host}")
        raise HTTPException(
            status_code=401,
            detail="Missing authentication headers"
        )
    
    service_id = auth_headers['service_id']
    timestamp = auth_headers['timestamp']
    signature = auth_headers['signature']
    
    # 验证 service_id 不为空
    if not service_id:
        logger.error("Service ID is empty in authentication headers")
        raise HTTPException(
            status_code=401,
            detail="Service ID is required"
        )
    
    logger.info(f"[BROKER] Received HMAC headers:")
    logger.info(f"  Service ID: {service_id}")
    logger.info(f"  Service Type: {service_type}")
    logger.info(f"  Timestamp: {timestamp}")
    logger.info(f"  Signature: {signature}")
    
    # 验证时间戳
    if not is_timestamp_valid(timestamp, service_auth_config.max_timestamp_age):
        logger.warning(f"Invalid timestamp from {service_id}: {timestamp}")
        raise HTTPException(
            status_code=401,
            detail="Request timestamp is invalid or expired"
        )
    
    # 获取服务实例的密钥（修改：必须提供 service_id）
    secret = service_auth_config.get_secret_for_service(service_type, service_id)
    if not secret:
        logger.error(f"No secret configured for {service_type}/{service_id}")
        raise HTTPException(
            status_code=401,
            detail=f"Unknown service: {service_type}/{service_id}"
        )
    
    # 获取请求路径和方法
    method = request.method
    path = request.url.path
    
    # 如果有查询参数，也包含在路径中
    if request.url.query:
        path = f"{path}?{request.url.query.decode() if isinstance(request.url.query, bytes) else request.url.query}"
    
    # 获取请求体
    body = None
    if request.method in ['POST', 'PUT', 'PATCH']:
        if body_data is not None:
            # 使用传入的已解析数据
            if hasattr(body_data, 'dict'):
                body = body_data.dict()
            elif isinstance(body_data, dict):
                body = body_data
            else:
                body = body_data
            logger.info(f"[BROKER] Received body from Pydantic model: {body}")
        else:
            # 尝试读取原始body（注意：这可能会失败如果body已经被读取）
            try:
                body_bytes = await request.body()
                if body_bytes:
                    try:
                        body = json.loads(body_bytes)
                    except json.JSONDecodeError:
                        body = body_bytes.decode('utf-8')
            except Exception as e:
                logger.warning(f"Could not read request body: {e}")
    
    # 验证签名
    if not verify_signature(secret, signature, method, path, timestamp, body):
        logger.warning(f"Invalid signature from {service_id}")
        logger.warning(f"Method: {method}, Path: {path}, Timestamp: {timestamp}")
        logger.warning(f"Body: {body}")
        logger.warning(f"Provided signature: {signature}")
        raise HTTPException(
            status_code=401,
            detail="Invalid signature"
        )
    
    logger.debug(f"Successfully authenticated service request from {service_id}")
    return True


class RequireServiceAuth:
    """
    FastAPI依赖类，用于要求服务认证
    """
    
    def __init__(self, service_type: str):
        """
        Args:
            service_type: 期望的服务类型 (container, agent, object)
        """
        self.service_type = service_type
    
    async def __call__(self, request: Request) -> bool:
        """
        验证请求
        
        Args:
            request: FastAPI请求对象
        
        Returns:
            验证成功返回True
        
        Raises:
            HTTPException: 认证失败时抛出
        """
        return await verify_service_request(request, self.service_type, None)


# 预定义的依赖实例
require_container_auth = RequireServiceAuth("container")
require_agent_auth = RequireServiceAuth("agent")
require_object_auth = RequireServiceAuth("object")


def get_service_id_from_request(request: Request) -> Optional[str]:
    """
    从请求头中获取服务ID
    
    Args:
        request: FastAPI请求对象
    
    Returns:
        服务ID，如果不存在则返回None
    """
    return request.headers.get('X-Service-ID')


# 用于依赖注入的函数
async def get_current_service(request: Request) -> str:
    """
    获取当前请求的服务ID（用于依赖注入）
    
    Args:
        request: FastAPI请求对象
    
    Returns:
        服务ID
    
    Raises:
        HTTPException: 如果没有服务ID
    """
    service_id = get_service_id_from_request(request)
    if not service_id:
        raise HTTPException(
            status_code=400,
            detail="Service ID not provided"
        )
    return service_id