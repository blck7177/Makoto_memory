# =============================================================================
# Memory Management Container - Conversation Extractor
# =============================================================================

import sys
import os
from typing import List, Dict, Any, Optional
from datetime import datetime

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from database.sql_model import ConversationModel, Conversation
from utils.logger import get_logger

class ConversationExtractor:
    """
    Class to extract unprocessed conversations from the database for memory processing.
    """
    
    def __init__(self, logger=None):
        """
        Initialize the ConversationExtractor.
        
        Args:
            logger: Optional shared logger instance. If not provided, creates its own.
        """
        self.logger = logger if logger else get_logger("ConversationExtractor")
        self.conversation_model = ConversationModel()
        self.logger.log_info("ConversationExtractor:ConversationExtractor initialized successfully")

    def get_unprocessed_conversations(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Extract oldest unprocessed conversations for a specific user.
        
        Args:
            user_id (str): The user ID to extract conversations for
            limit (int): Maximum number of conversations to extract (default: 20)
            
        Returns:
            List[Dict[str, Any]]: List of unprocessed conversation dictionaries
        """
        self.logger.log_info(f"ConversationExtractor:Extracting up to {limit} unprocessed conversations for user {user_id}")
        
        try:
            conversations = self.conversation_model.get_unprocessed_conversations(user_id, limit)
            
            if not conversations:
                self.logger.log_info(f"ConversationExtractor:No unprocessed conversations found for user {user_id}")
                return []
            
            self.logger.log_info(f"ConversationExtractor:Successfully extracted {len(conversations)} unprocessed conversations for user {user_id}")
            return conversations
            
        except Exception as e:
            self.logger.log_error(f"ConversationExtractor:Error extracting conversations for user {user_id}: {e}")
            raise

    def format_conversations_for_processing(self, conversations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Format conversations into a structured format for processing.
        
        Args:
            conversations (List[Dict[str, Any]]): List of conversation dictionaries
            
        Returns:
            List[Dict[str, Any]]: Formatted conversation data
        """
        self.logger.log_info(f"ConversationExtractor:Formatting {len(conversations)} conversations for processing")
        
        try:
            formatted_conversations = []
            
            for conversation in conversations:
                formatted_conv = {
                    "id": conversation['id'],  # Include the conversation ID
                    "user_input": conversation['user_input'],
                    "response": conversation['response'],
                    "time-stamp": conversation['timestamp'].isoformat() if conversation['timestamp'] else datetime.now().isoformat()
                }
                formatted_conversations.append(formatted_conv)
            
            self.logger.log_info(f"ConversationExtractor:Successfully formatted {len(formatted_conversations)} conversations")
            return formatted_conversations
            
        except Exception as e:
            self.logger.log_error(f"ConversationExtractor:Error formatting conversations: {e}")
            raise

    def get_conversation_ids(self, conversations: List[Dict[str, Any]]) -> List[str]:
        """
        Extract conversation IDs from a list of conversation dictionaries.
        
        Args:
            conversations (List[Dict[str, Any]]): List of conversation dictionaries
            
        Returns:
            List[str]: List of conversation IDs
        """
        try:
            conversation_ids = [conv['id'] for conv in conversations if conv.get('id')]
            self.logger.log_debug(f"ConversationExtractor:Extracted {len(conversation_ids)} conversation IDs")
            return conversation_ids
            
        except Exception as e:
            self.logger.log_error(f"ConversationExtractor:Error extracting conversation IDs: {e}")
            raise

    def mark_conversations_processed(self, conversation_ids: List[str]) -> bool:
        """
        Mark conversations as processed in the database.
        
        Args:
            conversation_ids (List[str]): List of conversation IDs to mark as processed
            
        Returns:
            bool: True if successful, False otherwise
        """
        if not conversation_ids:
            self.logger.log_info("ConversationExtractor:No conversation IDs provided for marking as processed")
            return True
            
        self.logger.log_info(f"ConversationExtractor:Marking {len(conversation_ids)} conversations as processed")
        
        try:
            # Mark each conversation as processed individually
            success_count = 0
            for conv_id in conversation_ids:
                if self.conversation_model.mark_processed(conv_id):
                    success_count += 1
            
            success = success_count == len(conversation_ids)
            
            if success:
                self.logger.log_info(f"ConversationExtractor:Successfully marked {len(conversation_ids)} conversations as processed")
            else:
                self.logger.log_warning(f"ConversationExtractor:Marked {success_count}/{len(conversation_ids)} conversations as processed")
            
            return success
            
        except Exception as e:
            self.logger.log_error(f"ConversationExtractor:Error marking conversations as processed: {e}")
            raise

    def get_user_unprocessed_count(self, user_id: str) -> int:
        """
        Get the count of unprocessed conversations for a specific user.
        
        Args:
            user_id (str): The user ID to check
            
        Returns:
            int: Number of unprocessed conversations
        """
        try:
            # Get user statistics which includes unprocessed count
            stats = self.conversation_model.get_user_conversation_statistics()
            
            for user_stat in stats.get('user_stats', []):
                if user_stat['user_id'] == user_id:
                    count = user_stat.get('unprocessed_conversations', 0)
                    self.logger.log_debug(f"ConversationExtractor:User {user_id} has {count} unprocessed conversations")
                    return count
            
            # User not found in statistics
            self.logger.log_debug(f"ConversationExtractor:User {user_id} not found in statistics - returning 0")
            return 0
            
        except Exception as e:
            self.logger.log_error(f"ConversationExtractor:Error getting unprocessed count for user {user_id}: {e}")
            return 0

    def validate_conversation_data(self, conversations: List[Dict[str, Any]]) -> bool:
        """
        Validate that conversations have the required data for processing.
        
        Args:
            conversations (List[Dict[str, Any]]): List of conversation dictionaries to validate
            
        Returns:
            bool: True if all conversations are valid, False otherwise
        """
        if not conversations:
            self.logger.log_info("ConversationExtractor:No conversations to validate")
            return False
        
        try:
            for i, conv in enumerate(conversations):
                if not conv.get('user_input') or not conv.get('response'):
                    self.logger.log_error(f"ConversationExtractor:Conversation {i} missing required data (user_input or response)")
                    return False
                
                if not conv.get('id') or not conv.get('user_id'):
                    self.logger.log_error(f"ConversationExtractor:Conversation {i} missing ID or user_id")
                    return False
            
            self.logger.log_info(f"ConversationExtractor:All {len(conversations)} conversations passed validation")
            return True
            
        except Exception as e:
            self.logger.log_error(f"ConversationExtractor:Error validating conversations: {e}")
            return False 