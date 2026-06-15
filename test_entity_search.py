#!/usr/bin/env python3
"""
Test script for entity search functionality
"""

import asyncio
import json
import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.entity_search_engine import EntitySearchEngine


def test_entity_search():
    """Test the entity search functionality"""
    
    # Test configuration
    user_id = "9be94158-42ab-4703-891d-82a6c8e00928"  # Updated user ID
    keywords = ["纽约"]
    min_nodes = 5
    max_nodes = 15
    entity_threshold = 0.6
    
    print("=" * 80)
    print("Entity Search Test")
    print("=" * 80)
    print(f"User ID: {user_id}")
    print(f"Keywords: {keywords}")
    print(f"Min nodes: {min_nodes}, Max nodes: {max_nodes}")
    print(f"Entity threshold: {entity_threshold}")
    print("-" * 80)
    
    try:
        # Initialize search engine
        print("\nInitializing EntitySearchEngine...")
        engine = EntitySearchEngine(user_id=user_id)
        
        # Perform search
        print("\nPerforming entity search...")
        result = engine.search_and_collect(
            keywords=keywords,
            min_nodes=min_nodes,
            max_nodes=max_nodes,
            entity_threshold=entity_threshold
        )
        
        # Display results
        print("\n" + "=" * 80)
        print("SEARCH RESULTS")
        print("=" * 80)
        
        # Matched entities
        print("\nMatched Entities:")
        for entity_info in result.get('matched_entities', []):
            print(f"  - Keyword: '{entity_info['keyword']}'")
            print(f"    Entity: {entity_info['entity']}")
            print(f"    Type: {entity_info['type']}")
            print(f"    Similarity: {entity_info['similarity']:.3f}")
        
        # Collected nodes
        nodes = result.get('nodes', [])
        print(f"\nTotal nodes collected: {len(nodes)}")
        
        # Show node labels
        print("\nNode labels (first 10):")
        for i, node in enumerate(nodes[:10], 1):
            label = node.get('label', 'N/A')
            print(f"  {i}. {label[:100]}...")  # Truncate long labels
        
        # Additional node info
        if nodes:
            print("\nSample node structure:")
            sample_node = nodes[0]
            print(f"  Fields: {list(sample_node.keys())}")
            if 'schema' in sample_node:
                print(f"  Schema: {sample_node['schema']}")
            if 'topic' in sample_node:
                print(f"  Topic: {sample_node['topic']}")
            if 'node_type' in sample_node:
                print(f"  Type: {sample_node['node_type']}")
        
        print("\n" + "=" * 80)
        print("Test completed successfully!")
        
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


def test_api_endpoint():
    """Test the API endpoint directly"""
    import requests
    
    print("\n" + "=" * 80)
    print("API Endpoint Test")
    print("=" * 80)
    
    url = "http://localhost:9000/search/entities"
    payload = {
        "keywords": ["纽约"],
        "user_id": "9be94158-42ab-4703-891d-82a6c8e00928",
        "min_nodes": 5,
        "max_nodes": 10,
        "entity_similarity_threshold": 0.6
    }
    
    print(f"URL: {url}")
    print(f"Payload: {json.dumps(payload, indent=2)}")
    
    try:
        print("\nSending request...")
        response = requests.post(url, json=payload, timeout=60)
        
        if response.status_code == 200:
            result = response.json()
            print("\n✅ Success!")
            print(f"Status: {result.get('status')}")
            print(f"Keywords: {result.get('keywords')}")
            print(f"Total nodes: {result.get('total_nodes')}")
            print(f"Message: {result.get('message')}")
            
            # Show first few node labels
            nodes = result.get('nodes', [])
            if nodes:
                print(f"\nFirst 5 node labels:")
                for i, label in enumerate(nodes[:5], 1):
                    print(f"  {i}. {label[:80]}...")
        else:
            print(f"\n❌ Request failed with status {response.status_code}")
            print(response.text)
    
    except requests.exceptions.ConnectionError:
        print("\n❌ Could not connect to API. Make sure the container is running.")
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")


if __name__ == "__main__":
    print("Entity Search Test Suite")
    print("=" * 80)
    
    # Check environment
    if not os.getenv('OPENAI_API_KEY') and not os.getenv('QWEN_API_KEY'):
        print("⚠️  Warning: No API key found for embeddings")
        print("   Set OPENAI_API_KEY or QWEN_API_KEY environment variable")
    
    # Run tests
    print("\n1. Testing EntitySearchEngine directly...")
    if test_entity_search():
        print("\n2. Testing API endpoint...")
        test_api_endpoint()
    
    print("\n" + "=" * 80)
    print("All tests completed!")