"""
Step 1: Conversation Extraction V2
Returns independent result without modifying state

Changes:
- Implements StepInterface
- Returns Step1Result dict
- Doesn't modify input state
"""

import asyncio
import logging
from typing import Dict, Any, List
from datetime import datetime, timedelta
import json
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Import ConversationModel for database operations
try:
    from database.sql_model import ConversationModel
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False
    ConversationModel = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Step1ConversationExtraction:
    """
    Step 1: Extract recent conversations from database
    Returns independent result dict
    """
    
    def __init__(self, conversation_limit: int = 10):
        """
        Args:
            conversation_limit: Number of recent conversations to retrieve (default 10)
        """
        self.conversation_limit = conversation_limit
        self.db_connection = None
    
    async def execute(self, user_id: str, dependencies: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute step 1: Extract conversations
        
        Args:
            user_id: User identifier
            dependencies: No dependencies needed for step 1
            
        Returns:
            Step1Result dict with conversations and metadata
        """
        logger.info(f"Extracting conversations for user: {user_id}")
        logger.info(f"Fetching last {self.conversation_limit} conversations")
        
        start_time = datetime.now()
        
        try:
            # Fetch recent conversations from database
            conversations = await self._fetch_recent_conversations(
                user_id=user_id,
                limit=self.conversation_limit
            )
            
            # Calculate statistics
            total_messages = sum(
                len(conv.get("messages", [])) 
                for conv in conversations
            )
            
            # Get time range from conversations
            if conversations:
                # Get earliest and latest conversation times
                conv_times = []
                for conv in conversations:
                    if "created_at" in conv:
                        conv_times.append(conv["created_at"])
                
                if conv_times:
                    earliest = min(conv_times)
                    latest = max(conv_times)
                else:
                    earliest = latest = datetime.now().isoformat()
            else:
                earliest = latest = datetime.now().isoformat()
            
            # Prepare result (independent dict)
            result = {
                "conversations": conversations,
                "conversation_count": len(conversations),
                "total_messages": total_messages,
                "time_range": {
                    "start_time": earliest,
                    "end_time": latest
                },
                "extraction_method": "database" if conversations else "empty",
                "conversation_limit": self.conversation_limit
            }
            
            logger.info(f"✅ Extracted {len(conversations)} conversations with {total_messages} messages")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in conversation extraction: {e}")
            
            # Return error result
            return {
                "conversations": [],
                "conversation_count": 0,
                "total_messages": 0,
                "time_range": {
                    "start_time": "",
                    "end_time": datetime.now().isoformat()
                },
                "extraction_method": "error",
                "error": str(e)
            }
    
    async def _fetch_recent_conversations(
        self, 
        user_id: str, 
        limit: int
    ) -> List[Dict[str, Any]]:
        """
        Fetch recent conversations from database using ConversationModel
        
        Returns:
            List of conversation dictionaries
        """
        if not DB_AVAILABLE or not ConversationModel:
            logger.warning("Database not available, using mock data")
            return self._get_mock_conversations(user_id)
            
        try:
            # Use ConversationModel to fetch conversations
            conversation_model = ConversationModel()
            conversations_data = conversation_model.get_recent_conversations(user_id, limit=limit)
            
            # Convert to expected format (conv is a dict, not an object)
            conversations = []
            for conv in conversations_data:
                conversations.append({
                    "conversation_id": str(conv['id']),
                    "user_id": str(conv['user_id']),
                    "created_at": conv['timestamp'].isoformat() if conv['timestamp'] else None,
                    "messages": [
                        {
                            "role": "user",
                            "content": conv['user_input'],
                            "timestamp": conv['timestamp'].isoformat() if conv['timestamp'] else None
                        },
                        {
                            "role": "assistant", 
                            "content": conv['response'],
                            "timestamp": conv['timestamp'].isoformat() if conv['timestamp'] else None
                        }
                    ]
                })
            
            logger.info(f"Successfully fetched {len(conversations)} conversations using ConversationModel")
            return conversations
            
        except Exception as e:
            logger.error(f"Database fetch error: {e}")
            
            # Fallback to mock data for testing
            logger.warning("Using mock data due to database error")
            return self._get_mock_conversations(user_id)
    
    def _get_mock_conversations(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get mock conversations for testing
        """
        try:
            mock_file = "test_data/step1_output_mock.json"
            if os.path.exists(mock_file):
                with open(mock_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get("conversations", [])
        except:
            pass
        
        # Fallback mock data
        return [
            {
                "conversation_id": "mock-conv-1",
                "user_id": user_id,
                "created_at": (datetime.now() - timedelta(hours=2)).isoformat(),
                "messages": [
                    {
                        "role": "user",
                        "content": "I'm working on the Makoto AI agent project",
                        "timestamp": (datetime.now() - timedelta(hours=2)).isoformat()
                    },
                    {
                        "role": "assistant",
                        "content": "That sounds interesting! How can I help with your AI agent?",
                        "timestamp": (datetime.now() - timedelta(hours=2, minutes=-5)).isoformat()
                    }
                ]
            },
            {
                "conversation_id": "mock-conv-2",
                "user_id": user_id,
                "created_at": (datetime.now() - timedelta(hours=5)).isoformat(),
                "messages": [
                    {
                        "role": "user",
                        "content": "The debugging is really difficult today",
                        "timestamp": (datetime.now() - timedelta(hours=5)).isoformat()
                    }
                ]
            }
        ]


async def test_step1():
    """Test Step 1 independently"""
    
    step1 = Step1ConversationExtraction(conversation_limit=10)  # Get last 10 conversations
    
    # Execute with only user_id
    result = await step1.execute(
        user_id="test_user",
        dependencies={}  # No dependencies for step 1
    )
    
    # Save result
    output_file = "test_data/step1_result_v2.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"✅ Step 1 result saved to {output_file}")
    
    # Print summary
    print("\n" + "=" * 60)
    print("STEP 1 RESULT SUMMARY")
    print("=" * 60)
    print(f"Conversations: {result['conversation_count']}")
    print(f"Total messages: {result['total_messages']}")
    print(f"Time range: {result['time_range']['start_time']} to {result['time_range']['end_time']}")
    print(f"Method: {result['extraction_method']}")


if __name__ == "__main__":
    asyncio.run(test_step1())