# =============================================================================
# Memory Management Container - Log Streaming API Router
# =============================================================================
"""
内存处理日志API路由器

这个模块提供了访问内存处理日志的RESTful API端点，支持：
1. 列出所有可用的日志文件
2. 获取特定用户的详细日志内容
3. 系统健康检查

## API端点

### 1. 健康检查
GET /logs/health
- 检查日志系统状态
- 验证目录访问、Redis连接等

### 2. 列出日志文件
GET /logs/memory-processing
查询参数：
- user_id (可选): 按用户ID过滤
- limit (可选): 限制返回数量 (1-100, 默认20)
- sort (可选): 排序方式 ("newest"|"oldest", 默认"newest")

### 3. 获取用户日志
GET /logs/memory-processing/{user_id}
查询参数：
- session_id (可选): 指定会话ID (默认最新)
- stage (可选): 按处理阶段过滤
- include_details (可选): 包含详细的LLM请求/响应日志

## 数据流架构

```
FastAPI Container ──[共享卷]──> Worker Container
     ↓                              ↓
   读取日志                      写入日志
     ↓                              ↓
  返回给前端                   /app/logs/memory_processing/
```

## 文件存储结构

```
/app/logs/memory_processing/
├── memory_processing_YYYYMMDD_HHMMSS_sessionid.jsonl  # 主日志文件
└── users/
    └── {user_id}/
        └── memory_processing_YYYYMMDD_HHMMSS_sessionid.jsonl  # 用户副本
```
"""

import json
import os
import re
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field
import logging

# Setup logging
logger = logging.getLogger(__name__)

# =============================================================================
# Pydantic Models for Request/Response Validation
# =============================================================================

class LogFileInfo(BaseModel):
    """Model for log file information"""
    filename: str = Field(..., description="Log file name")
    path: str = Field(..., description="Full path to the log file")
    size_bytes: int = Field(..., description="File size in bytes")
    timestamp: int = Field(..., description="Unix timestamp of file modification")
    created_time: str = Field(..., description="ISO formatted creation time")
    session_id: str = Field(..., description="Session ID extracted from filename")
    user_id: Optional[str] = Field(None, description="User ID if this is a user-specific file")
    is_user_specific: bool = Field(..., description="Whether this is a user-specific log file")
    date: str = Field(..., description="Date in YYYYMMDD format")
    time: str = Field(..., description="Time in HHMMSS format")

class LogListResponse(BaseModel):
    """Response model for log files list endpoint"""
    total_files: int = Field(..., description="Total number of log files found")
    files: List[LogFileInfo] = Field(..., description="List of log file information")
    filtered_by_user: Optional[str] = Field(None, description="User ID if filtered by user")
    query_timestamp: str = Field(..., description="Timestamp when the query was executed")

class DuplicationCheckLogInfo(BaseModel):
    """Model for duplication check log file information."""
    filename: str = Field(..., description="Log file name")
    path: str = Field(..., description="Full path to the log file")
    size_bytes: int = Field(..., description="File size in bytes")
    session_id: str = Field(..., description="Session ID extracted from filename")
    user_id: str = Field(..., description="User ID")
    timestamp: int = Field(..., description="Unix timestamp of file modification")
    created_time: str = Field(..., description="ISO formatted creation time")

class DuplicationCheckLogListResponse(BaseModel):
    """Response model for duplication check log files list endpoint."""
    total_files: int = Field(..., description="Total number of log files found")
    files: List[DuplicationCheckLogInfo] = Field(..., description="List of log file information")
    user_id: str = Field(..., description="User ID for which logs are listed")
    query_timestamp: str = Field(..., description="Timestamp when the query was executed")

class DuplicationCheckLogResponse(BaseModel):
    """Response model for a single duplication check log file."""
    user_id: str = Field(..., description="User ID")
    session_id: str = Field(..., description="Session ID of the log file")
    found: bool = Field(..., description="Whether a log file was found")
    content: str = Field(..., description="Raw JSONL content of the log file")
    file_info: Optional[DuplicationCheckLogInfo] = Field(None, description="Metadata of the log file")
    query_timestamp: str = Field(..., description="Timestamp when the query was executed")

class LogEntry(BaseModel):
    """Model for a single log entry"""
    timestamp: str = Field(..., description="Log entry timestamp")
    session_id: str = Field(..., description="Session ID")
    task_id: str = Field(..., description="Task ID")
    user_id: Optional[str] = Field(None, description="User ID")
    event: str = Field(..., description="Event type (e.g., 'stage', 'session_start')")
    stage: Optional[str] = Field(None, description="Processing stage")
    stage_name: Optional[str] = Field(None, description="Stage name in uppercase")
    message: str = Field(..., description="Log message")
    data: Optional[Dict[str, Any]] = Field(None, description="Additional log data")
    is_error: Optional[bool] = Field(None, description="Whether this is an error log")
    elapsed_seconds: Optional[float] = Field(None, description="Elapsed time since session start")
    
    # LLM-specific fields
    provider: Optional[str] = Field(None, description="LLM provider (e.g., 'openai')")
    model: Optional[str] = Field(None, description="LLM model name")
    config: Optional[Dict[str, Any]] = Field(None, description="LLM configuration")
    input_conversations_count: Optional[int] = Field(None, description="Number of input conversations")
    input_conversations: Optional[List[Dict[str, Any]]] = Field(None, description="Input conversations data")
    success: Optional[bool] = Field(None, description="Whether LLM request was successful")
    response_time: Optional[float] = Field(None, description="LLM response time in seconds")
    tokens_used: Optional[Dict[str, Any]] = Field(None, description="Token usage information")
    response_content: Optional[str] = Field(None, description="LLM response content")
    start_time: Optional[str] = Field(None, description="Start time for processing")

class ProcessingStatus(BaseModel):
    """Model for processing status from Redis"""
    task_id: str = Field(..., description="Task ID")
    user_id: str = Field(..., description="User ID")
    status: str = Field(..., description="Processing status (success/failed/processing)")
    timestamp: str = Field(..., description="Status timestamp")
    processing_time: Optional[float] = Field(None, description="Processing time in seconds")
    error: Optional[str] = Field(None, description="Error message if failed")
    conversations_processed: Optional[int] = Field(None, description="Number of conversations processed")
    memory_nodes_generated: Optional[int] = Field(None, description="Number of memory nodes generated")
    memory_nodes_stored: Optional[int] = Field(None, description="Number of memory nodes stored")

class RawMemoryLogResponse(BaseModel):
    """Response model for raw memory processing logs"""
    user_id: str = Field(..., description="User ID")
    session_id: Optional[str] = Field(None, description="Session ID from the log file")
    status: Optional[ProcessingStatus] = Field(None, description="Processing status from Redis")
    found: bool = Field(..., description="Whether log file was found")
    content: str = Field(..., description="Raw JSONL content")
    log_file: Optional[str] = Field(None, description="Path to the log file")
    log_count: int = Field(..., description="Number of log entries")
    filtered_stage: Optional[str] = Field(None, description="Stage filter applied")
    query_timestamp: str = Field(..., description="Timestamp when the query was executed")

class ErrorResponse(BaseModel):
    """Model for error responses"""
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Detailed error information")
    timestamp: str = Field(..., description="Error timestamp")

# =============================================================================
# File System Utility Functions
# =============================================================================

# 日志文件路径常量
LOG_BASE_PATH = Path("/app/logs/memory_processing")
LOG_USERS_PATH = LOG_BASE_PATH / "users"
DUPLICATION_LOG_BASE_PATH = Path("/app/logs/duplication_check")

def get_duplication_check_log_files_info(user_id: str) -> List[Dict[str, Any]]:
    """Get information about all duplication check log files for a user."""
    user_log_dir = DUPLICATION_LOG_BASE_PATH / user_id
    if not user_log_dir.exists():
        return []

    files = []
    for file_path in user_log_dir.glob("*.jsonl"):
        try:
            stat = file_path.stat()
            # Extract session_id from filename, e.g., duplication_check_20250712_074730_68155be9.jsonl
            match = re.search(r"duplication_check_\d{8}_\d{6}_([a-f0-9]{8})\.jsonl", file_path.name)
            if match:
                session_id_short = match.group(1)
                # Note: We only have the short session ID here. The full one is inside the log.
                files.append({
                    "filename": file_path.name,
                    "path": str(file_path),
                    "size_bytes": stat.st_size,
                    "session_id": session_id_short, # This is the short 8-char ID
                    "user_id": user_id,
                    "timestamp": int(stat.st_mtime),
                    "created_time": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                })
        except Exception as e:
            logger.warning(f"Failed to process duplication check log file {file_path}: {e}")
    
    files.sort(key=lambda x: x['timestamp'], reverse=True)
    return files


def get_log_files_info() -> List[Dict[str, Any]]:
    """
    Get information about all log files in the memory processing directory.
    
    Returns:
        List of dictionaries containing file information
        
    Raises:
        HTTPException: If directory is inaccessible
    """
    try:
        if not LOG_BASE_PATH.exists():
            logger.warning(f"Log directory does not exist: {LOG_BASE_PATH}")
            return []
        
        files = []
        # 查找所有 .jsonl 文件
        for file_path in LOG_BASE_PATH.glob("*.jsonl"):
            try:
                stat = file_path.stat()
                file_info = parse_log_file_info(str(file_path), int(stat.st_mtime), stat.st_size)
                if file_info:
                    files.append(file_info)
            except Exception as e:
                logger.warning(f"Failed to process file {file_path}: {e}")
                continue
        
        # Sort by timestamp descending (newest first)
        files.sort(key=lambda x: x['timestamp'], reverse=True)
        return files
        
    except Exception as e:
        logger.error(f"Failed to get log files info: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to access log directory: {str(e)}"
        )

def get_user_log_files_info(user_id: str) -> List[Dict[str, Any]]:
    """
    Get information about log files for a specific user.
    
    Args:
        user_id: The user ID to filter by
        
    Returns:
        List of dictionaries containing file information (empty list if none found)
    """
    try:
        user_log_path = LOG_USERS_PATH / user_id
        if not user_log_path.exists():
            logger.info(f"No user-specific log directory found for {user_id}")
            return []
        
        files = []
        # 查找用户特定的 .jsonl 文件
        for file_path in user_log_path.glob("*.jsonl"):
            try:
                stat = file_path.stat()
                file_info = parse_log_file_info(str(file_path), int(stat.st_mtime), stat.st_size, user_id=user_id)
                if file_info:
                    files.append(file_info)
            except Exception as e:
                logger.warning(f"Failed to process user file {file_path}: {e}")
                continue
        
        # Sort by timestamp descending (newest first)
        files.sort(key=lambda x: x['timestamp'], reverse=True)
        return files
        
    except Exception as e:
        logger.error(f"Failed to get user log files info for {user_id}: {e}")
        return []

def read_log_file_content(file_path: str) -> List[Dict[str, Any]]:
    """
    Read and parse the content of a log file.
    
    Args:
        file_path: Path to the log file
        
    Returns:
        List of parsed log entries
        
    Raises:
        HTTPException: If file cannot be read or parsed
    """
    try:
        # 安全路径验证
        file_path_obj = Path(file_path)
        if not file_path_obj.is_absolute():
            file_path_obj = LOG_BASE_PATH / file_path
        
        # 确保文件在允许的路径范围内
        if not str(file_path_obj).startswith(str(LOG_BASE_PATH)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid log file path"
            )
        
        if not file_path_obj.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Log file not found: {file_path}"
            )
        
        # 读取文件内容
        with open(file_path_obj, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if not content.strip():
            logger.warning(f"Log file {file_path} is empty")
            return []
        
        return parse_jsonl_content(content)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to read log file {file_path}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read log file: {str(e)}"
        )

def find_log_files_by_user_id(user_id: str) -> List[Dict[str, Any]]:
    """
    在主目录中查找包含特定用户ID的日志文件
    
    Args:
        user_id: 用户ID
        
    Returns:
        匹配的日志文件信息列表
    """
    try:
        matching_files = []
        
        # 获取所有日志文件
        all_files = get_log_files_info()
        
        for file_data in all_files:
            try:
                # 读取文件前几行来检查是否包含用户ID
                sample_logs = read_log_file_content(file_data['path'])
                if sample_logs and any(log.get('user_id') == user_id for log in sample_logs[:5]):
                    file_data['user_id'] = user_id
                    matching_files.append(file_data)
            except Exception as e:
                logger.warning(f"Failed to check file {file_data['path']} for user {user_id}: {e}")
                continue
        
        return matching_files
        
    except Exception as e:
        logger.error(f"Failed to find log files for user {user_id}: {e}")
        return []

# =============================================================================
# File Parsing Functions
# =============================================================================

def parse_log_file_info(file_path: str, timestamp: int, size: int, user_id: str = None) -> Optional[Dict[str, Any]]:
    """
    Parse log file information from path and metadata.
    
    Args:
        file_path: Full path to the log file
        timestamp: Unix timestamp of file modification
        size: File size in bytes
        user_id: User ID if this is a user-specific file
        
    Returns:
        Dictionary containing parsed file information
    """
    filename = Path(file_path).name
    
    # Parse filename: memory_processing_YYYYMMDD_HHMMSS_sessionid.jsonl
    match = re.match(r'memory_processing_(\d{8})_(\d{6})_([a-f0-9]{8})\.jsonl$', filename)
    
    if not match:
        logger.warning(f"Failed to parse filename format: {filename}")
        return None
    
    date_str, time_str, session_id = match.groups()
    
    try:
        # Parse datetime
        datetime_str = f"{date_str}_{time_str}"
        created_time = datetime.strptime(datetime_str, "%Y%m%d_%H%M%S")
        
        return {
            "filename": filename,
            "path": file_path,
            "size_bytes": size,
            "timestamp": timestamp,
            "created_time": created_time.isoformat(),
            "session_id": session_id,
            "user_id": user_id,
            "is_user_specific": user_id is not None,
            "date": date_str,
            "time": time_str
        }
    except ValueError as e:
        logger.error(f"Failed to parse datetime from filename {filename}: {e}")
        return None

def parse_jsonl_content(content: str) -> List[Dict[str, Any]]:
    """
    Parse JSONL (JSON Lines) content into a list of dictionaries.
    
    Args:
        content: Raw JSONL content as string
        
    Returns:
        List of parsed JSON objects
    """
    logs = []
    for line_num, line in enumerate(content.split('\n'), 1):
        line = line.strip()
        if not line:
            continue
        
        try:
            log_entry = json.loads(line)
            logs.append(log_entry)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON on line {line_num}: {e}")
            continue
    
    return logs

def filter_logs_by_stage(logs: List[Dict[str, Any]], stage: str) -> List[Dict[str, Any]]:
    """
    Filter log entries by processing stage.
    
    Args:
        logs: List of log entries
        stage: Stage name to filter by
        
    Returns:
        Filtered list of log entries
    """
    return [log for log in logs if log.get('stage') == stage]

def extract_user_id_from_logs(logs: List[Dict[str, Any]]) -> Optional[str]:
    """
    Extract user_id from log entries.
    
    Args:
        logs: List of log entries
        
    Returns:
        User ID if found, None otherwise
    """
    for log in logs:
        user_id = log.get('user_id')
        if user_id:
            return user_id
    return None

# =============================================================================
# Router Definition
# =============================================================================

router = APIRouter(tags=["logs"], prefix="/logs")

# =============================================================================
# Health Check and Error Handling
# =============================================================================

@router.get("/health")
async def logs_health_check():
    """
    Health check endpoint for the logs service.
    
    This endpoint verifies that the log system is working properly by:
    - Checking access to log directories
    - Verifying Redis connectivity
    - Counting available log files
    
    **Returns:**
    - Health status and system information
    """
    try:
        health_status = {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "checks": {}
        }
        
        # Test log directory access
        try:
            if LOG_BASE_PATH.exists():
                health_status["checks"]["log_directory"] = {"status": "ok", "message": "Log directory accessible"}
            else:
                health_status["checks"]["log_directory"] = {"status": "error", "message": "Log directory does not exist"}
                health_status["status"] = "degraded"
        except Exception as e:
            health_status["checks"]["log_directory"] = {"status": "error", "message": str(e)}
            health_status["status"] = "degraded"
        
        # Test Redis connectivity
        try:
            from FastAPI.tasks.monitoring_tasks import redis_client
            redis_client.ping()
            health_status["checks"]["redis"] = {"status": "ok", "message": "Redis connection working"}
        except Exception as e:
            health_status["checks"]["redis"] = {"status": "error", "message": f"Redis connection failed: {str(e)}"}
            health_status["status"] = "degraded"
        
        # Count available log files
        try:
            files = get_log_files_info()
            health_status["checks"]["log_files"] = {
                "status": "ok", 
                "message": f"Found {len(files)} log files",
                "count": len(files)
            }
        except Exception as e:
            health_status["checks"]["log_files"] = {"status": "error", "message": str(e)}
            health_status["status"] = "degraded"
        
        return health_status
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(e)
        }

def validate_user_id(user_id: str) -> str:
    """
    Validate and sanitize user ID parameter.
    
    Args:
        user_id: User ID to validate
        
    Returns:
        Sanitized user ID
        
    Raises:
        HTTPException: If user ID is invalid
    """
    if not user_id or not user_id.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User ID cannot be empty"
        )
    
    # Remove any potentially dangerous characters
    sanitized_user_id = re.sub(r'[^a-zA-Z0-9\-_]', '', user_id.strip())
    
    if not sanitized_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User ID contains only invalid characters"
        )
    
    if len(sanitized_user_id) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User ID is too long (max 100 characters)"
        )
    
    return sanitized_user_id

# =============================================================================
# API Endpoints
# =============================================================================

@router.get("/memory-processing", response_model=LogListResponse)
async def list_memory_processing_logs(
    user_id: Optional[str] = Query(None, description="Filter logs by user ID"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of files to return"),
    sort: str = Query("newest", regex="^(newest|oldest)$", description="Sort order (newest/oldest)")
):
    """
    List all available memory processing log files.
    
    This endpoint scans the memory processing log directory and returns
    information about all available log files, optionally filtered by user.
    
    **Query Parameters:**
    - `user_id`: Optional user ID to filter logs for a specific user
    - `limit`: Maximum number of files to return (1-100, default: 20)
    - `sort`: Sort order - 'newest' (default) or 'oldest'
    
    **Returns:**
    - List of log files with metadata including file size, creation time, session ID, etc.
    """
    try:
        query_timestamp = datetime.utcnow().isoformat()
        
        if user_id:
            # Get user-specific logs
            logger.info(f"Fetching logs for user: {user_id}")
            files_data = get_user_log_files_info(user_id)
            
            if not files_data:
                # If no user-specific logs found, also check main directory
                logger.info(f"No user-specific logs found for {user_id}, checking main directory")
                files_data = find_log_files_by_user_id(user_id)
        else:
            # Get all logs
            logger.info("Fetching all memory processing logs")
            files_data = get_log_files_info()
        
        # Apply sorting
        if sort == "oldest":
            files_data.sort(key=lambda x: x['timestamp'])
        else:  # newest (default)
            files_data.sort(key=lambda x: x['timestamp'], reverse=True)
        
        # Apply limit
        limited_files = files_data[:limit]
        
        # Convert to Pydantic models
        log_files = []
        for file_data in limited_files:
            try:
                log_file = LogFileInfo(**file_data)
                log_files.append(log_file)
            except Exception as e:
                logger.warning(f"Failed to create LogFileInfo model for file {file_data.get('path', 'unknown')}: {e}")
                continue
        
        logger.info(f"Successfully retrieved {len(log_files)} log files (total found: {len(files_data)})")
        
        return LogListResponse(
            total_files=len(files_data),
            files=log_files,
            filtered_by_user=user_id,
            query_timestamp=query_timestamp
        )
        
    except Exception as e:
        logger.error(f"Error listing memory processing logs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve log files: {str(e)}"
        )

@router.get("/memory-processing/{user_id}", response_model=RawMemoryLogResponse)
async def get_user_memory_processing_logs(
    user_id: str,
    session_id: Optional[str] = Query(None, description="Specific session ID (default: latest)"),
    stage: Optional[str] = Query(None, description="Filter by processing stage"),
    include_details: bool = Query(False, description="Include detailed LLM request/response logs")
):
    """
    Get detailed memory processing logs for a specific user.
    
    This endpoint retrieves the complete log content for a user's memory processing session,
    returning raw JSONL content for frontend parsing.
    
    **Path Parameters:**
    - `user_id`: The user ID to get logs for
    
    **Query Parameters:**
    - `session_id`: Optional specific session ID (if not provided, uses latest session)
    - `stage`: Optional filter by processing stage (e.g., 'llm_response_received')
    - `include_details`: Whether to include detailed LLM request/response logs
    
    **Returns:**
    - Raw JSONL content with processing status and other metadata.
    """
    try:
        user_id = validate_user_id(user_id)
        query_timestamp = datetime.utcnow().isoformat()
        logger.info(f"Processing raw log request for user: {user_id}")

        from FastAPI.tasks.monitoring_tasks import get_user_memory_processing_status
        
        processing_status = None
        log_file_path = None
        
        try:
            redis_status = get_user_memory_processing_status(user_id)
            if redis_status:
                processing_status = ProcessingStatus(**redis_status)
                log_file_path = redis_status.get('log_file')
                logger.info(f"Found Redis status for user {user_id}: {processing_status.status}")
        except Exception as e:
            logger.warning(f"Failed to get/parse Redis status for user {user_id}: {e}")

        if not log_file_path:
            logger.info(f"No log file path from Redis, searching for user {user_id} log files")
            user_files = get_user_log_files_info(user_id)
            all_files_to_check = user_files + find_log_files_by_user_id(user_id)
            
            # Deduplicate files based on path
            unique_files = {f['path']: f for f in all_files_to_check}.values()
            sorted_files = sorted(list(unique_files), key=lambda x: x['timestamp'], reverse=True)

            if session_id:
                matching_files = [f for f in sorted_files if f['session_id'] == session_id]
                if matching_files:
                    log_file_path = matching_files[0]['path']
            elif sorted_files:
                log_file_path = sorted_files[0]['path']
                session_id = sorted_files[0]['session_id']

        if not log_file_path:
            logger.warning(f"No log files found for user {user_id}")
            return RawMemoryLogResponse(
                user_id=user_id,
                session_id=session_id,
                status=processing_status,
                found=False,
                content="",
                log_file=None,
                log_count=0,
                filtered_stage=stage,
                query_timestamp=query_timestamp,
            )

        logger.info(f"Reading raw log file: {log_file_path}")
        
        try:
            # Securely read file content
            file_path_obj = Path(log_file_path)
            if not str(file_path_obj).startswith(str(LOG_BASE_PATH)):
                 raise HTTPException(status_code=403, detail="Access to log file is forbidden.")
            
            if not file_path_obj.exists():
                raise FileNotFoundError(f"Log file not found at path: {log_file_path}")

            with open(file_path_obj, 'r', encoding='utf-8') as f:
                lines = f.readlines()
        
        except (FileNotFoundError, HTTPException) as e:
             logger.error(f"Could not access log file for {user_id}: {e}")
             return RawMemoryLogResponse(
                user_id=user_id, session_id=session_id, status=processing_status,
                found=False, content="", log_file=log_file_path, log_count=0,
                filtered_stage=stage, query_timestamp=query_timestamp
             )

        filtered_lines = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            try:
                log_entry = json.loads(line)
                if stage and log_entry.get('stage') != stage:
                    continue
                if not include_details and log_entry.get('event') in ['llm_request_detailed', 'llm_response_detailed']:
                    continue
                filtered_lines.append(line)
            except json.JSONDecodeError:
                continue

        if not session_id and filtered_lines:
            try:
                first_log = json.loads(filtered_lines[0])
                if 'session_id' in first_log:
                    session_id = first_log['session_id']
            except (json.JSONDecodeError, IndexError):
                pass

        raw_content = '\n'.join(filtered_lines)
        
        logger.info(f"Successfully processed {len(filtered_lines)} raw log entries for user {user_id}")
        
        return RawMemoryLogResponse(
            user_id=user_id,
            session_id=session_id,
            status=processing_status,
            found=True,
            content=raw_content,
            log_file=log_file_path,
            log_count=len(filtered_lines),
            filtered_stage=stage,
            query_timestamp=query_timestamp,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving raw logs for user {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve user logs: {str(e)}"
        )

# =============================================================================
# Duplication Check Logs
# =============================================================================

@router.get("/duplication-check/{user_id}", response_model=DuplicationCheckLogListResponse)
async def list_duplication_check_logs(user_id: str):
    """List all available duplication check log files for a specific user."""
    try:
        validated_user_id = validate_user_id(user_id)
        files_info = get_duplication_check_log_files_info(validated_user_id)
        
        log_files = [DuplicationCheckLogInfo(**info) for info in files_info]

        return DuplicationCheckLogListResponse(
            total_files=len(log_files),
            files=log_files,
            user_id=validated_user_id,
            query_timestamp=datetime.utcnow().isoformat()
        )
    except Exception as e:
        logger.error(f"Error listing duplication check logs for user {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve duplication check logs: {str(e)}"
        )

@router.get("/duplication-check/{user_id}/{session_id}", response_model=DuplicationCheckLogResponse)
async def get_duplication_check_log_content(user_id: str, session_id: str):
    """Retrieve the raw content of a specific duplication check log file."""
    try:
        validated_user_id = validate_user_id(user_id)
        session_id_short = session_id[:8]
        
        user_log_dir = DUPLICATION_LOG_BASE_PATH / validated_user_id
        
        # Find the file that contains the short session ID
        matching_files = list(user_log_dir.glob(f"*_{session_id_short}.jsonl"))

        if not matching_files:
            return DuplicationCheckLogResponse(
                user_id=validated_user_id,
                session_id=session_id,
                found=False,
                content="",
                file_info=None,
                query_timestamp=datetime.utcnow().isoformat()
            )
            
        log_file_path = matching_files[0]
        
        with open(log_file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        file_info = DuplicationCheckLogInfo(
            filename=log_file_path.name,
            path=str(log_file_path),
            size_bytes=log_file_path.stat().st_size,
            session_id=session_id, # Return the full session ID
            user_id=validated_user_id,
            timestamp=int(log_file_path.stat().st_mtime),
            created_time=datetime.fromtimestamp(log_file_path.stat().st_mtime).isoformat()
        )

        return DuplicationCheckLogResponse(
            user_id=validated_user_id,
            session_id=session_id,
            found=True,
            content=content,
            file_info=file_info,
            query_timestamp=datetime.utcnow().isoformat()
        )
    except Exception as e:
        logger.error(f"Error retrieving duplication check log for user {user_id} and session {session_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve duplication check log: {str(e)}"
        )


# =============================================================================
# Search Logs - Centroids Gate
# =============================================================================

# Constants for search logs
SEARCH_LOG_BASE_PATH = Path("/app/logs/search_logger/centroidsgate")
NODE_SEARCH_LOG_BASE_PATH = Path("/app/logs/search_logger/nodesearch")

class SearchLogResponse(BaseModel):
    """Response model for search logs - returns raw JSONL content"""
    session_id: str = Field(..., description="Search session ID")
    found: bool = Field(..., description="Whether log file was found")
    content: str = Field(..., description="Raw JSONL content")
    file_info: Optional[Dict[str, Any]] = Field(None, description="File metadata")
    query_timestamp: str = Field(..., description="Timestamp when the query was executed")

def get_search_log_files_info() -> List[Dict[str, Any]]:
    """
    Get information about all search log files.
    
    Returns:
        List of dictionaries containing file information
    """
    try:
        if not SEARCH_LOG_BASE_PATH.exists():
            logger.warning(f"Search log directory does not exist: {SEARCH_LOG_BASE_PATH}")
            return []
        
        files = []
        # Look for all .jsonl files
        for file_path in SEARCH_LOG_BASE_PATH.glob("*.jsonl"):
            try:
                stat = file_path.stat()
                file_info = parse_search_log_file_info(str(file_path), int(stat.st_mtime), stat.st_size)
                if file_info:
                    files.append(file_info)
            except Exception as e:
                logger.warning(f"Failed to process search log file {file_path}: {e}")
                continue
        
        # Sort by timestamp descending (newest first)
        files.sort(key=lambda x: x['timestamp'], reverse=True)
        return files
        
    except Exception as e:
        logger.error(f"Failed to get search log files info: {e}")
        return []

def parse_search_log_file_info(file_path: str, timestamp: int, size: int) -> Optional[Dict[str, Any]]:
    """
    Parse search log file information from path and metadata.
    
    Args:
        file_path: Full path to the log file
        timestamp: Unix timestamp of file modification
        size: File size in bytes
        
    Returns:
        Dictionary containing parsed file information
    """
    filename = Path(file_path).name
    
    # Parse filename pattern for centroids gate logs
    # Expected format: centroids_gate_YYYYMMDD_HHMMSS_sessionid.jsonl
    centroids_match = re.match(r'centroids_gate_(\d{8})_(\d{6})_([a-f0-9]{8})\.jsonl$', filename)
    
    if centroids_match:
        date_str, time_str, session_id = centroids_match.groups()
    else:
        # Legacy format: search_YYYYMMDD_HHMMSS_sessionid.jsonl
        search_match = re.match(r'search_(\d{8})_(\d{6})_([a-f0-9]{8})\.jsonl$', filename)
        
        if search_match:
            date_str, time_str, session_id = search_match.groups()
        else:
            # Try fallback pattern without session ID
            fallback_match = re.match(r'(centroids_gate|search)_(\d{8})_(\d{6})\.jsonl$', filename)
            if fallback_match:
                prefix, date_str, time_str = fallback_match.groups()
                session_id = "unknown"
            else:
                # Try any .jsonl file in the search logs directory
                if filename.endswith('.jsonl'):
                    logger.warning(f"Unexpected search log filename format: {filename}")
                    return {
                        "filename": filename,
                        "path": file_path,
                        "size_bytes": size,
                        "timestamp": timestamp,
                        "created_time": datetime.fromtimestamp(timestamp).isoformat(),
                        "log_type": "search"
                    }
                else:
                    return None
    
    try:
        # Parse datetime
        datetime_str = f"{date_str}_{time_str}"
        created_time = datetime.strptime(datetime_str, "%Y%m%d_%H%M%S")
        
        return {
            "filename": filename,
            "path": file_path,
            "size_bytes": size,
            "timestamp": timestamp,
            "created_time": created_time.isoformat(),
            "date": date_str,
            "time": time_str,
            "session_id": session_id,
            "log_type": "search"
        }
    except ValueError as e:
        logger.error(f"Failed to parse datetime from search log filename {filename}: {e}")
        return {
            "filename": filename,
            "path": file_path,
            "size_bytes": size,
            "timestamp": timestamp,
            "created_time": datetime.fromtimestamp(timestamp).isoformat(),
            "log_type": "search"
        }

def read_search_log_file_content(file_path: str) -> List[Dict[str, Any]]:
    """
    Read and parse the content of a search log file.
    
    Args:
        file_path: Path to the search log file
        
    Returns:
        List of parsed log entries
    """
    try:
        # Ensure file path is within allowed directory
        file_path_obj = Path(file_path)
        if not file_path_obj.is_absolute():
            file_path_obj = SEARCH_LOG_BASE_PATH / file_path
        
        if not str(file_path_obj).startswith(str(SEARCH_LOG_BASE_PATH)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid search log file path"
            )
        
        if not file_path_obj.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Search log file not found: {file_path}"
            )
        
        # Read file content
        with open(file_path_obj, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if not content.strip():
            logger.warning(f"Search log file {file_path} is empty")
            return []
        
        return parse_jsonl_content(content)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to read search log file {file_path}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read search log file: {str(e)}"
        )

@router.get("/search/centroids-gate/{search_id}", response_model=SearchLogResponse)
async def get_centroids_gate_search_logs(
    search_id: str,
    user_id: Optional[str] = Query(None, description="Filter by user ID")
):
    """
    Get raw JSONL content for centroids gate search logs.
    
    This endpoint returns the raw JSONL file content for a specific search session,
    allowing the frontend to parse and render the logs with full flexibility.
    
    **Path Parameters:**
    - `search_id`: The search session ID to get logs for
    
    **Query Parameters:**
    - `user_id`: Optional user ID to verify search ownership
    
    **Returns:**
    - Raw JSONL content as string for frontend parsing
    """
    try:
        query_timestamp = datetime.utcnow().isoformat()
        
        logger.info(f"Processing search log request for search_id: {search_id}")
        
        # Get all search log files
        search_files = get_search_log_files_info()
        
        if not search_files:
            logger.info(f"No search log files found for search_id: {search_id}")
            return SearchLogResponse(
                session_id=search_id,
                found=False,
                content="",
                file_info=None,
                query_timestamp=query_timestamp
            )
        
        # Find the file containing this session_id
        matching_content = []
        matching_file_info = None
        
        for file_info in search_files:
            try:
                # Read raw file content
                with open(file_info['path'], 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Check if this file contains our session_id
                if search_id in content:
                    # Filter lines that contain the session_id
                    lines = content.strip().split('\n')
                    for line in lines:
                        if line.strip() and search_id in line:
                            # Verify it's actually the session_id field, not just anywhere in the line
                            try:
                                log_entry = json.loads(line.strip())
                                if log_entry.get('session_id') == search_id:
                                    matching_content.append(line.strip())
                            except json.JSONDecodeError:
                                # Skip malformed lines
                                continue
                    
                    if matching_content:
                        matching_file_info = file_info
                        break
                        
            except Exception as e:
                logger.warning(f"Failed to read search log file {file_info['path']}: {e}")
                continue
        
        if not matching_content:
            logger.info(f"No matching logs found for search_id: {search_id}")
            return SearchLogResponse(
                session_id=search_id,
                found=False,
                content="",
                file_info=None,
                query_timestamp=query_timestamp
            )
        
        # Optional: Verify user_id if provided
        if user_id:
            try:
                # Check first log entry for user verification
                first_log = json.loads(matching_content[0])
                if first_log.get('user_id') and first_log.get('user_id') != user_id:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Search logs belong to different user"
                    )
            except (json.JSONDecodeError, IndexError):
                pass  # Skip verification if can't parse
        
        # Return raw JSONL content
        raw_content = '\n'.join(matching_content)
        
        logger.info(f"Successfully found {len(matching_content)} log entries for search_id {search_id}")
        
        return SearchLogResponse(
            session_id=search_id,
            found=True,
            content=raw_content,
            file_info=matching_file_info,
            query_timestamp=query_timestamp
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving search logs for search_id {search_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve search logs: {str(e)}"
        )


# =============================================================================
# Search Logs - Node Search
# =============================================================================

def get_node_search_log_files_info() -> List[Dict[str, Any]]:
    """
    Get information about all node search log files.
    
    Returns:
        List of dictionaries containing file information
    """
    try:
        if not NODE_SEARCH_LOG_BASE_PATH.exists():
            logger.warning(f"Node search log directory does not exist: {NODE_SEARCH_LOG_BASE_PATH}")
            return []
        
        files = []
        # Look for all .jsonl files
        for file_path in NODE_SEARCH_LOG_BASE_PATH.glob("*.jsonl"):
            try:
                stat = file_path.stat()
                file_info = parse_search_log_file_info(str(file_path), int(stat.st_mtime), stat.st_size)
                if file_info:
                    files.append(file_info)
            except Exception as e:
                logger.warning(f"Failed to process node search log file {file_path}: {e}")
                continue
        
        # Sort by timestamp descending (newest first)
        files.sort(key=lambda x: x['timestamp'], reverse=True)
        return files
        
    except Exception as e:
        logger.error(f"Failed to get node search log files info: {e}")
        return []

@router.get("/search/nodes/{search_id}", response_model=SearchLogResponse)
async def get_node_search_logs(
    search_id: str,
    user_id: Optional[str] = Query(None, description="Filter by user ID")
):
    """
    Get raw JSONL content for node search logs.
    
    This endpoint returns the raw JSONL file content for a specific node search session,
    allowing the frontend to parse and render the logs with full flexibility.
    
    **Path Parameters:**
    - `search_id`: The search session ID to get logs for
    
    **Query Parameters:**
    - `user_id`: Optional user ID to verify search ownership
    
    **Returns:**
    - Raw JSONL content as string for frontend parsing
    """
    try:
        query_timestamp = datetime.utcnow().isoformat()
        
        logger.info(f"Processing node search log request for search_id: {search_id}")
        
        # Get all node search log files
        search_files = get_node_search_log_files_info()
        
        if not search_files:
            logger.info(f"No node search log files found for search_id: {search_id}")
            return SearchLogResponse(
                session_id=search_id,
                found=False,
                content="",
                file_info=None,
                query_timestamp=query_timestamp
            )
        
        # Find the file containing this session_id
        matching_content = []
        matching_file_info = None
        
        for file_info in search_files:
            try:
                # Read raw file content
                with open(file_info['path'], 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Check if this file contains our session_id
                if search_id in content:
                    # Filter lines that contain the session_id
                    lines = content.strip().split('\n')
                    for line in lines:
                        if line.strip() and search_id in line:
                            # Verify it's actually the session_id field, not just anywhere in the line
                            try:
                                log_entry = json.loads(line.strip())
                                if log_entry.get('session_id') == search_id:
                                    matching_content.append(line.strip())
                            except json.JSONDecodeError:
                                # Skip malformed lines
                                continue
                    
                    if matching_content:
                        matching_file_info = file_info
                        break
                        
            except Exception as e:
                logger.warning(f"Failed to read node search log file {file_info['path']}: {e}")
                continue
        
        if not matching_content:
            logger.info(f"No matching node search logs found for search_id: {search_id}")
            return SearchLogResponse(
                session_id=search_id,
                found=False,
                content="",
                file_info=None,
                query_timestamp=query_timestamp
            )
        
        # Optional: Verify user_id if provided
        if user_id:
            try:
                # Check first log entry for user verification
                first_log = json.loads(matching_content[0])
                if first_log.get('user_id') and first_log.get('user_id') != user_id:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Search logs belong to different user"
                    )
            except (json.JSONDecodeError, IndexError):
                pass  # Skip verification if can't parse
        
        # Return raw JSONL content
        raw_content = '\n'.join(matching_content)
        
        logger.info(f"Successfully found {len(matching_content)} log entries for node search_id {search_id}")
        
        return SearchLogResponse(
            session_id=search_id,
            found=True,
            content=raw_content,
            file_info=matching_file_info,
            query_timestamp=query_timestamp
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving node search logs for search_id {search_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve node search logs: {str(e)}"
        )

# =============================================================================
# Search Logs - Query-Based Search
# =============================================================================

class LogSearchRequest(BaseModel):
    """Request model for query-based log search"""
    query: Optional[str] = Field(None, description="Search query to match in logs")
    user_id: Optional[str] = Field(None, description="User ID to filter logs")
    time_range_hours: int = Field(24, ge=1, le=168, description="Time range in hours (1-168)")
    limit: int = Field(10, ge=1, le=50, description="Maximum number of log entries to return")
    log_types: List[str] = Field(["centroids-gate", "node-search"], description="Types of logs to search")

class LogSearchResult(BaseModel):
    """Individual log search result"""
    log_type: str = Field(..., description="Type of log (centroids-gate or node-search)")
    session_id: str = Field(..., description="Session ID")
    user_id: str = Field(..., description="User ID")
    query: str = Field(..., description="Original query")
    timestamp: str = Field(..., description="Log timestamp")
    file_path: str = Field(..., description="Log file path")
    summary: Dict[str, Any] = Field(..., description="Log summary information")

class LogSearchResponse(BaseModel):
    """Response model for query-based log search"""
    total_found: int = Field(..., description="Total number of matching logs")
    results: List[LogSearchResult] = Field(..., description="List of matching log entries")
    search_query: Optional[str] = Field(None, description="Search query used")
    search_user_id: Optional[str] = Field(None, description="User ID filter used")
    time_range_hours: int = Field(..., description="Time range searched")
    query_timestamp: str = Field(..., description="When the search was performed")

def search_logs_by_query(
    query: Optional[str] = None,
    user_id: Optional[str] = None,
    time_range_hours: int = 24,
    limit: int = 10,
    log_types: List[str] = ["centroids-gate", "node-search"]
) -> List[LogSearchResult]:
    """
    Search logs based on query conditions.
    
    Args:
        query: Optional query string to match
        user_id: Optional user ID to filter
        time_range_hours: Time range to search in hours
        limit: Maximum results to return
        log_types: Types of logs to search
        
    Returns:
        List of matching log results
    """
    results = []
    current_time = datetime.utcnow()
    time_threshold = current_time - timedelta(hours=time_range_hours)
    
    try:
        # Search centroids gate logs
        if "centroids-gate" in log_types:
            centroids_files = get_search_log_files_info()
            for file_info in centroids_files:
                file_time = datetime.fromtimestamp(file_info['timestamp'])
                if file_time < time_threshold:
                    continue
                    
                try:
                    with open(file_info['path'], 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    # Parse logs and filter by conditions
                    lines = content.strip().split('\n')
                    for line in lines:
                        if not line.strip():
                            continue
                        try:
                            log_entry = json.loads(line)
                            
                            # Filter by user_id if specified
                            if user_id and log_entry.get('user_id') != user_id:
                                continue
                                
                            # Filter by query if specified
                            if query:
                                log_query = log_entry.get('query', '')
                                if query.lower() not in log_query.lower():
                                    continue
                            
                            # Extract summary information
                            summary = {
                                'event': log_entry.get('event'),
                                'status': log_entry.get('success'),
                                'threshold': log_entry.get('threshold'),
                                'execution_time_ms': log_entry.get('execution_time_ms'),
                                'total_results': log_entry.get('total_results'),
                            }
                            
                            results.append(LogSearchResult(
                                log_type="centroids-gate",
                                session_id=log_entry.get('session_id', ''),
                                user_id=log_entry.get('user_id', ''),
                                query=log_entry.get('query', ''),
                                timestamp=log_entry.get('timestamp', ''),
                                file_path=file_info['path'],
                                summary=summary
                            ))
                            
                        except json.JSONDecodeError:
                            continue
                            
                except Exception as e:
                    logger.warning(f"Failed to read centroids gate log file {file_info['path']}: {e}")
                    continue
        
        # Search node search logs
        if "node-search" in log_types:
            node_search_files = get_node_search_log_files_info()
            for file_info in node_search_files:
                file_time = datetime.fromtimestamp(file_info['timestamp'])
                if file_time < time_threshold:
                    continue
                    
                try:
                    with open(file_info['path'], 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    # Parse logs and filter by conditions
                    lines = content.strip().split('\n')
                    for line in lines:
                        if not line.strip():
                            continue
                        try:
                            log_entry = json.loads(line)
                            
                            # Filter by user_id if specified
                            if user_id and log_entry.get('user_id') != user_id:
                                continue
                                
                            # Filter by query if specified
                            if query:
                                log_query = log_entry.get('query', '')
                                if query.lower() not in log_query.lower():
                                    continue
                            
                            # Extract summary information  
                            summary = {
                                'event': log_entry.get('event'),
                                'success': log_entry.get('success'),
                                'threshold': log_entry.get('threshold'),
                                'execution_time_ms': log_entry.get('execution_time_ms'),
                                'total_results': log_entry.get('total_results'),
                                'final_results_count': log_entry.get('final_results_count'),
                            }
                            
                            results.append(LogSearchResult(
                                log_type="node-search",
                                session_id=log_entry.get('session_id', ''),
                                user_id=log_entry.get('user_id', ''),
                                query=log_entry.get('query', ''),
                                timestamp=log_entry.get('timestamp', ''),
                                file_path=file_info['path'],
                                summary=summary
                            ))
                            
                        except json.JSONDecodeError:
                            continue
                            
                except Exception as e:
                    logger.warning(f"Failed to read node search log file {file_info['path']}: {e}")
                    continue
        
        # Sort by timestamp (newest first) and limit results
        results.sort(key=lambda x: x.timestamp, reverse=True)
        return results[:limit]
        
    except Exception as e:
        logger.error(f"Error searching logs by query: {e}")
        return []

@router.get("/search/query-based", response_model=LogSearchResponse)
async def search_logs_by_query_endpoint(
    query: Optional[str] = Query(None, description="Search query to match in logs"),
    user_id: Optional[str] = Query(None, description="User ID to filter logs"),
    time_range_hours: int = Query(24, ge=1, le=168, description="Time range in hours (1-168)"),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of log entries to return"),
    log_types: str = Query("centroids-gate,node-search", description="Comma-separated log types to search")
):
    """
    Search logs based on flexible query conditions.
    
    This endpoint allows searching across both centroids gate and node search logs
    using various filter conditions like query text, user ID, and time range.
    
    **Query Parameters:**
    - `query`: Optional query string to match in log entries
    - `user_id`: Optional user ID to filter logs for specific user
    - `time_range_hours`: Time range to search in hours (1-168, default: 24)
    - `limit`: Maximum number of results to return (1-50, default: 10)
    - `log_types`: Comma-separated log types (default: "centroids-gate,node-search")
    
    **Returns:**
    - List of matching log entries with summary information
    - Total count and search metadata
    """
    try:
        query_timestamp = datetime.utcnow().isoformat()
        
        # Parse log types
        log_types_list = [t.strip() for t in log_types.split(',') if t.strip()]
        if not log_types_list:
            log_types_list = ["centroids-gate", "node-search"]
        
        logger.info(f"Searching logs: query='{query}', user_id='{user_id}', "
                   f"time_range={time_range_hours}h, limit={limit}, types={log_types_list}")
        
        # Perform the search
        results = search_logs_by_query(
            query=query,
            user_id=user_id, 
            time_range_hours=time_range_hours,
            limit=limit,
            log_types=log_types_list
        )
        
        logger.info(f"Found {len(results)} matching log entries")
        
        return LogSearchResponse(
            total_found=len(results),
            results=results,
            search_query=query,
            search_user_id=user_id,
            time_range_hours=time_range_hours,
            query_timestamp=query_timestamp
        )
        
    except Exception as e:
        logger.error(f"Error in query-based log search endpoint: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to search logs: {str(e)}"
        )