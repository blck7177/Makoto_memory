#!/usr/bin/env python3
"""
Test script for the new database extraction endpoint
"""

import requests
import json
from datetime import datetime
import sys

# Configuration
BASE_URL = "http://localhost:8000"
HEADERS = {"Content-Type": "application/json"}

def test_database_info():
    """Test the database info endpoint"""
    print("🔍 Testing Database Info Endpoint...")
    try:
        response = requests.get(f"{BASE_URL}/database/info", headers=HEADERS, timeout=10)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Database Info Retrieved Successfully")
            print(f"Available Databases: {list(data['available_databases'].keys())}")
            return True
        else:
            print(f"❌ Failed with status {response.status_code}")
            print(f"Response: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_database_extraction(db_type, limit=None, user_id=None):
    """Test database extraction for a specific database type"""
    print(f"\n🔍 Testing Database Extraction for '{db_type}'...")
    
    try:
        # Build URL
        url = f"{BASE_URL}/database/extract/{db_type}"
        params = {}
        if limit:
            params['limit'] = limit
        if user_id:
            params['user_id'] = user_id
        
        # Make request
        response = requests.get(url, headers=HEADERS, params=params, timeout=30)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ {db_type.title()} Database Extraction Successful")
            print(f"Database Type: {data.get('database_type', 'Unknown')}")
            print(f"Timestamp: {data.get('timestamp', 'Unknown')}")
            
            # Print metadata
            metadata = data.get('metadata', {})
            if db_type in ['conversation', 'vector']:
                print(f"Total Records: {metadata.get('total_records', 0)}")
                print(f"Returned Records: {metadata.get('returned_records', 0)}")
                print(f"Table Name: {metadata.get('table_name', 'Unknown')}")
                
                # Print sample of data
                sample_data = data.get('data', [])
                if sample_data:
                    print(f"Sample Record (first): {json.dumps(sample_data[0], indent=2)}")
                else:
                    print("No data found in database")
                    
            elif db_type == 'qdrant':
                print(f"Total Collections: {metadata.get('total_collections', 0)}")
                print(f"Collection Names: {metadata.get('collection_names', [])}")
                print(f"Total Points: {metadata.get('total_points', 0)}")
                print(f"Returned Points: {metadata.get('returned_points', 0)}")
                
                # Print sample of data
                collections_data = data.get('data', {})
                if collections_data:
                    for collection_name, collection_data in collections_data.items():
                        print(f"Collection '{collection_name}': {len(collection_data.get('points', []))} points")
                        points = collection_data.get('points', [])
                        if points:
                            print(f"Sample Point: {json.dumps(points[0], indent=2)}")
                else:
                    print("No collections found in Qdrant database")
            
            return True
        else:
            print(f"❌ Failed with status {response.status_code}")
            print(f"Response: {response.text}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_invalid_database_type():
    """Test with invalid database type"""
    print(f"\n🔍 Testing Invalid Database Type...")
    try:
        response = requests.get(f"{BASE_URL}/database/extract/invalid", headers=HEADERS, timeout=10)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 400:
            print("✅ Invalid database type correctly rejected")
            return True
        else:
            print(f"❌ Expected 400 but got {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def main():
    """Run all tests"""
    print("="*60)
    print("     DATABASE EXTRACTION ENDPOINT TEST")
    print("="*60)
    
    # Test results
    results = []
    
    # Test 1: Database info
    results.append(test_database_info())
    
    # Test 2: Invalid database type
    results.append(test_invalid_database_type())
    
    # Test 3: Extract conversation data
    results.append(test_database_extraction('conversation', limit=5))
    
    # Test 4: Extract vector data
    results.append(test_database_extraction('vector', limit=5))
    
    # Test 5: Extract qdrant data (with test user_id)
    results.append(test_database_extraction('qdrant', limit=10, user_id='test_user_123'))
    
    # Test 6: Extract qdrant data without user_id (should fail)
    print(f"\n🔍 Testing Qdrant without user_id (should fail)...")
    try:
        response = requests.get(f"{BASE_URL}/database/extract/qdrant", headers=HEADERS, timeout=10)
        if response.status_code == 400:
            print("✅ Qdrant correctly requires user_id parameter")
            results.append(True)
        else:
            print(f"❌ Expected 400 but got {response.status_code}")
            results.append(False)
    except Exception as e:
        print(f"❌ Error: {e}")
        results.append(False)
    
    # Test Summary
    print("\n" + "="*60)
    print("                   TEST SUMMARY")
    print("="*60)
    
    total_tests = len(results)
    passed_tests = sum(results)
    failed_tests = total_tests - passed_tests
    
    print(f"Tests Completed: {total_tests}")
    print(f"Successful Tests: {passed_tests}")
    print(f"Failed Tests: {failed_tests}")
    
    if failed_tests == 0:
        print("✅ ALL TESTS PASSED! 🎉")
        print("ℹ️  Your Database Extraction API is working perfectly!")
    else:
        print(f"❌ {failed_tests} TESTS FAILED")
        print("ℹ️  Please check the error messages above")
    
    return failed_tests == 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 