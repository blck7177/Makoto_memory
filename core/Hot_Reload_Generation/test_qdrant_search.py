#!/usr/bin/env python3
"""
Test Qdrant search directly to debug why entities are not found
Tests the exact HTTP API call that similarity_search_node makes
"""

import requests
import json
import os
import sys
from typing import List, Dict, Any
import asyncio

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Set API key
os.environ.setdefault('OPENAI_API_KEY', os.getenv('OPENAI_API_KEY', ''))

USER_ID = "8f38b01d-fed5-4ddd-80bd-4474f8f12163"


def get_embedding(text: str) -> List[float]:
    """Get embedding for text using OpenAI"""
    from openai import OpenAI
    client = OpenAI()
    
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=text
    )
    
    return response.data[0].embedding


def test_direct_http_search(keyword: str = "google analytics"):
    """Test direct HTTP search to Qdrant"""
    
    print(f"\n{'='*80}")
    print(f"Testing Qdrant HTTP Search for: '{keyword}'")
    print(f"User ID (Collection): {USER_ID}")
    print(f"{'='*80}\n")
    
    # Get embedding
    print(f"1. Getting embedding for '{keyword}'...")
    embedding = get_embedding(keyword)
    print(f"   ✓ Embedding generated (dimension: {len(embedding)})")
    
    # Prepare search request
    qdrant_host = os.getenv("QDRANT_HOST", "qdrant")  # Use Docker service name
    qdrant_port = int(os.getenv("QDRANT_HTTP_PORT", "6333"))
    base_url = f"http://{qdrant_host}:{qdrant_port}"
    
    # Construct search URL
    url = f"{base_url}/collections/{USER_ID}/points/search"
    
    print(f"\n2. Search URL: {url}")
    
    # Test different threshold values
    thresholds = [0.85, 0.7, 0.5, 0.3]
    
    for threshold in thresholds:
        print(f"\n3. Testing with threshold: {threshold}")
        
        # Prepare search payload (exact same as similarity_search_node)
        search_payload = {
            "vector": embedding,
            "limit": 20,
            "with_payload": True,
            "with_vector": False,
            "score_threshold": threshold
        }
        
        try:
            # Send HTTP request
            response = requests.post(url, json=search_payload, timeout=10)
            
            if response.status_code == 200:
                search_results = response.json()['result']
                print(f"   ✓ Search successful: Found {len(search_results)} results")
                
                # Analyze results
                entity_count = 0
                node_count = 0
                other_count = 0
                
                for i, result in enumerate(search_results[:5]):  # Show first 5
                    payload = result.get("payload", {})
                    record_type = payload.get("record_type", "unknown")
                    label = payload.get("label", "no label")
                    score = result.get("score", 0)
                    
                    print(f"\n   Result {i+1}:")
                    print(f"     Score: {score:.4f}")
                    print(f"     Record Type: {record_type}")
                    print(f"     Label: {label}")
                    
                    if record_type == "entity":
                        entity_count += 1
                        print(f"     Entity Type: {payload.get('entity_type', 'N/A')}")
                    elif record_type == "node":
                        node_count += 1
                        print(f"     Node Type: {payload.get('node_type', 'N/A')}")
                    else:
                        other_count += 1
                
                print(f"\n   Summary:")
                print(f"     Entities: {entity_count}")
                print(f"     Nodes: {node_count}")
                print(f"     Other: {other_count}")
                
            else:
                print(f"   ✗ Search failed with status {response.status_code}")
                print(f"     Response: {response.text[:200]}")
                
        except Exception as e:
            print(f"   ✗ Error: {e}")
    
    # Also test without threshold (get all results)
    print(f"\n4. Testing without threshold (all results):")
    
    search_payload_no_threshold = {
        "vector": embedding,
        "limit": 50,
        "with_payload": True,
        "with_vector": False
        # No score_threshold
    }
    
    try:
        response = requests.post(url, json=search_payload_no_threshold, timeout=10)
        
        if response.status_code == 200:
            search_results = response.json()['result']
            print(f"   ✓ Found {len(search_results)} total results")
            
            # Group by record type
            by_type = {}
            for result in search_results:
                payload = result.get("payload", {})
                record_type = payload.get("record_type", "unknown")
                by_type[record_type] = by_type.get(record_type, 0) + 1
            
            print(f"\n   Results by record type:")
            for rtype, count in by_type.items():
                print(f"     {rtype}: {count}")
                
            # Show entities specifically
            print(f"\n   Entity records found:")
            entity_results = [r for r in search_results if r.get("payload", {}).get("record_type") == "entity"]
            for i, result in enumerate(entity_results[:10]):  # Show first 10 entities
                payload = result["payload"]
                print(f"     {i+1}. {payload.get('label')} (type: {payload.get('entity_type')}, score: {result.get('score', 0):.4f})")
                
    except Exception as e:
        print(f"   ✗ Error: {e}")


def test_collection_info():
    """Test getting collection information"""
    
    print(f"\n{'='*80}")
    print(f"Getting Collection Info")
    print(f"{'='*80}\n")
    
    qdrant_host = os.getenv("QDRANT_HOST", "qdrant")
    qdrant_port = int(os.getenv("QDRANT_HTTP_PORT", "6333"))
    base_url = f"http://{qdrant_host}:{qdrant_port}"
    
    # Get collection info
    url = f"{base_url}/collections/{USER_ID}"
    
    try:
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            info = response.json()['result']
            print(f"Collection: {USER_ID}")
            print(f"  Points count: {info.get('points_count', 0)}")
            print(f"  Vectors size: {info.get('config', {}).get('params', {}).get('vectors', {}).get('size', 'N/A')}")
            print(f"  Status: {info.get('status', 'N/A')}")
        else:
            print(f"Failed to get collection info: {response.status_code}")
            
    except Exception as e:
        print(f"Error: {e}")


def test_scroll_all_points():
    """Scroll through all points to see what's in the collection"""
    
    print(f"\n{'='*80}")
    print(f"Scrolling All Points in Collection")
    print(f"{'='*80}\n")
    
    qdrant_host = os.getenv("QDRANT_HOST", "qdrant")
    qdrant_port = int(os.getenv("QDRANT_HTTP_PORT", "6333"))
    base_url = f"http://{qdrant_host}:{qdrant_port}"
    
    url = f"{base_url}/collections/{USER_ID}/points/scroll"
    
    scroll_payload = {
        "limit": 100,
        "with_payload": True,
        "with_vector": False
    }
    
    try:
        response = requests.post(url, json=scroll_payload, timeout=10)
        
        if response.status_code == 200:
            result = response.json()['result']
            points = result.get('points', [])
            
            print(f"Total points in collection: {len(points)}")
            
            # Group by record type
            by_type = {}
            entities_by_type = {}
            
            for point in points:
                payload = point.get("payload", {})
                record_type = payload.get("record_type", "unknown")
                by_type[record_type] = by_type.get(record_type, 0) + 1
                
                if record_type == "entity":
                    entity_type = payload.get("entity_type", "unknown")
                    if entity_type not in entities_by_type:
                        entities_by_type[entity_type] = []
                    entities_by_type[entity_type].append(payload.get("label", "no label"))
            
            print(f"\nPoints by record type:")
            for rtype, count in by_type.items():
                print(f"  {rtype}: {count}")
            
            print(f"\nEntities by type:")
            for etype, labels in entities_by_type.items():
                print(f"  {etype}: {len(labels)} entities")
                # Show first few examples
                for label in labels[:5]:
                    print(f"    - {label}")
                if len(labels) > 5:
                    print(f"    ... and {len(labels) - 5} more")
                    
        else:
            print(f"Failed to scroll points: {response.status_code}")
            
    except Exception as e:
        print(f"Error: {e}")


def test_multiple_keywords_summary():
    """Test multiple keywords and summarize results"""
    
    test_keywords = [
        "memory container",
        "高并发",
        "网络分区",
        "服务器",
        "调度broker",
        "react",
        "数据分析",
        "google analytics",
        "稳定性"
    ]
    
    thresholds = [0.85, 0.7, 0.5, 0.3]
    
    print(f"\n{'='*80}")
    print(f"BATCH TESTING KEYWORDS WITH DIFFERENT THRESHOLDS")
    print(f"{'='*80}\n")
    
    # Results summary table
    results_table = {}
    
    for keyword in test_keywords:
        print(f"\nTesting: '{keyword}'")
        print("-" * 40)
        
        # Get embedding
        embedding = get_embedding(keyword)
        
        keyword_results = {}
        
        for threshold in thresholds:
            # Prepare search request
            qdrant_host = os.getenv("QDRANT_HOST", "qdrant")
            qdrant_port = int(os.getenv("QDRANT_HTTP_PORT", "6333"))
            base_url = f"http://{qdrant_host}:{qdrant_port}"
            url = f"{base_url}/collections/{USER_ID}/points/search"
            
            search_payload = {
                "vector": embedding,
                "limit": 10,
                "with_payload": True,
                "with_vector": False,
                "score_threshold": threshold
            }
            
            try:
                response = requests.post(url, json=search_payload, timeout=10)
                
                if response.status_code == 200:
                    search_results = response.json()['result']
                    
                    # Count entities found
                    entity_results = []
                    for result in search_results:
                        payload = result.get("payload", {})
                        if payload.get("record_type") == "entity":
                            entity_results.append({
                                "label": payload.get("label"),
                                "type": payload.get("entity_type"),
                                "score": result.get("score")
                            })
                    
                    keyword_results[threshold] = {
                        "total": len(search_results),
                        "entities": len(entity_results),
                        "best_match": entity_results[0] if entity_results else None
                    }
                    
                    # Print inline results
                    if entity_results:
                        best = entity_results[0]
                        print(f"  {threshold}: Found {len(entity_results)} entities | Best: '{best['label']}' ({best['type']}) score={best['score']:.3f}")
                    else:
                        print(f"  {threshold}: No entities found (total results: {len(search_results)})")
                else:
                    keyword_results[threshold] = {"error": f"Status {response.status_code}"}
                    print(f"  {threshold}: Error - Status {response.status_code}")
                    
            except Exception as e:
                keyword_results[threshold] = {"error": str(e)}
                print(f"  {threshold}: Error - {e}")
        
        results_table[keyword] = keyword_results
    
    # Print summary table
    print(f"\n{'='*80}")
    print(f"SUMMARY TABLE")
    print(f"{'='*80}\n")
    
    # Header
    print(f"{'Keyword':<20} | {'0.85':<15} | {'0.7':<15} | {'0.5':<15} | {'0.3':<15}")
    print("-" * 85)
    
    for keyword, results in results_table.items():
        row = f"{keyword[:19]:<20} |"
        for threshold in thresholds:
            if threshold in results:
                res = results[threshold]
                if "error" in res:
                    cell = "ERROR"
                elif res["best_match"]:
                    match = res["best_match"]
                    cell = f"{match['label'][:12]} ({match['score']:.2f})"
                else:
                    cell = f"None ({res['total']} total)"
                row += f" {cell:<15} |"
            else:
                row += f" {'N/A':<15} |"
        print(row)
    
    # Additional analysis
    print(f"\n{'='*80}")
    print(f"ANALYSIS")
    print(f"{'='*80}\n")
    
    for threshold in thresholds:
        found_count = sum(1 for k, r in results_table.items() 
                         if threshold in r and r[threshold].get("best_match"))
        total_keywords = len(test_keywords)
        print(f"Threshold {threshold}: {found_count}/{total_keywords} keywords matched to entities ({found_count/total_keywords*100:.1f}%)")


if __name__ == "__main__":
    # Test collection info first
    print("\n" + "="*80)
    print("COLLECTION INFORMATION")
    print("="*80)
    test_collection_info()
    
    # Run batch test with all keywords
    test_multiple_keywords_summary()