"""
Broadcast Admin Routes with HMAC Authentication
管理员广播路由 - 使用 HMAC 认证
"""

from fastapi import APIRouter, HTTPException, Request, Query, Body
from pydantic import BaseModel, Field, validator
from typing import List, Dict, Any, Optional, Literal
from datetime import datetime, timedelta
import logging
import uuid

from database_manager_async import async_db_manager
from websocket_manager import get_manager

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/admin/broadcasts",
    tags=["admin-broadcasts"]
)


# ===== Request/Response Models =====

class BroadcastCreate(BaseModel):
    """创建广播请求"""
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1, max_length=5000)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    target_audience: Literal["all", "agents", "users", "containers"] = "all"
    target_ids: Optional[List[str]] = Field(default_factory=list)
    scheduled_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)

    @validator('expires_at')
    def validate_expires_at(cls, v, values):
        if v and 'scheduled_at' in values and values['scheduled_at']:
            if v <= values['scheduled_at']:
                raise ValueError('Expiry time must be after scheduled time')
        elif v and v <= datetime.now():
            raise ValueError('Expiry time must be in the future')
        return v


class BroadcastUpdate(BaseModel):
    """更新广播请求"""
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    content: Optional[str] = Field(None, min_length=1, max_length=5000)
    priority: Optional[Literal["low", "normal", "high", "urgent"]] = None
    status: Optional[Literal["draft", "active", "expired", "cancelled"]] = None
    target_audience: Optional[Literal["all", "agents", "users", "containers"]] = None
    target_ids: Optional[List[str]] = None
    scheduled_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None


class BroadcastResponse(BaseModel):
    """广播响应"""
    broadcast_id: str
    title: str
    content: str
    priority: str
    status: str
    target_audience: str
    target_ids: List[str]
    created_by: str
    created_at: str
    scheduled_at: Optional[str] = None
    expires_at: Optional[str] = None
    delivered_count: int
    read_count: int
    metadata: Dict[str, Any]


class BroadcastSendRequest(BaseModel):
    """发送广播请求"""
    immediate: bool = True  # 是否立即发送
    test_mode: bool = False  # 测试模式，只发送给前10个用户


# ===== API Endpoints =====

@router.post("", response_model=BroadcastResponse)
async def create_broadcast(
    request: Request,
    broadcast_data: BroadcastCreate
) -> BroadcastResponse:
    """
    创建新广播
    Protected by HMAC middleware
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} creating new broadcast: {broadcast_data.title}")

        # 生成广播ID
        broadcast_id = f"bcast_{uuid.uuid4().hex[:12]}"

        # 准备数据
        data = {
            "broadcast_id": broadcast_id,
            "title": broadcast_data.title,
            "content": broadcast_data.content,
            "priority": broadcast_data.priority,
            "status": "draft",  # 默认创建为草稿
            "target_audience": broadcast_data.target_audience,
            "target_ids": broadcast_data.target_ids,
            "created_by": admin_user,
            "scheduled_at": broadcast_data.scheduled_at,
            "expires_at": broadcast_data.expires_at,
            "metadata": broadcast_data.metadata
        }

        # 保存到数据库
        result = await async_db_manager.create_broadcast(data)

        logger.info(f"Admin {admin_user} created broadcast {broadcast_id}")
        return BroadcastResponse(**result)

    except Exception as e:
        logger.error(f"Error creating broadcast: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to create broadcast: {str(e)}")


@router.get("", response_model=List[BroadcastResponse])
async def get_broadcasts(
    request: Request,
    status: Optional[str] = Query(None, description="Filter by status"),
    target_audience: Optional[str] = Query(None, description="Filter by target audience"),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of broadcasts to return")
) -> List[BroadcastResponse]:
    """
    获取广播列表
    Protected by HMAC middleware
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching broadcasts (status={status}, audience={target_audience})")

        broadcasts = await async_db_manager.get_broadcasts(
            status=status,
            target_audience=target_audience,
            limit=limit
        )

        return [BroadcastResponse(**b) for b in broadcasts]

    except Exception as e:
        logger.error(f"Error fetching broadcasts: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch broadcasts")


@router.get("/{broadcast_id}", response_model=BroadcastResponse)
async def get_broadcast(
    request: Request,
    broadcast_id: str
) -> BroadcastResponse:
    """
    获取单个广播详情
    Protected by HMAC middleware
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching broadcast {broadcast_id}")

        broadcast = await async_db_manager.get_broadcast(broadcast_id)
        if not broadcast:
            raise HTTPException(status_code=404, detail="Broadcast not found")

        return BroadcastResponse(**broadcast)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching broadcast: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch broadcast")


@router.put("/{broadcast_id}", response_model=BroadcastResponse)
async def update_broadcast(
    request: Request,
    broadcast_id: str,
    update_data: BroadcastUpdate
) -> BroadcastResponse:
    """
    更新广播
    Protected by HMAC middleware
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} updating broadcast {broadcast_id}")

        # 检查广播是否存在
        existing = await async_db_manager.get_broadcast(broadcast_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Broadcast not found")

        # 准备更新数据
        update_dict = update_data.dict(exclude_unset=True)

        # 更新广播
        result = await async_db_manager.update_broadcast(broadcast_id, update_dict)
        if not result:
            raise HTTPException(status_code=404, detail="Broadcast not found")

        logger.info(f"Admin {admin_user} updated broadcast {broadcast_id}")
        return BroadcastResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating broadcast: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to update broadcast")


@router.delete("/{broadcast_id}")
async def delete_broadcast(
    request: Request,
    broadcast_id: str
) -> Dict[str, str]:
    """
    删除广播
    Protected by HMAC middleware
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} deleting broadcast {broadcast_id}")

        # 检查广播是否存在
        existing = await async_db_manager.get_broadcast(broadcast_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Broadcast not found")

        # 不允许删除已发送的广播
        if existing["status"] == "active":
            raise HTTPException(status_code=400, detail="Cannot delete active broadcast")

        # 删除广播
        deleted = await async_db_manager.delete_broadcast(broadcast_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Broadcast not found")

        logger.info(f"Admin {admin_user} deleted broadcast {broadcast_id}")
        return {"message": f"Broadcast {broadcast_id} deleted successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting broadcast: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to delete broadcast")


@router.post("/{broadcast_id}/send")
async def send_broadcast(
    request: Request,
    broadcast_id: str,
    send_request: BroadcastSendRequest = Body(default=BroadcastSendRequest())
) -> Dict[str, Any]:
    """
    发送广播
    Protected by HMAC middleware
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} sending broadcast {broadcast_id}")

        # 获取广播
        broadcast = await async_db_manager.get_broadcast(broadcast_id)
        if not broadcast:
            raise HTTPException(status_code=404, detail="Broadcast not found")

        # 检查状态
        if broadcast["status"] not in ["draft", "active"]:
            raise HTTPException(status_code=400, detail=f"Cannot send broadcast in {broadcast['status']} status")

        # 更新广播状态为active
        if broadcast["status"] == "draft":
            await async_db_manager.update_broadcast(broadcast_id, {"status": "active"})

        # 获取目标接收者
        recipients = await _get_broadcast_recipients(broadcast, send_request.test_mode)

        # 记录投递
        delivered_count = 0
        failed_count = 0

        ws_manager = get_manager()

        for recipient in recipients:
            try:
                # 创建投递记录
                delivery_id = f"{broadcast_id}_{recipient['id']}"
                delivery_data = {
                    "delivery_id": delivery_id,
                    "broadcast_id": broadcast_id,
                    "recipient_id": recipient["id"],
                    "recipient_type": recipient["type"],
                    "status": "delivered"
                }

                await async_db_manager.record_broadcast_delivery(delivery_data)

                # 如果是用户且在线，通过WebSocket推送
                if recipient["type"] == "user" and ws_manager.is_user_connected(recipient["id"]):
                    await ws_manager.send_broadcast_to_user(recipient["id"], {
                        "type": "broadcast",
                        "broadcast": broadcast
                    })

                delivered_count += 1

            except Exception as e:
                logger.error(f"Failed to deliver broadcast to {recipient['id']}: {e}")
                failed_count += 1

        result = {
            "broadcast_id": broadcast_id,
            "status": "sent",
            "delivered_count": delivered_count,
            "failed_count": failed_count,
            "test_mode": send_request.test_mode
        }

        logger.info(f"Admin {admin_user} sent broadcast {broadcast_id}: {delivered_count} delivered, {failed_count} failed")
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending broadcast: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to send broadcast")


@router.get("/{broadcast_id}/stats")
async def get_broadcast_stats(
    request: Request,
    broadcast_id: str
) -> Dict[str, Any]:
    """
    获取广播统计信息
    Protected by HMAC middleware
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching stats for broadcast {broadcast_id}")

        stats = await async_db_manager.get_broadcast_stats(broadcast_id)
        if not stats:
            raise HTTPException(status_code=404, detail="Broadcast not found")

        return stats

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching broadcast stats: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to fetch broadcast stats")


# ===== Helper Functions =====

async def _get_broadcast_recipients(broadcast: Dict[str, Any], test_mode: bool = False) -> List[Dict[str, Any]]:
    """
    根据广播配置获取接收者列表
    """
    recipients = []

    if broadcast["target_ids"]:
        # 特定目标
        for target_id in broadcast["target_ids"]:
            recipients.append({
                "id": target_id,
                "type": broadcast["target_audience"].rstrip("s")  # users -> user
            })
    else:
        # 根据目标受众获取
        if broadcast["target_audience"] == "all":
            # 获取所有用户
            users = await async_db_manager.get_all_users(limit=10 if test_mode else 10000)
            for user in users:
                recipients.append({
                    "id": user["id"],
                    "type": "user"
                })

        elif broadcast["target_audience"] == "users":
            # 获取所有用户
            users = await async_db_manager.get_all_users(limit=10 if test_mode else 10000)
            for user in users:
                recipients.append({
                    "id": user["id"],
                    "type": "user"
                })

        elif broadcast["target_audience"] == "agents":
            # 获取所有agents
            agents = await async_db_manager.get_all_registered_agents()
            for agent in agents:
                recipients.append({
                    "id": agent["agent_id"],
                    "type": "agent"
                })
                if test_mode and len(recipients) >= 10:
                    break

        elif broadcast["target_audience"] == "containers":
            # 获取所有containers
            containers = await async_db_manager.get_all_registered_containers()
            for container in containers:
                recipients.append({
                    "id": container["container_id"],
                    "type": "container"
                })
                if test_mode and len(recipients) >= 10:
                    break

    return recipients