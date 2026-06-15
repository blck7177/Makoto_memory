"""
Memory Processing Log Writer

This module handles saving memory processing results as JSONL log files
for frontend compatibility and debugging purposes.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


def save_memory_processing_logs(user_id: str, task_id: str, final_state: Dict[str, Any], 
                               processing_time: float) -> Optional[str]:
    """
    Save memory processing final state as JSONL log file for frontend compatibility.
    
    Args:
        user_id: User ID
        task_id: Celery task ID
        final_state: Final state from memory graph processing
        processing_time: Total processing time in seconds
        
    Returns:
        Path to the saved log file, or None if save failed
    """
    try:
        # Generate session ID (use first 8 chars of task_id)
        session_id = task_id[:8] if task_id else datetime.utcnow().strftime("%f")[:8]
        
        # Create timestamp
        timestamp = datetime.utcnow()
        date_str = timestamp.strftime("%Y%m%d")
        time_str = timestamp.strftime("%H%M%S")
        
        # Create filename
        filename = f"memory_processing_{date_str}_{time_str}_{session_id}.jsonl"
        
        # Create log directory paths
        main_log_dir = Path("/app/logs/memory_processing")
        user_log_dir = main_log_dir / "users" / user_id
        
        # Ensure directories exist
        main_log_dir.mkdir(parents=True, exist_ok=True)
        user_log_dir.mkdir(parents=True, exist_ok=True)
        
        # Convert datetime objects to strings for JSON serialization
        def serialize_for_json(obj):
            if isinstance(obj, datetime):
                return obj.isoformat()
            elif isinstance(obj, set):
                return list(obj)
            elif isinstance(obj, dict):
                return {k: serialize_for_json(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [serialize_for_json(item) for item in obj]
            else:
                return obj
        
        # Add metadata to the final state
        log_entry = {
            "timestamp": timestamp.isoformat(),
            "session_id": session_id,
            "task_id": task_id,
            "processing_time": processing_time,
            "final_state": serialize_for_json(final_state)
        }
        
        # Write to main log directory
        main_log_path = main_log_dir / filename
        with open(main_log_path, 'w', encoding='utf-8') as f:
            f.write(json.dumps(log_entry, ensure_ascii=False) + '\n')
        
        # Write to user-specific directory
        user_log_path = user_log_dir / filename
        with open(user_log_path, 'w', encoding='utf-8') as f:
            f.write(json.dumps(log_entry, ensure_ascii=False) + '\n')
        
        logger.info(f"Saved memory processing logs to {main_log_path} and {user_log_path}")
        
        return str(main_log_path)
        
    except Exception as e:
        logger.error(f"Failed to save memory processing logs: {e}")
        return None


def save_memory_processing_error_logs(user_id: str, task_id: str, error_message: str,
                                    processing_time: float) -> Optional[str]:
    """
    Save memory processing error as JSONL log file for frontend compatibility.
    
    Args:
        user_id: User ID
        task_id: Celery task ID
        error_message: Error message
        processing_time: Processing time before error
        
    Returns:
        Path to the saved log file, or None if save failed
    """
    try:
        # Generate session ID (use first 8 chars of task_id)
        session_id = task_id[:8] if task_id else datetime.utcnow().strftime("%f")[:8]
        
        # Create timestamp
        timestamp = datetime.utcnow()
        date_str = timestamp.strftime("%Y%m%d")
        time_str = timestamp.strftime("%H%M%S")
        
        # Create filename
        filename = f"memory_processing_{date_str}_{time_str}_{session_id}.jsonl"
        
        # Create log directory paths
        main_log_dir = Path("/app/logs/memory_processing")
        user_log_dir = main_log_dir / "users" / user_id
        
        # Ensure directories exist
        main_log_dir.mkdir(parents=True, exist_ok=True)
        user_log_dir.mkdir(parents=True, exist_ok=True)
        
        # Prepare error log entries
        log_entries = [
            {
                "timestamp": timestamp.isoformat(),
                "session_id": session_id,
                "task_id": task_id,
                "user_id": user_id,
                "event": "session_start",
                "message": "Memory processing session started",
                "data": {}
            },
            {
                "timestamp": timestamp.isoformat(),
                "session_id": session_id,
                "task_id": task_id,
                "user_id": user_id,
                "event": "error",
                "is_error": True,
                "message": f"Memory processing failed: {error_message}",
                "data": {
                    "error": error_message,
                    "processing_time": processing_time
                }
            },
            {
                "timestamp": timestamp.isoformat(),
                "session_id": session_id,
                "task_id": task_id,
                "user_id": user_id,
                "event": "session_complete",
                "message": "Memory processing failed",
                "success": False,
                "data": {
                    "processing_time": processing_time,
                    "error": error_message
                }
            }
        ]
        
        # Write to main log directory
        main_log_path = main_log_dir / filename
        with open(main_log_path, 'w', encoding='utf-8') as f:
            for entry in log_entries:
                f.write(json.dumps(entry, ensure_ascii=False) + '\n')
        
        # Write to user-specific directory
        user_log_path = user_log_dir / filename
        with open(user_log_path, 'w', encoding='utf-8') as f:
            for entry in log_entries:
                f.write(json.dumps(entry, ensure_ascii=False) + '\n')
        
        logger.info(f"Saved error logs to {main_log_path} and {user_log_path}")
        
        return str(main_log_path)
        
    except Exception as e:
        logger.error(f"Failed to save error logs: {e}")
        return None