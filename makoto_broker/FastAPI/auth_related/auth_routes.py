"""
Authentication Routes
认证相关的API路由
"""

from fastapi import APIRouter, HTTPException, Request, Depends
from pydantic import BaseModel, Field, validator
from typing import Literal, Optional, Dict, Any
from datetime import datetime
import logging

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager
from .auth_manager import AuthManager
from .jwt_auth import (
    create_access_token,
    create_refresh_token,
    verify_token,
    verify_password,
    hash_password,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    REFRESH_TOKEN_EXPIRE_DAYS
)
from .auth_middleware import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["authentication"])


# ===== Request/Response Models =====

class CheckUserRequest(BaseModel):
    """检查用户请求"""
    identifier: str = Field(..., min_length=1, max_length=255)
    
    @validator('identifier')
    def validate_identifier(cls, v):
        v = v.strip()
        if not v:
            raise ValueError('Identifier cannot be empty')
        return v


class CheckUserResponse(BaseModel):
    """检查用户响应"""
    status: Literal["registered", "unrecognized"]
    identifier_type: Literal["username", "email"]
    display_name: Optional[str] = None  # 遮蔽后的标识符


class LoginRequest(BaseModel):
    """登录请求"""
    identifier: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=1)
    remember_me: bool = False


class RegisterRequest(BaseModel):
    """注册请求"""
    identifier: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    password_confirm: str = Field(..., min_length=8, max_length=128)
    invite_code: str = Field(..., min_length=14, max_length=14)
    privacy_consent: bool = Field(default=False)
    
    @validator('invite_code')
    def validate_invite_code(cls, v):
        v = v.strip().upper()
        if not AuthManager.validate_invite_code_format(v):
            raise ValueError('Invalid invite code format. Expected: MKTO-XXXX-XXXX')
        return v
    
    @validator('password_confirm')
    def passwords_match(cls, v, values):
        if 'password' in values and v != values['password']:
            raise ValueError('Passwords do not match')
        return v


class AuthResponse(BaseModel):
    """JWT 认证成功响应"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user_id: str
    username: str
    email: Optional[str] = None
    is_new_user: bool = False


class RefreshTokenRequest(BaseModel):
    """刷新令牌请求"""
    refresh_token: str


# ===== API Endpoints =====

@router.post("/check-user", response_model=CheckUserResponse)
async def check_user(request: CheckUserRequest):
    """
    检查用户是否存在 - 无需认证
    这是登录流程的第一步
    """
    try:
        identifier = request.identifier.strip()
        
        # 验证标识符格式
        id_type, is_valid = AuthManager.is_valid_identifier(identifier)
        if not is_valid:
            # 即使格式无效，也返回unrecognized，不暴露具体错误
            return CheckUserResponse(
                status="unrecognized",
                identifier_type=id_type or "username",
                display_name=None
            )
        
        # 检查用户是否存在
        user_exists = await async_db_manager.check_user_exists(identifier)
        
        if user_exists:
            # 用户存在，返回遮蔽后的标识符
            display_name = AuthManager.mask_identifier(identifier, id_type)
            return CheckUserResponse(
                status="registered",
                identifier_type=id_type,
                display_name=display_name
            )
        else:
            # 用户不存在
            return CheckUserResponse(
                status="unrecognized",
                identifier_type=id_type,
                display_name=None
            )
            
    except Exception as e:
        logger.error(f"Error checking user {request.identifier}: {e}")
        # 出错时返回unrecognized，不暴露内部错误
        return CheckUserResponse(
            status="unrecognized",
            identifier_type="username",
            display_name=None
        )


@router.post("/login", response_model=AuthResponse)
async def login(request: LoginRequest, req: Request):
    """
    登录已存在的用户
    """
    try:
        identifier = request.identifier.strip()
        
        # 获取用户信息
        user_data = await async_db_manager.get_user_for_login(identifier)
        
        if not user_data:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        
        # 检查账户是否被锁定
        if user_data.get('locked_until'):
            locked_until = user_data['locked_until']
            if isinstance(locked_until, datetime) and locked_until > datetime.utcnow():
                raise HTTPException(
                    status_code=423,  # Locked
                    detail=f"Account locked until {locked_until.isoformat()}"
                )
        
        # 验证密码
        password_hash = user_data.get('password_hash')
        if not password_hash:
            # 旧用户可能没有密码，需要引导设置密码
            raise HTTPException(
                status_code=400,
                detail="Password not set. Please reset your password."
            )
        
        if not verify_password(request.password, password_hash):
            # 密码错误，增加失败次数
            await async_db_manager.increment_failed_login_attempts(user_data['id'])
            raise HTTPException(status_code=401, detail="Invalid credentials")
        
        # 重置失败登录次数
        await async_db_manager.reset_failed_login_attempts(user_data['id'])
        
        # 生成 JWT tokens
        user_payload = {
            "user_id": str(user_data['id']),
            "username": user_data['username'],
            "email": user_data.get('email')
        }
        
        access_token = create_access_token(user_payload)
        refresh_token = create_refresh_token({"user_id": str(user_data['id'])})
        
        # 更新最后登录时间
        await async_db_manager.update_user_last_seen(user_data['id'])
        
        # 记录登录日志
        client_ip = req.client.host if req.client else "unknown"
        user_agent = req.headers.get("User-Agent", "unknown")
        logger.info(f"User {user_data['username']} logged in from {client_ip}")
        
        return AuthResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # convert to seconds
            user_id=str(user_data['id']),
            username=user_data['username'],
            email=user_data.get('email'),
            is_new_user=False
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error for {request.identifier}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/register", response_model=AuthResponse)
async def register(request: RegisterRequest, req: Request):
    """
    注册新用户（需要邀请码）
    """
    try:
        identifier = request.identifier.strip()
        
        # 验证标识符格式
        id_type, is_valid = AuthManager.is_valid_identifier(identifier)
        if not is_valid:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {id_type}: {identifier}"
            )
        
        # 检查用户是否已存在
        if await async_db_manager.check_user_exists(identifier):
            raise HTTPException(
                status_code=409,  # Conflict
                detail="User already exists"
            )
        
        # 验证密码强度
        is_strong, error_msg = AuthManager.validate_password_strength(request.password)
        if not is_strong:
            raise HTTPException(status_code=400, detail=error_msg)
        
        # 验证隐私政策同意
        if not request.privacy_consent:
            raise HTTPException(
                status_code=400,
                detail="Privacy policy consent is required"
            )
        
        # 验证邀请码
        invite_valid = await async_db_manager.validate_invite_code(request.invite_code)
        if not invite_valid:
            raise HTTPException(
                status_code=400,
                detail="Invalid or expired invite code"
            )
        
        # 哈希密码
        password_hash = hash_password(request.password)
        
        # 创建用户（原子操作：创建用户 + 标记邀请码已使用）
        user_data = await async_db_manager.create_user_with_password(
            identifier=identifier,
            identifier_type=id_type,
            password_hash=password_hash,
            invite_code=request.invite_code,
            privacy_consent=request.privacy_consent
        )
        
        if not user_data:
            raise HTTPException(
                status_code=500,
                detail="Failed to create user"
            )
        
        # 生成 JWT tokens
        user_payload = {
            "user_id": str(user_data['id']),
            "username": user_data['username'],
            "email": user_data.get('email')
        }
        
        access_token = create_access_token(user_payload)
        refresh_token = create_refresh_token({"user_id": str(user_data['id'])})
        
        # 记录注册日志
        client_ip = req.client.host if req.client else "unknown"
        user_agent = req.headers.get("User-Agent", "unknown")
        logger.info(f"New user {user_data['username']} registered from {client_ip}")
        
        return AuthResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # convert to seconds
            user_id=str(user_data['id']),
            username=user_data['username'],
            email=user_data.get('email'),
            is_new_user=True
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration error for {request.identifier}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/logout")
async def logout(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    登出用户（JWT 是无状态的，客户端删除 token 即可）
    """
    # JWT 是无状态的，服务端不需要做什么
    # 客户端应该删除存储的 token
    logger.info(f"User {current_user['username']} logged out")
    return {"message": "Logged out successfully"}


@router.post("/refresh")
async def refresh_token(request: RefreshTokenRequest):
    """
    刷新访问令牌
    """
    try:
        # 验证 refresh token
        payload = verify_token(request.refresh_token, expected_type="refresh")
        if not payload:
            raise HTTPException(status_code=401, detail="Invalid refresh token")
        
        # 获取用户信息
        user_id = payload.get("user_id")
        user_data = await async_db_manager.get_user_by_id(user_id)
        
        if not user_data:
            raise HTTPException(status_code=401, detail="User not found")
        
        # 生成新的 access token
        user_payload = {
            "user_id": str(user_data['id']),
            "username": user_data['username'],
            "email": user_data.get('email')
        }
        
        new_access_token = create_access_token(user_payload)
        
        logger.info(f"Token refreshed for user {user_data['username']}")
        
        return {
            "access_token": new_access_token,
            "token_type": "bearer",
            "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token refresh error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/validate")
async def validate_token(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    验证当前 JWT token 是否有效
    """
    return {
        "valid": True,
        "user_id": current_user["user_id"],
        "username": current_user["username"],
        "email": current_user.get("email")
    }