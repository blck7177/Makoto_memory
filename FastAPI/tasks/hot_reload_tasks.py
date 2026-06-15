# =============================================================================
# Memory Management Container - Hot Reload Memory Tasks
# =============================================================================

import logging
import redis
import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from celery import current_task

# Add parent directory to path for imports
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from FastAPI.celery_app import app
from database.sql_model import ConversationModel
from core.Hot_Reload_Generation.hot_reload_graph_v2 import HotReloadMemoryGraph
from core.Hot_Reload_Generation.hot_reload_log_writer import (
    save_hot_reload_logs,
    save_hot_reload_error_logs,
    get_hot_reload_logs
)

# Setup logging
logger = logging.getLogger(__name__)

# Redis client for storing Hot Reload state
redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)

# =============================================================================
# Hot Reload Memory Tasks
# =============================================================================

@app.task(bind=True, name='hot_reload_tasks.process_hot_reload_memory')
def process_hot_reload_memory(self, user_id: str, force: bool = False) -> Dict[str, Any]:
    """
    Process Hot Reload memory for a specific user.
    This task is triggered when user has 5 new conversations.
    
    Args:
        user_id (str): The user ID to process Hot Reload memory for
        force (bool): Force processing even if not enough new keywords
        
    Returns:
        Dict containing processing results and metadata
    """
    task_id = self.request.id
    start_time = datetime.utcnow()
    
    # Record task start in Redis
    redis_client.set(f"hot_reload:{user_id}:status", "processing")
    redis_client.set(f"hot_reload:{user_id}:task_id", task_id)
    redis_client.set(f"hot_reload:{user_id}:start_time", start_time.isoformat())
    
    try:
        logger.info(f"Starting Hot Reload memory processing for user {user_id} (force={force})")
        
        # ========================================================
        # STEP 1: Initialize Hot Reload Graph
        # ========================================================
        hot_reload_graph = HotReloadMemoryGraph(user_id=user_id)
        
        # ========================================================
        # STEP 2: Execute Hot Reload Pipeline
        # ========================================================
        result = asyncio.run(hot_reload_graph.generate_memory(user_id))
        
        # Check if pipeline was terminated early by StepX
        was_skipped = False
        if result.get("stepx"):
            stepx_result = result["stepx"]
            if not stepx_result.get("should_continue", True) and not force:
                was_skipped = True
                logger.info(f"Hot Reload pipeline skipped for user {user_id}: {stepx_result.get('reason', '')}")
        
        # ========================================================
        # STEP 3: Store Hot Reload Memory in Redis (if generated)
        # ========================================================
        if not was_skipped and result.get("memory_content"):
            # Store the Hot Reload memory summary
            memory_key = f"hot_reload:memory:{user_id}"
            memory_data = {
                "summary": result.get("summary", ""),
                "node_count": str(len(result.get("memory_content", {}).get("nodes", []))),  # Store as string for Redis hash
                "keywords": json.dumps(result.get("step2", {}).get("all_keywords", [])),
                "generated_at": datetime.utcnow().isoformat(),
                "task_id": task_id
            }
            
            # Store in Redis with hash
            for key, value in memory_data.items():
                redis_client.hset(memory_key, key, value)
            
            # Set expiration for 30 days
            redis_client.expire(memory_key, timedelta(days=30))
            
            # Reset the fact increment counter after successful generation
            redis_client.set(f"hot_reload:conversation_increment:{user_id}", 0)
            
            logger.info(f"Stored Hot Reload memory for user {user_id}: {result.get('statistics', {})}")
        
        # ========================================================
        # STEP 4: Save Logs
        # ========================================================
        processing_time = (datetime.utcnow() - start_time).total_seconds()
        
        log_file_path = save_hot_reload_logs(
            user_id=user_id,
            task_id=task_id,
            final_result=result,
            processing_time=processing_time
        )
        
        # Add metadata to result
        result["task_id"] = task_id
        result["user_id"] = user_id
        result["timestamp"] = datetime.utcnow().isoformat()
        result["processing_time"] = processing_time
        result["was_skipped"] = was_skipped
        result["force_mode"] = force
        
        if log_file_path:
            result["log_file"] = log_file_path
        
        # Store results in Redis
        redis_client.setex(
            f"hot_reload:{user_id}:latest",
            timedelta(hours=24),  # Keep results for 24 hours
            json.dumps(result, default=str)
        )
        
        # Update status
        redis_client.set(f"hot_reload:{user_id}:status", "completed" if not was_skipped else "skipped")
        
        return result
        
    except Exception as e:
        # Calculate processing time even on error
        processing_time = (datetime.utcnow() - start_time).total_seconds()
        
        # Try to save error log
        try:
            log_file_path = save_hot_reload_error_logs(
                user_id=user_id,
                task_id=task_id,
                error_message=str(e),
                processing_time=processing_time
            )
        except Exception as log_error:
            logger.error(f"Failed to save Hot Reload error logs: {log_error}")
            log_file_path = None
        
        error_result = {
            "task_id": task_id,
            "user_id": user_id,
            "success": False,
            "status": "failed",
            "timestamp": datetime.utcnow().isoformat(),
            "processing_time": processing_time,
            "error": str(e),
            "statistics": {}
        }
        
        if log_file_path:
            error_result['log_file'] = log_file_path
        
        # Store error result in Redis
        redis_client.setex(
            f"hot_reload:{user_id}:latest",
            timedelta(hours=24),
            json.dumps(error_result, default=str)
        )
        
        # Update status
        redis_client.set(f"hot_reload:{user_id}:status", "failed")
        
        logger.error(f"Hot Reload processing failed for user {user_id}: {e}")
        raise


@app.task(bind=True, name='hot_reload_tasks.check_hot_reload_trigger')
def check_hot_reload_trigger(self, user_id: str) -> Dict[str, Any]:
    """
    Check if user has enough new conversations to trigger Hot Reload processing.
    This is called after new conversations are stored.
    
    Args:
        user_id (str): The user ID to check
        
    Returns:
        Dict containing trigger check results
    """
    try:
        logger.info(f"Checking Hot Reload trigger for user {user_id}")
        
        # Get current conversation increment counter
        increment_key = f"hot_reload:conversation_increment:{user_id}"
        current_increment = int(redis_client.get(increment_key) or 0)
        
        # Increment the counter
        updated_increment = current_increment + 1
        redis_client.set(increment_key, updated_increment)
        
        # Check if we should trigger Hot Reload (every 5 conversations)
        TRIGGER_THRESHOLD = 5
        should_trigger = updated_increment >= TRIGGER_THRESHOLD
        
        # Only check total conversation count when threshold is reached
        if should_trigger:
            # NOW check if user has enough total conversations
            # Get batch size from environment variable
            batch_size = int(os.getenv('MEMORY_BATCH_SIZE', '20'))
            
            conversation_model = ConversationModel()
            user_conversation_count = conversation_model.get_single_user_conversation_count(user_id)
            
            # Skip Hot Reload if user has too few total conversations
            if user_conversation_count <= batch_size:
                logger.info(f"User {user_id} reached threshold but has only {user_conversation_count} total conversations, skipping Hot Reload")
                # Don't reset counter yet - wait until user has enough total conversations
                return {
                    "user_id": user_id,
                    "current_increment": updated_increment,
                    "total_conversations": user_conversation_count,
                    "triggered": False,
                    "reason": "insufficient_total_conversations",
                    "minimum_required": batch_size + 1,
                    "timestamp": datetime.utcnow().isoformat()
                }
            
            logger.info(f"User {user_id} has {user_conversation_count} total conversations, proceeding with Hot Reload check")
        
        result = {
            "user_id": user_id,
            "current_increment": updated_increment,
            "threshold": TRIGGER_THRESHOLD,
            "should_trigger": should_trigger,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        if should_trigger:
            # Add total conversations to result (already queried above)
            result["total_conversations"] = user_conversation_count
            
            # Check if Hot Reload is already being processed
            processing_status = redis_client.get(f"hot_reload:{user_id}:status")
            if processing_status == "processing":
                logger.info(f"Hot Reload already processing for user {user_id}")
                result["triggered"] = False
                result["reason"] = "already_processing"
            else:
                # Trigger Hot Reload processing
                try:
                    hot_reload_task = process_hot_reload_memory.apply_async(
                        args=[user_id],
                        queue='conversation_queue'
                    )
                    
                    logger.info(f"Hot Reload processing triggered for user {user_id} "
                              f"(task: {hot_reload_task.id}, conversations: {updated_increment})")
                    
                    result["triggered"] = True
                    result["hot_reload_task_id"] = hot_reload_task.id
                    
                    # Reset counter after triggering
                    redis_client.set(increment_key, 0)
                    
                except Exception as e:
                    logger.error(f"Failed to trigger Hot Reload processing: {e}")
                    result["triggered"] = False
                    result["error"] = str(e)
        else:
            result["triggered"] = False
            result["remaining"] = TRIGGER_THRESHOLD - updated_increment
            logger.debug(f"User {user_id}: {updated_increment}/{TRIGGER_THRESHOLD} conversations, {TRIGGER_THRESHOLD - updated_increment} more needed")
        
        return result
        
    except Exception as e:
        logger.error(f"Error checking Hot Reload trigger: {e}")
        return {
            "user_id": user_id,
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }


def get_hot_reload_status(user_id: str) -> Optional[Dict[str, Any]]:
    """
    Get the latest Hot Reload processing status for a user.
    
    Args:
        user_id (str): The user ID to check
        
    Returns:
        Dict containing processing status or None if not found
    """
    try:
        # Get basic status
        status = redis_client.get(f"hot_reload:{user_id}:status") or "unknown"
        task_id = redis_client.get(f"hot_reload:{user_id}:task_id")
        start_time = redis_client.get(f"hot_reload:{user_id}:start_time")
        
        # Get latest result
        latest_result = redis_client.get(f"hot_reload:{user_id}:latest")
        if latest_result:
            result = json.loads(latest_result)
            result["current_status"] = status
            return result
        
        # Return basic status if no result available
        return {
            "user_id": user_id,
            "status": status,
            "task_id": task_id,
            "start_time": start_time,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error retrieving Hot Reload status for user {user_id}: {e}")
        return None


def get_hot_reload_memory(user_id: str) -> Optional[Dict[str, Any]]:
    """
    Get the stored Hot Reload memory for a user.
    
    Args:
        user_id (str): The user ID
        
    Returns:
        Dict containing Hot Reload memory or None if not found
    """
    try:
        memory_key = f"hot_reload:memory:{user_id}"
        memory_data = redis_client.hgetall(memory_key)
        
        if not memory_data:
            return None
        
        # Parse keywords from JSON
        if "keywords" in memory_data:
            try:
                memory_data["keywords"] = json.loads(memory_data["keywords"])
            except:
                memory_data["keywords"] = []
        
        return memory_data
        
    except Exception as e:
        logger.error(f"Error retrieving Hot Reload memory for user {user_id}: {e}")
        return None