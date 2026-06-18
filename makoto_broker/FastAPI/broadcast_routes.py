"""
Broadcast Client Routes with JWT Authentication
客户端广播路由 - 使用 JWT 认证
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
from typing import List, Dict, Any, Optional, Literal
from datetime import datetime
import logging

from database_manager_async import async_db_manager
from auth_related.auth_middleware import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/client/broadcasts",
    tags=["client-broadcasts"]
)


# ===== Response Models =====

class ClientBroadcastResponse(BaseModel):
    """客户端广播响应"""
    broadcast_id: str
    title: str
    content: str
    priority: str
    created_at: str
    expires_at: Optional[str] = None
    delivery_status: str
    delivered_at: str
    read_at: Optional[str] = None
    metadata: Dict[str, Any]


class BroadcastListResponse(BaseModel):
    """广播列表响应"""
    broadcasts: List[ClientBroadcastResponse]
    total_count: int
    unread_count: int


# ===== API Endpoints =====

@router.get("", response_model=BroadcastListResponse)
async def get_my_broadcasts(
    current_user: Dict[str, Any] = Depends(get_current_user),
    status: Optional[Literal["delivered", "read"]] = Query(None, description="Filter by delivery status"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of broadcasts to return")
) -> BroadcastListResponse:
    """
    获取当前用户的广播
    Requires JWT authentication
    """
    try:
        user_id = current_user["user_id"]
        logger.info(f"User {user_id} fetching broadcasts (status={status})")

        # 获取用户的广播
        broadcasts = await async_db_manager.get_user_broadcasts(user_id, status)

        # 限制返回数量
        broadcasts = broadcasts[:limit]

        # 统计未读数量
        unread_count = sum(1 for b in broadcasts if b.get("delivery_status") != "read")

        # 格式化响应
        formatted_broadcasts = []
        for broadcast in broadcasts:
            formatted_broadcasts.append(ClientBroadcastResponse(
                broadcast_id=broadcast["broadcast_id"],
                title=broadcast["title"],
                content=broadcast["content"],
                priority=broadcast["priority"],
                created_at=broadcast["created_at"],
                expires_at=broadcast.get("expires_at"),
                delivery_status=broadcast["delivery_status"],
                delivered_at=broadcast["delivered_at"],
                read_at=broadcast.get("read_at"),
                metadata=broadcast.get("metadata", {})
            ))

        return BroadcastListResponse(
            broadcasts=formatted_broadcasts,
            total_count=len(formatted_broadcasts),
            unread_count=unread_count
        )

    except Exception as e:
        logger.error(f"Error fetching user broadcasts: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch broadcasts")


@router.get("/{broadcast_id}", response_model=ClientBroadcastResponse)
async def get_broadcast_detail(
    broadcast_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> ClientBroadcastResponse:
    """
    获取单个广播详情
    Requires JWT authentication
    """
    try:
        user_id = current_user["user_id"]
        logger.info(f"User {user_id} fetching broadcast {broadcast_id}")

        # 获取用户的所有广播
        broadcasts = await async_db_manager.get_user_broadcasts(user_id)

        # 查找指定的广播
        broadcast = next((b for b in broadcasts if b["broadcast_id"] == broadcast_id), None)

        if not broadcast:
            raise HTTPException(status_code=404, detail="Broadcast not found or not accessible")

        # 自动标记为已读
        await async_db_manager.mark_broadcast_read(broadcast_id, user_id)

        return ClientBroadcastResponse(
            broadcast_id=broadcast["broadcast_id"],
            title=broadcast["title"],
            content=broadcast["content"],
            priority=broadcast["priority"],
            created_at=broadcast["created_at"],
            expires_at=broadcast.get("expires_at"),
            delivery_status="read",  # 已标记为已读
            delivered_at=broadcast["delivered_at"],
            read_at=datetime.now().isoformat(),
            metadata=broadcast.get("metadata", {})
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching broadcast detail: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch broadcast")


@router.post("/{broadcast_id}/read")
async def mark_broadcast_read(
    broadcast_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> Dict[str, str]:
    """
    标记广播为已读
    Requires JWT authentication
    """
    try:
        user_id = current_user["user_id"]
        logger.info(f"User {user_id} marking broadcast {broadcast_id} as read")

        # 检查用户是否有权限访问该广播
        broadcasts = await async_db_manager.get_user_broadcasts(user_id)
        broadcast = next((b for b in broadcasts if b["broadcast_id"] == broadcast_id), None)

        if not broadcast:
            raise HTTPException(status_code=404, detail="Broadcast not found or not accessible")

        # 标记为已读
        success = await async_db_manager.mark_broadcast_read(broadcast_id, user_id)

        if success:
            logger.info(f"User {user_id} marked broadcast {broadcast_id} as read")
            return {"message": "Broadcast marked as read"}
        else:
            return {"message": "Broadcast was already marked as read"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error marking broadcast as read: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to mark broadcast as read")


@router.post("/mark-all-read")
async def mark_all_broadcasts_read(
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    标记所有未读广播为已读
    Requires JWT authentication
    """
    try:
        user_id = current_user["user_id"]
        logger.info(f"User {user_id} marking all broadcasts as read")

        # 获取所有未读广播
        broadcasts = await async_db_manager.get_user_broadcasts(user_id, status="delivered")

        marked_count = 0
        for broadcast in broadcasts:
            if broadcast.get("delivery_status") != "read":
                success = await async_db_manager.mark_broadcast_read(
                    broadcast["broadcast_id"],
                    user_id
                )
                if success:
                    marked_count += 1

        logger.info(f"User {user_id} marked {marked_count} broadcasts as read")
        return {
            "message": f"Marked {marked_count} broadcasts as read",
            "marked_count": marked_count
        }

    except Exception as e:
        logger.error(f"Error marking all broadcasts as read: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to mark broadcasts as read")


@router.get("/unread/count")
async def get_unread_count(
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> Dict[str, int]:
    """
    获取未读广播数量
    Requires JWT authentication
    """
    try:
        user_id = current_user["user_id"]

        # 获取所有广播
        broadcasts = await async_db_manager.get_user_broadcasts(user_id)

        # 统计未读数量
        unread_count = sum(1 for b in broadcasts if b.get("delivery_status") != "read")

        return {"unread_count": unread_count}

    except Exception as e:
        logger.error(f"Error getting unread count: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get unread count")