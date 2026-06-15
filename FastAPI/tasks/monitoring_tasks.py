# =============================================================================
# Memory Management Container - Monitoring Tasks
# =============================================================================

import logging
import redis
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from celery import current_task
from FastAPI.celery_app import app

# Database clients
import psycopg2
from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import UnexpectedResponse

# Add parent directory to path for imports
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from database.sql_model import ConversationModel
from core.conversation_extractor import ConversationExtractor
from core.Memory_Generation.memory_graph_new import create_memory_graph
from core.Memory_Generation.memory_log_writer import (
    save_memory_processing_logs,
    save_memory_processing_error_logs
)

# Setup logging
logger = logging.getLogger(__name__)

# Redis client for storing health check results
redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)

# =============================================================================
# Database Health Check Functions
# =============================================================================

def check_qdrant_health(host: str = "qdrant", port: int = 6333) -> Dict[str, Any]:
    """
    Check Qdrant database health
    
    Args:
        host (str): Qdrant host
        port (int): Qdrant port
        
    Returns:
        Dict containing health status
    """
    status = {
        "service": "qdrant",
        "healthy": False,
        "error": None,
        "response_time": None,
        "collections_count": 0,
        "checked_at": datetime.utcnow().isoformat()
    }
    
    try:
        start_time = datetime.utcnow()
        
        # Create client and test connection
        client = QdrantClient(host=host, port=port, timeout=5.0)
        
        # Test basic operations
        collections = client.get_collections()
        status["collections_count"] = len(collections.collections)
        
        # Calculate response time
        end_time = datetime.utcnow()
        status["response_time"] = (end_time - start_time).total_seconds()
        
        status["healthy"] = True
        logger.debug(f"Qdrant health check passed: {status['collections_count']} collections")
        
    except Exception as e:
        status["error"] = str(e)
        logger.warning(f"Qdrant health check failed: {e}")
    
    return status

def check_postgres_health(host: str, port: int, database: str, user: str = "postgres") -> Dict[str, Any]:
    """
    Check PostgreSQL database health
    
    Args:
        host (str): PostgreSQL host
        port (int): PostgreSQL port
        database (str): Database name
        user (str): Database user
        
    Returns:
        Dict containing health status
    """
    status = {
        "service": f"postgres-{database}",
        "database": database,
        "healthy": False,
        "error": None,
        "response_time": None,
        "version": None,
        "checked_at": datetime.utcnow().isoformat()
    }
    
    try:
        start_time = datetime.utcnow()
        
        # Connect to database
        conn = psycopg2.connect(
            host=host,
            port=port,
            database=database,
            user=user,
            connect_timeout=5
        )
        
        with conn.cursor() as cursor:
            # Test basic query
            cursor.execute("SELECT version();")
            version = cursor.fetchone()
            status["version"] = version[0] if version else "Unknown"
            
            # Test table count
            cursor.execute("""
                SELECT COUNT(*) 
                FROM information_schema.tables 
                WHERE table_schema = 'public';
            """)
            table_count = cursor.fetchone()
            status["table_count"] = table_count[0] if table_count else 0
        
        conn.close()
        
        # Calculate response time
        end_time = datetime.utcnow()
        status["response_time"] = (end_time - start_time).total_seconds()
        
        status["healthy"] = True
        logger.debug(f"PostgreSQL ({database}) health check passed")
        
    except Exception as e:
        status["error"] = str(e)
        logger.warning(f"PostgreSQL ({database}) health check failed: {e}")
    
    return status

def check_redis_health(host: str = "redis", port: int = 6379) -> Dict[str, Any]:
    """
    Check Redis health
    
    Args:
        host (str): Redis host
        port (int): Redis port
        
    Returns:
        Dict containing health status
    """
    status = {
        "service": "redis",
        "healthy": False,
        "error": None,
        "response_time": None,
        "info": None,
        "checked_at": datetime.utcnow().isoformat()
    }
    
    try:
        start_time = datetime.utcnow()
        
        # Create Redis client
        r = redis.Redis(host=host, port=port, db=0, decode_responses=True, socket_timeout=5)
        
        # Test ping
        r.ping()
        
        # Get basic info
        info = r.info()
        status["info"] = {
            "version": info.get("redis_version", "Unknown"),
            "connected_clients": info.get("connected_clients", 0),
            "used_memory": info.get("used_memory", 0),
            "uptime_in_seconds": info.get("uptime_in_seconds", 0)
        }
        
        # Calculate response time
        end_time = datetime.utcnow()
        status["response_time"] = (end_time - start_time).total_seconds()
        
        status["healthy"] = True
        logger.debug("Redis health check passed")
        
    except Exception as e:
        status["error"] = str(e)
        logger.warning(f"Redis health check failed: {e}")
    
    return status

def check_mongodb_health(host: str = "mongodb", port: int = 27017) -> Dict[str, Any]:
    """
    Check MongoDB health
    
    Args:
        host (str): MongoDB host
        port (int): MongoDB port
        
    Returns:
        Dict containing health status
    """
    from pymongo import MongoClient
    from pymongo.errors import ServerSelectionTimeoutError, ConnectionFailure
    
    status = {
        "service": "mongodb",
        "healthy": False,
        "error": None,
        "response_time": None,
        "database": "memory_db",
        "collections_count": 0,
        "total_documents": 0,
        "task_stats": {},
        "checked_at": datetime.utcnow().isoformat()
    }
    
    try:
        start_time = datetime.utcnow()
        
        # Create MongoDB client with timeout
        client = MongoClient(
            host=host,
            port=port,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000
        )
        
        # Test connection with ping
        client.admin.command('ping')
        
        # Get database
        db = client['memory_db']
        
        # Get collections count
        collections = db.list_collection_names()
        status["collections_count"] = len(collections)
        
        # Get total documents count and task statistics
        total_docs = 0
        task_stats = {"pending": 0, "completed": 0, "failed": 0}
        
        for collection_name in collections:
            if collection_name.endswith('_tasks'):
                collection = db[collection_name]
                count = collection.count_documents({})
                total_docs += count
                
                # Get task status counts
                pending = collection.count_documents({"status.state": "pending"})
                completed = collection.count_documents({"status.state": "completed"})
                failed = collection.count_documents({"status.state": "failed"})
                
                task_stats["pending"] += pending
                task_stats["completed"] += completed
                task_stats["failed"] += failed
        
        status["total_documents"] = total_docs
        status["task_stats"] = task_stats
        
        # Calculate response time
        end_time = datetime.utcnow()
        status["response_time"] = (end_time - start_time).total_seconds()
        
        status["healthy"] = True
        logger.debug(f"MongoDB health check passed: {status['collections_count']} collections, {total_docs} documents")
        
        client.close()
        
    except (ServerSelectionTimeoutError, ConnectionFailure) as e:
        status["error"] = f"Connection failed: {str(e)}"
        logger.warning(f"MongoDB health check failed: {e}")
    except Exception as e:
        status["error"] = str(e)
        logger.warning(f"MongoDB health check failed: {e}")
    
    return status

# =============================================================================
# Celery Tasks
# =============================================================================

@app.task(bind=True, name='monitoring_tasks.database_health_check')
def database_health_check(self) -> Dict[str, Any]:
    """
    Comprehensive database health check task
    Checks Qdrant, PostgreSQL Vector, PostgreSQL Conversation, and Redis
    
    Returns:
        Dict containing health status for all databases
    """
    try:
        logger.info("Starting database health check...")
        
        task_id = self.request.id
        
        # Record last run time for Beat scheduling
        redis_client.set(f"beat_task_last_run:{self.name}", datetime.utcnow().isoformat())
        
        # Check all databases
        health_results = {
            "task_id": task_id,
            "timestamp": datetime.utcnow().isoformat(),
            "overall_healthy": True,
            "services": {}
        }
        
        # Check Qdrant
        qdrant_status = check_qdrant_health()
        health_results["services"]["qdrant"] = qdrant_status
        if not qdrant_status["healthy"]:
            health_results["overall_healthy"] = False
        
        # PostgreSQL Vector DB removed - no longer checking
        # Vector functionality now handled by Qdrant only
        
        # Check PostgreSQL Conversation DB
        postgres_conversation_status = check_postgres_health(
            host="postgres-conversation",
            port=5432,
            database="conversation_db"
        )
        health_results["services"]["postgres_conversation"] = postgres_conversation_status
        if not postgres_conversation_status["healthy"]:
            health_results["overall_healthy"] = False
        
        # Check Redis
        redis_status = check_redis_health()
        health_results["services"]["redis"] = redis_status
        if not redis_status["healthy"]:
            health_results["overall_healthy"] = False
        
        # Check MongoDB
        mongodb_status = check_mongodb_health()
        health_results["services"]["mongodb"] = mongodb_status
        if not mongodb_status["healthy"]:
            health_results["overall_healthy"] = False
        
        # Store results in Redis with expiration
        redis_key = "health_check:latest"
        redis_client.setex(
            redis_key,
            timedelta(minutes=5),  # Expire after 5 minutes
            json.dumps(health_results)
        )
        
        # Also store in historical data
        historical_key = f"health_check:history:{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        redis_client.setex(
            historical_key,
            timedelta(hours=24),  # Keep history for 24 hours
            json.dumps(health_results)
        )
        
        logger.info(f"Database health check completed. Overall healthy: {health_results['overall_healthy']}")
        
        return health_results
        
    except Exception as e:
        error_result = {
            "task_id": self.request.id,
            "timestamp": datetime.utcnow().isoformat(),
            "overall_healthy": False,
            "error": str(e),
            "services": {}
        }
        
        # Store error result
        redis_key = "health_check:latest"
        redis_client.setex(
            redis_key,
            timedelta(minutes=5),
            json.dumps(error_result)
        )
        
        logger.error(f"Database health check failed: {e}")
        raise


@app.task(bind=True, name='monitoring_tasks.system_health_check')
def system_health_check(self) -> Dict[str, Any]:
    """
    Comprehensive system health check (existing task, enhanced)
    
    Returns:
        Dict containing system health status
    """
    try:
        logger.info("Starting system health check...")
        
        task_id = self.request.id
        
        # Run database health check
        db_health = database_health_check()
        
        # Add system-level information
        result = {
            "task_id": task_id,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "completed",
            "system_healthy": db_health.get("overall_healthy", False),
            "database_health": db_health,
            "celery_workers": {
                "active": True,  # If this task is running, celery is working
                "task_id": task_id
            }
        }
        
        logger.info(f"System health check completed. System healthy: {result['system_healthy']}")
        return result
        
    except Exception as e:
        logger.error(f"System health check failed: {e}")
        self.retry(countdown=60, max_retries=3)
        raise


# =============================================================================
# Utility Functions
# =============================================================================

def get_latest_health_check() -> Optional[Dict[str, Any]]:
    """
    Get the latest health check results from Redis
    
    Returns:
        Dict containing latest health check results or None if not available
    """
    try:
        result = redis_client.get("health_check:latest")
        if result:
            return json.loads(result)
        return None
    except Exception as e:
        logger.error(f"Error retrieving latest health check: {e}")
        return None


def get_health_check_history(hours: int = 24) -> List[Dict[str, Any]]:
    """
    Get health check history for the specified number of hours
    
    Args:
        hours (int): Number of hours to look back
        
    Returns:
        List of health check results
    """
    try:
        pattern = "health_check:history:*"
        keys = redis_client.keys(pattern)
        
        history = []
        for key in keys:
            result = redis_client.get(key)
            if result:
                history.append(json.loads(result))
        
        # Sort by timestamp
        history.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        
        return history
        
    except Exception as e:
        logger.error(f"Error retrieving health check history: {e}")
        return []


def should_trigger_keyword_recommendation(user_id: str, has_new_conversations: bool) -> bool:
    """
    Determine if keyword recommendation should be triggered for a user
    
    Args:
        user_id: User identifier
        has_new_conversations: Whether user has new conversations since last check
    
    Returns:
        bool: True if recommendation should be triggered
    """
    # Check time interval
    last_update_key = f"keyword_recommendation_last_update:{user_id}"
    last_update = redis_client.get(last_update_key)
    
    if last_update:
        try:
            last_time = datetime.fromisoformat(last_update)
            hours_passed = (datetime.now() - last_time).total_seconds() / 3600
            
            # Need more than 12 hours AND new conversations
            return hours_passed >= 12 and has_new_conversations
        except Exception as e:
            logger.warning(f"[Podcast Keywords] Error parsing last update time for {user_id}: {e}")
            # If error parsing time, trigger if has new conversations
            return has_new_conversations
    
    # If never generated before and has conversations, trigger
    return has_new_conversations


@app.task(bind=True, name='monitoring_tasks.user_statistics_scan')
def user_statistics_scan(self) -> Dict[str, Any]:
    """
    Scan conversation database and collect user statistics
    Runs every 10 seconds to keep user conversation statistics up-to-date
    
    Returns:
        Dict containing user statistics and task information
    """
    try:
        logger.info("Starting user statistics scan...")
        
        task_id = self.request.id
        start_time = datetime.utcnow()
        
        # Record last run time for Beat scheduling
        redis_client.set(f"beat_task_last_run:{self.name}", start_time.isoformat())
        
        # Initialize conversation model
        conversation_model = ConversationModel()
        
        # Get user statistics from database
        user_stats = conversation_model.get_user_conversation_statistics()
        
        # Log scan start (only log to standard logger, not memory processing logger)
        total_users = user_stats.get('total_users', 0)
        logger.info(f"Starting scan for {total_users} users")
        
        # Check for trigger conditions and dispatch memory processing tasks
        users_to_process = []
        for user_stat in user_stats.get('user_stats', []):
            user_id = user_stat['user_id']
            current_unprocessed = user_stat.get('unprocessed_conversations', 0)
            
            # Get previous unprocessed count from Redis
            previous_key = f"user_unprocessed_count:{user_id}"
            previous_unprocessed = redis_client.get(previous_key)
            previous_count = int(previous_unprocessed) if previous_unprocessed else 0
            
            # Get batch size from environment variable
            batch_size = int(os.getenv('MEMORY_BATCH_SIZE', '20'))
            
            # Check if user has enough unprocessed conversations
            if current_unprocessed >= batch_size:
                # Check if user is not already being processed
                processing_status = redis_client.get(f"memory_processing:{user_id}:status")
                if processing_status != "processing":
                    users_to_process.append(user_id)
                    # Log user discovery (use standard logger)
                    logger.info(f"User {user_id} discovered for processing: {previous_count} -> {current_unprocessed} unprocessed conversations")
                    logger.info(f"User {user_id} has {current_unprocessed} unprocessed conversations "
                               f"(was {previous_count}) - triggering memory processing")
                else:
                    # Log when user has enough conversations but is still being processed
                    logger.info(f"User {user_id} has {current_unprocessed} unprocessed conversations but is still being processed")
            
            # Update Redis with current count
            redis_client.set(previous_key, current_unprocessed)
            
            # Check if should trigger keyword recommendation
            # Consider new conversations if count increased OR user has any unprocessed conversations
            has_new_conversations = (current_unprocessed > previous_count) or (previous_count == 0 and current_unprocessed > 0)
            if should_trigger_keyword_recommendation(user_id, has_new_conversations):
                try:
                    task = generate_podcast_keyword_recommendation.apply_async(
                        args=[user_id], 
                        queue='search_queue'
                    )
                    logger.info(f"[Podcast Keywords] Triggered keyword recommendation task {task.id} for user {user_id}")
                except Exception as e:
                    logger.error(f"[Podcast Keywords] Failed to trigger keyword recommendation for user {user_id}: {e}")
        
        # Trigger memory processing for qualifying users
        triggered_tasks = []
        for user_id in users_to_process:
            try:
                task = process_user_memory.apply_async(args=[user_id], queue='conversation_queue')
                triggered_tasks.append({
                    "user_id": user_id,
                    "task_id": task.id,
                    "status": "triggered"
                })
                # Log task trigger (use standard logger)
                logger.info(f"Memory processing task {task.id} triggered for user {user_id}")
                logger.info(f"Triggered memory processing task {task.id} for user {user_id}")
            except Exception as e:
                logger.error(f"Failed to trigger memory processing for user {user_id}: {e}")
                triggered_tasks.append({
                    "user_id": user_id,
                    "task_id": None,
                    "status": "failed",
                    "error": str(e)
                })
        
        # Calculate response time
        end_time = datetime.utcnow()
        response_time = (end_time - start_time).total_seconds()
        
        # Prepare result with metadata
        result = {
            "task_id": task_id,
            "timestamp": end_time.isoformat(),
            "response_time": response_time,
            "status": "completed",
            "statistics": user_stats,
            "memory_processing_triggered": len(triggered_tasks),
            "triggered_tasks": triggered_tasks
        }
        
        # Store results in Redis with expiration
        redis_key = "user_statistics:latest"
        redis_client.setex(
            redis_key,
            timedelta(minutes=10),  # Expire after 10 minutes
            json.dumps(result, default=str)  # default=str to handle datetime serialization
        )
        
        # Also store in historical data (keep last 24 hours)
        historical_key = f"user_statistics:history:{end_time.strftime('%Y%m%d_%H%M%S')}"
        redis_client.setex(
            historical_key,
            timedelta(hours=24),  # Keep history for 24 hours
            json.dumps(result, default=str)
        )
        
        # Clean up old historical data to prevent memory bloat
        _cleanup_old_user_statistics()
        
        logger.info(f"User statistics scan completed in {response_time:.3f}s. "
                   f"Found {user_stats.get('total_users', 0)} users, "
                   f"{user_stats.get('total_conversations', 0)} conversations")
        
        return result
        
    except Exception as e:
        error_result = {
            "task_id": self.request.id,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "failed",
            "error": str(e),
            "statistics": {
                "total_users": 0,
                "total_conversations": 0,
                "user_stats": [],
                "error": str(e)
            }
        }
        
        # Store error result
        redis_key = "user_statistics:latest"
        redis_client.setex(
            redis_key,
            timedelta(minutes=10),
            json.dumps(error_result, default=str)
        )
        
        logger.error(f"User statistics scan failed: {e}")
        raise


def _cleanup_old_user_statistics():
    """
    Clean up old user statistics historical data to prevent memory bloat
    Keeps only the last 24 hours of data
    """
    try:
        pattern = "user_statistics:history:*"
        keys = redis_client.keys(pattern)
        
        if not keys:
            return
        
        # Extract timestamps and sort
        key_timestamps = []
        for key in keys:
            try:
                # Extract timestamp from key format: user_statistics:history:20240101_123456
                timestamp_str = key.split(':')[-1]
                timestamp = datetime.strptime(timestamp_str, '%Y%m%d_%H%M%S')
                key_timestamps.append((key, timestamp))
            except (ValueError, IndexError):
                # Delete malformed keys
                redis_client.delete(key)
        
        # Sort by timestamp (newest first)
        key_timestamps.sort(key=lambda x: x[1], reverse=True)
        
        # Keep only last 24 hours and limit to 720 entries (24 hours * 30 entries/hour)
        cutoff_time = datetime.utcnow() - timedelta(hours=24)
        max_entries = 720
        
        keys_to_delete = []
        for i, (key, timestamp) in enumerate(key_timestamps):
            if i >= max_entries or timestamp < cutoff_time:
                keys_to_delete.append(key)
        
        # Delete old keys
        if keys_to_delete:
            redis_client.delete(*keys_to_delete)
            logger.debug(f"Cleaned up {len(keys_to_delete)} old user statistics entries")
            
    except Exception as e:
        logger.error(f"Error cleaning up old user statistics: {e}")


def get_latest_user_statistics() -> Optional[Dict[str, Any]]:
    """
    Get the latest user statistics from Redis
    
    Returns:
        Dict containing latest user statistics or None if not available
    """
    try:
        result = redis_client.get("user_statistics:latest")
        if result:
            return json.loads(result)
        return None
    except Exception as e:
        logger.error(f"Error retrieving latest user statistics: {e}")
        return None


def get_user_statistics_history(hours: int = 24) -> List[Dict[str, Any]]:
    """
    Get user statistics history for the specified number of hours
    
    Args:
        hours (int): Number of hours to look back
        
    Returns:
        List of user statistics results
    """
    try:
        pattern = "user_statistics:history:*"
        keys = redis_client.keys(pattern)
        
        history = []
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        
        for key in keys:
            try:
                # Extract timestamp from key
                timestamp_str = key.split(':')[-1]
                timestamp = datetime.strptime(timestamp_str, '%Y%m%d_%H%M%S')
                
                if timestamp >= cutoff_time:
                    result = redis_client.get(key)
                    if result:
                        history.append(json.loads(result))
            except (ValueError, IndexError):
                continue
        
        # Sort by timestamp
        history.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        
        return history
        
    except Exception as e:
        logger.error(f"Error retrieving user statistics history: {e}")
        return []


@app.task(bind=True, name='monitoring_tasks.process_user_memory')
def process_user_memory(self, user_id: str) -> Dict[str, Any]:
    """
    Process unprocessed conversations for a specific user to generate memory data.
    The batch size is configurable via MEMORY_BATCH_SIZE environment variable (default: 20).
    
    Args:
        user_id (str): The user ID to process memory for
        
    Returns:
        Dict containing processing results and metadata
    """
    task_id = self.request.id
    start_time = datetime.utcnow()
    
    # Record task start in Redis
    redis_client.set(f"memory_processing:{user_id}:status", "processing")
    redis_client.set(f"memory_processing:{user_id}:task_id", task_id)
    redis_client.set(f"memory_processing:{user_id}:start_time", start_time.isoformat())
    
    try:
        
        # ========================================================
        # STEP 1: Extract conversations
        # ========================================================
        # Get batch size from environment variable
        batch_size = int(os.getenv('MEMORY_BATCH_SIZE', '20'))
        
        conversation_extractor = ConversationExtractor()
        conversations = conversation_extractor.get_unprocessed_conversations(user_id, batch_size)
        
        if not conversations:
            result = {
                "task_id": task_id,
                "user_id": user_id,
                "status": "no_conversations",
                "message": "No unprocessed conversations found",
                "timestamp": datetime.utcnow().isoformat(),
                "conversations_processed": 0,
                "memory_nodes_generated": 0,
                "memory_nodes_stored": 0
            }
            redis_client.set(f"memory_processing:{user_id}:status", "completed")
            redis_client.setex(
                f"memory_processing:{user_id}:latest",
                timedelta(hours=24),
                json.dumps(result, default=str)
            )
            return result
        
        # Validate conversation data
        if not conversation_extractor.validate_conversation_data(conversations):
            raise ValueError("Conversation data validation failed")
        
        # ========================================================
        # STEP 2: Format conversations for processing
        # ========================================================
        formatted_conversations = conversation_extractor.format_conversations_for_processing(conversations)
        if not formatted_conversations:
            raise ValueError("Failed to format conversations for processing")
        
        # ========================================================
        # STEP 3: Complete Memory Processing (LangGraph Method)
        # ========================================================
        # Initialize Memory Processing Graph
        memory_graph = create_memory_graph(user_id=user_id)
        
        # Use the new LangGraph-based method for complete memory processing
        # This handles: LLM processing, parsing, duplication checking, Qdrant storage, SQL storage
        memory_processing_result = asyncio.run(memory_graph.process_conversations(
            conversations=formatted_conversations
        ))
        
        # Check if memory processing was successful
        if not memory_processing_result.get("success", False):
            processing_errors = memory_processing_result.get("errors", [])
            raise Exception(f"Memory processing failed: {processing_errors}")
        
        # ========================================================
        # STEP 4: Mark conversations as processed
        # ========================================================
        conversation_ids = conversation_extractor.get_conversation_ids(conversations)
        if not conversation_extractor.mark_conversations_processed(conversation_ids):
            raise Exception("Failed to mark conversations as processed")
        
        # Add metadata to the result
        memory_processing_result["task_id"] = task_id
        memory_processing_result["user_id"] = user_id
        memory_processing_result["timestamp"] = datetime.utcnow().isoformat()
        memory_processing_result["processing_time"] = (datetime.utcnow() - start_time).total_seconds()
        memory_processing_result["conversations_processed"] = len(conversations)
        
        # Convert any sets to lists to ensure JSON serialization
        def convert_sets_to_lists(obj):
            if isinstance(obj, dict):
                return {k: convert_sets_to_lists(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_sets_to_lists(item) for item in obj]
            elif isinstance(obj, set):
                return list(obj)
            else:
                return obj
        
        # Clean up the result for JSON serialization
        serializable_result = convert_sets_to_lists(memory_processing_result)
        
        # Save final state as JSONL log file for frontend compatibility
        log_file_path = save_memory_processing_logs(
            user_id=user_id,
            task_id=task_id,
            final_state=memory_processing_result.get('state', {}),
            processing_time=(datetime.utcnow() - start_time).total_seconds()
        )
        
        # Add log file path to result
        if log_file_path:
            serializable_result['log_file'] = log_file_path
        
        # Store results in Redis
        redis_client.setex(
            f"memory_processing:{user_id}:latest",
            timedelta(hours=24),  # Keep results for 24 hours
            json.dumps(serializable_result, default=str)
        )
        
        # Update status
        redis_client.set(f"memory_processing:{user_id}:status", "completed")
        
        # Trigger fact threshold check as a separate task
        try:
            check_task = check_user_profile_threshold.apply_async(
                args=[user_id, serializable_result],
                queue='conversation_queue'
            )
            logger.info(f"Triggered profile threshold check task: {check_task.id}")
            serializable_result["profile_check_task_id"] = check_task.id
        except Exception as e:
            logger.error(f"Failed to trigger profile threshold check: {e}")
            # Don't fail the main task if threshold check fails to trigger
        
        return serializable_result
        
    except Exception as e:
        # Calculate processing time even on error
        processing_time = (datetime.utcnow() - start_time).total_seconds()
        
        # Try to save error log
        try:
            # Create minimal state for error logging
            error_state = {
                "user_id": user_id,
                "conversations": [],
                "completed_steps": [],
                "failed_steps": ["error"],
                "errors": [str(e)]
            }
            
            log_file_path = save_memory_processing_error_logs(
                user_id=user_id,
                task_id=task_id,
                error_message=str(e),
                processing_time=processing_time
            )
        except Exception as log_error:
            logger.error(f"Failed to save error logs: {log_error}")
            log_file_path = None
        
        error_result = {
            "task_id": task_id,
            "user_id": user_id,
            "success": False,
            "status": "failed",
            "timestamp": datetime.utcnow().isoformat(),
            "processing_time": processing_time,
            "error": str(e),
            "conversations_processed": 0,
            "memory_nodes_generated": 0,
            "memory_nodes_stored": 0
        }
        
        if log_file_path:
            error_result['log_file'] = log_file_path
        
        # Store error result in Redis
        redis_client.setex(
            f"memory_processing:{user_id}:latest",
            timedelta(hours=24),
            json.dumps(error_result, default=str)
        )
        
        # Update status
        redis_client.set(f"memory_processing:{user_id}:status", "failed")
        
        raise


def get_user_memory_processing_status(user_id: str) -> Optional[Dict[str, Any]]:
    """
    Get the latest memory processing status for a user.
    
    Args:
        user_id (str): The user ID to check
        
    Returns:
        Dict containing processing status or None if not found
    """
    try:
        result = redis_client.get(f"memory_processing:{user_id}:latest")
        if result:
            return json.loads(result)
        return None
    except Exception as e:
        logger.error(f"Error retrieving memory processing status for user {user_id}: {e}")
        return None


@app.task(bind=True, name='monitoring_tasks.check_user_profile_threshold')
def check_user_profile_threshold(self, user_id: str, memory_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Check if user has accumulated enough facts to trigger profile generation.
    This task runs AFTER memory processing completes.
    
    Args:
        user_id: User ID to check
        memory_result: Result from the memory processing task
        
    Returns:
        Dict with fact statistics and profile trigger status
    """
    try:
        logger.info(f"Checking profile generation threshold for user {user_id}")
        
        # Step 1: Get current fact count from Qdrant
        from database.qdrant_client import QdrantLocalClient
        from database.qdrant_model import QdrantModel
        
        client = QdrantLocalClient(host='qdrant', port=6334)
        qdrant_model = QdrantModel(client, user_id)
        current_total = qdrant_model.get_fact_nodes_count()
        
        # Step 2: Get last known total from Redis
        last_total_key = f"user_fact_total:{user_id}"
        last_total = int(redis_client.get(last_total_key) or 0)
        
        # Step 3: Calculate new facts in this batch
        new_facts = current_total - last_total
        
        # Step 4: Update total counter
        redis_client.set(last_total_key, current_total)
        
        # Step 5: Update increment counter
        increment_key = f"user_fact_increment:{user_id}"
        current_increment = int(redis_client.get(increment_key) or 0)
        updated_increment = current_increment + new_facts
        redis_client.set(increment_key, updated_increment)
        
        logger.info(f"Fact counts - Previous: {last_total}, Current: {current_total}, "
                   f"New: {new_facts}, Accumulated: {updated_increment}")
        
        # Step 6: Check threshold
        THRESHOLD = int(os.getenv('PROFILE_FACT_THRESHOLD', '10'))
        should_trigger = updated_increment >= THRESHOLD
        
        result = {
            "task_id": self.request.id,
            "user_id": user_id,
            "last_total": last_total,
            "current_total": current_total,
            "new_facts": new_facts,
            "accumulated_increment": updated_increment,
            "threshold": THRESHOLD,
            "should_trigger_profile": should_trigger,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Step 7: Trigger profile generation if threshold met
        if should_trigger:
            if os.getenv('PROFILE_AUTO_TRIGGER_ENABLED', 'true').lower() == 'true':
                try:
                    from FastAPI.tasks.profile_tasks import generate_user_profile_task
                    profile_task = generate_user_profile_task.apply_async(
                        args=[user_id],
                        queue='search_queue'
                    )
                    
                    logger.info(f"Profile generation triggered for user {user_id} "
                              f"(task: {profile_task.id}, accumulated facts: {updated_increment})")
                    
                    result["profile_task_triggered"] = True
                    result["profile_task_id"] = profile_task.id
                    
                except Exception as e:
                    logger.error(f"Failed to trigger profile generation: {e}")
                    result["profile_task_triggered"] = False
                    result["profile_trigger_error"] = str(e)
            else:
                logger.info(f"Profile generation threshold met but auto-trigger is disabled")
                result["profile_task_triggered"] = False
                result["auto_trigger_disabled"] = True
        
        return result
        
    except Exception as e:
        logger.error(f"Error checking profile threshold: {e}")
        return {
            "task_id": self.request.id,
            "user_id": user_id,
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }


@app.task(bind=True, name='monitoring_tasks.generate_podcast_keyword_recommendation')
def generate_podcast_keyword_recommendation(self, user_id: str) -> Dict[str, Any]:
    """
    Generate podcast keyword recommendations for a user
    Uses the KeywordRecommendationService to generate 3+3+2+2 recommendations
    
    Args:
        user_id: User identifier
    
    Returns:
        Dict with status and recommendations
    """
    try:
        logger.info(f"[Podcast Keywords] Starting keyword recommendation generation for user {user_id}")
        
        # Import here to avoid circular imports
        import sys
        import os
        sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))
        sys.path.append(os.path.join(os.path.dirname(__file__), '../../service_surrounding/podcast'))
        
        from service_surrounding.podcast.keyword_recommendation_service import KeywordRecommendationService
        
        # Create service instance
        service = KeywordRecommendationService(user_id)
        
        # Generate recommendations
        result = service.generate()
        
        # Log result
        if result.get("status") == "success":
            logger.info(f"[Podcast Keywords] Successfully generated {len(result.get('recommendations', []))} "
                       f"recommendations for user {user_id}")
        else:
            logger.error(f"[Podcast Keywords] Failed to generate recommendations for user {user_id}: "
                        f"{result.get('error', 'Unknown error')}")
        
        # Add task metadata
        result["task_id"] = self.request.id
        result["timestamp"] = datetime.now().isoformat()
        
        return result
        
    except Exception as e:
        logger.error(f"[Podcast Keywords] Error generating recommendations for user {user_id}: {e}")
        return {
            "status": "failed",
            "task_id": self.request.id,
            "user_id": user_id,
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }