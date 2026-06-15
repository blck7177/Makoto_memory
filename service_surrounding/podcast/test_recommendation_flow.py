#!/usr/bin/env python3
"""
Test script for Podcast Keyword Recommendation Service
Tests the complete flow and prints detailed information including the prompt
"""

import sys
import os
import json
from datetime import datetime

# Add parent directories to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from keyword_recommendation_service import KeywordRecommendationService

def print_section(title):
    """Print a formatted section header"""
    print("\n" + "="*80)
    print(f" {title}")
    print("="*80)

def test_recommendation_flow():
    """Test the complete recommendation flow with detailed output"""
    
    # Test user ID
    test_user_id = "c33498ee-2363-484f-b996-94c85295996b"
    
    print_section("PODCAST KEYWORD RECOMMENDATION SERVICE - DETAILED TEST")
    print(f"User ID: {test_user_id}")
    print(f"Start Time: {datetime.now().isoformat()}")
    
    # Initialize service
    print_section("1. INITIALIZING SERVICE")
    service = KeywordRecommendationService(test_user_id)
    print("✅ Service initialized")
    
    # Step 1: Get data from all sources
    print_section("2. FETCHING DATA FROM ALL SOURCES")
    
    print("\n📚 MongoDB - Podcast Keywords:")
    podcast_keywords = service.get_mongodb_podcast_keywords()
    print(f"Found {len(podcast_keywords)} unique keywords:")
    if podcast_keywords:
        for i, keyword in enumerate(podcast_keywords[:10], 1):
            print(f"  {i}. {keyword}")
        if len(podcast_keywords) > 10:
            print(f"  ... and {len(podcast_keywords) - 10} more")
    else:
        print("  No keywords found")
    
    print("\n🔍 Qdrant - Entity Nodes:")
    entities = service.get_qdrant_entities()
    print(f"Found {len(entities)} entities (excluding emotions):")
    if entities:
        for i, entity in enumerate(entities[:10], 1):
            print(f"  {i}. {entity['label']} (type: {entity['entity_type']}, freq: {entity['frequency']})")
        if len(entities) > 10:
            print(f"  ... and {len(entities) - 10} more")
    else:
        print("  No entities found")
    
    print("\n👤 Redis - User Profile:")
    user_profile = service.get_redis_user_profile()
    if user_profile:
        print("Profile found with all fields:")
        profile_fields = [
            ('identity', '身份'),
            ('education', '教育'),
            ('work_and_skill', '工作技能'),
            ('interest', '兴趣'),
            ('lifestyle', '生活方式'),
            ('relationship', '人际关系'),
            ('values_beliefs', '价值观信念'),
            ('aspirations', '愿望'),
            ('digital_behavior', '数字行为'),
            ('health', '健康'),
            ('finance', '财务'),
            ('location', '位置')
        ]
        for key, label in profile_fields:
            value = user_profile.get(key, 'Not set')
            # Skip empty or default values
            if value and value != '暂无相关信息':
                # Truncate long values for display
                if isinstance(value, str) and len(value) > 150:
                    value = value[:150] + "..."
                print(f"  {label} ({key}): {value}")
    else:
        print("  No profile found")
    
    print("\n💬 PostgreSQL - Conversation History:")
    conversations = service.get_conversation_history()
    print(f"Found {len(conversations)} recent conversations (showing first 5):")
    if conversations:
        for i, conv in enumerate(conversations[:5], 1):
            print(f"\n  Conversation {i}:")
            print(f"    Timestamp: {conv.get('timestamp', 'N/A')}")
            user_input = conv.get('user_input', '')[:150]
            if len(conv.get('user_input', '')) > 150:
                user_input += "..."
            print(f"    User: {user_input}")
            response = conv.get('response', '')[:150]
            if len(conv.get('response', '')) > 150:
                response += "..."
            print(f"    Assistant: {response}")
    else:
        print("  No conversations found")
    
    # Step 2: Build and display the prompt
    print_section("3. BUILDING RECOMMENDATION PROMPT")
    prompt = service.build_recommendation_prompt(
        podcast_keywords,
        entities,
        user_profile,
        conversations
    )
    
    print("📝 COMPLETE PROMPT:")
    print("-" * 80)
    print(prompt)
    print("-" * 80)
    
    # Step 3: Generate recommendations
    print_section("4. GENERATING RECOMMENDATIONS VIA LLM")
    print("Calling Gemini-2.0-flash-exp with temperature=0.3...")
    
    recommendations = service.generate_recommendations(prompt)
    
    if recommendations:
        print(f"\n✅ Successfully generated {len(recommendations)} recommendations:")
        for i, keyword in enumerate(recommendations, 1):
            if i <= 3:
                source = "历史关键词"
            elif i <= 6:
                source = "知识图谱"
            elif i <= 8:
                source = "用户画像"
            else:
                source = "对话历史"
            print(f"  {i:2}. {keyword:<20} (来源: {source})")
    else:
        print("\n❌ Failed to generate recommendations from LLM")
    
    # Step 4: Save to Redis
    print_section("5. SAVING TO REDIS")
    if recommendations:
        success = service.save_recommendations(recommendations)
        if success:
            print("✅ Successfully saved recommendations to Redis")
            
            # Verify storage
            import redis
            redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
            
            # Get saved data
            key = f"podcast_keyword_recommendation:{test_user_id}"
            saved_data = redis_client.get(key)
            
            if saved_data:
                saved_json = json.loads(saved_data)
                print("\n📦 Stored Data Structure:")
                print(json.dumps(saved_json, indent=2, ensure_ascii=False))
                
                # Check last update time
                update_key = f"keyword_recommendation_last_update:{test_user_id}"
                last_update = redis_client.get(update_key)
                print(f"\n⏰ Last update timestamp: {last_update}")
        else:
            print("❌ Failed to save recommendations to Redis")
    
    # Step 5: Test the complete generate method
    print_section("6. TESTING COMPLETE GENERATE METHOD")
    result = service.generate()
    
    print("\n📊 Final Result:")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    # Summary
    print_section("7. TEST SUMMARY")
    print(f"Status: {result['status']}")
    print(f"Total recommendations: {len(result.get('recommendations', []))}")
    print(f"Data sources used:")
    if 'data_sources' in result:
        for source, value in result['data_sources'].items():
            print(f"  - {source}: {value}")
    print(f"End Time: {datetime.now().isoformat()}")

if __name__ == "__main__":
    try:
        test_recommendation_flow()
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()