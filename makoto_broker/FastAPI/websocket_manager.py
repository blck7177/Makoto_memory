"""
WebSocket Manager for Broker
WebSocket连接管理器 - 处理客户端和Agent的实时通信
"""

import json
import logging
from typing import Dict, Set, Optional, Any, List
from datetime import datetime
import asyncio
from fastapi import WebSocket, WebSocketDisconnect
import aiohttp

logger = logging.getLogger(__name__)


class ConnectionManager:
    """WebSocket连接管理器"""
    
    def __init__(self):
        # 客户端连接池: user_id -> WebSocket
        self.client_connections: Dict[str, WebSocket] = {}
        
        # Agent连接池: agent_id -> WebSocket
        self.agent_connections: Dict[str, WebSocket] = {}
        
        # 会话映射: session_id -> {user_id, agent_id, created_at}
        self.active_sessions: Dict[str, Dict[str, Any]] = {}
        
        # 反向映射: user_id -> session_id
        self.user_sessions: Dict[str, str] = {}
        
        # 反向映射: agent_id -> Set[session_id]
        self.agent_sessions: Dict[str, Set[str]] = {}
        
        # 连接锁
        self._lock = asyncio.Lock()
        
        # Debug tracking
        self._connection_counter = 0
        logger.info(f"[MANAGER-INIT] ConnectionManager initialized at {id(self)}")
    
    async def connect_client(self, websocket: WebSocket, user_id: str):
        """连接客户端"""
        await websocket.accept()
        async with self._lock:
            # 如果已有连接，先断开旧连接
            if user_id in self.client_connections:
                old_ws = self.client_connections[user_id]
                try:
                    await old_ws.close()
                except:
                    pass
            
            self.client_connections[user_id] = websocket
            logger.info(f"Client {user_id} connected via WebSocket")
    
    
    async def disconnect_client(self, user_id: str):
        """断开客户端连接"""
        async with self._lock:
            if user_id in self.client_connections:
                del self.client_connections[user_id]
                
                # 结束相关会话
                if user_id in self.user_sessions:
                    session_id = self.user_sessions[user_id]
                    await self.end_session(session_id)
                
                logger.info(f"Client {user_id} disconnected")
    
    async def connect_agent(self, websocket: WebSocket, agent_id: str):
        """连接Agent"""
        self._connection_counter += 1
        connection_id = self._connection_counter
        logger.info(f"[CONNECT-AGENT-{connection_id}] ENTER: Connecting agent {agent_id}")
        logger.info(f"[CONNECT-AGENT-{connection_id}] Manager instance: {id(self)}")
        logger.info(f"[CONNECT-AGENT-{connection_id}] Current connections BEFORE: {list(self.agent_connections.keys())}")
        
        async with self._lock:
            # 如果已有连接，先断开旧连接
            if agent_id in self.agent_connections:
                old_ws = self.agent_connections[agent_id]
                try:
                    await old_ws.close()
                except:
                    pass
            
            self.agent_connections[agent_id] = websocket
            logger.info(f"[CONNECT-AGENT-{connection_id}] Added {agent_id} to connections")
            logger.info(f"[CONNECT-AGENT-{connection_id}] Agent connections dict id: {id(self.agent_connections)}")
            logger.info(f"[CONNECT-AGENT-{connection_id}] Total connected agents: {len(self.agent_connections)}")
            logger.info(f"[CONNECT-AGENT-{connection_id}] Connected agents: {list(self.agent_connections.keys())}")
            
            # Verify the connection was actually added
            if agent_id in self.agent_connections:
                logger.info(f"[CONNECT-AGENT-{connection_id}] ✓ VERIFIED: {agent_id} is in agent_connections")
            else:
                logger.error(f"[CONNECT-AGENT-{connection_id}] ❌ ERROR: {agent_id} NOT in agent_connections after adding!")
            
            # 更新数据库中的Agent最后见到时间（这会自动将状态设置为active）
            try:
                from database_manager_async import async_db_manager
                await async_db_manager.update_agent_last_seen(agent_id)
                logger.info(f"[CONNECT-AGENT-{connection_id}] Agent {agent_id} status updated to active")
            except Exception as e:
                logger.error(f"[CONNECT-AGENT-{connection_id}] Error updating agent status: {e}")
        
        logger.info(f"[CONNECT-AGENT-{connection_id}] EXIT: Current connections AFTER: {list(self.agent_connections.keys())}")
    
    async def disconnect_agent(self, agent_id: str):
        """断开Agent连接"""
        async with self._lock:
            if agent_id in self.agent_connections:
                del self.agent_connections[agent_id]
                logger.info(f"Agent {agent_id} disconnected from WebSocket")
                
                # Clean up any sessions for this agent
                if agent_id in self.agent_sessions:
                    sessions_to_end = list(self.agent_sessions[agent_id])
                    logger.info(f"Cleaning up {len(sessions_to_end)} sessions for disconnected agent {agent_id}")
                    for session_id in sessions_to_end:
                        await self.end_session(session_id)
                
                # Note: We don't have a method to set status to 'disconnected'
                # The status will be updated to 'inactive' by the monitoring system
                # when the agent stops sending health reports
                logger.info(f"Agent {agent_id} will be marked inactive after health report timeout")
            else:
                logger.warning(f"Attempted to disconnect agent {agent_id} but it was not in connections")
    
    async def create_session(self, session_id: str, user_id: str, agent_id: str, user_nickname: Optional[str] = None) -> bool:
        """创建会话映射"""
        async with self._lock:
            # 检查客户端连接是否存在
            if user_id not in self.client_connections:
                logger.error(f"Client {user_id} not connected")
                return False
            
            # 如果用户已有会话，先结束旧会话
            if user_id in self.user_sessions:
                old_session_id = self.user_sessions[user_id]
                await self.end_session(old_session_id)
            
            # 创建新会话
            self.active_sessions[session_id] = {
                "user_id": user_id,
                "user_nickname": user_nickname or user_id,  # Default to user_id if no nickname
                "agent_id": agent_id,
                "created_at": datetime.now().isoformat()
            }
            
            self.user_sessions[user_id] = session_id
            
            if agent_id not in self.agent_sessions:
                self.agent_sessions[agent_id] = set()
            self.agent_sessions[agent_id].add(session_id)
            
            logger.info(f"Session {session_id} created between user {user_id} and agent {agent_id}")
            
            # 通知客户端会话已建立
            await self.send_to_client(user_id, {
                "type": "session_start",
                "session_id": session_id,
                "agent_id": agent_id
            })
            
            return True
    
    async def end_session(self, session_id: str):
        """结束会话"""
        if session_id not in self.active_sessions:
            return
        
        session = self.active_sessions[session_id]
        user_id = session["user_id"]
        agent_id = session["agent_id"]
        
        # 清理映射
        del self.active_sessions[session_id]
        
        if user_id in self.user_sessions and self.user_sessions[user_id] == session_id:
            del self.user_sessions[user_id]
        
        if agent_id in self.agent_sessions:
            self.agent_sessions[agent_id].discard(session_id)
        
        logger.info(f"Session {session_id} ended")
        
        # 通知客户端会话已结束
        await self.send_to_client(user_id, {
            "type": "session_end",
            "session_id": session_id
        })
    
    async def route_to_agent(self, session_id: str, message: Dict[str, Any]) -> bool:
        """路由消息到Agent via WebSocket"""
        if session_id not in self.active_sessions:
            logger.error(f"Session {session_id} not found")
            return False
        
        session_data = self.active_sessions[session_id]
        agent_id = session_data["agent_id"]
        user_id = session_data["user_id"]
        user_nickname = session_data.get("user_nickname", user_id)
        
        logger.info(f"Routing to agent: '{agent_id}' for session {session_id}")
        
        # Check if agent is connected via WebSocket
        if agent_id not in self.agent_connections:
            logger.error(f"Agent {agent_id} not connected via WebSocket")
            return False
        
        try:
            # Prepare message with all required fields
            agent_message = {
                "type": "chat_message",
                "session_id": session_id,
                "user_id": user_id,
                "user_nickname": user_nickname,
                "content": message.get("content", ""),
                "timestamp": datetime.now().isoformat(),
                "original_message": message
            }
            
            # Send via WebSocket
            websocket = self.agent_connections[agent_id]
            logger.info(f"Sending message to agent {agent_id}: {agent_message}")
            await websocket.send_json(agent_message)
            logger.info(f"Successfully sent message to agent {agent_id} via WebSocket")
            return True
                        
        except Exception as e:
            logger.error(f"Error routing message to agent {agent_id}: {e}")
            return False
    
    async def route_to_client(self, session_id: str, message: Dict[str, Any]) -> bool:
        """路由消息到客户端"""
        if session_id not in self.active_sessions:
            logger.error(f"Session {session_id} not found")
            return False
        
        user_id = self.active_sessions[session_id]["user_id"]
        
        # 添加路由信息
        message["_routed_from"] = "agent"
        message["_session_id"] = session_id
        
        return await self.send_to_client(user_id, message)
    
    async def send_to_client(self, user_id: str, message: Dict[str, Any]) -> bool:
        """发送消息到特定客户端"""
        if user_id not in self.client_connections:
            logger.error(f"Client {user_id} not connected")
            return False
        
        try:
            websocket = self.client_connections[user_id]
            await websocket.send_json(message)
            return True
        except Exception as e:
            logger.error(f"Error sending to client {user_id}: {e}")
            # Don't immediately disconnect on send errors - could be temporary
            # The WebSocket handler will detect real disconnections
            return False
    
    
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """获取连接统计信息"""
        return {
            "client_connections": len(self.client_connections),
            "agent_connections": len(self.agent_connections),
            "active_sessions": len(self.active_sessions),
            "clients": list(self.client_connections.keys()),
            "agents": list(self.agent_connections.keys()),
            "sessions": {
                session_id: {
                    **info,
                    "duration": (datetime.now() - datetime.fromisoformat(info["created_at"])).total_seconds()
                }
                for session_id, info in self.active_sessions.items()
            }
        }
    
    async def get_available_agents(self) -> List[Dict[str, Any]]:
        """获取可用的Agent列表（按负载排序）"""
        logger.info("="*80)
        logger.info("[AGENT-AVAILABILITY-CHECK] Starting agent availability check")
        logger.info(f"[AGENT-AVAILABILITY-CHECK] Manager instance: {id(self)}")
        logger.info(f"[AGENT-AVAILABILITY-CHECK] Agent connections dict id: {id(self.agent_connections)}")
        logger.info(f"[AGENT-AVAILABILITY-CHECK] Agent connections content: {list(self.agent_connections.keys())}")
        logger.info(f"[AGENT-AVAILABILITY-CHECK] Client connections: {list(self.client_connections.keys())}")
        logger.info(f"[AGENT-AVAILABILITY-CHECK] Active sessions: {list(self.active_sessions.keys())}")
        logger.info("="*80)
        
        # 从数据库获取所有已注册且确认的agents
        from database_manager_async import async_db_manager
        logger.info("[AGENT-AVAILABILITY-CHECK] Step 1: Fetching registered agents from database...")
        registered_agents = await async_db_manager.get_all_registered_agents()
        
        logger.info(f"[AGENT-AVAILABILITY-CHECK] Total registered agents in DB: {len(registered_agents)}")
        logger.info(f"[AGENT-AVAILABILITY-CHECK] Current WebSocket connections: {list(self.agent_connections.keys())}")
        logger.info(f"[AGENT-AVAILABILITY-CHECK] Total WebSocket connections: {len(self.agent_connections)}")
        
        # Print all registered agents
        for idx, agent in enumerate(registered_agents):
            logger.info(f"[AGENT-AVAILABILITY-CHECK] Registered Agent #{idx+1}: {agent}")
        
        agents = []
        logger.info("[AGENT-AVAILABILITY-CHECK] Step 2: Checking each agent's availability...")
        
        for idx, agent in enumerate(registered_agents):
            agent_id = agent['agent_id']
            confirmed = agent.get('confirmed', False)
            status = agent.get('status', 'unknown')
            ws_connected = agent_id in self.agent_connections
            
            logger.info(f"[AGENT-AVAILABILITY-CHECK] --- Checking Agent #{idx+1}: {agent_id} ---")
            logger.info(f"[AGENT-AVAILABILITY-CHECK]     Raw agent data: {agent}")
            logger.info(f"[AGENT-AVAILABILITY-CHECK]     Confirmed: {confirmed} (type: {type(confirmed)})")
            logger.info(f"[AGENT-AVAILABILITY-CHECK]     Status: '{status}' (type: {type(status)})")
            logger.info(f"[AGENT-AVAILABILITY-CHECK]     WebSocket connected: {ws_connected}")
            logger.info(f"[AGENT-AVAILABILITY-CHECK]     Agent in connections dict: {agent_id in self.agent_connections}")
            
            # Check confirmed
            if not confirmed:
                logger.info(f"[AGENT-AVAILABILITY-CHECK]     ❌ SKIPPED: Not confirmed (confirmed={confirmed})")
                continue
            else:
                logger.info(f"[AGENT-AVAILABILITY-CHECK]     ✓ Confirmed check passed")
                
            # Check status
            if status != 'active':
                logger.info(f"[AGENT-AVAILABILITY-CHECK]     ❌ SKIPPED: Status not active (status='{status}')")
                continue
            else:
                logger.info(f"[AGENT-AVAILABILITY-CHECK]     ✓ Status check passed")
            
            # Check WebSocket connection
            if not ws_connected:
                logger.info(f"[AGENT-AVAILABILITY-CHECK]     ❌ SKIPPED: No WebSocket connection")
                logger.info(f"[AGENT-AVAILABILITY-CHECK]     Current connections: {list(self.agent_connections.keys())}")
                continue
            else:
                logger.info(f"[AGENT-AVAILABILITY-CHECK]     ✓ WebSocket check passed")
                
            # 计算活跃会话数
            session_count = len(self.agent_sessions.get(agent_id, set()))
            logger.info(f"[AGENT-AVAILABILITY-CHECK]     ✓ ALL CHECKS PASSED - Adding to available agents")
            logger.info(f"[AGENT-AVAILABILITY-CHECK]     Active sessions: {session_count}")
            
            agents.append({
                "agent_id": agent_id,
                "active_sessions": session_count,
                "internal_ip": agent['internal_ip'],
                "port": agent['port'],
                "ws_connected": True
            })
        
        # 按会话数排序（负载最低的优先）
        agents.sort(key=lambda x: x["active_sessions"])
        
        logger.info("="*80)
        logger.info(f"[AGENT-AVAILABILITY-CHECK] FINAL RESULT: {len(agents)} available agents")
        for idx, agent in enumerate(agents):
            logger.info(f"[AGENT-AVAILABILITY-CHECK] Available Agent #{idx+1}: {agent}")
        logger.info("="*80)
        
        return agents
    
    async def find_best_agent_for_user(self, user_id: str) -> Optional[str]:
        """为用户找到最佳Agent（负载最低）"""
        logger.info(f"[FIND-BEST-AGENT] Finding best agent for user: {user_id}")
        available_agents = await self.get_available_agents()
        
        if not available_agents:
            logger.error(f"[FIND-BEST-AGENT] ❌ NO AVAILABLE AGENTS FOUND for user {user_id}")
            logger.error(f"[FIND-BEST-AGENT] Returning None")
            return None
        
        # 返回负载最低的Agent
        best_agent_id = available_agents[0]["agent_id"]
        logger.info(f"[FIND-BEST-AGENT] ✓ Found best agent: {best_agent_id} with {available_agents[0]['active_sessions']} active sessions")
        return best_agent_id
    
    def debug_agent_connections(self) -> None:
        """Debug method to log current agent connections state"""
        logger.info("[DEBUG-CONNECTIONS] " + "="*60)
        logger.info(f"[DEBUG-CONNECTIONS] Manager instance ID: {id(self)}")
        logger.info(f"[DEBUG-CONNECTIONS] Agent connections dict ID: {id(self.agent_connections)}")
        logger.info(f"[DEBUG-CONNECTIONS] Total agents connected: {len(self.agent_connections)}")
        logger.info(f"[DEBUG-CONNECTIONS] Connected agents: {list(self.agent_connections.keys())}")
        for agent_id, ws in self.agent_connections.items():
            logger.info(f"[DEBUG-CONNECTIONS] Agent {agent_id}: WebSocket={ws}, Closed={ws.closed if ws else 'None'}")
        logger.info("[DEBUG-CONNECTIONS] " + "="*60)
    
    async def notify_agent_of_session(self, agent_id: str, session_id: str, user_id: str) -> bool:
        """通过HTTP通知Agent有新会话"""
        try:
            # 从数据库获取Agent信息
            from database_manager_async import async_db_manager
            agent_info = await async_db_manager.get_agent_registration(agent_id)
            
            if not agent_info:
                logger.error(f"Agent {agent_id} not found in database")
                return False
            
            # 构建Agent的HTTP URL, 处理localhost到docker内部地址的映射
            agent_ip = agent_info['internal_ip']
            if agent_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
                # 在Docker环境中，将localhost映射到host.docker.internal
                agent_ip = 'host.docker.internal'
            
            agent_url = f"http://{agent_ip}:{agent_info['port']}/session/notify"
            
            # 准备通知数据
            notification_data = {
                "session_id": session_id,
                "user_id": user_id,
                "broker_ws_url": f"ws://localhost:8080/ws/agent/{agent_id}"  # TODO: make configurable
            }
            
            # 发送HTTP通知
            async with aiohttp.ClientSession() as session:
                async with session.post(agent_url, json=notification_data, timeout=5) as response:
                    if response.status == 200:
                        logger.info(f"Successfully notified agent {agent_id} about session {session_id}")
                        return True
                    else:
                        logger.error(f"Failed to notify agent {agent_id}: HTTP {response.status}")
                        return False
                        
        except Exception as e:
            logger.error(f"Error notifying agent {agent_id}: {e}")
            return False


# 创建全局连接管理器
_manager_instance = None

def get_manager():
    """Get or create the singleton ConnectionManager instance"""
    global _manager_instance
    if _manager_instance is None:
        logger.info(f"[SINGLETON] Creating new ConnectionManager instance")
        _manager_instance = ConnectionManager()
    else:
        logger.info(f"[SINGLETON] Returning existing ConnectionManager instance at {id(_manager_instance)}")
    return _manager_instance

# For backward compatibility
manager = get_manager()