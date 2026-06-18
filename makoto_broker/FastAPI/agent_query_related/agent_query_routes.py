"""
Agent Query Routes - Placeholder
临时占位文件，让应用能正常启动
TODO: 实现实际的 agent query 功能
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter(
    prefix="/agent",
    tags=["agent-query"],
)

# 请求模型
class AgentQueryRequest(BaseModel):
    query: str
    user_id: str
    container_id: Optional[str] = None

# 响应模型
class AgentQueryResponse(BaseModel):
    status: str
    message: str
    data: Optional[Dict[str, Any]] = None

@router.post("/query")
async def agent_query(request: AgentQueryRequest):
    """
    Agent Query endpoint - Placeholder
    目前返回一个占位响应
    """
    logger.warning(f"Agent query endpoint called but not implemented. Query: {request.query}")
    
    return AgentQueryResponse(
        status="not_implemented",
        message="Agent query functionality is not yet implemented",
        data={
            "query": request.query,
            "user_id": request.user_id,
            "container_id": request.container_id,
            "note": "This is a placeholder endpoint"
        }
    )

@router.get("/query/health")
async def agent_query_health():
    """健康检查端点"""
    return {
        "status": "healthy",
        "service": "agent-query",
        "message": "Agent query service is running (placeholder mode)"
    }