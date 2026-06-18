"""
WebSocket Routes for Real-time Communication
WebSocket路由 - 处理客户端和Agent的实时连接
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException, Depends
from typing import Dict, Any, Optional, List
import json
import logging
import uuid
import asyncio
from datetime import datetime

from websocket_manager import get_manager
from database_manager_async import async_db_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["websocket"])


@router.websocket("/client/{user_id}")
async def websocket_client_endpoint(websocket: WebSocket, user_id: str):
    """
    客户端WebSocket连接端点
    """
    try:
        # 验证用户是否存在
        user_data = await async_db_manager.get_user_by_id(user_id)
        if not user_data:
            await websocket.close(code=4001, reason="User not found")
            return
        
        # 连接客户端
        manager = get_manager()
        await manager.connect_client(websocket, user_id)
        
        # 发送欢迎消息
        await websocket.send_json({
            "type": "connected",
            "user_id": user_id,
            "timestamp": datetime.now().isoformat()
        })
        
        # 主消息循环
        while True:
            try:
                # 接收消息
                data = await websocket.receive_json()
                
                # 处理不同类型的消息
                message_type = data.get("type", "message")
                
                if message_type == "ping":
                    # 心跳响应
                    await websocket.send_json({"type": "pong"})
                
                elif message_type == "message":
                    # 聊天消息
                    session_id = data.get("session_id")
                    
                    # 如果没有会话，创建新会话
                    logger.info(f"[CLIENT-MESSAGE] Checking session for user {user_id}")
                    logger.info(f"[CLIENT-MESSAGE] Current session_id from message: {session_id}")
                    logger.info(f"[CLIENT-MESSAGE] Stored session_id for user: {get_manager().user_sessions.get(user_id)}")
                    
                    if not session_id or get_manager().user_sessions.get(user_id) != session_id:
                        logger.info(f"[CLIENT-MESSAGE] Need to create new session (session_id={session_id}, stored={get_manager().user_sessions.get(user_id)})")
                        
                        # 找到最佳Agent
                        agent_id = await get_manager().find_best_agent_for_user(user_id)
                        if not agent_id:
                            logger.error(f"[CLIENT-MESSAGE] ❌ NO AGENT AVAILABLE - Sending error to client")
                            await websocket.send_json({
                                "type": "error",
                                "error": "No available agents"
                            })
                            continue
                        else:
                            logger.info(f"[CLIENT-MESSAGE] ✓ Found agent: {agent_id}")
                        
                        logger.info(f"Creating new session for user {user_id} with agent {agent_id}")
                        
                        # 创建新会话
                        session_id = f"{user_id}_{int(datetime.now().timestamp())}"
                        
                        # Extract username from message if available
                        username = data.get("username")
                        
                        # 现在创建会话
                        success = await get_manager().create_session(session_id, user_id, agent_id, username)
                        
                        if not success:
                            await websocket.send_json({
                                "type": "error",
                                "error": "Failed to create session"
                            })
                            continue
                        
                        # 在数据库中记录会话
                        await async_db_manager.create_agent_session(
                            session_id, user_id, agent_id,
                            metadata={"source": "websocket"}
                        )
                    
                    # 路由消息到Agent
                    data["session_id"] = session_id
                    # Preserve conversation_id from client
                    if "conversation_id" in data:
                        logger.info(f"Routing message to agent for session {session_id}, conversation_id: {data['conversation_id']}")
                    else:
                        logger.info(f"Routing message to agent for session {session_id}")
                    success = await get_manager().route_to_agent(session_id, data)
                    
                    if not success:
                        logger.error(f"Failed to route message to agent for session {session_id}")
                        await websocket.send_json({
                            "type": "error",
                            "error": "Failed to route message to agent"
                        })
                
                elif message_type == "end_session":
                    # 结束会话
                    session_id = data.get("session_id")
                    if session_id:
                        await get_manager().end_session(session_id)
                        await async_db_manager.end_agent_session(session_id)
                
            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "error": "Invalid JSON"
                })
            except Exception as e:
                logger.error(f"Error handling client message: {e}")
                await websocket.send_json({
                    "type": "error",
                    "error": str(e)
                })
    
    except Exception as e:
        logger.error(f"WebSocket error for client {user_id}: {e}")
    
    finally:
        # 断开连接
        await get_manager().disconnect_client(user_id)


# Agent WebSocket endpoint
@router.websocket("/agent/{agent_id}")
async def websocket_agent_endpoint(websocket: WebSocket, agent_id: str):
    """
    Agent WebSocket connection endpoint
    Agents connect here after registration confirmation
    """
    try:
        # Verify agent is registered
        agent_data = await async_db_manager.get_agent_registration(agent_id)
        if not agent_data:
            await websocket.close(code=4001, reason="Agent not registered")
            return
        
        if not agent_data.get('confirmed'):
            await websocket.close(code=4002, reason="Agent registration not confirmed")
            return
        
        # Accept connection
        await websocket.accept()
        logger.info(f"Agent {agent_id} connected via WebSocket")
        
        # Store agent WebSocket connection
        manager = get_manager()
        await manager.connect_agent(websocket, agent_id)
        
        # Send connection confirmation
        await websocket.send_json({
            "type": "connected",
            "agent_id": agent_id,
            "timestamp": datetime.now().isoformat()
        })
        
        # Main message loop
        while True:
            try:
                # Receive message
                data = await websocket.receive_json()
                
                # Log debug messages
                if data.get("type") == "debug":
                    logger.info(f"[AGENT-DEBUG] {agent_id}: {data.get('message')} (count: {data.get('count', 'N/A')})")
                
                # Handle different message types
                message_type = data.get("type", "unknown")
                
                if message_type == "heartbeat":
                    # Heartbeat response
                    await websocket.send_json({"type": "heartbeat_ack"})
                
                elif message_type == "agent_connected":
                    # Agent identification
                    logger.info(f"Agent {agent_id} identified: version={data.get('version')}")
                
                elif message_type == "session_acknowledged":
                    # Session acknowledgment
                    session_id = data.get("session_id")
                    logger.info(f"Agent {agent_id} acknowledged session {session_id}")
                
                elif message_type == "chat_response" or message_type == "token" or message_type == "response":
                    # Route response to client
                    session_id = data.get("session_id")
                    if session_id:
                        await get_manager().route_to_client(session_id, data)
                
                elif message_type == "tool_progress":
                    # Route tool progress to client
                    session_id = data.get("session_id")
                    if session_id:
                        await get_manager().route_to_client(session_id, data)
                
                elif message_type == "turn_done":
                    # Route turn done to client
                    session_id = data.get("session_id")
                    if session_id:
                        await get_manager().route_to_client(session_id, data)
                
                elif message_type == "dialog_chain_update":
                    # Route dialog chain update to client
                    session_id = data.get("session_id")
                    if session_id:
                        logger.info(f"Routing dialog_chain_update to client for session {session_id}: {data.get('content')}")
                        await get_manager().route_to_client(session_id, data)
                
                elif message_type == "end" or message_type == "session_end":
                    # Route session end to client
                    session_id = data.get("session_id")
                    if session_id:
                        await get_manager().route_to_client(session_id, data)
                
                else:
                    logger.debug(f"Unhandled message from agent {agent_id}: {message_type}")
                
            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "error": "Invalid JSON"
                })
            except Exception as e:
                logger.error(f"Error handling agent message: {e}")
                await websocket.send_json({
                    "type": "error", 
                    "error": str(e)
                })
    
    except Exception as e:
        logger.error(f"WebSocket error for agent {agent_id}: {e}")
    
    finally:
        # Disconnect agent
        await get_manager().disconnect_agent(agent_id)


@router.get("/stats")
async def get_websocket_stats() -> Dict[str, Any]:
    """
    获取WebSocket连接统计信息
    """
    manager = get_manager()
    manager.debug_agent_connections()
    return manager.get_connection_stats()


@router.get("/debug")
async def debug_connections() -> Dict[str, Any]:
    """
    Debug endpoint to check connection state
    """
    manager = get_manager()
    logger.info(f"[DEBUG-ENDPOINT] Manager instance: {id(manager)}")
    logger.info(f"[DEBUG-ENDPOINT] Agent connections: {list(manager.agent_connections.keys())}")
    manager.debug_agent_connections()
    
    return {
        "manager_id": id(manager),
        "agent_connections": list(manager.agent_connections.keys()),
        "client_connections": list(manager.client_connections.keys()),
        "active_sessions": list(manager.active_sessions.keys()),
        "stats": manager.get_connection_stats()
    }


@router.post("/sessions/{session_id}/end")
async def end_session_http(session_id: str) -> Dict[str, Any]:
    """
    通过HTTP结束会话（备用接口）
    """
    await get_manager().end_session(session_id)
    await async_db_manager.end_agent_session(session_id)
    
    return {"message": "Session ended successfully", "session_id": session_id}