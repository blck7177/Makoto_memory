"""
Redis-based WebSocket Connection Manager
Shared state across multiple worker processes
"""

import json
import logging
import os
from typing import Dict, Set, Optional, Any, List
from datetime import datetime
import asyncio
import redis.asyncio as redis
from fastapi import WebSocket
import traceback

logger = logging.getLogger(__name__)

# Configure detailed logging for agent operations
AGENT_OPS_LOGGER = logging.getLogger(f"{__name__}.agent_ops")
AGENT_OPS_LOGGER.setLevel(logging.DEBUG)


class RedisConnectionManager:
    """WebSocket connection manager with Redis-backed shared state"""
    
    def __init__(self, redis_url: Optional[str] = None):
        self.redis_url = redis_url or os.getenv('REDIS_URL', 'redis://localhost:6379')
        self._redis: Optional[redis.Redis] = None
        
        # Local WebSocket connections (per worker)
        self.local_client_connections: Dict[str, WebSocket] = {}
        self.local_agent_connections: Dict[str, WebSocket] = {}
        
        # Redis key prefixes
        self.AGENT_KEY = "agent:"
        self.CLIENT_KEY = "client:"
        self.SESSION_KEY = "session:"
        self.USER_SESSION_KEY = "user_session:"
        self.AGENT_SESSION_KEY = "agent_session:"
        
        # Worker ID (process-specific)
        self.worker_id = f"worker_{os.getpid()}"
        
        # TTL monitoring
        self._ttl_monitor_task: Optional[asyncio.Task] = None
        self._reconnection_tasks: Dict[str, asyncio.Task] = {}
        
        logger.info(f"[REDIS-MANAGER] Initialized for {self.worker_id}")
    
    async def connect(self):
        """Connect to Redis"""
        if not self._redis:
            self._redis = await redis.from_url(self.redis_url, decode_responses=True)
            logger.info(f"[REDIS-MANAGER] Connected to Redis at {self.redis_url}")
    
    async def disconnect(self):
        """Disconnect from Redis"""
        if self._redis:
            await self._redis.close()
            self._redis = None
    
    async def connect_client(self, websocket: WebSocket, user_id: str):
        """Connect a client"""
        await websocket.accept()
        await self.connect()
        
        # Store local WebSocket reference
        self.local_client_connections[user_id] = websocket
        
        # Register in Redis
        client_data = {
            "user_id": user_id,
            "worker_id": self.worker_id,
            "connected_at": datetime.now().isoformat()
        }
        await self._redis.setex(
            f"{self.CLIENT_KEY}{user_id}",
            300,  # 5 minute TTL
            json.dumps(client_data)
        )
        
        logger.info(f"[REDIS-MANAGER] Client {user_id} connected on {self.worker_id}")
    
    async def disconnect_client(self, user_id: str):
        """Disconnect a client"""
        # Remove local reference
        if user_id in self.local_client_connections:
            del self.local_client_connections[user_id]
        
        # Remove from Redis
        await self._redis.delete(f"{self.CLIENT_KEY}{user_id}")
        
        # Clean up sessions
        session_id = await self._redis.get(f"{self.USER_SESSION_KEY}{user_id}")
        if session_id:
            await self.end_session(session_id)
        
        logger.info(f"[REDIS-MANAGER] Client {user_id} disconnected")
    
    async def connect_agent(self, websocket: WebSocket, agent_id: str):
        """Connect an agent"""
        await self.connect()
        
        # Store local WebSocket reference
        self.local_agent_connections[agent_id] = websocket
        
        # Check if agent key already exists and get its TTL
        agent_key = f"{self.AGENT_KEY}{agent_id}"
        existing_ttl = await self._redis.ttl(agent_key)
        
        # Register in Redis
        agent_data = {
            "agent_id": agent_id,
            "worker_id": self.worker_id,
            "connected_at": datetime.now().isoformat()
        }
        await self._redis.setex(
            agent_key,
            300,  # 5 minute TTL
            json.dumps(agent_data)
        )
        
        # Log the CREATE operation
        AGENT_OPS_LOGGER.info(
            f"[AGENT_KEY_OPERATION] "
            f"Operation=CREATE | "
            f"AgentID={agent_id} | "
            f"PreviousTTL={existing_ttl if existing_ttl > 0 else 'None'} | "
            f"NewTTL=300 | "
            f"Caller=connect_agent | "
            f"Context=WebSocket_connection | "
            f"WorkerID={self.worker_id} | "
            f"Timestamp={datetime.now().isoformat()} | "
            f"Stack={traceback.extract_stack()[-2].name}"
        )
        
        # Update agent status in database
        try:
            from database_manager_async import async_db_manager
            await async_db_manager.update_agent_last_seen(agent_id)
            logger.info(f"[REDIS-MANAGER] Agent {agent_id} status updated to active")
        except Exception as e:
            logger.error(f"[REDIS-MANAGER] Error updating agent status: {e}")
        
        logger.info(f"[REDIS-MANAGER] Agent {agent_id} connected on {self.worker_id}")
    
    async def disconnect_agent(self, agent_id: str):
        """Disconnect an agent"""
        # Get current TTL before deletion
        agent_key = f"{self.AGENT_KEY}{agent_id}"
        current_ttl = await self._redis.ttl(agent_key)
        
        # Remove local reference
        if agent_id in self.local_agent_connections:
            del self.local_agent_connections[agent_id]
        
        # Remove from Redis
        delete_result = await self._redis.delete(agent_key)
        
        # Log the DELETE operation
        AGENT_OPS_LOGGER.info(
            f"[AGENT_KEY_OPERATION] "
            f"Operation=DELETE | "
            f"AgentID={agent_id} | "
            f"TTLBeforeDeletion={current_ttl if current_ttl > 0 else 'None'} | "
            f"DeleteResult={delete_result} | "
            f"Caller=disconnect_agent | "
            f"Context=WebSocket_disconnection | "
            f"WorkerID={self.worker_id} | "
            f"Timestamp={datetime.now().isoformat()} | "
            f"Stack={traceback.extract_stack()[-2].name}"
        )
        
        # Clean up sessions
        session_keys = await self._redis.keys(f"{self.AGENT_SESSION_KEY}{agent_id}:*")
        for key in session_keys:
            session_id = key.split(":")[-1]
            await self.end_session(session_id)
        
        logger.info(f"[REDIS-MANAGER] Agent {agent_id} disconnected")
    
    async def refresh_agent_ttl(self, agent_id: str) -> bool:
        """Refresh the TTL for an agent in Redis"""
        await self.connect()
        
        # Check if agent exists in Redis
        agent_key = f"{self.AGENT_KEY}{agent_id}"
        agent_data = await self._redis.get(agent_key)
        
        if agent_data:
            # Get current TTL before refresh
            current_ttl = await self._redis.ttl(agent_key)
            
            # Refresh the TTL to 5 minutes
            refresh_result = await self._redis.expire(agent_key, 300)
            
            # Get new TTL after refresh
            new_ttl = await self._redis.ttl(agent_key)
            
            # Log the REFRESH operation
            AGENT_OPS_LOGGER.info(
                f"[AGENT_KEY_OPERATION] "
                f"Operation=REFRESH | "
                f"AgentID={agent_id} | "
                f"TTLBefore={current_ttl} | "
                f"TTLAfter={new_ttl} | "
                f"RefreshResult={refresh_result} | "
                f"Caller=refresh_agent_ttl | "
                f"Context=TTL_refresh | "
                f"WorkerID={self.worker_id} | "
                f"Timestamp={datetime.now().isoformat()} | "
                f"Stack={traceback.extract_stack()[-2].name}"
            )
            
            logger.info(f"[REDIS-MANAGER] Refreshed TTL for agent {agent_id}")
            return True
        else:
            # Log the failed REFRESH operation
            AGENT_OPS_LOGGER.warning(
                f"[AGENT_KEY_OPERATION] "
                f"Operation=REFRESH_FAILED | "
                f"AgentID={agent_id} | "
                f"Reason=Agent_not_found | "
                f"Caller=refresh_agent_ttl | "
                f"Context=TTL_refresh | "
                f"WorkerID={self.worker_id} | "
                f"Timestamp={datetime.now().isoformat()} | "
                f"Stack={traceback.extract_stack()[-2].name}"
            )
            
            logger.warning(f"[REDIS-MANAGER] Agent {agent_id} not found in Redis, cannot refresh TTL")
            return False
    
    async def refresh_client_ttl(self, user_id: str) -> bool:
        """Refresh the TTL for a client in Redis"""
        await self.connect()
        
        # Check if client exists in Redis
        client_key = f"{self.CLIENT_KEY}{user_id}"
        client_data = await self._redis.get(client_key)
        
        if client_data:
            # Refresh the TTL to 5 minutes
            await self._redis.expire(client_key, 300)
            logger.info(f"[REDIS-MANAGER] Refreshed TTL for client {user_id}")
            return True
        else:
            logger.warning(f"[REDIS-MANAGER] Client {user_id} not found in Redis, cannot refresh TTL")
            return False
    
    async def create_session(self, session_id: str, user_id: str, agent_id: str, user_nickname: Optional[str] = None) -> bool:
        """Create a session"""
        # Check if client is connected (in Redis)
        client_data = await self._redis.get(f"{self.CLIENT_KEY}{user_id}")
        if not client_data:
            logger.error(f"[REDIS-MANAGER] Client {user_id} not connected")
            return False
        
        # Check if agent is connected (in Redis)
        agent_key = f"{self.AGENT_KEY}{agent_id}"
        agent_data = await self._redis.get(agent_key)
        
        if not agent_data:
            # Log the CHECK operation that found no agent
            AGENT_OPS_LOGGER.info(
                f"[AGENT_KEY_OPERATION] "
                f"Operation=CHECK | "
                f"AgentID={agent_id} | "
                f"Result=NOT_FOUND | "
                f"Caller=create_session | "
                f"Context=Session_creation_check | "
                f"WorkerID={self.worker_id} | "
                f"Timestamp={datetime.now().isoformat()} | "
                f"Stack={traceback.extract_stack()[-2].name}"
            )
            logger.error(f"[REDIS-MANAGER] Agent {agent_id} not connected")
            return False
        
        # Log successful CHECK operation
        current_ttl = await self._redis.ttl(agent_key)
        AGENT_OPS_LOGGER.debug(
            f"[AGENT_KEY_OPERATION] "
            f"Operation=CHECK | "
            f"AgentID={agent_id} | "
            f"Result=FOUND | "
            f"CurrentTTL={current_ttl} | "
            f"Caller=create_session | "
            f"Context=Session_creation_check | "
            f"WorkerID={self.worker_id} | "
            f"Timestamp={datetime.now().isoformat()}"
        )
        
        # End any existing session for this user
        old_session_id = await self._redis.get(f"{self.USER_SESSION_KEY}{user_id}")
        if old_session_id:
            await self.end_session(old_session_id)
        
        # Create session
        session_data = {
            "session_id": session_id,
            "user_id": user_id,
            "user_nickname": user_nickname or user_id,
            "agent_id": agent_id,
            "created_at": datetime.now().isoformat()
        }
        
        # Store session data
        await self._redis.setex(
            f"{self.SESSION_KEY}{session_id}",
            3600,  # 1 hour TTL
            json.dumps(session_data)
        )
        
        # Store mappings
        await self._redis.setex(f"{self.USER_SESSION_KEY}{user_id}", 3600, session_id)
        await self._redis.setex(f"{self.AGENT_SESSION_KEY}{agent_id}:{session_id}", 3600, "1")
        
        logger.info(f"[REDIS-MANAGER] Session {session_id} created between user {user_id} and agent {agent_id}")
        
        # Notify client if on this worker
        if user_id in self.local_client_connections:
            try:
                await self.local_client_connections[user_id].send_json({
                    "type": "session_start",
                    "session_id": session_id,
                    "agent_id": agent_id
                })
            except Exception as e:
                logger.error(f"[REDIS-MANAGER] Error notifying client: {e}")
        
        return True
    
    async def end_session(self, session_id: str):
        """End a session"""
        session_data = await self._redis.get(f"{self.SESSION_KEY}{session_id}")
        if not session_data:
            return
        
        session = json.loads(session_data)
        user_id = session["user_id"]
        agent_id = session["agent_id"]
        
        # Clean up Redis keys
        await self._redis.delete(f"{self.SESSION_KEY}{session_id}")
        await self._redis.delete(f"{self.USER_SESSION_KEY}{user_id}")
        await self._redis.delete(f"{self.AGENT_SESSION_KEY}{agent_id}:{session_id}")
        
        logger.info(f"[REDIS-MANAGER] Session {session_id} ended")
        
        # Notify client if on this worker
        if user_id in self.local_client_connections:
            try:
                await self.local_client_connections[user_id].send_json({
                    "type": "session_end",
                    "session_id": session_id
                })
            except Exception as e:
                logger.error(f"[REDIS-MANAGER] Error notifying client: {e}")
    
    async def route_to_agent(self, session_id: str, message: Dict[str, Any]) -> bool:
        """Route message to agent"""
        print(f"\n[DEBUG-REDIS] route_to_agent called")
        print(f"  - session_id: {session_id}")
        print(f"  - message keys: {message.keys() if message else 'None'}")
        
        session_data = await self._redis.get(f"{self.SESSION_KEY}{session_id}")
        if not session_data:
            logger.error(f"[REDIS-MANAGER] Session {session_id} not found")
            print(f"[DEBUG-REDIS] ERROR: Session not found in Redis")
            return False
        
        session = json.loads(session_data)
        agent_id = session["agent_id"]
        user_id = session["user_id"]
        user_nickname = session.get("user_nickname", user_id)
        
        print(f"[DEBUG-REDIS] Session data retrieved:")
        print(f"  - agent_id: {agent_id}")
        print(f"  - user_id: {user_id}")
        print(f"  - user_nickname: {user_nickname}")
        
        # Check if agent is on this worker
        print(f"[DEBUG-REDIS] Checking if agent is local...")
        print(f"  - Local agent connections: {list(self.local_agent_connections.keys())}")
        if agent_id in self.local_agent_connections:
            # Direct send
            try:
                agent_message = {
                    "type": "chat_message",
                    "session_id": session_id,
                    "user_id": user_id,
                    "user_nickname": user_nickname,
                    "content": message.get("content", ""),
                    "conversation_id": message.get("conversation_id"),  # Forward conversation_id
                    "voice_response": message.get("voice_response", False),
                    "lipsync": message.get("lipsync", False),
                    "timestamp": datetime.now().isoformat(),
                    "original_message": message
                }
                
                await self.local_agent_connections[agent_id].send_json(agent_message)
                logger.info(f"[REDIS-MANAGER] Sent message to agent {agent_id} (local)")
                return True
            except Exception as e:
                logger.error(f"[REDIS-MANAGER] Error sending to agent: {e}")
                return False
        else:
            # Agent is on different worker - publish to Redis channel
            agent_key = f"{self.AGENT_KEY}{agent_id}"
            agent_data = await self._redis.get(agent_key)
            
            if not agent_data:
                # Log the CHECK operation that found no agent
                AGENT_OPS_LOGGER.info(
                    f"[AGENT_KEY_OPERATION] "
                    f"Operation=CHECK | "
                    f"AgentID={agent_id} | "
                    f"Result=NOT_FOUND | "
                    f"Caller=route_to_agent | "
                    f"Context=Message_routing_check | "
                    f"WorkerID={self.worker_id} | "
                    f"Timestamp={datetime.now().isoformat()} | "
                    f"Stack={traceback.extract_stack()[-2].name}"
                )
                logger.error(f"[REDIS-MANAGER] Agent {agent_id} not connected")
                return False
            
            # Log successful CHECK operation
            current_ttl = await self._redis.ttl(agent_key)
            AGENT_OPS_LOGGER.debug(
                f"[AGENT_KEY_OPERATION] "
                f"Operation=CHECK | "
                f"AgentID={agent_id} | "
                f"Result=FOUND | "
                f"CurrentTTL={current_ttl} | "
                f"Caller=route_to_agent | "
                f"Context=Message_routing_check | "
                f"WorkerID={self.worker_id} | "
                f"Timestamp={datetime.now().isoformat()}"
            )
            
            agent_info = json.loads(agent_data)
            target_worker = agent_info["worker_id"]
            
            # Publish message to worker channel
            channel_message = {
                "type": "route_to_agent",
                "agent_id": agent_id,
                "session_id": session_id,
                "user_id": user_id,
                "user_nickname": user_nickname,
                "content": message.get("content", ""),
                "voice_response": message.get("voice_response", False),
                "lipsync": message.get("lipsync", False),
                "timestamp": datetime.now().isoformat(),
                "original_message": message
            }
            
            await self._redis.publish(
                f"worker_channel:{target_worker}",
                json.dumps(channel_message)
            )
            
            logger.info(f"[REDIS-MANAGER] Published message for agent {agent_id} to {target_worker}")
            return True
    
    async def route_to_agent_direct(self, user_id: str, agent_id: str, message: Dict[str, Any]) -> bool:
        """Route message directly to agent without session"""
        print(f"\n[DEBUG-REDIS] route_to_agent_direct called")
        print(f"  - user_id: {user_id}")
        print(f"  - agent_id: {agent_id}")
        print(f"  - message keys: {message.keys() if message else 'None'}")
        
        # Check if agent is on this worker
        print(f"[DEBUG-REDIS] Checking if agent is local...")
        print(f"  - Local agent connections: {list(self.local_agent_connections.keys())}")
        
        if agent_id in self.local_agent_connections:
            # Direct send
            try:
                agent_message = {
                    "type": "chat_message",
                    "user_id": user_id,
                    "content": message.get("content", ""),
                    "conversation_id": message.get("conversation_id"),  # Forward conversation_id
                    "voice_response": message.get("voice_response", False),
                    "lipsync": message.get("lipsync", False),
                    "image_description": message.get("image_description"),
                    "timestamp": datetime.now().isoformat(),
                    "original_message": message
                }
                
                await self.local_agent_connections[agent_id].send_json(agent_message)
                logger.info(f"[REDIS-MANAGER] Sent message to agent {agent_id} (local) for user {user_id}")
                return True
            except Exception as e:
                logger.error(f"[REDIS-MANAGER] Error sending to agent: {e}")
                return False
        else:
            # Agent is on different worker - publish to Redis channel
            agent_key = f"{self.AGENT_KEY}{agent_id}"
            agent_data = await self._redis.get(agent_key)
            
            if not agent_data:
                logger.error(f"[REDIS-MANAGER] Agent {agent_id} not connected")
                return False
            
            agent_info = json.loads(agent_data)
            target_worker = agent_info["worker_id"]
            
            # Publish message to worker channel
            channel_message = {
                "type": "route_to_agent",
                "agent_id": agent_id,
                "user_id": user_id,
                "content": message.get("content", ""),
                "voice_response": message.get("voice_response", False),
                "lipsync": message.get("lipsync", False),
                "image_description": message.get("image_description"),
                "timestamp": datetime.now().isoformat(),
                "original_message": message
            }
            
            await self._redis.publish(
                f"worker_channel:{target_worker}",
                json.dumps(channel_message)
            )
            
            logger.info(f"[REDIS-MANAGER] Published message for agent {agent_id} to {target_worker}")
            return True
    
    async def route_to_client(self, session_id: str, message: Dict[str, Any]) -> bool:
        """Route message to client"""
        session_data = await self._redis.get(f"{self.SESSION_KEY}{session_id}")
        if not session_data:
            logger.error(f"[REDIS-MANAGER] Session {session_id} not found")
            return False
        
        session = json.loads(session_data)
        user_id = session["user_id"]
        
        # Add routing info
        message["_routed_from"] = "agent"
        message["_session_id"] = session_id
        
        # Check if client is on this worker
        if user_id in self.local_client_connections:
            # Direct send
            try:
                await self.local_client_connections[user_id].send_json(message)
                logger.info(f"[REDIS-MANAGER] Sent message to client {user_id} (local)")
                return True
            except Exception as e:
                logger.error(f"[REDIS-MANAGER] Error sending to client: {e}")
                return False
        else:
            # Client is on different worker - publish to Redis channel
            client_data = await self._redis.get(f"{self.CLIENT_KEY}{user_id}")
            if not client_data:
                logger.error(f"[REDIS-MANAGER] Client {user_id} not connected")
                return False
            
            client_info = json.loads(client_data)
            target_worker = client_info["worker_id"]
            
            # Publish message to worker channel
            channel_message = {
                "type": "route_to_client",
                "user_id": user_id,
                "message": message
            }
            
            await self._redis.publish(
                f"worker_channel:{target_worker}",
                json.dumps(channel_message)
            )
            
            logger.info(f"[REDIS-MANAGER] Published message for client {user_id} to {target_worker}")
            return True
    
    async def route_to_client_by_user(self, user_id: str, message: Dict[str, Any]) -> bool:
        """Route message to client by user_id (no session needed)"""
        # Add routing info
        message["_routed_from"] = "agent"
        message["_user_id"] = user_id
        
        # Check if client is on this worker
        if user_id in self.local_client_connections:
            # Direct send
            try:
                await self.local_client_connections[user_id].send_json(message)
                logger.info(f"[REDIS-MANAGER] Sent message to client {user_id} (local)")
                return True
            except Exception as e:
                logger.error(f"[REDIS-MANAGER] Error sending to client: {e}")
                return False
        else:
            # Client is on different worker - publish to Redis channel
            client_data = await self._redis.get(f"{self.CLIENT_KEY}{user_id}")
            if not client_data:
                logger.error(f"[REDIS-MANAGER] Client {user_id} not connected")
                return False
            
            client_info = json.loads(client_data)
            target_worker = client_info["worker_id"]
            
            # Publish message to worker channel
            channel_message = {
                "type": "route_to_client",
                "user_id": user_id,
                "message": message
            }
            
            await self._redis.publish(
                f"worker_channel:{target_worker}",
                json.dumps(channel_message)
            )
            
            logger.info(f"[REDIS-MANAGER] Published message for client {user_id} to {target_worker}")
            return True
    
    async def get_available_agents(self) -> List[Dict[str, Any]]:
        """Get available agents"""
        logger.info("[REDIS-MANAGER] Checking available agents")
        
        # Get all registered agents from database
        from database_manager_async import async_db_manager
        registered_agents = await async_db_manager.get_all_registered_agents()
        
        # Get connected agents from Redis
        agent_keys = await self._redis.keys(f"{self.AGENT_KEY}*")
        connected_agent_ids = {key.replace(self.AGENT_KEY, "") for key in agent_keys}
        
        logger.info(f"[REDIS-MANAGER] Connected agents in Redis: {connected_agent_ids}")
        
        # Log bulk CHECK operation
        AGENT_OPS_LOGGER.info(
            f"[AGENT_KEY_OPERATION] "
            f"Operation=CHECK_BULK | "
            f"TotalAgentKeysFound={len(agent_keys)} | "
            f"AgentIDs={list(connected_agent_ids)} | "
            f"Caller=get_available_agents | "
            f"Context=Available_agents_scan | "
            f"WorkerID={self.worker_id} | "
            f"Timestamp={datetime.now().isoformat()}"
        )
        
        available_agents = []
        expired_agents = []
        
        for agent in registered_agents:
            agent_id = agent['agent_id']
            
            # Check if confirmed and active
            if not agent.get('confirmed', False) or agent.get('status') != 'active':
                continue
            
            # Check if connected
            if agent_id not in connected_agent_ids:
                continue
            
            # Check TTL and verify key still exists
            agent_key = f"{self.AGENT_KEY}{agent_id}"
            current_ttl = await self._redis.ttl(agent_key)
            
            # If TTL is -2, key has expired (this shouldn't happen if we just found it, but check anyway)
            if current_ttl == -2:
                expired_agents.append(agent_id)
                AGENT_OPS_LOGGER.warning(
                    f"[AGENT_KEY_OPERATION] "
                    f"Operation=CHECK_EXPIRED | "
                    f"AgentID={agent_id} | "
                    f"Result=KEY_EXPIRED | "
                    f"Caller=get_available_agents | "
                    f"Context=Available_agents_scan | "
                    f"WorkerID={self.worker_id} | "
                    f"Timestamp={datetime.now().isoformat()}"
                )
                continue
            
            # Log individual agent check with TTL
            AGENT_OPS_LOGGER.debug(
                f"[AGENT_KEY_OPERATION] "
                f"Operation=CHECK | "
                f"AgentID={agent_id} | "
                f"Result=ACTIVE | "
                f"CurrentTTL={current_ttl} | "
                f"Caller=get_available_agents | "
                f"Context=Available_agents_scan | "
                f"Timestamp={datetime.now().isoformat()}"
            )
            
            # Count active sessions
            session_keys = await self._redis.keys(f"{self.AGENT_SESSION_KEY}{agent_id}:*")
            session_count = len(session_keys)
            
            available_agents.append({
                "agent_id": agent_id,
                "active_sessions": session_count,
                "internal_ip": agent['internal_ip'],
                "port": agent['port'],
                "ws_connected": True,
                "ttl_seconds": current_ttl if current_ttl > 0 else None
            })
        
        # Sort by session count
        available_agents.sort(key=lambda x: x["active_sessions"])
        
        # Log summary
        AGENT_OPS_LOGGER.info(
            f"[AGENT_KEY_OPERATION] "
            f"Operation=CHECK_SUMMARY | "
            f"TotalAvailable={len(available_agents)} | "
            f"ExpiredFound={len(expired_agents)} | "
            f"ExpiredAgentIDs={expired_agents} | "
            f"Caller=get_available_agents | "
            f"Context=Available_agents_scan_complete | "
            f"WorkerID={self.worker_id} | "
            f"Timestamp={datetime.now().isoformat()}"
        )
        
        logger.info(f"[REDIS-MANAGER] Found {len(available_agents)} available agents")
        return available_agents
    
    async def find_best_agent_for_user(self, user_id: str) -> Optional[str]:
        """Find best agent for user"""
        print(f"[DEBUG-REDIS] find_best_agent_for_user called for user: {user_id}")
        available_agents = await self.get_available_agents()
        print(f"[DEBUG-REDIS] Available agents: {available_agents}")
        
        if not available_agents:
            logger.error(f"[REDIS-MANAGER] No available agents for user {user_id}")
            print(f"[DEBUG-REDIS] ERROR: No available agents!")
            return None
        
        best_agent = available_agents[0]["agent_id"]
        logger.info(f"[REDIS-MANAGER] Best agent for user {user_id}: {best_agent}")
        print(f"[DEBUG-REDIS] Selected best agent: {best_agent}")
        return best_agent
    
    async def start_worker_listener(self):
        """Start listening for messages from other workers"""
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(f"worker_channel:{self.worker_id}")
        
        logger.info(f"[REDIS-MANAGER] Started worker listener for {self.worker_id}")
        
        async for message in pubsub.listen():
            if message['type'] == 'message':
                try:
                    data = json.loads(message['data'])
                    msg_type = data.get('type')
                    
                    if msg_type == 'route_to_agent':
                        # Route to local agent
                        agent_id = data['agent_id']
                        if agent_id in self.local_agent_connections:
                            agent_message = {
                                "type": "chat_message",
                                "user_id": data['user_id'],
                                "content": data.get('content', ''),
                                "conversation_id": data.get('conversation_id'),  # Forward conversation_id
                                "voice_response": data.get('voice_response', False),
                                "lipsync": data.get('lipsync', False),
                                "image_description": data.get('image_description'),
                                "timestamp": data['timestamp'],
                                "original_message": data.get('original_message', {})
                            }
                            await self.local_agent_connections[agent_id].send_json(agent_message)
                            logger.info(f"[REDIS-MANAGER] Routed message to local agent {agent_id}")
                    
                    elif msg_type == 'route_to_client':
                        # Route to local client
                        user_id = data['user_id']
                        if user_id in self.local_client_connections:
                            await self.local_client_connections[user_id].send_json(data['message'])
                            logger.info(f"[REDIS-MANAGER] Routed message to local client {user_id}")
                
                except Exception as e:
                    logger.error(f"[REDIS-MANAGER] Error processing worker message: {e}")
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """Get connection statistics"""
        # This would need to be async and aggregate from Redis
        # For now, return local stats
        return {
            "worker_id": self.worker_id,
            "local_client_connections": len(self.local_client_connections),
            "local_agent_connections": len(self.local_agent_connections),
            "clients": list(self.local_client_connections.keys()),
            "agents": list(self.local_agent_connections.keys())
        }
    
    async def start_ttl_monitor(self):
        """Monitor agent TTLs and trigger reconnection before expiry"""
        logger.info(f"[TTL-MONITOR] Starting TTL monitor on {self.worker_id}")
        
        while True:
            try:
                # Check all agent keys
                agent_keys = await self._redis.keys(f"{self.AGENT_KEY}*")
                
                for key in agent_keys:
                    ttl = await self._redis.ttl(key)
                    agent_id = key.replace(self.AGENT_KEY, "")
                    
                    # Log current TTL status
                    if ttl > 0:
                        logger.debug(f"[TTL-MONITOR] Agent {agent_id} TTL: {ttl}s")
                    
                    # If TTL < 60 seconds, trigger reconnection
                    if 0 < ttl < 60:
                        logger.warning(
                            f"[TTL-MONITOR] Agent {agent_id} TTL critically low: {ttl}s - "
                            f"Triggering reconnection"
                        )
                        
                        # Log the low TTL event
                        AGENT_OPS_LOGGER.warning(
                            f"[AGENT_KEY_OPERATION] "
                            f"Operation=TTL_LOW | "
                            f"AgentID={agent_id} | "
                            f"TTL={ttl} | "
                            f"Worker={self.worker_id} | "
                            f"Timestamp={datetime.now().isoformat()} | "
                            f"Action=triggering_reconnection"
                        )
                        
                        # Trigger reconnection
                        await self.trigger_agent_reconnection(agent_id)
                    
                    elif ttl == -2:
                        # Key doesn't exist
                        logger.debug(f"[TTL-MONITOR] Agent {agent_id} key missing")
                
                # Check every 10 seconds
                await asyncio.sleep(10)
                
            except Exception as e:
                logger.error(f"[TTL-MONITOR] Error in TTL monitor: {e}")
                await asyncio.sleep(10)
    
    async def trigger_agent_reconnection(self, agent_id: str):
        """Trigger agent to reconnect before TTL expires"""
        try:
            # Check if we're already trying to reconnect this agent
            if agent_id in self._reconnection_tasks:
                task = self._reconnection_tasks[agent_id]
                if not task.done():
                    logger.info(f"[TTL-MONITOR] Reconnection already in progress for {agent_id}")
                    return
            
            # Send reconnection request through Redis pub/sub
            reconnect_message = {
                "command": "reconnect",
                "reason": "ttl_low",
                "timestamp": datetime.now().isoformat()
            }
            
            await self._redis.publish(
                f"agent_command:{agent_id}",
                json.dumps(reconnect_message)
            )
            
            logger.info(f"[TTL-MONITOR] Sent reconnection command to agent {agent_id}")
            
            # Also try to refresh TTL immediately if agent is connected locally
            if agent_id in self.local_agent_connections:
                # Send a ping to trigger response
                try:
                    await self.local_agent_connections[agent_id].send_json({
                        "type": "ping",
                        "reason": "ttl_refresh"
                    })
                    logger.info(f"[TTL-MONITOR] Sent ping to local agent {agent_id}")
                except Exception as e:
                    logger.error(f"[TTL-MONITOR] Failed to ping local agent {agent_id}: {e}")
            
            # Log the reconnection trigger
            AGENT_OPS_LOGGER.info(
                f"[AGENT_KEY_OPERATION] "
                f"Operation=RECONNECT_TRIGGERED | "
                f"AgentID={agent_id} | "
                f"Worker={self.worker_id} | "
                f"Timestamp={datetime.now().isoformat()}"
            )
            
        except Exception as e:
            logger.error(f"[TTL-MONITOR] Error triggering reconnection for {agent_id}: {e}")
    
    async def stop_ttl_monitor(self):
        """Stop the TTL monitor"""
        if self._ttl_monitor_task and not self._ttl_monitor_task.done():
            self._ttl_monitor_task.cancel()
            try:
                await self._ttl_monitor_task
            except asyncio.CancelledError:
                pass
            logger.info(f"[TTL-MONITOR] Stopped TTL monitor on {self.worker_id}")


# Create manager instance
_redis_manager_instance = None

def get_redis_manager() -> RedisConnectionManager:
    """Get or create the Redis connection manager"""
    global _redis_manager_instance
    if _redis_manager_instance is None:
        _redis_manager_instance = RedisConnectionManager()
    return _redis_manager_instance