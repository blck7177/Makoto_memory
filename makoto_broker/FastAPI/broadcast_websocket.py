"""
Broadcast WebSocket Routes
广播WebSocket路由 - 实时推送广播给用户
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from typing import Dict, Any, Optional
import json
import logging
import asyncio
from datetime import datetime

from database_manager_async import async_db_manager
from auth_related.auth_middleware import verify_websocket_token
from websocket_manager import get_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["broadcast-websocket"])


# 存储广播WebSocket连接
broadcast_connections: Dict[str, WebSocket] = {}


@router.websocket("/broadcast/{user_id}")
async def websocket_broadcast_endpoint(
    websocket: WebSocket,
    user_id: str,
    token: str = Query(..., description="JWT token for authentication")
):
    """
    广播WebSocket连接端点
    用于实时推送广播给用户
    """
    try:
        # 验证JWT token
        user_info = await verify_websocket_token(token)
        if not user_info or user_info["user_id"] != user_id:
            await websocket.close(code=4001, reason="Authentication failed")
            return

        # 接受连接
        await websocket.accept()
        broadcast_connections[user_id] = websocket

        logger.info(f"User {user_id} connected to broadcast WebSocket")

        # 发送连接成功消息
        await websocket.send_json({
            "type": "connected",
            "message": "Connected to broadcast service",
            "user_id": user_id,
            "timestamp": datetime.now().isoformat()
        })

        # 发送未读广播数量
        unread_broadcasts = await async_db_manager.get_user_broadcasts(user_id, status="delivered")
        unread_count = len(unread_broadcasts)

        if unread_count > 0:
            await websocket.send_json({
                "type": "unread_count",
                "count": unread_count,
                "timestamp": datetime.now().isoformat()
            })

        # 主消息循环
        while True:
            try:
                # 接收客户端消息
                data = await websocket.receive_json()
                message_type = data.get("type", "")

                if message_type == "ping":
                    # 心跳响应
                    await websocket.send_json({
                        "type": "pong",
                        "timestamp": datetime.now().isoformat()
                    })

                elif message_type == "get_unread":
                    # 获取未读广播
                    broadcasts = await async_db_manager.get_user_broadcasts(user_id, status="delivered")
                    await websocket.send_json({
                        "type": "unread_broadcasts",
                        "broadcasts": broadcasts[:10],  # 限制数量
                        "total_count": len(broadcasts),
                        "timestamp": datetime.now().isoformat()
                    })

                elif message_type == "mark_read":
                    # 标记广播已读
                    broadcast_id = data.get("broadcast_id")
                    if broadcast_id:
                        success = await async_db_manager.mark_broadcast_read(broadcast_id, user_id)
                        await websocket.send_json({
                            "type": "mark_read_result",
                            "broadcast_id": broadcast_id,
                            "success": success,
                            "timestamp": datetime.now().isoformat()
                        })

            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "message": "Invalid JSON format",
                    "timestamp": datetime.now().isoformat()
                })
            except Exception as e:
                logger.error(f"Error in broadcast WebSocket for user {user_id}: {e}")
                await websocket.send_json({
                    "type": "error",
                    "message": str(e),
                    "timestamp": datetime.now().isoformat()
                })

    except WebSocketDisconnect:
        logger.info(f"User {user_id} disconnected from broadcast WebSocket")
    except Exception as e:
        logger.error(f"Error in broadcast WebSocket connection: {e}", exc_info=True)
    finally:
        # 清理连接
        if user_id in broadcast_connections:
            del broadcast_connections[user_id]
            logger.info(f"Cleaned up broadcast WebSocket connection for user {user_id}")


async def send_broadcast_to_user(user_id: str, broadcast: Dict[str, Any]) -> bool:
    """
    向特定用户发送广播

    Args:
        user_id: 用户ID
        broadcast: 广播内容

    Returns:
        是否发送成功
    """
    if user_id not in broadcast_connections:
        return False

    try:
        websocket = broadcast_connections[user_id]
        await websocket.send_json({
            "type": "new_broadcast",
            "broadcast": broadcast,
            "timestamp": datetime.now().isoformat()
        })
        logger.info(f"Sent broadcast {broadcast.get('broadcast_id')} to user {user_id}")
        return True
    except Exception as e:
        logger.error(f"Failed to send broadcast to user {user_id}: {e}")
        # 移除失效的连接
        if user_id in broadcast_connections:
            del broadcast_connections[user_id]
        return False


async def broadcast_to_all_users(broadcast: Dict[str, Any]) -> Dict[str, int]:
    """
    向所有在线用户广播

    Args:
        broadcast: 广播内容

    Returns:
        发送统计
    """
    sent_count = 0
    failed_count = 0

    for user_id in list(broadcast_connections.keys()):
        success = await send_broadcast_to_user(user_id, broadcast)
        if success:
            sent_count += 1
        else:
            failed_count += 1

    return {
        "sent_count": sent_count,
        "failed_count": failed_count
    }


# 扩展WebSocket管理器以支持广播
def extend_websocket_manager():
    """扩展现有的WebSocket管理器以支持广播功能"""
    manager = get_manager()

    async def send_broadcast_message(self, user_id: str, broadcast_data: Dict[str, Any]) -> bool:
        """通过WebSocket发送广播消息给用户"""
        # 首先尝试通过广播专用WebSocket发送
        if user_id in broadcast_connections:
            return await send_broadcast_to_user(user_id, broadcast_data)

        # 如果没有专用连接，尝试通过普通WebSocket发送
        if user_id in self.user_connections:
            try:
                websocket = self.user_connections[user_id]
                await websocket.send_json({
                    "type": "broadcast",
                    "data": broadcast_data,
                    "timestamp": datetime.now().isoformat()
                })
                return True
            except Exception as e:
                logger.error(f"Failed to send broadcast through regular WebSocket: {e}")
                return False

        return False

    # 将方法添加到管理器
    manager.send_broadcast_to_user = lambda user_id, data: asyncio.create_task(
        send_broadcast_message(manager, user_id, data)
    )

    logger.info("Extended WebSocket manager with broadcast support")


# 在模块加载时扩展管理器
try:
    extend_websocket_manager()
except Exception as e:
    logger.warning(f"Could not extend WebSocket manager: {e}")