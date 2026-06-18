"""
WebSocket Routes for Real-time Communication with Redis
WebSocket路由 - 处理客户端和Agent的实时连接（Redis版本）
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException, Depends, Query
from typing import Dict, Any, Optional, List
import json
import logging
import uuid
import asyncio
from datetime import datetime
from urllib.parse import parse_qs, urlparse

from redis_connection_manager import get_redis_manager, RedisConnectionManager
from database_manager_async import async_db_manager
from auth_related.auth_middleware import verify_websocket_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["websocket"])


@router.websocket("/client/{user_id}")
async def websocket_client_endpoint(websocket: WebSocket, user_id: str):
    """
    客户端WebSocket连接端点
    需要通过查询参数传递 JWT token
    示例: ws://localhost:8080/ws/client/123?token=eyJhbGc...
    """
    manager = get_redis_manager()
    
    try:
        # 从查询参数获取 token
        query_params = parse_qs(urlparse(str(websocket.url)).query)
        token = query_params.get('token', [None])[0]
        
        if not token:
            logger.warning(f"WebSocket connection attempted without token for user {user_id}")
            await websocket.close(code=4001, reason="Authentication required")
            return
        
        # 验证 token
        user_info = await verify_websocket_token(token)
        if not user_info:
            logger.warning(f"WebSocket connection with invalid token for user {user_id}")
            await websocket.close(code=4001, reason="Invalid or expired token")
            return
        
        # 验证 token 中的用户与请求的用户匹配
        if str(user_info["user_id"]) != str(user_id):
            logger.warning(f"Token user {user_info['user_id']} doesn't match requested user {user_id}")
            await websocket.close(code=4003, reason="Forbidden - user mismatch")
            return
        
        # 验证用户是否存在
        user_data = await async_db_manager.get_user_by_id(user_id)
        if not user_data:
            await websocket.close(code=4001, reason="User not found")
            return
        
        # 连接客户端
        await manager.connect_client(websocket, user_id)
        
        # 发送欢迎消息（包含认证信息）
        await websocket.send_json({
            "type": "connected",
            "user_id": user_id,
            "username": user_info.get("username"),
            "authenticated": True,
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
                    
                    # Refresh client TTL in Redis
                    try:
                        refreshed = await manager.refresh_client_ttl(user_id)
                        if refreshed:
                            logger.debug(f"[CLIENT-PING] Refreshed TTL for client {user_id}")
                    except Exception as e:
                        logger.warning(f"[CLIENT-PING] Failed to refresh TTL for client {user_id}: {e}")
                
                elif message_type == "message":
                    # 聊天消息
                    print(f"\n{'='*80}")
                    print(f"[DEBUG-BROKER] Step 1: Received message from client")
                    print(f"  - User ID: {user_id}")
                    print(f"  - Message type: {message_type}")
                    print(f"  - Full data: {data}")
                    print(f"{'='*80}\n")
                    
                    # 找到最佳Agent（每次都查找，支持负载均衡）
                    print(f"[DEBUG-BROKER] Step 2: Finding best agent for user {user_id}")
                    agent_id = await manager.find_best_agent_for_user(user_id)
                    if not agent_id:
                        logger.error(f"[CLIENT-MESSAGE] ❌ NO AGENT AVAILABLE - Sending error to client")
                        print(f"[DEBUG-BROKER] ERROR: No agent available!")
                        await websocket.send_json({
                            "type": "error",
                            "error": "No available agents"
                        })
                        continue
                    else:
                        logger.info(f"[CLIENT-MESSAGE] ✓ Found agent: {agent_id}")
                        print(f"[DEBUG-BROKER] Step 3: Found agent: {agent_id}")
                    
                    # 直接路由消息到Agent（无需session）
                    data["user_id"] = user_id  # 确保user_id在消息中
                    logger.info(f"Routing message to agent {agent_id} for user {user_id}")
                    print(f"[DEBUG-BROKER] Step 4: Routing message to agent")
                    print(f"  - Agent ID: {agent_id}")
                    print(f"  - User ID: {user_id}")
                    print(f"  - Message data: {data}")
                    
                    # 使用新的直接路由方法
                    success = await manager.route_to_agent_direct(user_id, agent_id, data)
                    print(f"  - Routing result: {success}")
                    
                    if not success:
                        logger.error(f"Failed to route message to agent {agent_id} for user {user_id}")
                        print(f"[DEBUG-BROKER] ERROR: Failed to route message to agent")
                        await websocket.send_json({
                            "type": "error",
                            "error": "Failed to route message to agent"
                        })
                
                elif message_type == "end_session":
                    # Session 管理已移除，此消息类型保留以兼容旧客户端
                    logger.info(f"Received end_session from user {user_id} (ignored - sessions removed)")
                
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
        await manager.disconnect_client(user_id)


# Agent WebSocket endpoint
@router.websocket("/agent/{agent_id}")
async def websocket_agent_endpoint(websocket: WebSocket, agent_id: str):
    """
    Agent WebSocket connection endpoint
    Agents connect here after registration confirmation
    """
    manager = get_redis_manager()
    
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
                
                elif message_type == "execution_started":
                    # Execution started acknowledgment
                    execution_id = data.get("execution_id")
                    user_id = data.get("user_id")
                    logger.info(f"Agent {agent_id} started execution {execution_id} for user {user_id}")
                
                elif message_type in ["chat_response", "token", "response", 
                                      "stream_start", "stream_end", 
                                      "node_complete", "execution_complete", "execution_error"]:
                    # Route v5 streaming events and responses to client
                    user_id = data.get("user_id")
                    execution_id = data.get("execution_id")
                    if user_id:
                        # Log v5 streaming events for debugging
                        if message_type in ["stream_start", "stream_end", "node_complete"]:
                            logger.info(f"[AGENT-V5] Routing {message_type} to user {user_id} (execution: {execution_id})")
                        await manager.route_to_client_by_user(user_id, data)
                
                elif message_type == "new_execution":
                    # Route new execution notification to client
                    user_id = data.get("user_id")
                    if user_id:
                        logger.info(f"[NEW-EXEC] Routing new_execution to user {user_id}: orig={data.get('original_execution_id')}, new={data.get('new_execution_id')}, reason={data.get('reason')}")
                        await manager.route_to_client_by_user(user_id, data)

                elif message_type == "tool_progress":
                    # Route tool progress to client
                    user_id = data.get("user_id")
                    if user_id:
                        await manager.route_to_client_by_user(user_id, data)

                elif message_type == "turn_done":
                    # Route turn done to client
                    user_id = data.get("user_id")
                    if user_id:
                        await manager.route_to_client_by_user(user_id, data)
                
                elif message_type == "dialog_chain_update":
                    # Route dialog chain update to client
                    user_id = data.get("user_id")
                    if user_id:
                        logger.info(f"Routing dialog_chain_update to user {user_id}: {data.get('content')}")
                        await manager.route_to_client_by_user(user_id, data)
                
                elif message_type in ["audio_init", "audio_chunk", "audio_end", "audio"]:
                    # Route audio streaming messages to client
                    user_id = data.get("user_id")
                    execution_id = data.get("execution_id")
                    if user_id:
                        # Log audio events with INFO level for better visibility
                        if message_type == "audio_init":
                            logger.info(f"[AUDIO] Routing audio_init to user {user_id}, execution: {execution_id}, response_id: {data.get('response_id')}, sentence: {data.get('idx')}")
                        elif message_type == "audio_chunk":
                            # Audio data field name varies: 'data' from v5, 'audio' from v4
                            audio_data = data.get("data") or data.get("audio") or ""
                            logger.info(f"[AUDIO] Routing audio_chunk to user {user_id}, execution: {execution_id}, response_id: {data.get('response_id')}, size: {len(audio_data)} bytes")
                        elif message_type == "audio_end":
                            logger.info(f"[AUDIO] Routing audio_end to user {user_id}, execution: {execution_id}, response_id: {data.get('response_id')}, sentence: {data.get('idx')}")
                        elif message_type == "audio":
                            logger.info(f"[AUDIO] Routing audio event to user {user_id}, execution: {execution_id}, response_id: {data.get('response_id')}")
                        
                        await manager.route_to_client_by_user(user_id, data)
                
                elif message_type == "health_report":
                    # Process health report
                    logger.info(f"[AGENT-HEALTH] Received health report from {agent_id}")
                    await process_agent_health_report(data, agent_id, manager)
                    
                    # Send acknowledgment
                    await websocket.send_json({
                        "type": "health_report_ack",
                        "timestamp": datetime.now().isoformat()
                    })
                
                elif message_type == "execution_sync":
                    # Process execution synchronization from agent (if needed)
                    logger.info(f"[EXECUTION-SYNC] Received execution sync from agent {agent_id}")
                    # Process execution sync if needed in the future
                    
                    # Send acknowledgment
                    await websocket.send_json({
                        "type": "execution_sync_ack",
                        "timestamp": datetime.now().isoformat()
                    })
                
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
        await manager.disconnect_agent(agent_id)


@router.get("/stats")
async def get_websocket_stats() -> Dict[str, Any]:
    """
    获取WebSocket连接统计信息
    """
    manager = get_redis_manager()
    return manager.get_connection_stats()


@router.get("/debug")
async def debug_connections() -> Dict[str, Any]:
    """
    Debug endpoint to check connection state
    """
    manager = get_redis_manager()
    await manager.connect()
    
    # Get all connected agents from Redis
    agent_keys = await manager._redis.keys(f"{manager.AGENT_KEY}*")
    connected_agents = [key.replace(manager.AGENT_KEY, "") for key in agent_keys]
    
    # Get all connected clients from Redis
    client_keys = await manager._redis.keys(f"{manager.CLIENT_KEY}*")
    connected_clients = [key.replace(manager.CLIENT_KEY, "") for key in client_keys]
    
    # Get all active sessions from Redis
    session_keys = await manager._redis.keys(f"{manager.SESSION_KEY}*")
    active_sessions = [key.replace(manager.SESSION_KEY, "") for key in session_keys]
    
    return {
        "worker_id": manager.worker_id,
        "redis_connected_agents": connected_agents,
        "redis_connected_clients": connected_clients,
        "redis_active_sessions": active_sessions,
        "local_stats": manager.get_connection_stats()
    }


async def process_agent_health_report(report_data: dict, agent_id: str, manager: RedisConnectionManager):
    """Process health report received through WebSocket"""
    
    try:
        # Extract health metrics
        uptime_seconds = report_data.get("uptime_seconds", 0)
        active_sessions = report_data.get("active_sessions", 0)
        total_sessions = report_data.get("total_sessions", 0)
        memory_usage = report_data.get("memory_usage", {})
        performance_metrics = report_data.get("performance_metrics", {})
        
        # Update database with health metrics
        await async_db_manager.save_agent_report(
            agent_id,
            uptime_seconds,
            active_sessions,
            total_sessions,
            memory_usage,
            performance_metrics
        )
        
        # Update last seen
        await async_db_manager.update_agent_last_seen(agent_id)
        
        # Ensure Redis key exists and refresh TTL
        agent_key = f"{manager.AGENT_KEY}{agent_id}"
        agent_data = await manager._redis.get(agent_key)
        
        if not agent_data:
            # Recreate key if missing
            logger.warning(f"[HEALTH-REPORT] Recreating Redis key for {agent_id}")
            agent_data = {
                "agent_id": agent_id,
                "worker_id": manager.worker_id,
                "connected_at": datetime.now().isoformat()
            }
            await manager._redis.setex(agent_key, 300, json.dumps(agent_data))
            
            # Log the recreation
            logger.info(
                f"[AGENT_KEY_OPERATION] "
                f"Operation=RECREATE_FROM_HEALTH | "
                f"AgentID={agent_id} | "
                f"Worker={manager.worker_id} | "
                f"Timestamp={datetime.now().isoformat()} | "
                f"Context=health_report_missing_key"
            )
        else:
            # Refresh TTL to 5 minutes
            await manager._redis.expire(agent_key, 300)
            current_ttl = await manager._redis.ttl(agent_key)
            
            # Log the refresh
            logger.debug(
                f"[AGENT_KEY_OPERATION] "
                f"Operation=REFRESH_FROM_HEALTH | "
                f"AgentID={agent_id} | "
                f"TTL={current_ttl} | "
                f"Worker={manager.worker_id} | "
                f"Timestamp={datetime.now().isoformat()}"
            )
        
        logger.info(
            f"[HEALTH-REPORT] Processed for {agent_id} - "
            f"Uptime: {uptime_seconds}s, Active: {active_sessions}, Total: {total_sessions}"
        )
        
    except Exception as e:
        logger.error(f"[HEALTH-REPORT] Error processing health report for {agent_id}: {e}")
        raise


async def process_agent_session_sync(data: Dict[str, Any], agent_id: str):
    """
    处理来自Agent的session同步请求
    根据Agent的真实session状态更新broker的记录
    """
    try:
        real_sessions = data.get("real_active_sessions", {})
        session_count = data.get("session_count", 0)
        sync_timestamp = data.get("timestamp", "")
        
        logger.info(f"[SESSION-SYNC] Processing sync from {agent_id}: {session_count} real sessions")
        
        # 1. 清理数据库中此agent的所有旧session记录
        async with async_db_manager.get_connection() as conn:
            # 结束所有此agent的活跃session
            await conn.execute("""
                UPDATE user_agent_sessions 
                SET ended_at = NOW()
                WHERE agent_id = $1 AND ended_at IS NULL
            """, agent_id)
            
            logger.info(f"[SESSION-SYNC] Cleaned old sessions for agent {agent_id}")
        
        # 2. 根据真实session状态重新创建记录
        for session_id, session_info in real_sessions.items():
            user_id = session_info.get("user_id", "unknown")
            last_activity = session_info.get("last_activity", 0)
            
            # 将last_activity时间戳转为datetime
            if last_activity > 0:
                from datetime import datetime
                started_at = datetime.fromtimestamp(last_activity)
            else:
                started_at = datetime.now()
            
            # 创建新的session记录
            try:
                await async_db_manager.create_agent_session(
                    session_id=session_id,
                    user_id=user_id, 
                    agent_id=agent_id,
                    metadata={
                        "synced_from_agent": True,
                        "sync_timestamp": sync_timestamp,
                        "turn_locked": session_info.get("turn_locked", False),
                        "pending_tasks": session_info.get("pending_tasks", 0),
                        "followup_counter": session_info.get("followup_counter", 0)
                    }
                )
                logger.info(f"[SESSION-SYNC] Recreated session {session_id} for user {user_id}")
            except Exception as e:
                logger.error(f"[SESSION-SYNC] Failed to recreate session {session_id}: {e}")
        
        # 3. 更新内存中的session映射（如果使用WebSocket manager）
        manager = get_redis_manager()
        
        # 清理agent的旧session映射
        if hasattr(manager, 'agent_sessions') and agent_id in manager.agent_sessions:
            old_sessions = manager.agent_sessions[agent_id].copy()
            for old_session_id in old_sessions:
                if old_session_id not in real_sessions:
                    # 结束不存在于真实状态中的session
                    await manager.end_session(old_session_id)
                    logger.info(f"[SESSION-SYNC] Ended obsolete session {old_session_id}")
        
        logger.info(f"[SESSION-SYNC] Successfully synced {len(real_sessions)} sessions for agent {agent_id}")
        
    except Exception as e:
        logger.error(f"[SESSION-SYNC] Error processing session sync from {agent_id}: {e}")
        raise


@router.post("/sessions/{session_id}/end")
async def end_session_http(session_id: str) -> Dict[str, Any]:
    """
    通过HTTP结束会话（备用接口）
    """
    manager = get_redis_manager()
    await manager.end_session(session_id)
    await async_db_manager.end_agent_session(session_id)
    
    return {"message": "Session ended successfully", "session_id": session_id}