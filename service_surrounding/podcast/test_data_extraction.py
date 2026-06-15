#!/usr/bin/env python3
"""
Test script for extracting data from 4 sources for podcast keyword recommendation
Tests MongoDB, Qdrant, Redis, and ConversationDB connections and data retrieval
"""

import sys
import os
import json
import redis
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
sys.path.append(os.path.join(os.path.dirname(__file__), '../../database'))

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Test user ID
TEST_USER_ID = "c33498ee-2363-484f-b996-94c85295996b"

# MongoDB Configuration
MONGODB_HOST = os.getenv("MONGODB_HOST", "mongodb")
MONGODB_PORT = int(os.getenv("MONGODB_PORT", 27017))
MONGODB_DATABASE = os.getenv("MONGODB_DATABASE", "memory_db")


def get_mongodb_podcast_keywords(user_id: str, days: int = 5) -> List[str]:
    """
    Get recent podcast keywords from MongoDB
    
    Args:
        user_id: User identifier
        days: Number of days to look back (default 5)
    
    Returns:
        List of unique keywords from recent podcast executions
    """
    try:
        print(f"\n{'='*60}")
        print(f"1. MongoDB - Podcast Keywords (last {days} days)")
        print(f"{'='*60}")
        
        # Connect to MongoDB
        connection_string = f"mongodb://{MONGODB_HOST}:{MONGODB_PORT}/"
        client = MongoClient(connection_string, serverSelectionTimeoutMS=5000)
        db = client[MONGODB_DATABASE]
        
        # Get user collection
        collection_name = f"{user_id}_tasks"
        collection = db[collection_name]
        
        print(f"Connected to MongoDB: {MONGODB_HOST}:{MONGODB_PORT}")
        print(f"Database: {MONGODB_DATABASE}")
        print(f"Collection: {collection_name}")
        
        # Query for recent podcast service executions
        cutoff_date = datetime.now() - timedelta(days=days)
        query = {
            "service": "podcast",
            "status.state": "completed",
            "created_at": {"$gte": cutoff_date}
        }
        
        # Get documents
        documents = list(collection.find(query).sort("created_at", DESCENDING))
        print(f"\nFound {len(documents)} podcast executions in last {days} days")
        
        # Extract all keywords
        all_keywords = set()
        for doc in documents:
            # Keywords are in results.keywords, not request_data.keywords
            keywords = doc.get("results", {}).get("keywords", [])
            if keywords:
                all_keywords.update(keywords)
                print(f"\nExecution ID: {doc.get('execution_id', 'N/A')}")
                print(f"Created at: {doc.get('created_at', 'N/A')}")
                print(f"Keywords: {keywords}")
        
        keywords_list = list(all_keywords)
        print(f"\n📊 Total unique keywords: {len(keywords_list)}")
        print(f"Keywords: {keywords_list}")
        
        client.close()
        return keywords_list
        
    except Exception as e:
        logger.error(f"Failed to get MongoDB podcast keywords: {e}")
        print(f"❌ Error: {e}")
        return []


def get_qdrant_entities(user_id: str, top_n: int = 20) -> List[Dict[str, Any]]:
    """
    Get entity nodes from Qdrant (excluding emotion type)
    
    Args:
        user_id: User identifier
        top_n: Number of top entities to return (default 20)
    
    Returns:
        List of top N entity dictionaries sorted by frequency
    """
    try:
        print(f"\n{'='*60}")
        print(f"2. Qdrant - Entity Nodes (Top {top_n}, excluding emotions)")
        print(f"{'='*60}")
        
        # Connect to Qdrant
        client = QdrantClient(host="qdrant", port=6333)
        collection_name = user_id  # Direct user_id, no prefix
        
        print(f"Connected to Qdrant: qdrant:6333")
        print(f"Collection: {collection_name}")
        
        # Check if collection exists
        collections = client.get_collections()
        collection_names = [col.name for col in collections.collections]
        
        if collection_name not in collection_names:
            print(f"⚠️ Collection {collection_name} does not exist")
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
        
        # Get all matching points (fetch more to ensure we have enough after filtering)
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
                "frequency": point.payload.get("frequency", 1),
                "first_mention": point.payload.get("first_mention", ""),
                "last_mention": point.payload.get("last_mention", "")
            }
            entities.append(entity_data)
        
        # Sort by frequency (descending) and take top N
        entities.sort(key=lambda x: x["frequency"], reverse=True)
        top_entities = entities[:top_n]
        
        print(f"\n📊 Total entities found (excluding emotions): {len(entities)}")
        print(f"Returning top {len(top_entities)} entities")
        
        # Print top entities
        print(f"\nTop {len(top_entities)} entities by frequency:")
        for i, entity in enumerate(top_entities, 1):
            print(f"{i:2}. {entity['label']:<30} (type: {entity['entity_type']:<15}, freq: {entity['frequency']:3})")
        
        # Print entity type distribution for all entities
        type_distribution = {}
        for entity in entities:
            entity_type = entity['entity_type']
            type_distribution[entity_type] = type_distribution.get(entity_type, 0) + 1
        
        print("\nEntity type distribution (all entities):")
        for entity_type, count in sorted(type_distribution.items(), key=lambda x: x[1], reverse=True):
            print(f"  {entity_type}: {count}")
        
        return top_entities
        
    except Exception as e:
        logger.error(f"Failed to get Qdrant entities: {e}")
        print(f"❌ Error: {e}")
        return []


def get_redis_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    """
    Get user profile from Redis
    
    Args:
        user_id: User identifier
    
    Returns:
        User profile dictionary or None if not found
    """
    try:
        print(f"\n{'='*60}")
        print(f"3. Redis - User Profile")
        print(f"{'='*60}")
        
        # Connect to Redis
        redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
        
        print(f"Connected to Redis: redis:6379")
        
        # Get user profile
        profile_key = f"user_profile:{user_id}"
        profile_json = redis_client.get(profile_key)
        
        if profile_json:
            profile = json.loads(profile_json)
            print(f"\n✅ User profile found for key: {profile_key}")
            
            # Print profile fields
            print("\nProfile details:")
            for key in ['identity', 'education', 'work_and_skill', 'interest']:
                value = profile.get(key, 'Not set')
                print(f"  {key}: {value}")
            
            # Print other available fields
            other_fields = [k for k in profile.keys() if k not in ['identity', 'education', 'work_and_skill', 'interest']]
            if other_fields:
                print("\nOther fields available:")
                for field in other_fields:
                    print(f"  {field}: {profile.get(field, '')[:100]}...")  # Truncate long values
            
            return profile
        else:
            print(f"⚠️ No user profile found for key: {profile_key}")
            return None
            
    except Exception as e:
        logger.error(f"Failed to get Redis user profile: {e}")
        print(f"❌ Error: {e}")
        return None


def get_conversation_history(user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    """
    Get recent conversation history from ConversationDB
    
    Args:
        user_id: User identifier
        limit: Maximum number of conversations to retrieve
    
    Returns:
        List of conversation dictionaries
    """
    try:
        print(f"\n{'='*60}")
        print(f"4. ConversationDB - Recent Conversations (limit: {limit})")
        print(f"{'='*60}")
        
        # Database connection parameters
        host = os.getenv("POSTGRES_CONVERSATION_HOST", "postgres-conversation")
        port = 5432
        database = "conversation_db"
        user = "postgres"
        password = os.getenv("POSTGRES_CONVERSATION_PASSWORD", "")
        
        print(f"Connecting to PostgreSQL: {host}:{port}/{database}")
        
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
                (user_id, limit)
            )
            conversations = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        print(f"\n📊 Total conversations found: {len(conversations)}")
        
        # Print conversation summaries
        for i, conv in enumerate(conversations, 1):
            print(f"\n{i}. Conversation ID: {conv['id']}")
            print(f"   Timestamp: {conv['timestamp']}")
            print(f"   Processed: {conv['processed']}")
            print(f"   User input: {conv['user_input'][:100]}...")
            print(f"   Response: {conv['response'][:100]}...")
        
        return conversations
        
    except Exception as e:
        logger.error(f"Failed to get conversation history: {e}")
        print(f"❌ Error: {e}")
        return []


def main():
    """
    Main function to test all data sources
    """
    print("\n" + "="*60)
    print("PODCAST KEYWORD RECOMMENDATION - DATA EXTRACTION TEST")
    print(f"User ID: {TEST_USER_ID}")
    print("="*60)
    
    # Test MongoDB
    mongodb_keywords = get_mongodb_podcast_keywords(TEST_USER_ID)
    
    # Test Qdrant
    qdrant_entities = get_qdrant_entities(TEST_USER_ID)
    
    # Test Redis
    redis_profile = get_redis_user_profile(TEST_USER_ID)
    
    # Test ConversationDB
    conversations = get_conversation_history(TEST_USER_ID)
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"✅ MongoDB Keywords: {len(mongodb_keywords)} unique keywords")
    print(f"✅ Qdrant Entities: {len(qdrant_entities)} entities")
    print(f"✅ Redis Profile: {'Found' if redis_profile else 'Not found'}")
    print(f"✅ Conversations: {len(conversations)} recent conversations")
    
    # Check if we have enough data for recommendation
    print("\n" + "="*60)
    print("DATA AVAILABILITY CHECK")
    print("="*60)
    
    if len(mongodb_keywords) >= 3:
        print("✅ Sufficient MongoDB keywords for recommendation (need 3)")
    else:
        print(f"⚠️ Insufficient MongoDB keywords: {len(mongodb_keywords)}/3")
    
    if len(qdrant_entities) >= 3:
        print("✅ Sufficient Qdrant entities for recommendation (need 3)")
    else:
        print(f"⚠️ Insufficient Qdrant entities: {len(qdrant_entities)}/3")
    
    if redis_profile:
        print("✅ User profile available for recommendation")
    else:
        print("⚠️ User profile not available")
    
    if len(conversations) > 0:
        print("✅ Conversation history available for recommendation")
    else:
        print("⚠️ No conversation history available")


if __name__ == "__main__":
    main()