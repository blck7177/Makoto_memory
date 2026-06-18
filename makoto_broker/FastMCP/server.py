#!/usr/bin/env python3
"""
MCP Tool Server for Agent Memory
Provides tools to interact with the test_agent_memory API
"""

import asyncio
import logging
import requests
import time
from datetime import datetime
from typing import Any, Dict, List, Optional
from fastmcp import FastMCP

# Setup logging with timestamp
logging.basicConfig(
    level=logging.INFO,
    format='⏱️  [%(asctime)s.%(msecs)03d] %(name)s - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

# Configuration
CONTAINER_URL = "http://localhost:9000"
DEFAULT_USER_ID = "8f38b01d-fed5-4ddd-80bd-4474f8f12163"

# Create FastMCP server instance
mcp = FastMCP("agent-memory-mcp-server")


@mcp.tool()
def search_agent_memory(query: str, user_id: str, limit: int = 10, min_score: float = 0.7) -> Dict[str, Any]:
    """
    Search my personal memories and experiences.
    
    This tool searches through my own memories, experiences, and knowledge
    about myself. I have stored memories about my identity, preferences,
    past experiences, and personal information. Use this to help me recall
    information about myself.
    
    Args:
        query (str): A first-person question to search for in my memories (MUST be in first-person question form, e.g., "What is my name?", "What do I like?", "Where am I located?", "What happened to me yesterday?")
        user_id (str): The unique identifier of the user (REQUIRED)
        limit (int): Maximum number of results to return (default: 10)
        min_score (float): Minimum similarity score threshold (default: 0.7)
        
    Returns:
        Dict containing:
        - status (str): Search status (success/no_results/error)
        - results (List): List of matching memories with scores and content
        - count (int): Number of results found
        - timestamp (str): When the search was performed
    """
    # 记录MCP服务器收到请求的时间
    request_time = time.time()
    logger.info(f"[MCP-T2] 收到工具调用请求 - Tool: search_agent_memory")
    logger.info(f"[MCP-T2] 请求参数 - user_id: {user_id}, query: {query}, limit: {limit}, min_score: {min_score}")
    
    # Validate user_id
    if not user_id or not user_id.strip():
        return {
            "status": "error",
            "results": [],
            "count": 0,
            "message": "User ID is required and cannot be empty",
            "timestamp": datetime.now().isoformat()
        }
    
    # Validate that query is a question
    query = query.strip()
    if not query:
        return {
            "status": "error",
            "results": [],
            "count": 0,
            "message": "Query cannot be empty",
            "timestamp": datetime.now().isoformat()
        }
    
    # Check if query is in question form (simple check for question marks or question words)
    question_words = ['what', 'who', 'where', 'when', 'why', 'how', 'which', 'whose', 'whom', 'is', 'are', 'do', 'does', 'did', 'can', 'could', 'will', 'would', 'should', 'have', 'has', 'had']
    is_question = query.endswith('?') or query.lower().split()[0] in question_words if query.split() else False
    
    if not is_question:
        logger.warning(f"Query '{query}' does not appear to be in question form")
        # Add a question mark if it seems like it should be a question
        if any(query.lower().startswith(word) for word in question_words[:9]):  # Check main question words
            query = query + "?"
            logger.info(f"Modified query to: {query}")
    
    # 记录向容器发送请求的时间
    container_request_time = time.time()
    logger.info(f"[MCP] 向容器发送请求 - URL: {CONTAINER_URL}/test_agent_memory/search")
    
    try:
        response = requests.post(
            f"{CONTAINER_URL}/test_agent_memory/search",
            json={
                "user_id": user_id,
                "query": query,
                "limit": limit,
                "min_score": min_score
            },
            timeout=30
        )
        
        # 记录从容器收到响应的时间
        container_response_time = time.time()
        container_duration = container_response_time - container_request_time
        logger.info(f"[MCP] 从容器收到响应 - 耗时: {container_duration:.3f}秒")
        
        if response.status_code == 200:
            result = response.json()
            logger.info(f"[MCP] 搜索成功 - 找到 {result.get('count', 0)} 条结果")
            
            # 记录MCP服务器返回结果的时间
            response_time = time.time()
            total_duration = response_time - request_time
            logger.info(f"[MCP-T3] 返回工具调用结果 - 总耗时: {total_duration:.3f}秒")
            
            return {
                **result,
                "timestamp": datetime.now().isoformat(),
                "_timing": {
                    "mcp_request_received": request_time,
                    "container_request_sent": container_request_time,
                    "container_response_received": container_response_time,
                    "mcp_response_sent": response_time,
                    "container_duration": container_duration,
                    "total_duration": total_duration
                }
            }
        else:
            logger.error(f"Container returned error {response.status_code}: {response.text}")
            return {
                "status": "error",
                "results": [],
                "count": 0,
                "message": f"Container returned error {response.status_code}",
                "error": response.text,
                "timestamp": datetime.now().isoformat()
            }
            
    except requests.RequestException as e:
        logger.error(f"Failed to connect to container: {str(e)}")
        return {
            "status": "error",
            "results": [],
            "count": 0,
            "message": "Failed to connect to container",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"Unexpected error during memory search: {str(e)}")
        return {
            "status": "error",
            "results": [],
            "count": 0,
            "message": "An unexpected error occurred",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }


# Resources
@mcp.resource("server://info")
def server_info() -> str:
    """Get detailed server information"""
    info_data = {
        "name": "agent-memory-mcp-server",
        "description": "MCP server for agent memory management with Qdrant vector database",
        "version": "2.0.0",
        "container_url": CONTAINER_URL,
        "default_user_id": DEFAULT_USER_ID,
        "created": datetime.now().isoformat(),
        "capabilities": {
            "tools": ["search_agent_memory"],
            "resources": ["server://info", "server://status", "server://health"]
        },
        "tool_info": {
            "search_agent_memory": {
                "description": "Search my personal memories and experiences about myself",
                "parameters": {
                    "query": "Required - A first-person question about my memories (e.g., 'What is my name?', 'Where am I located?', 'What are my hobbies?')",
                    "user_id": "Required - User identifier",
                    "limit": "Optional - Max results (default: 10)",
                    "min_score": "Optional - Min similarity score (default: 0.7)"
                }
            }
        }
    }
    return str(info_data)


@mcp.resource("server://status")
def server_status() -> str:
    """Get the current server status"""
    # Check container health
    container_healthy = False
    try:
        response = requests.get(f"{CONTAINER_URL}/test_agent_memory/health", timeout=5)
        container_healthy = response.status_code == 200
    except:
        pass
    
    status_data = {
        "status": "running",
        "timestamp": datetime.now().isoformat(),
        "container_connection": "healthy" if container_healthy else "unavailable",
        "container_url": CONTAINER_URL,
        "health": "healthy" if container_healthy else "degraded"
    }
    return str(status_data)


@mcp.resource("server://health")
def health_check() -> str:
    """Perform comprehensive health check"""
    checks = {
        "mcp_server": "healthy",
        "container_api": "unknown",
        "test_agent_memory": "unknown"
    }
    
    # Check container API
    try:
        response = requests.get(f"{CONTAINER_URL}/test_agent_memory/health", timeout=5)
        if response.status_code == 200:
            checks["container_api"] = "healthy"
            result = response.json()
            if result.get("status") == "healthy":
                checks["test_agent_memory"] = "healthy"
        else:
            checks["container_api"] = "unhealthy"
    except Exception as e:
        checks["container_api"] = f"error: {str(e)}"
    
    overall_health = "healthy" if all(v == "healthy" for v in checks.values()) else "degraded"
    
    return str({
        "overall": overall_health,
        "checks": checks,
        "timestamp": datetime.now().isoformat()
    })


if __name__ == "__main__":
    logger.info("Starting Agent Memory MCP Server...")
    logger.info(f"Connecting to container at: {CONTAINER_URL}")
    logger.info(f"Default user ID: {DEFAULT_USER_ID}")
    
    # Test container connection
    try:
        response = requests.get(f"{CONTAINER_URL}/test_agent_memory/health", timeout=5)
        if response.status_code == 200:
            logger.info("✓ Successfully connected to container API")
        else:
            logger.warning(f"Container API returned status {response.status_code}")
    except Exception as e:
        logger.warning(f"Could not connect to container API: {e}")
        logger.warning("Server will start anyway, but tools may not work until container is available")
    
    mcp.run(transport='streamable-http', host='0.0.0.0', port=8090, path='/mcp')