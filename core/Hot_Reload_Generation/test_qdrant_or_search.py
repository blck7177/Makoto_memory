#!/usr/bin/env python3
"""
Test script to find the correct Qdrant syntax for OR conditions with array fields
Enhanced to show complete node information
"""

import os
import sys
import asyncio
import json
from typing import List, Dict, Any

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Set API key
os.environ.setdefault('OPENAI_API_KEY', os.getenv('OPENAI_API_KEY', ''))

from qdrant_client import QdrantClient
from qdrant_client import models

USER_ID = "8f38b01d-fed5-4ddd-80bd-4474f8f12163"
TEST_ENTITY = "内存容器系统"


def print_node_info(point, index: int):
    """Helper function to print complete node information"""
    payload = point.payload
    print(f"\nResult {index}:")
    print(f"  ID: {point.id if hasattr(point, 'id') else 'N/A'}")
    print(f"  Label: {payload.get('label', 'N/A')}")
    print(f"  Schema: {payload.get('schema', 'N/A')}")
    print(f"  Topic: {payload.get('topic', 'N/A')}")
    print(f"  Node Type: {payload.get('node_type', 'N/A')}")
    print(f"  Concept: {payload.get('Concept', [])}")
    print(f"  Person: {payload.get('Person', [])}")
    print(f"  Tool: {payload.get('Tool', [])}")
    print(f"  Emotion: {payload.get('Emotion', [])}")
    
    # Check if all entity fields are present
    entity_fields = ['Concept', 'Person', 'Tool', 'Emotion']
    missing_fields = [f for f in entity_fields if f not in payload]
    if missing_fields:
        print(f"  ⚠️ Missing fields: {missing_fields}")
    else:
        print(f"  ✅ All entity fields present")


def test_or_conditions():
    """Test different OR condition syntaxes in Qdrant"""
    
    # Connect to Qdrant (use Docker service name)
    client = QdrantClient(host="qdrant", port=6333)
    collection_name = USER_ID
    
    print(f"\n{'='*80}")
    print(f"Testing OR Conditions for Entity Search")
    print(f"Collection: {collection_name}")
    print(f"Target Entity: {TEST_ENTITY}")
    print(f"{'='*80}\n")
    
    # Test 1: Using should with MatchAny for array fields
    print("Test 1: Using 'should' with MatchAny")
    print("-" * 40)
    try:
        filter1 = models.Filter(
            must=[
                models.FieldCondition(
                    key="record_type",
                    match=models.MatchValue(value="node")
                )
            ],
            should=[
                models.FieldCondition(
                    key="Person",
                    match=models.MatchAny(any=[TEST_ENTITY])
                ),
                models.FieldCondition(
                    key="Tool",
                    match=models.MatchAny(any=[TEST_ENTITY])
                ),
                models.FieldCondition(
                    key="Concept",
                    match=models.MatchAny(any=[TEST_ENTITY])
                ),
                models.FieldCondition(
                    key="Emotion",
                    match=models.MatchAny(any=[TEST_ENTITY])
                )
            ]
        )
        
        results = client.scroll(
            collection_name=collection_name,
            scroll_filter=filter1,
            limit=10,
            with_payload=True,
            with_vectors=False
        )
        
        print(f"✓ Success! Found {len(results[0])} results")
        for i, point in enumerate(results[0][:3], 1):
            print_node_info(point, i)
            
    except Exception as e:
        print(f"✗ Failed: {e}")
    
    # Test 2: Direct search in Concept field only (baseline)
    print("\n\nTest 2: Direct search in Concept field (baseline)")
    print("-" * 40)
    try:
        filter2 = models.Filter(
            must=[
                models.FieldCondition(
                    key="record_type",
                    match=models.MatchValue(value="node")
                ),
                models.FieldCondition(
                    key="Concept",
                    match=models.MatchAny(any=[TEST_ENTITY])
                )
            ]
        )
        
        results = client.scroll(
            collection_name=collection_name,
            scroll_filter=filter2,
            limit=10,
            with_payload=True,
            with_vectors=False
        )
        
        print(f"✓ Success! Found {len(results[0])} results")
        for i, point in enumerate(results[0][:3], 1):
            print_node_info(point, i)
            
    except Exception as e:
        print(f"✗ Failed: {e}")


def test_using_qdrant_model():
    """Test using QdrantModel's search_entity_in_fields method"""
    print(f"\n{'='*80}")
    print(f"Testing QdrantModel.search_entity_in_fields Method")
    print(f"{'='*80}\n")
    
    # Import QdrantModel
    from database.qdrant_model import QdrantModel
    from database.qdrant_client import QdrantLocalClient
    
    # Initialize QdrantModel
    qdrant_client = QdrantLocalClient(host="qdrant", port=6333)
    qdrant_model = QdrantModel(
        client=qdrant_client,
        user_id=USER_ID,
        openai_api_key=os.environ['OPENAI_API_KEY']
    )
    
    # Test search
    entity_fields = ["Person", "Tool", "Concept", "Emotion"]
    
    print(f"Searching for entity: {TEST_ENTITY}")
    print(f"Fields to search: {entity_fields}")
    print("-" * 40)
    
    results = qdrant_model.search_entity_in_fields(
        entity_value=TEST_ENTITY,
        fields=entity_fields,
        limit=10
    )
    
    print(f"\n✓ Found {len(results)} results using QdrantModel")
    
    for i, result in enumerate(results[:3], 1):
        print(f"\n{'='*60}")
        print(f"Result {i}:")
        print(f"{'='*60}")
        
        # Check structure
        print(f"Result type: {type(result)}")
        print(f"Result keys: {list(result.keys()) if isinstance(result, dict) else 'Not a dict'}")
        
        if isinstance(result, dict):
            result_id = result.get('id', 'N/A')
            payload = result.get('payload', {})
            
            print(f"\nID: {result_id}")
            print(f"\nPayload fields: {list(payload.keys())}")
            
            # Display all important fields
            print(f"\nNode Information:")
            print(f"  Label: {payload.get('label', 'N/A')}")
            print(f"  Schema: {payload.get('schema', 'N/A')}")
            print(f"  Topic: {payload.get('topic', 'N/A')}")
            print(f"  Node Type: {payload.get('node_type', 'N/A')}")
            print(f"  Original UUID: {payload.get('original_uuid', 'N/A')}")
            
            # Display entity fields
            print(f"\nEntity Fields:")
            for field in entity_fields:
                value = payload.get(field, [])
                print(f"  {field}: {value}")
            
            # Check completeness
            missing_fields = [f for f in entity_fields if f not in payload]
            if missing_fields:
                print(f"\n⚠️ WARNING: Missing entity fields: {missing_fields}")
            else:
                print(f"\n✅ All entity fields present!")
    
    print(f"\n{'='*80}")
    print("COMPLETENESS CHECK")
    print(f"{'='*80}")
    
    # Check if all results have complete fields
    incomplete_count = 0
    for result in results:
        if isinstance(result, dict):
            payload = result.get('payload', {})
            missing = [f for f in entity_fields if f not in payload]
            if missing:
                incomplete_count += 1
    
    if incomplete_count > 0:
        print(f"⚠️ {incomplete_count}/{len(results)} results have missing entity fields")
    else:
        print(f"✅ All {len(results)} results have complete entity fields")


def test_array_field_search():
    """Test specifically how to search in array fields"""
    
    client = QdrantClient(host="qdrant", port=6333)
    collection_name = USER_ID
    
    print(f"\n{'='*80}")
    print(f"Testing Array Field Search Syntax")
    print(f"{'='*80}\n")
    
    # First, let's check what the actual data looks like
    print("Checking actual data structure:")
    print("-" * 40)
    
    try:
        # Get a sample of nodes
        sample_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="record_type",
                    match=models.MatchValue(value="node")
                )
            ]
        )
        
        results = client.scroll(
            collection_name=collection_name,
            scroll_filter=sample_filter,
            limit=5,
            with_payload=True,
            with_vectors=False
        )
        
        print(f"Sample nodes to understand structure:")
        for i, point in enumerate(results[0][:3], 1):
            payload = point.payload
            print(f"\nNode {i}:")
            print(f"  Concept type: {type(payload.get('Concept'))}")
            print(f"  Concept value: {payload.get('Concept')}")
            if payload.get('Concept'):
                print(f"  Concept[0] type: {type(payload.get('Concept')[0]) if isinstance(payload.get('Concept'), list) and len(payload.get('Concept')) > 0 else 'N/A'}")
        
    except Exception as e:
        print(f"Error getting sample: {e}")
    
    # Now test different syntaxes for array search
    test_values = ["内存容器系统", "Claude", "Python"]
    
    for test_val in test_values:
        print(f"\n\nSearching for: {test_val}")
        print("-" * 40)
        
        # Method 1: MatchAny
        try:
            filter_any = models.Filter(
                must=[
                    models.FieldCondition(
                        key="record_type",
                        match=models.MatchValue(value="node")
                    ),
                    models.FieldCondition(
                        key="Concept",
                        match=models.MatchAny(any=[test_val])
                    )
                ]
            )
            
            results = client.scroll(
                collection_name=collection_name,
                scroll_filter=filter_any,
                limit=5,
                with_payload=True,
                with_vectors=False
            )
            
            print(f"  MatchAny: Found {len(results[0])} results")
            if results[0]:
                payload = results[0][0].payload
                print(f"    First result - All fields: {list(payload.keys())}")
                print(f"    Concept: {payload.get('Concept')}")
                print(f"    Person: {payload.get('Person', [])}")
                print(f"    Tool: {payload.get('Tool', [])}")
                print(f"    Emotion: {payload.get('Emotion', [])}")
        except Exception as e:
            print(f"  MatchAny: Failed - {e}")


if __name__ == "__main__":
    print("\nStarting Qdrant OR condition tests...")
    print("Make sure the container is running and accessible on localhost:6333\n")
    
    # Run tests
    test_or_conditions()
    test_using_qdrant_model()
    test_array_field_search()