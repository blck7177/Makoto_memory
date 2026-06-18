"""
Invite Code Management Routes
邀请码管理相关的API路由（管理员功能）
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
import logging

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager
from .auth_manager import AuthManager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin/invites", tags=["invite-codes"])


# ===== Request/Response Models =====

class GenerateInvitesRequest(BaseModel):
    """生成邀请码请求"""
    count: int = Field(default=5, ge=1, le=100)
    metadata: Optional[dict] = None  # 可选的元数据


class InviteCodeResponse(BaseModel):
    """邀请码响应"""
    code: str
    created_at: str
    created_by: str
    used_at: Optional[str] = None
    used_by_user_id: Optional[str] = None
    used_by_username: Optional[str] = None
    is_active: bool
    metadata: dict = {}


class BulkGenerateResponse(BaseModel):
    """批量生成响应"""
    generated_count: int
    codes: List[str]


# ===== API Endpoints =====

@router.post("/generate", response_model=BulkGenerateResponse)
async def generate_invite_codes(request: GenerateInvitesRequest):
    """
    生成多个邀请码
    TODO: 添加管理员认证
    """
    try:
        generated_codes = []
        
        for _ in range(request.count):
            # 生成唯一的邀请码
            max_attempts = 10
            for attempt in range(max_attempts):
                code = AuthManager.generate_invite_code()
                
                # 检查是否已存在
                if not await async_db_manager.check_invite_code_exists(code):
                    # 保存到数据库
                    success = await async_db_manager.create_invite_code(
                        code=code,
                        created_by="admin",  # TODO: 从认证中获取实际管理员
                        metadata=request.metadata or {}
                    )
                    
                    if success:
                        generated_codes.append(code)
                        break
                
                if attempt == max_attempts - 1:
                    logger.warning(f"Failed to generate unique code after {max_attempts} attempts")
        
        return BulkGenerateResponse(
            generated_count=len(generated_codes),
            codes=generated_codes
        )
        
    except Exception as e:
        logger.error(f"Error generating invite codes: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate invite codes")


@router.get("", response_model=List[InviteCodeResponse])  # 不带斜杠，匹配 /admin/invites
async def list_invite_codes(
    only_active: bool = Query(False, description="Only show active codes"),
    only_unused: bool = Query(False, description="Only show unused codes"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
):
    """
    列出所有邀请码及其状态
    TODO: 添加管理员认证
    """
    try:
        codes = await async_db_manager.list_invite_codes(
            only_active=only_active,
            only_unused=only_unused,
            limit=limit,
            offset=offset
        )
        
        result = []
        for code in codes:
            # 处理 metadata - 可能是字符串或字典
            metadata = code.get('metadata', {})
            if isinstance(metadata, str):
                try:
                    import json
                    metadata = json.loads(metadata)
                except:
                    metadata = {}
            elif metadata is None:
                metadata = {}
                
            result.append(InviteCodeResponse(
                code=code['code'],
                created_at=code['created_at'].isoformat(),
                created_by=code['created_by'],
                used_at=code['used_at'].isoformat() if code['used_at'] else None,
                used_by_user_id=str(code['used_by_user_id']) if code['used_by_user_id'] else None,
                used_by_username=code.get('used_by_username'),
                is_active=code['is_active'],
                metadata=metadata
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"Error listing invite codes: {e}")
        raise HTTPException(status_code=500, detail="Failed to list invite codes")


@router.get("/{code}", response_model=InviteCodeResponse)
async def get_invite_code(code: str):
    """
    获取特定邀请码的详细信息
    TODO: 添加管理员认证
    """
    try:
        code = code.strip().upper()
        code_data = await async_db_manager.get_invite_code(code)
        
        if not code_data:
            raise HTTPException(status_code=404, detail="Invite code not found")
        
        # 处理 metadata - 可能是字符串或字典
        metadata = code_data.get('metadata', {})
        if isinstance(metadata, str):
            try:
                import json
                metadata = json.loads(metadata)
            except:
                metadata = {}
        elif metadata is None:
            metadata = {}
        
        return InviteCodeResponse(
            code=code_data['code'],
            created_at=code_data['created_at'].isoformat(),
            created_by=code_data['created_by'],
            used_at=code_data['used_at'].isoformat() if code_data['used_at'] else None,
            used_by_user_id=str(code_data['used_by_user_id']) if code_data['used_by_user_id'] else None,
            used_by_username=code_data.get('used_by_username'),
            is_active=code_data['is_active'],
            metadata=metadata
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting invite code {code}: {e}")
        raise HTTPException(status_code=500, detail="Failed to get invite code")


@router.delete("/{code}")
async def deactivate_invite_code(code: str):
    """
    停用特定的邀请码
    TODO: 添加管理员认证
    """
    try:
        code = code.strip().upper()
        
        # 检查邀请码是否存在
        code_data = await async_db_manager.get_invite_code(code)
        if not code_data:
            raise HTTPException(status_code=404, detail="Invite code not found")
        
        if code_data['used_at']:
            raise HTTPException(status_code=400, detail="Cannot deactivate used invite code")
        
        # 停用邀请码
        success = await async_db_manager.deactivate_invite_code(code)
        
        if success:
            return {"message": f"Invite code {code} deactivated successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to deactivate invite code")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deactivating invite code {code}: {e}")
        raise HTTPException(status_code=500, detail="Failed to deactivate invite code")


@router.post("/{code}/activate")
async def activate_invite_code(code: str):
    """
    重新激活邀请码
    TODO: 添加管理员认证
    """
    try:
        code = code.strip().upper()
        
        # 检查邀请码是否存在
        code_data = await async_db_manager.get_invite_code(code)
        if not code_data:
            raise HTTPException(status_code=404, detail="Invite code not found")
        
        if code_data['used_at']:
            raise HTTPException(status_code=400, detail="Cannot activate used invite code")
        
        # 激活邀请码
        success = await async_db_manager.activate_invite_code(code)
        
        if success:
            return {"message": f"Invite code {code} activated successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to activate invite code")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error activating invite code {code}: {e}")
        raise HTTPException(status_code=500, detail="Failed to activate invite code")


@router.get("/stats/summary")
async def get_invite_stats():
    """
    获取邀请码统计信息
    TODO: 添加管理员认证
    """
    try:
        stats = await async_db_manager.get_invite_code_stats()
        
        return {
            "total_codes": stats['total'],
            "active_codes": stats['active'],
            "used_codes": stats['used'],
            "deactivated_codes": stats['deactivated'],
            "usage_rate": f"{(stats['used'] / stats['total'] * 100):.1f}%" if stats['total'] > 0 else "0%",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting invite stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to get invite statistics")