# =============================================================================
# Memory Management Container - Conversation Processing Tasks
# =============================================================================

import logging
import sys
import os
from datetime import datetime
from typing import Dict, Any, List
from celery import current_task

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from FastAPI.celery_app import app
from database.sql_model import ConversationModel, Conversation

# Setup logging
logger = logging.getLogger(__name__)

# =============================================================================
# Conversation Processing Tasks
# =============================================================================

@app.task(bind=True, name='conversation_tasks.process_conversation_data_task')
def process_conversation_data_task(self, conversation_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Process and store conversation data in the database
    
    Args:
        conversation_data (List[Dict[str, Any]]): List of conversation entries with keys:
            - user_id: str (UUID format)
            - user_input: str
            - response: str
            - timestamp: str (ISO format)
    
    Returns:
        Dict[str, Any]: Processing result with success/failure details
    """
    try:
        logger.info(f"Processing {len(conversation_data)} conversation entries")
        
        # Initialize conversation model
        conversation_model = ConversationModel()
        
        # Process each conversation entry
        processed_count = 0
        failed_count = 0
        errors = []
        
        for idx, entry in enumerate(conversation_data):
            try:
                # Parse timestamp
                timestamp = datetime.fromisoformat(entry['timestamp'].replace('Z', '+00:00'))
                
                # Create conversation object with audio fields
                conversation = Conversation(
                    id=entry.get('conversation_id'),  # 使用传入的conversation_id（如果有）
                    user_id=entry['user_id'],
                    user_input=entry['user_input'],
                    response=entry['response'],
                    timestamp=timestamp,
                    user_input_audio=entry.get('user_input_audio'),
                    response_audio=entry.get('response_audio'),
                    audio_metadata=entry.get('audio_metadata')
                )
                
                # Log conversation_id and audio info
                if entry.get('conversation_id'):
                    logger.info(f"Using pre-generated conversation_id: {entry['conversation_id']}")
                if entry.get('response_audio'):
                    logger.info(f"Processing conversation with audio for user {entry['user_id']}")
                
                # Insert into database
                success = conversation_model.create_conversation(conversation)
                
                if success:
                    processed_count += 1
                    logger.debug(f"Successfully processed conversation entry {idx + 1}")
                    
                    # Trigger Hot Reload check for this user
                    try:
                        from FastAPI.tasks.hot_reload_tasks import check_hot_reload_trigger
                        check_hot_reload_trigger.apply_async(args=[entry['user_id']], queue='conversation_queue')
                        logger.debug(f"Triggered Hot Reload check for user {entry['user_id']}")
                    except Exception as hr_error:
                        logger.warning(f"Failed to trigger Hot Reload check: {hr_error}")
                else:
                    failed_count += 1
                    error_msg = f"Failed to insert conversation entry {idx + 1} into database"
                    errors.append(error_msg)
                    logger.error(error_msg)
                
            except Exception as e:
                failed_count += 1
                error_msg = f"Error processing conversation entry {idx + 1}: {str(e)}"
                errors.append(error_msg)
                logger.error(error_msg)
        
        # Prepare result
        result = {
            "task_id": self.request.id,
            "status": "completed",
            "processed_count": processed_count,
            "failed_count": failed_count,
            "total_count": len(conversation_data),
            "errors": errors,
            "completed_at": datetime.now().isoformat()
        }
        
        if failed_count > 0:
            result["status"] = "completed_with_errors"
            logger.warning(f"Task completed with {failed_count} errors")
        else:
            logger.info(f"Task completed successfully - processed {processed_count} entries")
        
        return result
        
    except Exception as e:
        error_msg = f"Critical error in conversation processing task: {str(e)}"
        logger.error(error_msg)
        
        # Return error result
        return {
            "task_id": self.request.id,
            "status": "failed",
            "error": error_msg,
            "processed_count": 0,
            "failed_count": len(conversation_data),
            "total_count": len(conversation_data),
            "completed_at": datetime.now().isoformat()
        }

@app.task(bind=True, name='conversation_tasks.validate_conversation_data_task')
def validate_conversation_data_task(self, conversation_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Validate conversation data format and structure
    
    Args:
        conversation_data (List[Dict[str, Any]]): List of conversation entries to validate
    
    Returns:
        Dict[str, Any]: Validation result
    """
    try:
        logger.info(f"Validating {len(conversation_data)} conversation entries")
        
        required_fields = ['user_id', 'user_input', 'response', 'timestamp']
        validation_errors = []
        valid_count = 0
        
        for idx, entry in enumerate(conversation_data):
            entry_errors = []
            
            # Check required fields
            for field in required_fields:
                if field not in entry:
                    entry_errors.append(f"Missing required field: {field}")
                elif not entry[field]:
                    entry_errors.append(f"Empty value for required field: {field}")
            
            # Validate user_id format (UUID)
            if 'user_id' in entry and entry['user_id']:
                try:
                    import uuid
                    uuid.UUID(entry['user_id'])
                except ValueError:
                    entry_errors.append("user_id must be a valid UUID format")
            
            # Validate timestamp format
            if 'timestamp' in entry and entry['timestamp']:
                try:
                    datetime.fromisoformat(entry['timestamp'].replace('Z', '+00:00'))
                except ValueError:
                    entry_errors.append("timestamp must be a valid ISO format datetime")
            
            if entry_errors:
                validation_errors.append({
                    "entry_index": idx,
                    "errors": entry_errors
                })
            else:
                valid_count += 1
        
        # Prepare result
        result = {
            "task_id": self.request.id,
            "status": "completed",
            "valid_count": valid_count,
            "invalid_count": len(validation_errors),
            "total_count": len(conversation_data),
            "validation_errors": validation_errors,
            "completed_at": datetime.now().isoformat()
        }
        
        logger.info(f"Validation completed - {valid_count} valid entries, {len(validation_errors)} invalid entries")
        
        return result
        
    except Exception as e:
        error_msg = f"Critical error in conversation validation task: {str(e)}"
        logger.error(error_msg)
        
        return {
            "task_id": self.request.id,
            "status": "failed",
            "error": error_msg,
            "valid_count": 0,
            "invalid_count": len(conversation_data),
            "total_count": len(conversation_data),
            "completed_at": datetime.now().isoformat()
        } 