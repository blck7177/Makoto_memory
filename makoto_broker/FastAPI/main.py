"""
Broker FastAPI Application - Simple Proxy Mode
最简单的代理转发服务，不做任何额外逻辑处理
"""

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import json
import logging
import asyncio
from typing import Dict, Any

# 导入模块
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from container_related.container_proxy import ContainerProxy, get_container_config
from container_related.container_routes import router as container_router
from agent_related.agent_routes import router as agent_router
# frontend_routes removed - replaced by admin_routes
from admin_routes import router as admin_router
from middleware.admin_auth import AdminAuthMiddleware
from conversation_related.conversation_routes import router as conversation_router
from memory_related.memory_routes import router as memory_router
from profile_related.profile_routes import router as profile_router
from hot_reload_related.hot_reload_routes import router as hot_reload_router
from user_related.user_routes import router as user_router
from auth_related.auth_routes import router as auth_router
from agent_query_related.agent_query_routes import router as agent_query_router
from object_related.object_service_routes import router as object_service_router
from object_related.object_proxy_routes import router as object_proxy_router
from provider_related.provider_routes import router as provider_router
from websocket_routes_redis import router as websocket_router
from traffic_websocket_routes import router as traffic_websocket_router
from podcast_routes import router as podcast_router
from service_routes import router as service_router
from entity_search_related.entity_search_routes import router as entity_search_router
from client_routes import router as client_router
from agent_unified.agent_unified_routes import router as agent_unified_router
from token_usage_related.token_usage_routes import report_router as token_report_router, admin_router as token_admin_router
from broadcast_routes import router as broadcast_client_router
from broadcast_admin_routes import router as broadcast_admin_router
from broadcast_websocket import router as broadcast_ws_router
from database_manager_async import async_db_manager
from monitoring.status_monitor import start_monitoring
from monitoring.cleanup_task import start_cleanup_task
from middleware.traffic_monitor import TrafficMonitorMiddleware

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="Memory Broker API",
    description="Simple proxy service for container communication",
    version="1.0.0"
)

# 添加流量监控中间件 - 必须在最外层以捕获所有请求
app.add_middleware(TrafficMonitorMiddleware)

# 添加Admin认证中间件 - 保护所有 /admin/* 端点
# 注意：必须在CORS中间件之前添加（FastAPI中间件是后进先出）
app.add_middleware(AdminAuthMiddleware)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发环境，生产环境需要配置具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 创建代理实例
proxy = ContainerProxy()

# 注册路由
# 新的统一 Agent 路由 - 所有 Agent 请求的唯一入口
app.include_router(agent_unified_router, tags=["agent-unified"])

# 新的统一 Client 路由 - 所有客户端 HTTP 请求的入口 (JWT保护)
app.include_router(client_router, tags=["client"])

# 其他管理路由
app.include_router(container_router, tags=["container-management"])
app.include_router(agent_router, tags=["agent-management"])
app.include_router(provider_router, tags=["provider-management"])
app.include_router(user_router, tags=["user-management"])
app.include_router(auth_router, tags=["authentication"])
app.include_router(websocket_router, tags=["websocket"])
app.include_router(traffic_websocket_router, tags=["traffic-websocket"])
# Admin routes replace frontend_router - protected by HMAC middleware
app.include_router(admin_router, tags=["admin"])

# 以下路由仅供内部使用，不再对外暴露给 Agent
app.include_router(conversation_router)  # 恢复以支持客户端的 /conversation/history 端点
# app.include_router(profile_router)  # 已迁移到 /agent/profile/retrieve
# app.include_router(hot_reload_router)  # 已迁移到 /agent/memory/hot-reload
# app.include_router(podcast_router)  # 已迁移到 /agent/podcast/progress
# app.include_router(service_router, tags=["service-management"])  # 已迁移到 /agent/service/*
# app.include_router(object_proxy_router)  # 已迁移到 /agent/object/upload/audio

# 保留的路由（客户端或其他服务使用）
app.include_router(memory_router)
app.include_router(agent_query_router)
app.include_router(object_service_router)
app.include_router(entity_search_router)

# Token使用跟踪路由
app.include_router(token_report_router, tags=["token-usage-report"])  # /report/token-usage
app.include_router(token_admin_router, tags=["token-usage-admin"])    # /admin/token-usage/*

# Broadcast路由
app.include_router(broadcast_client_router, tags=["client-broadcasts"])  # /client/broadcasts (JWT保护)
app.include_router(broadcast_admin_router, tags=["admin-broadcasts"])    # /admin/broadcasts (HMAC保护)
app.include_router(broadcast_ws_router, tags=["broadcast-websocket"])    # /ws/broadcast WebSocket端点

# Feedback路由
from feedback_routes import router as feedback_router
from feedback_admin_routes import router as feedback_admin_router
app.include_router(feedback_router, tags=["feedback"])  # /client/feedback (JWT保护)
app.include_router(feedback_admin_router, prefix="/admin", tags=["admin-feedback"])  # /admin/feedback/* (HMAC保护)

@app.get("/")
async def root():
    """根路径 - 返回broker状态"""
    # 获取容器配置
    container_config = await get_container_config()
    
    # 过滤出容器ID到URL的映射
    containers = container_config.get("containers", {})
    
    return {
        "service": "Memory Broker",
        "status": "running",
        "version": "1.0.0",
        "routing_mode": "database",
        "registered_containers": containers,
        "routing_header": "X-Container-Target: <container_id>"
    }

@app.get("/broker/health")
async def broker_health():
    """Broker自身的健康检查"""
    container_config = await get_container_config()
    return {
        "status": "healthy",
        "service": "broker",
        "containers_configured": len(container_config.get("containers", {}))
    }


@app.get("/health")
async def health():
    """简单的健康检查 - 前端使用"""
    return {"status": "healthy", "service": "broker"}


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
async def proxy_all_requests(request: Request, path: str):
    """
    通用代理端点 - 转发所有请求到容器
    只处理需要代理的路径
    """
    
    # 定义不需要代理的路径前缀（这些是 broker 自己处理的路径）
    BROKER_PATHS = [
        "admin/",        # 管理端点
        "auth/",         # 认证端点
        "ws/"            # WebSocket 端点
    ]
    
    # 这些路径虽然在 broker 注册了路由，但实际上是转发到容器的
    # 所以不应该在这里排除：
    # - users/
    # - containers/
    # - agents/
    # - conversations/
    # - memory/
    # - profile/
    # - health
    # - user-statistics/
    
    # 检查是否是broker自己的路径
    for broker_path in BROKER_PATHS:
        if path.startswith(broker_path) or path == broker_path.rstrip('/'):
            # 这些路径应该由特定的路由处理，如果到达这里说明没有匹配的路由
            raise HTTPException(status_code=404, detail=f"Endpoint /{path} not found")
    
    # 获取请求信息
    method = request.method
    headers = dict(request.headers)
    params = dict(request.query_params)
    body = await request.body()
    
    # 日志记录
    logger.info(f"Proxying {method} request for /{path}")
    
    try:
        # 转发请求到容器
        result = await proxy.forward_request(method, path, headers, params, body)
        return result
        
    except HTTPException as e:
        # 重新抛出HTTP异常
        raise e
    except Exception as e:
        # 处理其他异常
        logger.error(f"Unexpected error in proxy: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal proxy error")

# 启动时日志
@app.on_event("startup")
async def startup_event():
    logger.info("Memory Broker starting up...")
    # 初始化数据库连接池
    await async_db_manager.init_pool()
    logger.info("Database connection pool initialized")
    
    # 启动状态监控任务
    await start_monitoring()
    logger.info("Status monitoring started")
    
    # 启动流量监控清理任务
    await start_cleanup_task()
    logger.info("Traffic metrics cleanup task started")
    
    # Start Redis worker listener
    from redis_connection_manager import get_redis_manager
    manager = get_redis_manager()
    await manager.connect()
    asyncio.create_task(manager.start_worker_listener())
    logger.info(f"Redis worker listener started for {manager.worker_id}")
    
    # Start TTL monitor for agent keys
    manager._ttl_monitor_task = asyncio.create_task(manager.start_ttl_monitor())
    logger.info(f"TTL monitor started for agent keys on {manager.worker_id}")
    
    container_config = await get_container_config()
    logger.info("Routing mode: DATABASE")
    
    # 显示容器映射
    containers = container_config.get("containers", {})
    logger.info(f"Available containers from DB: {containers}")
    logger.info("Routing Header: X-Container-Target (ID)")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Memory Broker shutting down...")
    
    # Close Redis connection
    from redis_connection_manager import get_redis_manager
    manager = get_redis_manager()
    
    # Stop TTL monitor first
    await manager.stop_ttl_monitor()
    logger.info("TTL monitor stopped")
    
    await manager.disconnect()
    logger.info("Redis connection closed")
    
    await async_db_manager.close_pool()
    logger.info("Database connection pool closed")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080) 