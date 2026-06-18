"""
Agent Routes Module
Agent路由模块 - 处理Agent注册、健康报告相关的路由逻辑
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime

# 导入数据库管理器
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager

# 配置日志
logger = logging.getLogger(__name__)

# 数据模型定义
class AgentRegistration(BaseModel):
    """Agent注册信息"""
    agent_id: str
    agent_name: str
    agent_type: str  # 'makoto', 'claude', etc.
    agent_version: Optional[str] = None
    internal_ip: str
    port: int
    agent_description: Optional[str] = None
    capabilities: Optional[Dict[str, Any]] = None
    host_info: Optional[Dict[str, Any]] = None
    timestamp: Optional[str] = None

class AgentHealthReport(BaseModel):
    """Agent健康报告"""
    agent_id: str
    uptime_seconds: int
    active_sessions: int
    total_sessions: int
    memory_usage: Optional[Dict[str, Any]] = None
    performance_metrics: Optional[Dict[str, Any]] = None
    timestamp: Optional[str] = None

class SessionInfo(BaseModel):
    """会话信息"""
    session_id: str
    user_id: str
    agent_id: str
    action: str  # 'start' or 'end'
    metadata: Optional[Dict[str, Any]] = None

# 创建路由器
router = APIRouter()

@router.post("/agents/register")
async def register_agent(registration: AgentRegistration, request: Request):
    """
    Agent注册端点
    处理新Agent注册和已有Agent的重新注册
    """
    # 验证HMAC认证
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "agent", registration)
    
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        agent_data = await async_db_manager.register_agent(
            registration.agent_id,
            registration.agent_name,
            registration.agent_type,
            registration.internal_ip,
            registration.port,
            registration.agent_version,
            registration.agent_description,
            registration.capabilities,
            registration.host_info
        )
        
        is_new = agent_data.get("is_new_registration", False)
        was_confirmed = agent_data.get("was_confirmed", False)
        
        if is_new:
            # 新Agent注册
            logger.info(f"New agent registered: {registration.agent_id} ({registration.agent_type}) at {registration.internal_ip}:{registration.port}")
            message = f"Agent {registration.agent_id} registered successfully"
            next_step = "Please call /agents/registration_confirmation to confirm registration"
        else:
            # 重新注册
            if was_confirmed:
                logger.info(f"Previously confirmed agent re-registered: {registration.agent_id}")
                message = f"Agent {registration.agent_id} already registered and confirmed, information updated"
                next_step = "Registration is already complete, no further action needed"
            else:
                logger.info(f"Unconfirmed agent re-registered: {registration.agent_id}")
                message = f"Agent {registration.agent_id} was already registered but not confirmed, information updated"
                next_step = "Please call /agents/registration_confirmation to confirm registration"
        
        return {
            "status": "success",
            "message": message,
            "agent_id": registration.agent_id,
            "agent_type": registration.agent_type,
            "registered_at": agent_data["registered_at"],
            "last_seen": agent_data["last_seen"],
            "is_new_registration": is_new,
            "was_confirmed": was_confirmed,
            "current_confirmed": agent_data.get("confirmed", False),
            "next_step": next_step
        }
        
    except Exception as e:
        logger.error(f"Error registering agent: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Registration failed: {str(e)}")

@router.post("/agents/registration_confirmation")
async def confirm_agent_registration(agent_id: str, request: Request):
    """
    Agent注册确认端点
    Agent启动后调用此端点确认已经完成注册流程
    """
    # 验证HMAC认证
    from auth_related.service_auth import verify_service_request
    await verify_service_request(request, "agent", None)
    
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 检查Agent是否已注册
        registration = await async_db_manager.get_agent_registration(agent_id)
        if not registration:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found in registration")
        
        # 确认注册
        confirmed = await async_db_manager.confirm_agent_registration(agent_id)
        if not confirmed:
            raise HTTPException(status_code=500, detail=f"Failed to confirm registration for agent {agent_id}")
        
        logger.info(f"Agent registration confirmed: {agent_id}")
        
        return {
            "status": "success",
            "message": f"Agent {agent_id} registration confirmed successfully",
            "agent_id": agent_id,
            "confirmed_at": datetime.now().isoformat(),
            "registration_complete": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error confirming agent registration: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Confirmation failed: {str(e)}")

# HTTP health reports have been removed - all health reports must go through WebSocket
# This ensures consistent status tracking through a single connection

@router.post("/agents/session")
async def manage_agent_session(session: SessionInfo):
    """
    管理Agent会话
    记录会话的开始和结束
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        if session.action == "start":
            # 创建新会话
            success = await async_db_manager.create_agent_session(
                session.session_id,
                session.user_id,
                session.agent_id,
                session.metadata
            )
            if success:
                logger.info(f"Session {session.session_id} started for user {session.user_id} on agent {session.agent_id}")
                return {
                    "status": "success",
                    "message": "Session started successfully",
                    "session_id": session.session_id,
                    "action": "started"
                }
            else:
                raise HTTPException(status_code=500, detail="Failed to start session")
                
        elif session.action == "end":
            # 结束会话
            success = await async_db_manager.end_agent_session(session.session_id)
            if success:
                logger.info(f"Session {session.session_id} ended")
                return {
                    "status": "success",
                    "message": "Session ended successfully",
                    "session_id": session.session_id,
                    "action": "ended"
                }
            else:
                raise HTTPException(status_code=404, detail="Session not found or already ended")
        else:
            raise HTTPException(status_code=400, detail="Invalid action. Must be 'start' or 'end'")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error managing agent session: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Session management failed: {str(e)}")

@router.get("/agents/status")
async def get_agents_status():
    """
    获取所有Agent的状态信息
    包括注册信息和最新健康报告
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 获取所有注册的Agent
        registered_agents = await async_db_manager.get_all_registered_agents()
        
        # 构建状态信息
        agents_status = {}
        for registration in registered_agents:
            agent_id = registration["agent_id"]
            latest_report = await async_db_manager.get_agent_report(agent_id)
            active_sessions = await async_db_manager.get_agent_active_sessions(agent_id)
            
            agents_status[agent_id] = {
                "registration": registration,
                "latest_report": latest_report,
                "current_active_sessions": active_sessions
            }
        
        # 获取汇总统计
        summary = await async_db_manager.get_agents_summary()
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "summary": summary,
            "agents": agents_status
        }
        
    except Exception as e:
        logger.error(f"Error getting agents status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Status retrieval failed: {str(e)}")

@router.get("/agents/{agent_id}/status")
async def get_agent_status(agent_id: str):
    """
    获取特定Agent的详细状态信息
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 获取注册信息
        registration = await async_db_manager.get_agent_registration(agent_id)
        if not registration:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
        
        # 获取最新健康报告
        latest_report = await async_db_manager.get_agent_report(agent_id)
        
        # 获取活跃会话数
        active_sessions = await async_db_manager.get_agent_active_sessions(agent_id)
        
        return {
            "status": "success",
            "agent_id": agent_id,
            "registration": registration,
            "latest_report": latest_report,
            "current_active_sessions": active_sessions,
            "is_reporting": latest_report is not None,
            "is_confirmed": registration.get("confirmed", False)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting status for agent {agent_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Status retrieval failed: {str(e)}")

@router.get("/agents/available")
async def get_available_agents():
    """
    获取可用的Agent列表
    返回已确认且活跃的Agent
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 获取所有已确认的Agent
        all_agents = await async_db_manager.get_all_registered_agents()
        
        # 过滤出可用的Agent
        available_agents = []
        for agent in all_agents:
            if agent.get("confirmed") and agent.get("status") in ["confirmed", "active"]:
                # 获取活跃会话数
                active_sessions = await async_db_manager.get_agent_active_sessions(agent["agent_id"])
                
                available_agents.append({
                    "agent_id": agent["agent_id"],
                    "agent_name": agent["agent_name"],
                    "agent_type": agent["agent_type"],
                    "internal_ip": agent["internal_ip"],
                    "port": agent["port"],
                    "active_sessions": active_sessions,
                    "capabilities": agent.get("capabilities", {})
                })
        
        # 按活跃会话数排序（负载均衡）
        available_agents.sort(key=lambda x: x["active_sessions"])
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "available_agents": available_agents,
            "total_available": len(available_agents)
        }
        
    except Exception as e:
        logger.error(f"Error getting available agents: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get available agents: {str(e)}")

@router.delete("/agents/{agent_id}")
async def delete_agent(agent_id: str):
    """
    删除Agent注册
    删除Agent及其所有相关数据（报告、会话等）
    """
    try:
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # 检查Agent是否存在
        registration = await async_db_manager.get_agent_registration(agent_id)
        if not registration:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
        
        # 删除Agent注册（这应该级联删除相关数据）
        success = await async_db_manager.delete_agent(agent_id)
        
        if success:
            logger.info(f"Agent {agent_id} deleted successfully")
            return {
                "status": "success",
                "message": f"Agent {agent_id} and all related data deleted successfully"
            }
        else:
            raise HTTPException(status_code=500, detail=f"Failed to delete agent {agent_id}")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting agent {agent_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete agent: {str(e)}")

# 提供访问Agent数据的函数（供其他模块使用）
async def get_registered_agents():
    """获取所有注册的Agent"""
    await async_db_manager.init_pool()
    return await async_db_manager.get_all_registered_agents()

async def get_agent_reports():
    """获取所有Agent健康报告"""
    await async_db_manager.init_pool()
    agents = await async_db_manager.get_all_registered_agents()
    reports = []
    for agent in agents:
        report = await async_db_manager.get_agent_report(agent["agent_id"])
        if report:
            reports.append(report)
    return reports

async def get_agents_summary():
    """获取Agent状态汇总"""
    await async_db_manager.init_pool()
    return await async_db_manager.get_agents_summary()