#!/usr/bin/env python3
# =============================================================================
# Test Script for Conversation API
# =============================================================================

import json
import uuid
import requests
import time
from datetime import datetime, timezone
from pathlib import Path
import logging
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuration
API_BASE_URL = "http://localhost:8000"
CHAT_DATA_FILE = "../../data/input/chat_simu_1.json"

def load_and_transform_chat_data(file_path: str) -> list:
    """
    Load chat data from JSON file and transform it to match conversation database schema
    
    Args:
        file_path (str): Path to the chat data JSON file
        
    Returns:
        list: Transformed conversation data
    """
    try:
        # Load the original chat data
        with open(file_path, 'r', encoding='utf-8') as f:
            original_data = json.load(f)
        
        logger.info(f"Loaded {len(original_data)} conversation entries from {file_path}")
        
        # Generate a single user_id for this conversation session
        user_id = "3b450e66-7bae-49c5-ad12-9bf04c9d30b8"
        logger.info(f"Generated user_id: {user_id}")
        
        # Transform the data to match the database schema
        transformed_data = []
        
        for entry in original_data:
            # Parse the original timestamp and convert to proper ISO format
            original_timestamp = entry.get('time-stamp', '')
            try:
                # Parse the original timestamp format "2025-04-28 10:00:00"
                dt = datetime.strptime(original_timestamp, "%Y-%m-%d %H:%M:%S")
                # Convert to UTC timezone and ISO format
                dt_utc = dt.replace(tzinfo=timezone.utc)
                iso_timestamp = dt_utc.isoformat()
            except ValueError:
                # If parsing fails, use current time
                logger.warning(f"Failed to parse timestamp '{original_timestamp}', using current time")
                iso_timestamp = datetime.now(timezone.utc).isoformat()
            
            # Create the transformed entry
            transformed_entry = {
                'user_id': user_id,
                'user_input': entry.get('user_input', ''),
                'response': entry.get('response', ''),
                'timestamp': iso_timestamp
            }
            
            transformed_data.append(transformed_entry)
        
        logger.info(f"Transformed {len(transformed_data)} conversation entries")
        return transformed_data
        
    except Exception as e:
        logger.error(f"Error loading and transforming chat data: {e}")
        raise

def test_conversation_api_add_data(conversation_data: list) -> str:
    """
    Test the conversation API add endpoint
    
    Args:
        conversation_data (list): List of conversation entries
        
    Returns:
        str: Task ID if successful
    """
    try:
        url = f"{API_BASE_URL}/conversation/add"
        
        # Prepare the request payload
        payload = {
            "data": conversation_data
        }
        
        logger.info(f"Sending POST request to {url}")
        logger.info(f"Payload contains {len(conversation_data)} conversation entries")
        
        # Send the request
        response = requests.post(url, json=payload, timeout=30)
        
        # Check response
        if response.status_code == 200:
            result = response.json()
            task_id = result.get('task_id')
            logger.info(f"✅ Successfully submitted conversation data. Task ID: {task_id}")
            logger.info(f"Response: {result}")
            return task_id
        else:
            logger.error(f"❌ Failed to submit conversation data. Status: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return None
            
    except Exception as e:
        logger.error(f"❌ Error testing conversation API: {e}")
        return None

def test_conversation_api_get_task_status(task_id: str) -> dict:
    """
    Test the conversation API task status endpoint
    
    Args:
        task_id (str): Task ID to check
        
    Returns:
        dict: Task status information
    """
    try:
        url = f"{API_BASE_URL}/conversation/task/{task_id}"
        
        logger.info(f"Checking task status: {url}")
        
        # Send the request
        response = requests.get(url, timeout=30)
        
        # Check response
        if response.status_code == 200:
            result = response.json()
            logger.info(f"✅ Task status retrieved successfully")
            logger.info(f"Status: {result}")
            return result
        else:
            logger.error(f"❌ Failed to get task status. Status: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return None
            
    except Exception as e:
        logger.error(f"❌ Error getting task status: {e}")
        return None

def test_conversation_api_health() -> bool:
    """
    Test the conversation API health endpoint
    
    Returns:
        bool: True if healthy
    """
    try:
        url = f"{API_BASE_URL}/conversation/health"
        
        logger.info(f"Checking health: {url}")
        
        # Send the request
        response = requests.get(url, timeout=10)
        
        # Check response
        if response.status_code == 200:
            result = response.json()
            logger.info(f"✅ Conversation API is healthy")
            logger.info(f"Health check result: {result}")
            return True
        else:
            logger.error(f"❌ Conversation API health check failed. Status: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error checking conversation API health: {e}")
        return False

def wait_for_task_completion(task_id: str, max_wait_time: int = 60) -> dict:
    """
    Wait for task completion and return the final result
    
    Args:
        task_id (str): Task ID to monitor
        max_wait_time (int): Maximum time to wait in seconds
        
    Returns:
        dict: Final task result
    """
    start_time = time.time()
    
    while time.time() - start_time < max_wait_time:
        result = test_conversation_api_get_task_status(task_id)
        
        if result:
            status = result.get('status', '')
            
            if status in ['SUCCESS', 'FAILURE']:
                logger.info(f"Task completed with status: {status}")
                return result
            else:
                logger.info(f"Task still processing... Status: {status}")
                time.sleep(2)
        else:
            logger.error("Failed to get task status")
            break
    
    logger.warning(f"Task did not complete within {max_wait_time} seconds")
    return None

def main():
    """Main test function"""
    logger.info("🚀 Starting Conversation API Test")
    
    # Step 1: Check API health
    logger.info("\n" + "="*50)
    logger.info("Step 1: Checking API Health")
    logger.info("="*50)
    
    if not test_conversation_api_health():
        logger.error("❌ API health check failed. Exiting.")
        return
    
    # Step 2: Load and transform chat data
    logger.info("\n" + "="*50)
    logger.info("Step 2: Loading and Transforming Chat Data")
    logger.info("="*50)
    
    try:
        conversation_data = load_and_transform_chat_data(CHAT_DATA_FILE)
        
        # Print sample data for verification
        logger.info("\n📋 Sample of transformed data:")
        for i, entry in enumerate(conversation_data[:3]):
            logger.info(f"Entry {i+1}:")
            logger.info(f"  User ID: {entry['user_id']}")
            logger.info(f"  User Input: {entry['user_input'][:50]}...")
            logger.info(f"  Response: {entry['response'][:50]}...")
            logger.info(f"  Timestamp: {entry['timestamp']}")
            logger.info("")
        
    except Exception as e:
        logger.error(f"❌ Failed to load and transform data: {e}")
        return
    
    # Step 3: Submit conversation data
    logger.info("\n" + "="*50)
    logger.info("Step 3: Submitting Conversation Data")
    logger.info("="*50)
    
    task_id = test_conversation_api_add_data(conversation_data)
    
    if not task_id:
        logger.error("❌ Failed to submit conversation data. Exiting.")
        return
    
    # Step 4: Monitor task completion
    logger.info("\n" + "="*50)
    logger.info("Step 4: Monitoring Task Completion")
    logger.info("="*50)
    
    final_result = wait_for_task_completion(task_id)
    
    if final_result:
        logger.info("\n📊 Final Task Result:")
        logger.info(json.dumps(final_result, indent=2, ensure_ascii=False))
    else:
        logger.error("❌ Task did not complete successfully")
    
    logger.info("\n🎉 Conversation API Test Completed!")

if __name__ == "__main__":
    main() 