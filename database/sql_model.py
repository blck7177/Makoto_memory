"""
Database SQL Model Module (PGVector Models Removed)
===========================================
This module removes pgvector-dependent models (SchemaModel, TopicModel, SubnodeModel).
ConversationModel is preserved unchanged as it doesn't depend on pgvector.
"""

import uuid
import logging
import psycopg2
import psycopg2.extras
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import os
import json

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add parent directory to path to enable imports
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# =============================================================================
# DEPRECATED PGVECTOR MODELS - REMOVED
# =============================================================================

class SchemaModel:
    """DEPRECATED: SchemaModel removed due to pgvector dependency."""
    def __init__(self):
        raise NotImplementedError("SchemaModel removed with pgvector. Implement with alternative vector solution.")

class TopicModel:
    """DEPRECATED: TopicModel removed due to pgvector dependency."""
    def __init__(self):
        raise NotImplementedError("TopicModel removed with pgvector. Implement with alternative vector solution.")

class SubnodeModel:
    """DEPRECATED: SubnodeModel removed due to pgvector dependency."""
    def __init__(self):
        raise NotImplementedError("SubnodeModel removed with pgvector. Implement with alternative vector solution.")


# =============================================================================
# CONVERSATION MODEL - PRESERVED (NO PGVECTOR DEPENDENCY)
# =============================================================================

@dataclass
class Conversation:
    """
    Data class representing a conversation record.
    Corresponds to the conversations table in PostgreSQL.
    """
    id: Optional[str] = None
    user_id: str = None
    user_input: str = None
    response: str = None
    timestamp: Optional[datetime] = None
    processed: bool = False
    user_input_audio: Optional[str] = None  # Base64 encoded audio from user
    response_audio: Optional[str] = None     # Base64 encoded TTS audio from agent
    audio_metadata: Optional[Dict[str, Any]] = None  # Metadata about audio files
    tag: Optional[Dict[str, Any]] = None  # Structured data tags for task categorization
    task_response: Optional[str] = None   # Task completion response from followup
    
    def __post_init__(self):
        """Generate UUID for id and set timestamp if not provided."""
        if self.id is None:
            self.id = str(uuid.uuid4())
        if self.timestamp is None:
            self.timestamp = datetime.now()


class ConversationModel:
    """
    Database model for managing conversation records.
    
    This model handles storage and retrieval of conversation data between users
    and the AI system, including audio support and processing status tracking.
    """
    
    def __init__(self):
        """Initialize the ConversationModel with database connection."""
        self.host = os.getenv("POSTGRES_CONVERSATION_HOST", "postgres-conversation")
        self.port = 5432
        self.database = "conversation_db"
        self.user = "postgres"
        self.password = os.getenv("POSTGRES_CONVERSATION_PASSWORD", "")
        logger.info(f"ConversationModel initialized for {self.host}:{self.port}/{self.database}")
    
    def _get_connection(self):
        """
        Get a database connection to the conversation database.
        
        Returns:
            psycopg2.connection: Database connection
        """
        return psycopg2.connect(
            host=self.host,
            port=self.port,
            database=self.database,
            user=self.user,
            password=self.password,
            connect_timeout=10
        )
    
    def create_conversation(self, conversation: Conversation) -> bool:
        """
        Create a new conversation record.
        
        Args:
            conversation (Conversation): Conversation object to store
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO conversations (id, user_id, user_input, response, timestamp, processed,
                                                 user_input_audio, response_audio, audio_metadata, tag, task_response)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (conversation.id, conversation.user_id, conversation.user_input,
                         conversation.response, conversation.timestamp, conversation.processed,
                         conversation.user_input_audio, conversation.response_audio,
                         json.dumps(conversation.audio_metadata) if conversation.audio_metadata else None,
                         json.dumps(conversation.tag) if conversation.tag else None,
                         conversation.task_response)
                    )
                    conn.commit()
                    return True
        except Exception as e:
            logger.error(f"Error creating conversation: {e}")
            return False
    
    def get_conversations(self, user_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get conversations for a specific user.
        
        Args:
            user_id (str): User ID to filter by
            limit (int): Maximum number of conversations to return
            
        Returns:
            List[Dict[str, Any]]: List of conversation dictionaries
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(
                        """
                        SELECT * FROM conversations 
                        WHERE user_id = %s 
                        ORDER BY timestamp DESC 
                        LIMIT %s
                        """,
                        (user_id, limit)
                    )
                    return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting conversations: {e}")
            return []
    
    def get_recent_conversations(self, user_id: str, hours: int = 24, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get recent conversations for a specific user within specified hours.
        
        Args:
            user_id (str): User ID to filter by
            hours (int): Number of hours back to look for conversations
            limit (int): Maximum number of conversations to return
            
        Returns:
            List[Dict[str, Any]]: List of recent conversation dictionaries
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(
                        """
                        SELECT * FROM conversations 
                        WHERE user_id = %s 
                        AND timestamp >= NOW() - INTERVAL '%s hours'
                        ORDER BY timestamp DESC 
                        LIMIT %s
                        """,
                        (user_id, hours, limit)
                    )
                    return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting recent conversations: {e}")
            return []
    
    def mark_processed(self, conversation_id: str) -> bool:
        """
        Mark a conversation as processed.
        
        Args:
            conversation_id (str): ID of the conversation to mark as processed
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "UPDATE conversations SET processed = TRUE WHERE id = %s",
                        (conversation_id,)
                    )
                    conn.commit()
                    return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error marking conversation as processed: {e}")
            return False
    
    def get_unprocessed_conversations(self, user_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get unprocessed conversations for a specific user.
        
        Args:
            user_id (str): User ID to filter by
            limit (int): Maximum number of conversations to return
            
        Returns:
            List[Dict[str, Any]]: List of unprocessed conversation dictionaries
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(
                        """
                        SELECT * FROM conversations 
                        WHERE user_id = %s AND processed = FALSE
                        ORDER BY timestamp ASC 
                        LIMIT %s
                        """,
                        (user_id, limit)
                    )
                    return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting unprocessed conversations: {e}")
            return []
    
    def get_user_statistics(self, user_id: str) -> Dict[str, Any]:
        """
        Get conversation statistics for a specific user.
        
        Args:
            user_id (str): User ID to get statistics for
            
        Returns:
            Dict[str, Any]: Statistics dictionary with counts and dates
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(
                        """
                        SELECT 
                            COUNT(*) as total_conversations,
                            COUNT(CASE WHEN processed = TRUE THEN 1 END) as processed_conversations,
                            COUNT(CASE WHEN processed = FALSE THEN 1 END) as unprocessed_conversations,
                            MIN(timestamp) as first_conversation,
                            MAX(timestamp) as last_conversation
                        FROM conversations 
                        WHERE user_id = %s
                        """,
                        (user_id,)
                    )
                    result = cursor.fetchone()
                    return dict(result) if result else {}
        except Exception as e:
            logger.error(f"Error getting user statistics: {e}")
            return {}
    
    def get_all_users(self) -> List[str]:
        """
        Get all unique user IDs from conversations.
        
        Returns:
            List[str]: List of unique user IDs
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT DISTINCT user_id FROM conversations")
                    return [row[0] for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting all users: {e}")
            return []
    
    def delete_user_conversations(self, user_id: str) -> bool:
        """
        Delete all conversations for a specific user.
        
        Args:
            user_id (str): User ID whose conversations to delete
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("DELETE FROM conversations WHERE user_id = %s", (user_id,))
                    deleted_count = cursor.rowcount
                    conn.commit()
                    logger.info(f"Deleted {deleted_count} conversations for user {user_id}")
                    return True
        except Exception as e:
            logger.error(f"Error deleting conversations for user {user_id}: {e}")
            return False
    
    def get_conversation_by_id(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific conversation by ID.
        
        Args:
            conversation_id (str): ID of the conversation to retrieve
            
        Returns:
            Optional[Dict[str, Any]]: Conversation dictionary or None if not found
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(
                        "SELECT * FROM conversations WHERE id = %s",
                        (conversation_id,)
                    )
                    result = cursor.fetchone()
                    return dict(result) if result else None
        except Exception as e:
            logger.error(f"Error getting conversation by ID: {e}")
            return None
    
    def get_user_conversation_statistics(self) -> Dict[str, Any]:
        """
        Get comprehensive conversation statistics per user.
        
        Returns:
            Dict[str, Any]: Dictionary containing user statistics with the following structure:
                {
                    'total_users': int,
                    'total_conversations': int,
                    'user_stats': [
                        {
                            'user_id': str,
                            'conversation_count': int,
                            'unprocessed_conversations': int,
                            'processed_conversations': int,
                            'first_conversation': datetime,
                            'last_conversation': datetime,
                            'avg_conversation_length': float
                        }
                    ],
                    'last_updated': datetime
                }
        """
        statistics_query = '''
        SELECT 
            user_id,
            COUNT(*) as conversation_count,
            COUNT(CASE WHEN processed = FALSE THEN 1 END) as unprocessed_conversations,
            COUNT(CASE WHEN processed = TRUE THEN 1 END) as processed_conversations,
            MIN(timestamp) as first_conversation,
            MAX(timestamp) as last_conversation,
            AVG(LENGTH(user_input) + LENGTH(response)) as avg_conversation_length
        FROM conversations
        GROUP BY user_id
        ORDER BY conversation_count DESC
        '''
        
        total_count_query = '''
        SELECT 
            COUNT(*) as total_conversations,
            COUNT(DISTINCT user_id) as total_users
        FROM conversations
        '''
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    # Get total counts
                    cursor.execute(total_count_query)
                    total_result = cursor.fetchone()
                    total_conversations = total_result['total_conversations'] if total_result else 0
                    total_users = total_result['total_users'] if total_result else 0
                    
                    # Get user statistics
                    cursor.execute(statistics_query)
                    results = cursor.fetchall()
                    
                    user_stats = []
                    for row in results:
                        user_stats.append({
                            'user_id': str(row['user_id']),
                            'conversation_count': int(row['conversation_count']),
                            'unprocessed_conversations': int(row['unprocessed_conversations']),
                            'processed_conversations': int(row['processed_conversations']),
                            'first_conversation': row['first_conversation'],
                            'last_conversation': row['last_conversation'],
                            'avg_conversation_length': float(row['avg_conversation_length']) if row['avg_conversation_length'] else 0.0
                        })
                    
                    statistics = {
                        'total_users': total_users,
                        'total_conversations': total_conversations,
                        'user_stats': user_stats,
                        'last_updated': datetime.now()
                    }
                    
                    logger.info(f"User conversation statistics retrieved: {total_users} users, {total_conversations} conversations")
                    return statistics
                    
        except Exception as e:
            logger.error(f"Error retrieving user conversation statistics: {e}")
            return {
                'total_users': 0,
                'total_conversations': 0,
                'user_stats': [],
                'last_updated': datetime.now(),
                'error': str(e)
            }
    
    def get_single_user_conversation_count(self, user_id: str) -> int:
        """
        Get conversation count for a single user.
        More efficient than get_user_conversation_statistics when only need one user's count.
        
        Args:
            user_id (str): The user ID to query
            
        Returns:
            int: Total conversation count for the user
        """
        query = '''
        SELECT COUNT(*) as conversation_count
        FROM conversations
        WHERE user_id = %s
        '''
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                    cur.execute(query, (user_id,))
                    result = cur.fetchone()
                    
                    if result:
                        count = int(result['conversation_count'])
                        logger.debug(f"User {user_id} has {count} total conversations")
                        return count
                    else:
                        logger.debug(f"User {user_id} has no conversations")
                        return 0
                        
        except Exception as e:
            logger.error(f"Error getting conversation count for user {user_id}: {e}")
            return 0

    def update_task_response(self, conversation_id: str, user_id: str,
                            task_response: str, tag: Optional[Dict[str, Any]] = None) -> bool:
        """
        Update task response and tag for an existing conversation

        This method is specifically designed for task followup responses.
        It updates the task_response and tag fields of an existing conversation
        after a task has been completed.

        Args:
            conversation_id (str): ID of the conversation to update
            user_id (str): User ID for validation
            task_response (str): Task completion response text
            tag (Optional[Dict[str, Any]]): Structured tag data

        Returns:
            bool: True if successful, False otherwise
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    # Prepare tag as JSON if provided
                    tag_json = json.dumps(tag) if tag else None

                    cursor.execute(
                        """
                        UPDATE conversations
                        SET task_response = %s,
                            tag = %s
                        WHERE id = %s AND user_id = %s
                        """,
                        (task_response, tag_json, conversation_id, user_id)
                    )

                    updated = cursor.rowcount > 0
                    conn.commit()

                    if updated:
                        logger.info(f"Updated task response for conversation {conversation_id}")
                    else:
                        logger.warning(f"No conversation found to update: {conversation_id} for user {user_id}")

                    return updated

        except Exception as e:
            logger.error(f"Error updating task response for conversation {conversation_id}: {e}")
            return False


# Migration notice
logger.warning("""
=============================================================================
PGVECTOR MODELS REMOVED
=============================================================================
The following models have been removed due to pgvector dependencies:
- SchemaModel: Removed (used pgvector similarity search)
- TopicModel: Removed (used pgvector similarity search)  
- SubnodeModel: Removed (used pgvector similarity search)

ConversationModel remains fully functional as it uses the conversation database.

Search functionality needs to be re-implemented with alternative vector solutions.
=============================================================================
""")