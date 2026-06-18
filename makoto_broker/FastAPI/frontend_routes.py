
from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
import logging

from database_manager_async import async_db_manager

# Configure logging
logger = logging.getLogger(__name__)

# Create a new router for frontend-specific endpoints
router = APIRouter(
    prefix="/frontend",
    tags=["Frontend"],
)

@router.get("/containers", response_model=List[Dict[str, Any]])
async def get_all_containers():
    """
    Get all registered containers.
    This endpoint is specifically for the frontend to list all containers
    that have registered with the broker.
    """
    try:
        logger.info("Fetching all registered containers for the frontend.")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        containers = await async_db_manager.get_all_registered_containers()
        logger.info(f"Found {len(containers)} registered containers.")
        return containers
    except Exception as e:
        logger.error(f"Error fetching registered containers: {e}", exc_info=True)
        # In a real-world app, you might want to return a more specific error
        raise HTTPException(status_code=500, detail="Internal server error while fetching containers.")


@router.get("/object-services", response_model=List[Dict[str, Any]])
async def get_all_object_services():
    """
    Get all registered object services.
    This endpoint is specifically for the frontend to list all object services
    that have registered with the broker.
    """
    try:
        logger.info("Fetching all registered object services for the frontend.")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        object_services = await async_db_manager.get_all_registered_object_services()
        logger.info(f"Found {len(object_services)} registered object services.")
        return object_services
    except Exception as e:
        logger.error(f"Error fetching registered object services: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching object services.")


@router.get("/object-service-reports/{object_service_id}", response_model=Dict[str, Any])
async def get_object_service_reports(object_service_id: str):
    """
    Get recent reports for a specific object service.
    
    Args:
        object_service_id: The ID of the object service to fetch reports for.
    
    Returns:
        A dictionary containing the object service info and its recent reports.
    """
    try:
        logger.info(f"Fetching reports for object service: {object_service_id}")
        
        # Ensure database connection pool is initialized
        await async_db_manager.init_pool()
        
        # Get object service info
        service_info = await async_db_manager.get_object_service_registration(object_service_id)
        if not service_info:
            raise HTTPException(status_code=404, detail=f"Object service {object_service_id} not found")
        
        # Get the latest report
        latest_report = await async_db_manager.get_object_service_report(object_service_id)
        reports = [latest_report] if latest_report else []
        
        return {
            "service": service_info,
            "reports": reports,
            "report_count": len(reports)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching object service reports: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching object service reports.")


@router.get("/database-users", response_model=Dict[str, Any])
async def get_database_users():
    """
    Get registered databases (containers) and their assigned users.
    Returns a summary of all containers with their user counts and user lists.
    Also includes user-agent mappings and user ID to username mappings.
    """
    try:
        logger.info("Fetching database users information for the frontend.")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # Get all registered containers
        containers = await async_db_manager.get_all_registered_containers()
        
        # Get user counts per container
        user_counts = await async_db_manager.get_container_user_counts()
        
        # Get all user-container mappings
        async with async_db_manager.get_connection() as conn:
            user_mappings = await conn.fetch("""
                SELECT user_id, container_id, assigned_at 
                FROM user_container_mapping 
                ORDER BY assigned_at DESC
            """)
        
        # Get all users with their usernames
        all_users = await async_db_manager.get_all_users(limit=1000)
        user_id_to_username = {user["id"]: user["username"] for user in all_users}
        
        # Get all agents data
        agents = await async_db_manager.get_all_registered_agents()
        
        # Get all user-agent sessions
        async with async_db_manager.get_connection() as conn:
            agent_sessions = await conn.fetch("""
                SELECT session_id, user_id, agent_id, started_at, ended_at 
                FROM user_agent_sessions 
                ORDER BY started_at DESC
            """)
        
        # Organize data by container
        container_data = {}
        for container in containers:
            container_id = container["container_id"]
            container_data[container_id] = {
                "container_info": dict(container),
                "user_count": user_counts.get(container_id, 0),
                "users": []
            }
        
        # Add users to their respective containers
        for mapping in user_mappings:
            container_id = mapping["container_id"]
            if container_id in container_data:
                user_id = mapping["user_id"]
                container_data[container_id]["users"].append({
                    "user_id": user_id,
                    "username": user_id_to_username.get(user_id, "Unknown"),
                    "assigned_at": mapping["assigned_at"].isoformat() if mapping["assigned_at"] else None
                })
        
        # Convert to list format
        result = []
        for container_id, data in container_data.items():
            result.append({
                "container_id": container_id,
                "container_name": data["container_info"].get("container_name", "Unknown"),
                "status": data["container_info"].get("status", "unknown"),
                "internal_ip": data["container_info"].get("internal_ip"),
                "port": data["container_info"].get("port"),
                "registered_at": data["container_info"]["registered_at"].isoformat() if data["container_info"].get("registered_at") else None,
                "user_count": data["user_count"],
                "users": data["users"]
            })
        
        # Sort by user count (descending)
        result.sort(key=lambda x: x["user_count"], reverse=True)
        
        # Organize agent data with user sessions
        agent_user_sessions = {}
        for agent in agents:
            agent_id = agent["agent_id"]
            agent_user_sessions[agent_id] = {
                "agent_info": agent,
                "sessions": []
            }
        
        # Add sessions to agents
        for session in agent_sessions:
            agent_id = session["agent_id"]
            if agent_id in agent_user_sessions:
                user_id = session["user_id"]
                agent_user_sessions[agent_id]["sessions"].append({
                    "session_id": session["session_id"],
                    "user_id": user_id,
                    "username": user_id_to_username.get(user_id, "Unknown"),
                    "started_at": session["started_at"].isoformat() if session["started_at"] else None,
                    "ended_at": session["ended_at"].isoformat() if session["ended_at"] else None,
                    "is_active": session["ended_at"] is None
                })
        
        return {
            "total_containers": len(result),
            "total_users": sum(c["user_count"] for c in result),
            "total_registered_users": len(all_users),
            "databases": result,
            "users": [
                {
                    "id": user["id"],
                    "username": user["username"],
                    "created_at": user["created_at"],
                    "last_seen": user["last_seen"]
                }
                for user in all_users
            ],
            "agent_sessions": agent_user_sessions
        }
        
    except Exception as e:
        logger.error(f"Error fetching database users: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching database users.")


@router.delete("/reset-container-mappings")
async def reset_container_mappings(confirm: str = ""):
    """
    Reset all user-container mappings and container registrations.
    Requires confirmation string 'RESET_CONTAINER_MAPPINGS' for safety.
    
    WARNING: This will:
    1. Delete all user-container mappings
    2. Delete all container registrations
    3. This action cannot be undone!
    """
    try:
        # Safety check - require explicit confirmation
        if confirm != "RESET_CONTAINER_MAPPINGS":
            raise HTTPException(
                status_code=400,
                detail="Confirmation required. Pass confirm='RESET_CONTAINER_MAPPINGS' to proceed."
            )
        
        logger.warning("CONTAINER MAPPINGS RESET REQUESTED - Starting reset process")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # Execute reset operations in a transaction
        async with async_db_manager.get_connection() as conn:
            async with conn.transaction():
                # Count records before deletion for logging
                user_count = await conn.fetchval("SELECT COUNT(*) FROM user_container_mapping")
                container_count = await conn.fetchval("SELECT COUNT(*) FROM registered_containers")
                
                logger.warning(f"Deleting {user_count} user mappings and {container_count} container registrations")
                
                # Delete all user-container mappings first (due to foreign key constraint)
                await conn.execute("DELETE FROM user_container_mapping")
                logger.info("Deleted all user-container mappings")
                
                # Delete all container reports (due to foreign key constraint)
                await conn.execute("DELETE FROM container_reports")
                logger.info("Deleted all container reports")
                
                # Delete all registered containers
                await conn.execute("DELETE FROM registered_containers")
                logger.info("Deleted all registered containers")
        
        logger.warning("CONTAINER MAPPINGS RESET COMPLETED - All user mappings and container registrations have been deleted")
        
        return {
            "status": "success",
            "message": "Container mappings have been reset successfully",
            "deleted": {
                "user_mappings": user_count,
                "containers": container_count
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resetting container mappings: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Internal server error while resetting container mappings: {str(e)}"
        )


@router.delete("/reset-users")
async def reset_users(confirm: str = ""):
    """
    Delete all registered users from the users table.
    Requires confirmation string 'RESET_ALL_USERS' for safety.
    
    WARNING: This will delete all user records permanently!
    """
    try:
        # Safety check - require explicit confirmation
        if confirm != "RESET_ALL_USERS":
            raise HTTPException(
                status_code=400,
                detail="Confirmation required. Pass confirm='RESET_ALL_USERS' to proceed."
            )
        
        logger.warning("USER RESET REQUESTED - Starting user deletion process")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # Execute reset operations in a transaction
        async with async_db_manager.get_connection() as conn:
            async with conn.transaction():
                # Count records before deletion
                user_count = await conn.fetchval("SELECT COUNT(*) FROM users")
                
                logger.warning(f"Deleting {user_count} user records")
                
                # Delete all users
                await conn.execute("DELETE FROM users")
                logger.info("Deleted all user records")
        
        logger.warning("USER RESET COMPLETED - All user records have been deleted")
        
        return {
            "status": "success",
            "message": "All users have been deleted successfully",
            "deleted": {
                "users": user_count
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resetting users: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Internal server error while resetting users: {str(e)}"
        )


@router.delete("/reset-agent-sessions")
async def reset_agent_sessions(confirm: str = ""):
    """
    Delete all agent sessions from the user_agent_sessions table.
    Requires confirmation string 'RESET_ALL_SESSIONS' for safety.
    
    WARNING: This will delete all session records permanently!
    """
    try:
        # Safety check - require explicit confirmation
        if confirm != "RESET_ALL_SESSIONS":
            raise HTTPException(
                status_code=400,
                detail="Confirmation required. Pass confirm='RESET_ALL_SESSIONS' to proceed."
            )
        
        logger.warning("AGENT SESSIONS RESET REQUESTED - Starting session deletion process")
        
        # 确保数据库连接池已初始化
        await async_db_manager.init_pool()
        
        # Execute reset operations in a transaction
        async with async_db_manager.get_connection() as conn:
            async with conn.transaction():
                # Count records before deletion
                session_count = await conn.fetchval("SELECT COUNT(*) FROM user_agent_sessions")
                
                logger.warning(f"Deleting {session_count} agent session records")
                
                # Delete all agent sessions
                await conn.execute("DELETE FROM user_agent_sessions")
                logger.info("Deleted all agent session records")
        
        logger.warning("AGENT SESSIONS RESET COMPLETED - All session records have been deleted")
        
        return {
            "status": "success",
            "message": "All agent sessions have been deleted successfully",
            "deleted": {
                "sessions": session_count
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resetting agent sessions: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Internal server error while resetting agent sessions: {str(e)}"
        ) 