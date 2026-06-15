#!/usr/bin/env python3
"""
Podcast Keyword Recommendation Service
生成基于多数据源的 podcast 关键词推荐
采用 3+3+2+2 推荐规格
"""

import sys
import os
import json
import redis
import re
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pymongo import MongoClient, DESCENDING
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue
import logging
import psycopg2
import psycopg2.extras

# Add parent directories to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))
sys.path.append(os.path.join(os.path.dirname(__file__), '../../utils'))
sys.path.append(os.path.join(os.path.dirname(__file__), '../../database'))

# Import LLM client
from utils.llm_client import send_llm_request

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# MongoDB Configuration
MONGODB_HOST = os.getenv("MONGODB_HOST", "mongodb")
MONGODB_PORT = int(os.getenv("MONGODB_PORT", 27017))
MONGODB_DATABASE = os.getenv("MONGODB_DATABASE", "memory_db")


class KeywordRecommendationService:
    """
    Podcast Keyword Recommendation Service
    Generates keyword recommendations based on 4 data sources
    """
    
    def __init__(self, user_id: str):
        """Initialize the service with user ID"""
        self.user_id = user_id
        self.redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
        logger.info(f"Initialized KeywordRecommendationService for user: {user_id}")
    
    def get_mongodb_podcast_keywords(self, days: int = 5) -> List[str]:
        """
        Get recent podcast keywords from MongoDB
        
        Args:
            days: Number of days to look back (default 5)
        
        Returns:
            List of unique keywords from recent podcast executions
        """
        try:
            # Connect to MongoDB
            connection_string = f"mongodb://{MONGODB_HOST}:{MONGODB_PORT}/"
            client = MongoClient(connection_string, serverSelectionTimeoutMS=5000)
            db = client[MONGODB_DATABASE]
            
            # Get user collection
            collection_name = f"{self.user_id}_tasks"
            collection = db[collection_name]
            
            # Query for recent podcast service executions
            cutoff_date = datetime.now() - timedelta(days=days)
            query = {
                "service": "podcast",
                "status.state": "completed",
                "created_at": {"$gte": cutoff_date}
            }
            
            # Get documents
            documents = list(collection.find(query).sort("created_at", DESCENDING))
            
            # Extract all keywords (from results.keywords, not request_data)
            all_keywords = set()
            for doc in documents:
                keywords = doc.get("results", {}).get("keywords", [])
                if keywords:
                    all_keywords.update(keywords)
            
            keywords_list = list(all_keywords)
            logger.info(f"Found {len(keywords_list)} unique keywords from {len(documents)} podcast executions")
            
            client.close()
            return keywords_list
            
        except Exception as e:
            logger.error(f"Failed to get MongoDB podcast keywords: {e}")
            return []
    
    def get_qdrant_entities(self, top_n: int = 30) -> List[Dict[str, Any]]:
        """
        Get entity nodes from Qdrant (excluding emotion type)
        
        Args:
            top_n: Number of top entities to return (default 30)
        
        Returns:
            List of top N entity dictionaries sorted by frequency
        """
        try:
            # Connect to Qdrant
            client = QdrantClient(host="qdrant", port=6333)
            collection_name = self.user_id  # Direct user_id, no prefix
            
            # Check if collection exists
            collections = client.get_collections()
            collection_names = [col.name for col in collections.collections]
            
            if collection_name not in collection_names:
                logger.warning(f"Qdrant collection {collection_name} does not exist")
                return []
            
            # Build filter: record_type = entity AND entity_type != emotion
            filter_conditions = Filter(
                must=[
                    FieldCondition(
                        key="record_type",
                        match=MatchValue(value="entity")
                    )
                ],
                must_not=[
                    FieldCondition(
                        key="entity_type",
                        match=MatchValue(value="emotion")
                    )
                ]
            )
            
            # Get all matching points
            results = client.scroll(
                collection_name=collection_name,
                scroll_filter=filter_conditions,
                limit=200,  # Fetch more to ensure we have enough
                with_payload=True,
                with_vectors=False
            )
            
            entities = []
            for point in results[0]:
                # Double-check emotion filtering
                if point.payload.get("entity_type", "").lower() == "emotion":
                    continue
                    
                entity_data = {
                    "id": point.id,
                    "label": point.payload.get("label", ""),
                    "entity_type": point.payload.get("entity_type", ""),
                    "frequency": point.payload.get("frequency", 1)
                }
                entities.append(entity_data)
            
            # Sort by frequency (descending) and take top N
            entities.sort(key=lambda x: x["frequency"], reverse=True)
            top_entities = entities[:top_n]
            
            logger.info(f"Found {len(entities)} entities, returning top {len(top_entities)}")
            return top_entities
            
        except Exception as e:
            logger.error(f"Failed to get Qdrant entities: {e}")
            return []
    
    def get_redis_user_profile(self) -> Optional[Dict[str, Any]]:
        """
        Get user profile from Redis
        
        Returns:
            User profile dictionary or None if not found
        """
        try:
            # Get user profile
            profile_key = f"user_profile:{self.user_id}"
            profile_json = self.redis_client.get(profile_key)
            
            if profile_json:
                profile = json.loads(profile_json)
                logger.info(f"User profile found for {self.user_id}")
                return profile
            else:
                logger.warning(f"No user profile found for {self.user_id}")
                return None
                
        except Exception as e:
            logger.error(f"Failed to get Redis user profile: {e}")
            return None
    
    def get_conversation_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get recent conversation history from ConversationDB
        
        Args:
            limit: Maximum number of conversations to retrieve
        
        Returns:
            List of conversation dictionaries
        """
        try:
            # Database connection parameters
            host = os.getenv("POSTGRES_CONVERSATION_HOST", "postgres-conversation")
            port = 5432
            database = "conversation_db"
            user = "postgres"
            password = os.getenv("POSTGRES_CONVERSATION_PASSWORD", "")
            
            # Connect to database
            conn = psycopg2.connect(
                host=host,
                port=port,
                database=database,
                user=user,
                password=password,
                connect_timeout=10
            )
            
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                # Get recent conversations (no time limit, just the most recent ones)
                cursor.execute(
                    """
                    SELECT id, user_id, user_input, response, timestamp, processed
                    FROM conversations 
                    WHERE user_id = %s 
                    ORDER BY timestamp DESC 
                    LIMIT %s
                    """,
                    (self.user_id, limit)
                )
                conversations = [dict(row) for row in cursor.fetchall()]
            
            conn.close()
            logger.info(f"Found {len(conversations)} recent conversations")
            return conversations
            
        except Exception as e:
            logger.error(f"Failed to get conversation history: {e}")
            return []
    
    def format_entities(self, entities: List[Dict[str, Any]]) -> str:
        """
        Format entity list for prompt
        
        Args:
            entities: List of entity dictionaries
        
        Returns:
            Formatted string for prompt
        """
        if not entities:
            return "无实体数据"
        
        formatted_lines = []
        for i, entity in enumerate(entities[:30], 1):  # Limit to top 30
            label = entity.get("label", "")
            entity_type = entity.get("entity_type", "")
            frequency = entity.get("frequency", 1)
            formatted_lines.append(f"{i}. {label} (类型: {entity_type}, 频率: {frequency})")
        
        return "\n".join(formatted_lines)
    
    def format_conversations(self, conversations: List[Dict[str, Any]]) -> str:
        """
        Format conversation list for prompt
        
        Args:
            conversations: List of conversation dictionaries
        
        Returns:
            Formatted string for prompt
        """
        if not conversations:
            return "无对话数据"
        
        formatted_lines = []
        for i, conv in enumerate(conversations[:10], 1):  # Show 10 most recent conversations
            user_input = conv.get("user_input", "")[:200]  # Truncate long inputs
            response = conv.get("response", "")[:200]
            timestamp = conv.get("timestamp", "")
            
            formatted_lines.append(f"对话 {i} ({timestamp}):")
            formatted_lines.append(f"  用户: {user_input}")
            formatted_lines.append(f"  助手: {response}")
            formatted_lines.append("")
        
        return "\n".join(formatted_lines)
    
    def build_recommendation_prompt(self,
                                   podcast_keywords: List[str],
                                   entities: List[Dict],
                                   user_profile: Dict,
                                   conversations: List[Dict]) -> str:
        """
        Build prompt for LLM recommendation
        
        Args:
            podcast_keywords: List of historical podcast keywords
            entities: List of entity dictionaries
            user_profile: User profile dictionary
            conversations: List of conversation dictionaries
        
        Returns:
            Formatted prompt string
        """
        # Handle empty or None user_profile
        if not user_profile:
            user_profile = {}
        
        # Format user profile with all fields
        profile_fields = [
            ('身份', 'identity'),
            ('教育', 'education'),
            ('工作技能', 'work_and_skill'),
            ('兴趣', 'interest'),
            ('生活方式', 'lifestyle'),
            ('人际关系', 'relationship'),
            ('价值观信念', 'values_beliefs'),
            ('愿望', 'aspirations'),
            ('数字行为', 'digital_behavior'),
            ('健康', 'health'),
            ('财务', 'finance'),
            ('位置', 'location')
        ]
        
        profile_text = []
        for label, key in profile_fields:
            value = user_profile.get(key, '暂无信息')
            if value and value != '暂无相关信息':
                profile_text.append(f"{label}: {value}")
        
        profile_section = '\n'.join(profile_text) if profile_text else '无用户画像数据'
        
        prompt = f"""你是一个智能推荐助手，请根据用户的历史数据推荐 podcast 关键词。

** 请注意 ** 不是所有提供的词语都适合作为 Podcast 的搜索关键词。 
** 请注意 ** 重点寻找适合进行新闻类搜索的的 Podcast 关键词。

## 数据输入

### 1. 历史 Podcast 关键词（过去5天）
{', '.join(podcast_keywords[:20]) if podcast_keywords else '无历史关键词'}

### 2. 用户知识图谱实体（按频率排序）
{self.format_entities(entities)}

### 3. 用户画像
{profile_section}

### 4. 最近对话内容（10条）
{self.format_conversations(conversations)}

## 推荐要求

请严格按照以下规格推荐关键词：
1. 从"历史 Podcast 关键词"中选择 3 个最相关的（如果不足3个，用其他来源补充）
2. 从"用户知识图谱实体"中选择 3 个最重要的
3. 从"用户画像"中提炼 2 个核心关键词
4. 从"最近对话内容"中提炼 2 个热点关键词

总共推荐 10 个关键词，关键词应该：
- 简洁明了（2-4个字为主）
- 适合作为新闻搜索关键词
- 覆盖用户的不同兴趣领域
- 避免过于宽泛或过于具体

## 输出格式
recommendation：【关键词1, 关键词2, 关键词3, 关键词4, 关键词5, 关键词6, 关键词7, 关键词8, 关键词9, 关键词10】

注意：请直接输出recommendation行，不要有其他说明文字。"""
        
        return prompt
    
    def generate_recommendations(self, prompt: str) -> List[str]:
        """
        Generate recommendations using LLM
        
        Args:
            prompt: The formatted prompt string
        
        Returns:
            List of recommended keywords
        """
        try:
            # Build payload for LLM
            payload = {
                "model": os.getenv('LLM_MODEL', 'gemini-2.5-flash'),
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 1000,  # Increased from 500 to give room for actual response
                "thinking": True,  # Disable thinking to save tokens for actual content
                "thinking_budget": 400  # Not needed when thinking is disabled
            }
            
            # Get API key - try both GEMINI_API_KEY and GOOGLE_API_KEY
            api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
            if not api_key:
                raise ValueError("No API key found. Please set GEMINI_API_KEY or GOOGLE_API_KEY environment variable.")
            
            # Send request using llm_client with proper monitoring parameters
            response = send_llm_request(
                payload=payload,
                provider="gemini",  # llm_client expects lowercase
                api_key=api_key,
                user_id=self.user_id,  # Pass user_id for broker reporting
                request_type='service-podcast_keyword_recommendation'  # Proper request type for monitoring
            )
            
            # Extract token usage information
            token_usage = {}
            if hasattr(response, 'usage') and response.usage:
                token_usage = {
                    'input_tokens': response.usage.get('input_tokens', 0),
                    'output_tokens': response.usage.get('output_tokens', 0),
                    'cached_tokens': response.usage.get('cached_tokens', 0),
                    'total_tokens': response.usage.get('total_tokens', 0)
                }
                logger.info(f"[Podcast Keywords] Token usage - Input: {token_usage['input_tokens']}, "
                           f"Output: {token_usage['output_tokens']}, Total: {token_usage['total_tokens']}")

            # Debug: Print raw response object
            logger.debug(f"LLM raw response type: {type(response)}")
            logger.debug(f"LLM raw response: {response}")

            # Extract content from response
            content = response.content
            logger.debug(f"LLM response content type: {type(content)}")
            logger.debug(f"LLM response content: {content}")
            
            # Check if content is None or empty
            if not content:
                logger.error(f"LLM response content is empty or None")
                logger.error(f"Full response object: {vars(response) if hasattr(response, '__dict__') else response}")
                return []
            
            # Use regex to extract recommendation：【...】
            match = re.search(r'recommendation[：:]\s*【([^】]+)】', content, re.IGNORECASE)
            if match:
                keywords_str = match.group(1)
                keywords = [k.strip() for k in keywords_str.split(',')]
                keywords = keywords[:10]  # Ensure max 10 keywords
                logger.info(f"Successfully extracted {len(keywords)} keywords: {keywords}")
                return keywords, token_usage
            else:
                logger.error(f"Failed to parse keywords from LLM response")
                logger.error(f"Full content: {content}")
                return [], token_usage

        except Exception as e:
            logger.error(f"Failed to generate recommendations: {e}")
            return [], {}
    
    def save_recommendations(self, keywords: List[str]) -> bool:
        """
        Save recommendations to Redis
        
        Args:
            keywords: List of recommended keywords
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Build storage data with source distribution
            recommendation_data = {
                "keywords": keywords,
                "generated_at": datetime.now().isoformat(),
                "source_distribution": {
                    "podcast_history": keywords[:3] if len(keywords) >= 3 else keywords,
                    "knowledge_graph": keywords[3:6] if len(keywords) >= 6 else [],
                    "user_profile": keywords[6:8] if len(keywords) >= 8 else [],
                    "conversation": keywords[8:10] if len(keywords) >= 10 else []
                },
                "user_id": self.user_id
            }
            
            # Store to Redis with 24 hour expiration
            key = f"podcast_keyword_recommendation:{self.user_id}"
            self.redis_client.setex(
                key,
                86400,  # 24 hours in seconds
                json.dumps(recommendation_data, ensure_ascii=False)
            )
            
            # Update last recommendation time with 48 hour expiration
            self.redis_client.setex(
                f"keyword_recommendation_last_update:{self.user_id}",
                172800,  # 48 hours in seconds
                datetime.now().isoformat()
            )
            
            logger.info(f"Successfully saved {len(keywords)} recommendations for user {self.user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save recommendations: {e}")
            return False
    
    def generate(self) -> Dict[str, Any]:
        """
        Main method to generate keyword recommendations
        
        Returns:
            Dictionary with status and recommendations
        """
        try:
            logger.info(f"Starting keyword recommendation generation for user {self.user_id}")
            
            # Step 1: Get data from all sources
            logger.info("Step 1: Fetching data from all sources...")
            podcast_keywords = self.get_mongodb_podcast_keywords()
            entities = self.get_qdrant_entities()
            user_profile = self.get_redis_user_profile()
            conversations = self.get_conversation_history()
            
            # Log data availability
            logger.info(f"Data fetched - Keywords: {len(podcast_keywords)}, Entities: {len(entities)}, "
                       f"Profile: {'Yes' if user_profile else 'No'}, Conversations: {len(conversations)}")
            
            # Step 2: Build prompt
            logger.info("Step 2: Building recommendation prompt...")
            prompt = self.build_recommendation_prompt(
                podcast_keywords,
                entities,
                user_profile,
                conversations
            )
            
            # Step 3: Generate recommendations
            logger.info("Step 3: Generating recommendations via LLM...")
            recommendations, token_usage = self.generate_recommendations(prompt)

            if not recommendations:
                logger.warning("No recommendations generated, using fallback...")
                # Fallback: Use top entities and keywords
                fallback_keywords = []
                fallback_keywords.extend(podcast_keywords[:5])
                fallback_keywords.extend([e["label"] for e in entities[:5]])
                recommendations = fallback_keywords[:10]
                token_usage = {}  # No token usage for fallback
            
            # Step 4: Save results
            logger.info("Step 4: Saving recommendations to Redis...")
            success = self.save_recommendations(recommendations)
            
            return {
                "status": "success" if success else "failed",
                "user_id": self.user_id,
                "recommendations": recommendations,
                "timestamp": datetime.now().isoformat(),
                "token_usage": token_usage,  # Include token usage in response
                "data_sources": {
                    "podcast_keywords_count": len(podcast_keywords),
                    "entities_count": len(entities),
                    "has_profile": user_profile is not None,
                    "conversations_count": len(conversations)
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to generate recommendations for {self.user_id}: {e}")
            return {
                "status": "failed",
                "user_id": self.user_id,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }


def main():
    """
    Test the recommendation service
    """
    # Test user ID
    test_user_id = "c33498ee-2363-484f-b996-94c85295996b"
    
    print("\n" + "="*60)
    print("PODCAST KEYWORD RECOMMENDATION SERVICE TEST")
    print("="*60)
    
    # Initialize service
    service = KeywordRecommendationService(test_user_id)
    
    # Generate recommendations
    result = service.generate()
    
    # Print results
    print("\n" + "="*60)
    print("RESULTS")
    print("="*60)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # Check if recommendations were saved to Redis
    if result["status"] == "success":
        print("\n" + "="*60)
        print("VERIFYING REDIS STORAGE")
        print("="*60)
        
        redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
        
        # Get saved recommendations
        key = f"podcast_keyword_recommendation:{test_user_id}"
        saved_data = redis_client.get(key)
        
        if saved_data:
            saved_json = json.loads(saved_data)
            print("Saved recommendations:")
            print(json.dumps(saved_json, indent=2, ensure_ascii=False))
        else:
            print("❌ No recommendations found in Redis")
        
        # Check last update time
        update_key = f"keyword_recommendation_last_update:{test_user_id}"
        last_update = redis_client.get(update_key)
        if last_update:
            print(f"\nLast update time: {last_update}")


if __name__ == "__main__":
    main()