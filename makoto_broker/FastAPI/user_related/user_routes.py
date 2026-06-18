"""
User Management Routes
用户管理相关路由
"""

from fastapi import APIRouter, HTTPException, Query, Depends
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
import logging
from datetime import datetime

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager
from auth_related.auth_middleware import get_current_user, get_current_user_optional

# 配置日志
logger = logging.getLogger(__name__)

# 创建用户相关路由
router = APIRouter(prefix="/users", tags=["users"])


class UserRegisterRequest(BaseModel):
    """用户注册请求"""
    username: str = Field(..., min_length=3, max_length=20, pattern="^[a-zA-Z0-9_-]+$")


class UserResponse(BaseModel):
    """用户响应"""
    id: str
    username: str
    created_at: str
    last_seen: str
    is_new: Optional[bool] = None


@router.post("/register", response_model=UserResponse)
async def register_user(request: UserRegisterRequest) -> UserResponse:
    """
    注册新用户或获取已存在用户
    - 如果用户名不存在，创建新用户并返回UUID
    - 如果用户名已存在，返回现有用户信息
    """
    try:
        user_data = await async_db_manager.create_or_get_user(request.username)
        
        return UserResponse(**user_data)
        
    except Exception as e:
        logger.error(f"Error registering user: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to register user: {str(e)}")


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> UserResponse:
    """
    通过用户ID获取用户信息
    """
    try:
        # 验证用户只能访问自己的数据
        if str(current_user["user_id"]) != str(user_id):
            raise HTTPException(status_code=403, detail="You can only access your own user data")
        
        user_data = await async_db_manager.get_user_by_id(user_id)
        
        if not user_data:
            raise HTTPException(status_code=404, detail="User not found")
        
        return UserResponse(**user_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting user {user_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get user: {str(e)}")


@router.get("/username/{username}", response_model=UserResponse)
async def get_user_by_username(username: str) -> UserResponse:
    """
    通过用户名获取用户信息
    """
    try:
        user_data = await async_db_manager.get_user_by_username(username)
        
        if not user_data:
            raise HTTPException(status_code=404, detail="User not found")
        
        return UserResponse(**user_data)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting user by username {username}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get user: {str(e)}")


@router.post("/{user_id}/touch")
async def touch_user(user_id: str) -> Dict[str, Any]:
    """
    更新用户最后访问时间
    """
    try:
        success = await async_db_manager.update_user_last_seen(user_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="User not found")
        
        return {"message": "User last seen updated successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating user last seen {user_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update user: {str(e)}")


@router.get("/", response_model=List[UserResponse])
async def list_users(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
) -> List[UserResponse]:
    """
    获取用户列表
    """
    try:
        users = await async_db_manager.get_all_users(limit=limit, offset=offset)
        return [UserResponse(**user) for user in users]
        
    except Exception as e:
        logger.error(f"Error listing users: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to list users: {str(e)}")


@router.get("/stats/summary")
async def get_users_summary() -> Dict[str, Any]:
    """
    获取用户统计信息
    """
    try:
        total_users = await async_db_manager.get_users_count()
        
        return {
            "total_users": total_users,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting users summary: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get users summary: {str(e)}")


# 健康检查端点
@router.get("/health")
async def health_check() -> Dict[str, str]:
    """用户服务健康检查"""
    return {"status": "healthy", "service": "users"}