"""
Traffic Monitoring Middleware
流量监控中间件 - 捕获并记录所有HTTP请求的详细指标
"""

import json
import time
import uuid
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.datastructures import Headers
import asyncio
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager

logger = logging.getLogger(__name__)


class TrafficMonitorMiddleware(BaseHTTPMiddleware):
    """
    Middleware to capture and record all HTTP request metrics
    Records performance metrics, request/response details, and errors
    """
    
    def __init__(self, app):
        super().__init__(app)
        self.excluded_paths = {
            "/health",
            "/broker/health",
            "/favicon.ico",
            "/docs",
            "/redoc",
            "/openapi.json"
        }
        
    async def dispatch(self, request: Request, call_next):
        """Main middleware handler"""
        # Skip monitoring for excluded paths
        if request.url.path in self.excluded_paths:
            return await call_next(request)
            
        # Generate request ID
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        # Record start time
        start_time = time.time()
        requested_at = datetime.utcnow()
        
        # Extract request information
        request_info = await self._extract_request_info(request)
        
        # Process the request
        error_info = {}
        status_code = 200
        response_headers = {}
        response_size = 0
        
        try:
            # Call the actual endpoint
            response = await call_next(request)
            status_code = response.status_code
            
            # Extract response headers
            response_headers = dict(response.headers)
            
            # Estimate response size (for streaming responses this is approximate)
            if hasattr(response, 'body'):
                response_size = len(response.body) if response.body else 0
            
        except Exception as e:
            # Capture error information
            error_info = {
                "error_type": type(e).__name__,
                "error_message": str(e)
            }
            status_code = 500
            logger.error(f"Request {request_id} failed: {str(e)}")
            
            # Return error response
            response = JSONResponse(
                status_code=500,
                content={"error": "Internal server error", "request_id": request_id}
            )
        
        # Calculate response time
        response_time_ms = (time.time() - start_time) * 1000
        responded_at = datetime.utcnow()
        
        # Prepare metrics data
        metrics_data = {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "full_path": str(request.url),
            "query_params": dict(request.query_params) if request.query_params else {},
            "client_ip": request.client.host if request.client else None,
            "user_agent": request.headers.get("user-agent", ""),
            "referer": request.headers.get("referer", ""),
            "request_size_bytes": request_info.get("content_length", 0),
            "response_size_bytes": response_size,
            "response_time_ms": round(response_time_ms, 3),
            "status_code": status_code,
            "requested_at": requested_at,
            "responded_at": responded_at,
            "headers": request_info.get("headers", {}),
            "response_headers": response_headers,
            **self._extract_auth_info(request),
            **error_info
        }
        
        # Async write to database and broadcast via WebSocket (fire and forget)
        asyncio.create_task(self._save_and_broadcast_metrics(metrics_data))
        
        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id
        
        return response
    
    async def _extract_request_info(self, request: Request) -> Dict[str, Any]:
        """Extract detailed request information"""
        headers = {}
        for key, value in request.headers.items():
            # Skip sensitive headers
            if key.lower() not in ["authorization", "cookie", "x-api-key"]:
                headers[key] = value
                
        content_length = 0
        if "content-length" in request.headers:
            try:
                content_length = int(request.headers["content-length"])
            except (ValueError, TypeError):
                pass
                
        return {
            "headers": headers,
            "content_length": content_length
        }
    
    def _extract_auth_info(self, request: Request) -> Dict[str, Any]:
        """Extract authentication information from request"""
        auth_info = {
            "user_id": None,
            "agent_id": None,
            "container_id": None,
            "auth_type": "none"
        }
        
        # Check for admin authentication
        if hasattr(request.state, "admin_user"):
            auth_info["user_id"] = request.state.admin_user
            auth_info["auth_type"] = "admin"
            
        # Check for HMAC authentication headers
        elif "x-hmac-user" in request.headers:
            auth_info["user_id"] = request.headers.get("x-hmac-user")
            auth_info["auth_type"] = "hmac"
            
        # Check for agent authentication
        elif "x-agent-id" in request.headers:
            auth_info["agent_id"] = request.headers.get("x-agent-id")
            auth_info["auth_type"] = "agent"
            
        # Check for container routing
        if "x-container-target" in request.headers:
            auth_info["container_id"] = request.headers.get("x-container-target")
            
        # Try to extract from state if set by other middleware
        if hasattr(request.state, "user_id"):
            auth_info["user_id"] = request.state.user_id
        if hasattr(request.state, "agent_id"):
            auth_info["agent_id"] = request.state.agent_id
            
        return auth_info
    
    async def _save_and_broadcast_metrics(self, metrics_data: Dict[str, Any]):
        """Save metrics to database and broadcast via WebSocket asynchronously"""
        # Save to database
        await self._save_metrics(metrics_data)
        
        # Broadcast via WebSocket
        try:
            from traffic_websocket_routes import broadcast_new_metric
            await broadcast_new_metric(metrics_data)
        except Exception as e:
            # Don't crash if WebSocket broadcast fails
            logger.debug(f"Failed to broadcast metric via WebSocket: {str(e)}")
    
    async def _save_metrics(self, metrics_data: Dict[str, Any]):
        """Save metrics to database asynchronously"""
        try:
            async with async_db_manager.pool.acquire() as conn:
                # Convert dict fields to JSON strings
                query_params_json = json.dumps(metrics_data.get("query_params", {}))
                headers_json = json.dumps(metrics_data.get("headers", {}))
                response_headers_json = json.dumps(metrics_data.get("response_headers", {}))
                
                # Insert metrics data
                await conn.execute("""
                    INSERT INTO request_metrics (
                        request_id, method, path, full_path, query_params,
                        client_ip, user_agent, referer,
                        user_id, agent_id, container_id, auth_type,
                        request_size_bytes, response_size_bytes, response_time_ms,
                        status_code, error_type, error_message,
                        requested_at, responded_at,
                        headers, response_headers
                    ) VALUES (
                        $1, $2, $3, $4, $5::jsonb,
                        $6::inet, $7, $8,
                        $9, $10, $11, $12,
                        $13, $14, $15,
                        $16, $17, $18,
                        $19, $20,
                        $21::jsonb, $22::jsonb
                    )
                """,
                    metrics_data["request_id"],
                    metrics_data["method"],
                    metrics_data["path"],
                    metrics_data["full_path"],
                    query_params_json,
                    metrics_data.get("client_ip"),
                    metrics_data.get("user_agent", ""),
                    metrics_data.get("referer", ""),
                    metrics_data.get("user_id"),
                    metrics_data.get("agent_id"),
                    metrics_data.get("container_id"),
                    metrics_data.get("auth_type", "none"),
                    metrics_data.get("request_size_bytes", 0),
                    metrics_data.get("response_size_bytes", 0),
                    metrics_data["response_time_ms"],
                    metrics_data["status_code"],
                    metrics_data.get("error_type"),
                    metrics_data.get("error_message"),
                    metrics_data["requested_at"],
                    metrics_data["responded_at"],
                    headers_json,
                    response_headers_json
                )
                
                logger.debug(f"Saved metrics for request {metrics_data['request_id']}")
                
        except Exception as e:
            # Log error but don't crash the application
            logger.error(f"Failed to save metrics for request {metrics_data.get('request_id')}: {str(e)}")