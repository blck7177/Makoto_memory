"""
Hot Reload Processing Log Writer

This module handles saving Hot Reload processing results as JSONL log files
for debugging and monitoring purposes.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


def save_hot_reload_logs(user_id: str, task_id: str, final_result: Dict[str, Any], 
                         processing_time: float) -> Optional[str]:
    """
    Save Hot Reload processing final result as JSONL log file.
    
    Args:
        user_id: User ID
        task_id: Celery task ID
        final_result: Final result from Hot Reload graph processing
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
        filename = f"hot_reload_{date_str}_{time_str}_{session_id}.jsonl"
        
        # Create log directory paths
        main_log_dir = Path("/app/logs/hot_reload")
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
        
        # Create structured log entries for each step
        log_entries = []
        
        # Session start
        log_entries.append({
            "timestamp": timestamp.isoformat(),
            "session_id": session_id,
            "task_id": task_id,
            "user_id": user_id,
            "event": "session_start",
            "message": "Hot Reload processing session started",
            "data": {}
        })
        
        # Step 1: Conversation Extraction
        if final_result.get("step1"):
            step1_data = final_result["step1"]
            log_entries.append({
                "timestamp": timestamp.isoformat(),
                "session_id": session_id,
                "event": "step1_complete",
                "message": f"Extracted {step1_data.get('conversation_count', 0)} conversations",
                "data": serialize_for_json(step1_data)
            })
        
        # Step 2: Keyword Extraction
        if final_result.get("step2"):
            step2_data = final_result["step2"]
            log_entries.append({
                "timestamp": timestamp.isoformat(),
                "session_id": session_id,
                "event": "step2_complete",
                "message": f"Extracted {step2_data.get('all_keyword_count', 0)} keywords (all) and {step2_data.get('last5_keyword_count', 0)} keywords (last 5)",
                "data": serialize_for_json(step2_data)
            })
        
        # Step X: Determination
        if final_result.get("stepx"):
            stepx_data = final_result["stepx"]
            should_continue = stepx_data.get("should_continue", True)
            log_entries.append({
                "timestamp": timestamp.isoformat(),
                "session_id": session_id,
                "event": "stepx_decision",
                "message": f"Decision: {'Continue' if should_continue else 'Skip'} - {stepx_data.get('reason', '')}",
                "data": serialize_for_json(stepx_data)
            })
            
            # If skipped, add early termination log
            if not should_continue:
                log_entries.append({
                    "timestamp": timestamp.isoformat(),
                    "session_id": session_id,
                    "event": "early_termination",
                    "message": f"Pipeline terminated early: only {stepx_data.get('new_unique_count', 0)} new keywords found",
                    "data": {}
                })
        
        # Step 3: Keyword Unification
        if final_result.get("step3"):
            step3_data = final_result["step3"]
            log_entries.append({
                "timestamp": timestamp.isoformat(),
                "session_id": session_id,
                "event": "step3_complete",
                "message": f"Unified {step3_data.get('unified_count', 0)} keywords",
                "data": serialize_for_json(step3_data)
            })
        
        # Step 4: Node Collection
        if final_result.get("step4"):
            step4_data = final_result["step4"]
            log_entries.append({
                "timestamp": timestamp.isoformat(),
                "session_id": session_id,
                "event": "step4_complete",
                "message": f"Collected {step4_data.get('total_collected', 0)}/{step4_data.get('total_required', 0)} nodes",
                "data": serialize_for_json(step4_data)
            })
        
        # Step 5: Summary Generation
        if final_result.get("step5"):
            step5_data = final_result["step5"]
            log_entries.append({
                "timestamp": timestamp.isoformat(),
                "session_id": session_id,
                "event": "step5_complete",
                "message": f"Generated summary with {step5_data.get('summary_length', 0)} characters",
                "data": serialize_for_json(step5_data)
            })
        
        # Session complete
        log_entries.append({
            "timestamp": timestamp.isoformat(),
            "session_id": session_id,
            "task_id": task_id,
            "user_id": user_id,
            "event": "session_complete",
            "message": "Hot Reload processing completed",
            "success": not final_result.get("error", False),
            "data": {
                "processing_time": processing_time,
                "statistics": serialize_for_json(final_result.get("statistics", {})),
                "summary": final_result.get("summary", ""),
                "error": final_result.get("error_message", None)
            }
        })
        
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
        
        logger.info(f"Saved Hot Reload logs to {main_log_path} and {user_log_path}")
        
        return str(main_log_path)
        
    except Exception as e:
        logger.error(f"Failed to save Hot Reload logs: {e}")
        return None


def save_hot_reload_error_logs(user_id: str, task_id: str, error_message: str,
                               processing_time: float) -> Optional[str]:
    """
    Save Hot Reload processing error as JSONL log file.
    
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
        filename = f"hot_reload_{date_str}_{time_str}_{session_id}.jsonl"
        
        # Create log directory paths
        main_log_dir = Path("/app/logs/hot_reload")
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
                "message": "Hot Reload processing session started",
                "data": {}
            },
            {
                "timestamp": timestamp.isoformat(),
                "session_id": session_id,
                "task_id": task_id,
                "user_id": user_id,
                "event": "error",
                "is_error": True,
                "message": f"Hot Reload processing failed: {error_message}",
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
                "message": "Hot Reload processing failed",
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
        
        logger.info(f"Saved Hot Reload error logs to {main_log_path} and {user_log_path}")
        
        return str(main_log_path)
        
    except Exception as e:
        logger.error(f"Failed to save Hot Reload error logs: {e}")
        return None


def get_hot_reload_logs(user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    """
    Get recent Hot Reload processing logs for a user.
    
    Args:
        user_id: User ID
        limit: Maximum number of log files to return
        
    Returns:
        List of log entries from recent sessions
    """
    try:
        user_log_dir = Path("/app/logs/hot_reload/users") / user_id
        
        if not user_log_dir.exists():
            return []
        
        # Get all log files, sorted by modification time (newest first)
        log_files = sorted(user_log_dir.glob("*.jsonl"), key=lambda x: x.stat().st_mtime, reverse=True)
        
        all_logs = []
        for log_file in log_files[:limit]:
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        if line.strip():
                            all_logs.append(json.loads(line))
            except Exception as e:
                logger.error(f"Error reading log file {log_file}: {e}")
                continue
        
        return all_logs
        
    except Exception as e:
        logger.error(f"Error retrieving Hot Reload logs for user {user_id}: {e}")
        return []