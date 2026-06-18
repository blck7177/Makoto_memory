"""
Authentication Middleware
认证中间件 - 处理 JWT 认证和用户权限验证
"""

from fastapi import Depends, HTTPException, Header, Request, WebSocket, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional, Dict, Any
import logging

from .jwt_auth import verify_token

logger = logging.getLogger(__name__)

# HTTP Bearer 认证
security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> Dict[str, Any]:
    """
    从请求中获取当前用户信息
    
    Args:
        credentials: Bearer token 认证信息
    
    Returns:
        用户信息字典
    
    Raises:
        HTTPException: 401 如果认证失败
    """
    if not credentials:
        logger.warning("Missing authentication credentials")
        raise HTTPException(
            status_code=401,
            detail="Missing authentication",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    token = credentials.credentials
    payload = verify_token(token, expected_type="access")
    
    if not payload:
        logger.warning(f"Invalid or expired token")
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    user_info = {
        "user_id": payload.get("user_id"),
        "username": payload.get("username"),
        "email": payload.get("email")
    }
    
    logger.debug(f"Authenticated user: {user_info['user_id']} ({user_info['username']})")
    return user_info


async def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> Optional[Dict[str, Any]]:
    """
    可选的用户认证（用于某些公开端点）
    
    Args:
        credentials: Bearer token 认证信息
    
    Returns:
        用户信息字典或 None
    """
    if not credentials:
        return None
    
    token = credentials.credentials
    payload = verify_token(token, expected_type="access")
    
    if not payload:
        return None
    
    return {
        "user_id": payload.get("user_id"),
        "username": payload.get("username"),
        "email": payload.get("email")
    }


async def verify_user_access(
    user_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> None:
    """
    验证用户只能访问自己的数据
    
    Args:
        user_id: 请求访问的用户 ID
        current_user: 当前认证的用户
    
    Raises:
        HTTPException: 403 如果访问被拒绝
    """
    if str(current_user["user_id"]) != str(user_id):
        logger.warning(
            f"User {current_user['user_id']} attempted to access data of user {user_id}"
        )
        raise HTTPException(
            status_code=403,
            detail="Access denied - you can only access your own data"
        )


async def verify_websocket_token(token: str) -> Optional[Dict[str, Any]]:
    """
    WebSocket 连接的 token 验证
    
    Args:
        token: JWT token 字符串
    
    Returns:
        用户信息字典，如果无效返回 None
    """
    if not token:
        logger.warning("WebSocket connection attempted without token")
        return None
    
    payload = verify_token(token, expected_type="access")
    if not payload:
        logger.warning("WebSocket connection with invalid token")
        return None
    
    user_info = {
        "user_id": payload.get("user_id"),
        "username": payload.get("username"),
        "email": payload.get("email")
    }
    
    logger.info(f"WebSocket authenticated for user: {user_info['user_id']} ({user_info['username']})")
    return user_info


class RequireAuth:
    """
    依赖注入类，用于保护端点
    """
    
    def __init__(self, verify_owner: bool = True):
        """
        Args:
            verify_owner: 是否验证资源所有权
        """
        self.verify_owner = verify_owner
    
    async def __call__(
        self,
        request: Request,
        current_user: Dict[str, Any] = Depends(get_current_user)
    ) -> Dict[str, Any]:
        """
        验证请求
        
        Args:
            request: FastAPI 请求对象
            current_user: 当前用户信息
        
        Returns:
            用户信息
        
        Raises:
            HTTPException: 如果验证失败
        """
        # 如果需要验证所有权，检查 URL 中的 user_id
        if self.verify_owner:
            # 从路径参数中获取 user_id
            path_params = request.path_params
            if "user_id" in path_params:
                requested_user_id = path_params["user_id"]
                if str(current_user["user_id"]) != str(requested_user_id):
                    logger.warning(
                        f"User {current_user['user_id']} attempted to access resource of user {requested_user_id}"
                    )
                    raise HTTPException(
                        status_code=403,
                        detail="Access denied - you can only access your own resources"
                    )
        
        return current_user


# 预定义的依赖
require_auth = RequireAuth(verify_owner=True)
require_auth_no_owner_check = RequireAuth(verify_owner=False)