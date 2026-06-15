#!/usr/bin/env python3
"""
Test script for agent query endpoint
"""

import requests
import json
import sys

def test_agent_query():
    """Test the agent query endpoint"""
    
    # API endpoint
    base_url = "http://localhost:9000"  # Adjust port if needed
    endpoint = f"{base_url}/agent/query"
    
    # Test cases
    test_cases = [
        {
            "query": "什么是家庭成员",
            "user_id": "test_user_123"
        },
        {
            "query": "什么是职业角色",
            "user_id": "test_user_123"
        },
        {
            "query": "什么是艺术家学者",
            "user_id": "test_user_123"
        },
        {
            "query": "什么是父亲",
            "user_id": "test_user_123"
        },
        {
            "query": "什么是未知概念",  # This should return empty results
            "user_id": "test_user_123"
        }
    ]
    
    print("Testing Agent Query Endpoint")
    print("=" * 60)
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\nTest Case {i}:")
        print(f"Query: {test_case['query']}")
        print(f"User ID: {test_case['user_id']}")
        print("-" * 40)
        
        try:
            # Make request
            response = requests.post(
                endpoint,
                json=test_case,
                headers={"Content-Type": "application/json"}
            )
            
            # Check response
            if response.status_code == 200:
                data = response.json()
                print(f"Status: SUCCESS")
                print(f"Results found: {data['count']}")
                print(f"Message: {data['message']}")
                
                if data['results']:
                    print("\nResults:")
                    for j, result in enumerate(data['results'], 1):
                        print(f"  {j}. Score: {result['score']:.3f}")
                        print(f"     Question: {result['question']}")
                        print(f"     Explanation: {result['explanation'][:100]}...")
                        print(f"     Node ID: {result['node_id']}")
                else:
                    print("  No results found above threshold")
                    
            else:
                print(f"Status: FAILED (HTTP {response.status_code})")
                print(f"Error: {response.text}")
                
        except requests.exceptions.ConnectionError:
            print("ERROR: Cannot connect to API. Make sure the FastAPI server is running.")
            print("Start the server with: docker-compose up fastapi")
            sys.exit(1)
        except Exception as e:
            print(f"ERROR: {e}")
    
    print("\n" + "=" * 60)
    print("Test completed!")

if __name__ == "__main__":
    test_agent_query()