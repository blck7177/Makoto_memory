"""
Traffic Monitoring WebSocket Routes
实时推送流量监控数据到前端
"""

import json
import asyncio
import logging
from typing import Set, Dict, Any
from datetime import datetime
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from database_manager_async import async_db_manager
from monitoring.traffic_metrics import metrics_analyzer

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/ws",
    tags=["WebSocket"],
)

class TrafficWebSocketManager:
    """Manage WebSocket connections for traffic monitoring"""
    
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self.broadcast_task = None
        self.is_broadcasting = False
        
    async def connect(self, websocket: WebSocket):
        """Accept and register a new WebSocket connection"""
        await websocket.accept()
        self.active_connections.add(websocket)
        logger.info(f"Traffic WebSocket client connected. Total connections: {len(self.active_connections)}")
        
        # Start broadcast task if not running
        if not self.is_broadcasting:
            self.is_broadcasting = True
            self.broadcast_task = asyncio.create_task(self._broadcast_loop())
            
    def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection"""
        self.active_connections.discard(websocket)
        logger.info(f"Traffic WebSocket client disconnected. Total connections: {len(self.active_connections)}")
        
        # Stop broadcast task if no connections
        if len(self.active_connections) == 0 and self.broadcast_task:
            self.is_broadcasting = False
            if self.broadcast_task:
                self.broadcast_task.cancel()
                
    async def send_message(self, websocket: WebSocket, message: Dict[str, Any]):
        """Send a message to a specific WebSocket"""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Error sending message to WebSocket: {e}")
            self.disconnect(websocket)
            
    async def broadcast(self, message: Dict[str, Any]):
        """Broadcast a message to all connected WebSockets"""
        if not self.active_connections:
            return
            
        # Send to all connections concurrently
        disconnected = []
        tasks = []
        
        for connection in self.active_connections:
            tasks.append(self._send_safe(connection, message, disconnected))
            
        await asyncio.gather(*tasks)
        
        # Remove disconnected clients
        for conn in disconnected:
            self.disconnect(conn)
            
    async def _send_safe(self, websocket: WebSocket, message: Dict[str, Any], disconnected: list):
        """Safely send message and track disconnected clients"""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.debug(f"Failed to send to WebSocket: {e}")
            disconnected.append(websocket)
            
    async def broadcast_metric(self, metric: Dict[str, Any]):
        """Broadcast a single metric to all clients"""
        message = {
            "type": "metrics",
            "data": metric,
            "timestamp": datetime.utcnow().isoformat()
        }
        await self.broadcast(message)
        
    async def _broadcast_loop(self):
        """Periodically broadcast summary statistics"""
        while self.is_broadcasting:
            try:
                # Wait 5 seconds between broadcasts
                await asyncio.sleep(5)
                
                if not self.active_connections:
                    continue
                    
                # Get latest summary (last 5 minutes for real-time view)
                try:
                    summary = await metrics_analyzer.get_summary_stats(hours=1)
                    
                    # Get recent metrics
                    recent_metrics = await metrics_analyzer.get_realtime_metrics(minutes=1)
                    
                    # Broadcast summary
                    summary_message = {
                        "type": "summary",
                        "data": {
                            "summary": summary,
                            "recent_count": len(recent_metrics),
                            "latest_metric": recent_metrics[0] if recent_metrics else None
                        },
                        "timestamp": datetime.utcnow().isoformat()
                    }
                    
                    await self.broadcast(summary_message)
                    
                except Exception as e:
                    logger.error(f"Error fetching metrics for broadcast: {e}")
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in broadcast loop: {e}")
                await asyncio.sleep(5)  # Wait before retrying
                
        logger.info("Traffic broadcast loop stopped")

# Create global manager instance
traffic_ws_manager = TrafficWebSocketManager()

@router.websocket("/traffic")
async def websocket_traffic_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time traffic monitoring
    
    Sends:
    - Real-time metrics as they come in
    - Summary statistics every 5 seconds
    - Alerts for slow queries or errors
    """
    await traffic_ws_manager.connect(websocket)
    
    try:
        # Send initial connection confirmation
        await websocket.send_json({
            "type": "connected",
            "message": "Connected to traffic monitoring",
            "timestamp": datetime.utcnow().isoformat()
        })
        
        # Keep connection alive and handle incoming messages
        while True:
            # Wait for messages from client (like ping/pong or filters)
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                
                # Handle client messages
                try:
                    message = json.loads(data)
                    
                    # Handle different message types
                    if message.get("type") == "ping":
                        await websocket.send_json({
                            "type": "pong",
                            "timestamp": datetime.utcnow().isoformat()
                        })
                    elif message.get("type") == "subscribe":
                        # Handle subscription to specific metrics
                        # This could be extended to filter what data is sent
                        await websocket.send_json({
                            "type": "subscribed",
                            "filters": message.get("filters", {}),
                            "timestamp": datetime.utcnow().isoformat()
                        })
                        
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON received from WebSocket: {data}")
                    
            except asyncio.TimeoutError:
                # Send ping to check if client is still alive
                try:
                    await websocket.send_json({
                        "type": "ping",
                        "timestamp": datetime.utcnow().isoformat()
                    })
                except Exception:
                    break
                    
    except WebSocketDisconnect:
        logger.info("Traffic WebSocket client disconnected normally")
    except Exception as e:
        logger.error(f"Traffic WebSocket error: {e}")
    finally:
        traffic_ws_manager.disconnect(websocket)

# Function to be called from middleware to broadcast new metrics
async def broadcast_new_metric(metric_data: Dict[str, Any]):
    """
    Called by the traffic monitoring middleware to broadcast new metrics
    
    Args:
        metric_data: The metric data to broadcast
    """
    await traffic_ws_manager.broadcast_metric(metric_data)
    
    # Check for alerts (slow queries, high error rates, etc.)
    if metric_data.get("response_time_ms", 0) > 3000:
        alert_message = {
            "type": "alert",
            "data": {
                "alert_type": "slow_query",
                "metric": metric_data,
                "threshold_ms": 3000
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        await traffic_ws_manager.broadcast(alert_message)
        
    if metric_data.get("status_code", 200) >= 500:
        alert_message = {
            "type": "alert",
            "data": {
                "alert_type": "server_error",
                "metric": metric_data
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        await traffic_ws_manager.broadcast(alert_message)