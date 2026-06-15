from datetime import datetime
from fastapi import APIRouter, HTTPException, status, Query
from pydantic import BaseModel, Field, validator
from typing import Dict, Any, List, Optional
import uuid
import json
import logging
from celery.result import AsyncResult
import psycopg2
import psycopg2.extras

try:
    # Relative imports for when used as a package
    from ..tasks.conversation_tasks import process_conversation_data_task
    from ...database import ConversationModel
except ImportError:
    # Absolute imports for direct execution
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from tasks.conversation_tasks import process_conversation_data_task
    from database import ConversationModel

# Setup logging
logger = logging.getLogger(__name__)

# =============================================================================
# Pydantic Models for Request/Response Validation
# =============================================================================

class ConversationEntry(BaseModel):
    """Pydantic model for individual conversation entry validation"""
    conversation_id: Optional[str] = Field(None, description="Pre-generated conversation ID (UUID format)")  # 新增字段
    user_id: str = Field(..., description="User ID (UUID format)")
    user_input: str = Field(..., min_length=1, description="User input text")
    response: str = Field(..., min_length=1, description="Response text")
    timestamp: datetime = Field(..., description="Timestamp in ISO format")
    user_input_audio: Optional[str] = Field(None, description="Base64 encoded audio from user")
    response_audio: Optional[str] = Field(None, description="Base64 encoded TTS audio from agent")
    audio_metadata: Optional[Dict[str, Any]] = Field(None, description="Metadata about audio files")
    
    @validator('user_id')
    def validate_user_id(cls, v):
        """Validate that user_id is a valid UUID format"""
        try:
            uuid.UUID(v)
            return v
        except ValueError:
            raise ValueError('user_id must be a valid UUID format')
    
    @validator('timestamp')
    def validate_timestamp(cls, v):
        """Validate timestamp format"""
        if isinstance(v, str):
            try:
                return datetime.fromisoformat(v.replace('Z', '+00:00'))
            except ValueError:
                raise ValueError('timestamp must be a valid ISO format datetime')
        return v
    
    @validator('response_audio')
    def validate_audio_size(cls, v):
        """Validate that audio data is not too large (10MB limit)"""
        if v and len(v) > 10 * 1024 * 1024:  # 10MB in base64
            raise ValueError('Audio data exceeds maximum size of 10MB')
        return v

class ConversationDataRequest(BaseModel):
    """Pydantic model for conversation data request validation"""
    data: List[ConversationEntry] = Field(..., min_items=1, description="List of conversation entries")
    
    @validator('data')
    def validate_data_not_empty(cls, v):
        """Validate that data list is not empty"""
        if not v:
            raise ValueError('data list cannot be empty')
        return v

class ConversationDataResponse(BaseModel):
    """Pydantic model for conversation data response"""
    status: str
    message: str
    task_id: str
    entries_count: int
    timestamp: datetime

class TaskStatusResponse(BaseModel):
    """Pydantic model for task status response"""
    task_id: str
    status: str
    result: Dict[str, Any] = None
    error: str = None

class AudioUpdateRequest(BaseModel):
    """Pydantic model for audio update request"""
    conversation_id: str = Field(..., description="Conversation ID to update")
    audio_data: List[Dict[str, Any]] = Field(..., description="Audio segments list")
    audio_metadata: Optional[Dict[str, Any]] = Field(None, description="Audio metadata")
    
    @validator('conversation_id')
    def validate_conversation_id(cls, v):
        """Validate that conversation_id is a valid UUID format"""
        try:
            uuid.UUID(v)
            return v
        except ValueError:
            raise ValueError('conversation_id must be a valid UUID format')

class AudioUpdateResponse(BaseModel):
    """Pydantic model for audio update response"""
    status: str
    message: str
    conversation_id: str
    timestamp: datetime

class TaskResponseUpdateRequest(BaseModel):
    """Pydantic model for task response update request"""
    conversation_id: str = Field(..., description="Conversation ID to update")
    user_id: str = Field(..., description="User ID for validation")
    task_response: str = Field(..., description="Task completion response")
    tag: Optional[Dict[str, Any]] = Field(None, description="Structured tag data")

    @validator('conversation_id')
    def validate_conversation_id(cls, v):
        """Validate that conversation_id is a valid UUID format"""
        try:
            uuid.UUID(v)
            return v
        except ValueError:
            raise ValueError('conversation_id must be a valid UUID format')

    @validator('user_id')
    def validate_user_id(cls, v):
        """Validate that user_id is a valid UUID format"""
        try:
            uuid.UUID(v)
            return v
        except ValueError:
            raise ValueError('user_id must be a valid UUID format')

class TaskResponseUpdateResponse(BaseModel):
    """Pydantic model for task response update response"""
    status: str
    message: str
    conversation_id: str
    timestamp: datetime

# =============================================================================
# Router Definition
# =============================================================================

router = APIRouter(tags=["conversation"], prefix="/conversation")

@router.post("/add", response_model=ConversationDataResponse)
async def add_conversation_data(request: ConversationDataRequest):
    """
    Add new conversation data to the database
    
    Args:
        request (ConversationDataRequest): Request containing list of conversation entries
        
    Returns:
        ConversationDataResponse: Response with task ID and status information
    """
    try:
        # Convert Pydantic models to dictionaries for Celery task
        conversation_data = []
        for entry in request.data:
            conversation_entry = {
                'conversation_id': entry.conversation_id,  # 新增：包含预生成的conversation_id
                'user_id': entry.user_id,
                'user_input': entry.user_input,
                'response': entry.response,
                'timestamp': entry.timestamp.isoformat(),
                'user_input_audio': entry.user_input_audio,
                'response_audio': entry.response_audio,
                'audio_metadata': entry.audio_metadata
            }
            conversation_data.append(conversation_entry)
            
            # Log conversation_id and audio info
            if entry.conversation_id:
                logger.info(f"Processing conversation with pre-generated ID: {entry.conversation_id}")
            if entry.response_audio:
                logger.info(f"Processing conversation with audio for user {entry.user_id}")
        
        # Submit task to Celery
        task_result = process_conversation_data_task.delay(conversation_data)
        
        logger.info(f"Conversation data processing task submitted: {task_result.id}")
        
        return ConversationDataResponse(
            status="accepted",
            message="Conversation data submitted for processing",
            task_id=task_result.id,
            entries_count=len(conversation_data),
            timestamp=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"Error submitting conversation data: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit conversation data for processing: {str(e)}"
        )

@router.get("/task/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str):
    """
    Get the status of a conversation processing task
    
    Args:
        task_id (str): The task ID returned from add_conversation_data
        
    Returns:
        TaskStatusResponse: Current task status and result
    """
    try:
        # Get task result
        task_result = AsyncResult(task_id)
        
        response = TaskStatusResponse(
            task_id=task_id,
            status=task_result.status
        )
        
        if task_result.ready():
            if task_result.successful():
                response.result = task_result.result
            else:
                response.error = str(task_result.info)
        
        return response
        
    except Exception as e:
        logger.error(f"Error getting task status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve task status: {str(e)}"
        )

@router.get("/health")
async def conversation_health_check():
    """Health check endpoint for conversation service"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "message": "Conversation service is running"
    }

@router.get("/history/{user_id}")
async def get_conversation_history(
    user_id: str,
    limit: int = Query(20, description="Number of conversations to return", ge=1, le=100),
    offset: int = Query(0, description="Number of conversations to skip", ge=0)
):
    """
    Get paginated conversation history for a specific user
    
    Args:
        user_id (str): User ID (UUID format)
        limit (int): Number of conversations to return (default: 20, max: 100)
        offset (int): Number of conversations to skip for pagination (default: 0)
        
    Returns:
        Dict containing paginated conversation history
    """
    try:
        # Validate user_id format
        try:
            uuid.UUID(user_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid user_id format. Must be a valid UUID"
            )
        
        # Initialize ConversationModel
        model = ConversationModel()
        
        # Get total count for this user
        with model._get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT COUNT(*) FROM conversations WHERE user_id = %s",
                    (user_id,)
                )
                total_count = cursor.fetchone()[0]
        
        # Get paginated conversations
        with model._get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute(
                    """
                    SELECT id, user_id, user_input, response, timestamp,
                           user_input_audio, response_audio, audio_metadata,
                           tag, task_response, processed
                    FROM conversations
                    WHERE user_id = %s
                    ORDER BY timestamp DESC
                    LIMIT %s OFFSET %s
                    """,
                    (user_id, limit, offset)
                )
                conversations = cursor.fetchall()
                
                # Convert to list and serialize
                conversation_list = []
                for conv in conversations:
                    conv_dict = dict(conv)
                    # Convert UUID and datetime to strings
                    if conv_dict.get('id'):
                        conv_dict['id'] = str(conv_dict['id'])
                    if conv_dict.get('user_id'):
                        conv_dict['user_id'] = str(conv_dict['user_id'])
                    if conv_dict.get('timestamp'):
                        conv_dict['timestamp'] = conv_dict['timestamp'].isoformat()
                    
                    # Note: audio_metadata and tag are JSONB in PostgreSQL
                    # RealDictCursor automatically converts them to Python dict
                    # No need to manually parse with json.loads()

                    conversation_list.append(conv_dict)
        
        logger.info(f"Retrieved {len(conversation_list)} conversations for user {user_id} (offset: {offset}, limit: {limit})")
        
        return {
            "status": "success",
            "user_id": user_id,
            "conversations": conversation_list,
            "pagination": {
                "total": total_count,
                "limit": limit,
                "offset": offset,
                "has_more": (offset + limit) < total_count
            },
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving conversation history: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve conversation history: {str(e)}"
        )

@router.patch("/audio/update", response_model=AudioUpdateResponse)
async def update_conversation_audio(request: AudioUpdateRequest):
    """
    Update audio data for an existing conversation
    
    This endpoint allows updating the audio data for a conversation after 
    the initial conversation data has been stored. This supports the async
    audio generation pipeline where audio data arrives later than text.
    
    Args:
        request (AudioUpdateRequest): Request containing conversation_id and audio data
        
    Returns:
        AudioUpdateResponse: Response with update status information
    """
    try:
        logger.info(f"Updating audio for conversation: {request.conversation_id}")
        logger.info(f"Audio segments count: {len(request.audio_data)}")
        
        # Initialize ConversationModel
        model = ConversationModel()
        
        # Check if conversation exists
        existing_conversation = model.get_conversation_by_id(request.conversation_id)
        if not existing_conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conversation with ID {request.conversation_id} not found"
            )
        
        # Update the conversation with audio data
        with model._get_connection() as conn:
            with conn.cursor() as cursor:
                # Convert audio_data list to JSON string for storage
                audio_data_json = json.dumps(request.audio_data)
                audio_metadata_json = json.dumps(request.audio_metadata) if request.audio_metadata else None
                
                update_query = """
                UPDATE conversations 
                SET response_audio = %s, 
                    audio_metadata = %s,
                    updated_at = %s
                WHERE id = %s
                """
                
                cursor.execute(
                    update_query,
                    (audio_data_json, audio_metadata_json, datetime.now(), request.conversation_id)
                )
                conn.commit()
                
                logger.info(f"Successfully updated audio for conversation {request.conversation_id}")
        
        return AudioUpdateResponse(
            status="success",
            message=f"Audio data successfully updated for conversation {request.conversation_id}",
            conversation_id=request.conversation_id,
            timestamp=datetime.now()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating audio for conversation {request.conversation_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update audio data: {str(e)}"
        )

@router.patch("/task/update", response_model=TaskResponseUpdateResponse)
async def update_task_response(request: TaskResponseUpdateRequest):
    """
    Update task response for an existing conversation

    This endpoint is specifically designed for task followup responses.
    It updates the task_response and tag fields of an existing conversation
    after a task has been completed.

    Args:
        request (TaskResponseUpdateRequest): Request containing conversation_id, user_id, task_response and optional tag

    Returns:
        TaskResponseUpdateResponse: Response with update status information
    """
    try:
        logger.info(f"Updating task response for conversation: {request.conversation_id}")
        logger.info(f"User ID: {request.user_id}, Tag: {request.tag}")

        # Initialize ConversationModel
        model = ConversationModel()

        # Check if conversation exists and belongs to the user
        existing_conversation = model.get_conversation_by_id(request.conversation_id)
        if not existing_conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conversation with ID {request.conversation_id} not found"
            )

        # Verify user_id matches
        if str(existing_conversation.get('user_id')) != str(request.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Conversation {request.conversation_id} does not belong to user {request.user_id}"
            )

        # Update the conversation with task response
        success = model.update_task_response(
            conversation_id=request.conversation_id,
            user_id=request.user_id,
            task_response=request.task_response,
            tag=request.tag
        )

        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update task response in database"
            )

        logger.info(f"Successfully updated task response for conversation {request.conversation_id}")

        return TaskResponseUpdateResponse(
            status="success",
            message=f"Task response successfully updated for conversation {request.conversation_id}",
            conversation_id=request.conversation_id,
            timestamp=datetime.now()
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating task response for conversation {request.conversation_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update task response: {str(e)}"
        ) 