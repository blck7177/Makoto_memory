#!/usr/bin/env python3
# =============================================================================
# Test Client for Sending Chat Data to Memory Server
# =============================================================================

import json
import requests
import time
from datetime import datetime, timezone
import logging
import sys

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuration
API_BASE_URL = "http://localhost:9000"
CHAT_DATA_FILE = "core/Memory_Generation/test_data/conversation.jsonl"
FIXED_USER_ID = "6765072c-ccdb-430e-afad-ae5a4153d29f"  # User specified ID

# Different UUIDs for each batch (generated but deterministic)
BATCH_USER_IDS = {
    1: "343fb189-242b-4f07-8627-f674d9cceabf",  # Batch 1
    2: "343fb189-242b-4f07-8627-f674d9cceabf",  # Batch 2
    3: "343fb189-242b-4f07-8627-f674d9cceabf",  # Batch 3 (original)
    4: "343fb189-242b-4f07-8627-f674d9cceabf",  # Batch 4
}

def load_and_transform_chat_data(file_path: str, batch_number: int = None) -> list:
    """
    Load chat data from JSON or JSONL file and transform it to match conversation API schema

    Args:
        file_path (str): Path to the chat data file (JSON array or JSONL)
        batch_number (int): Which batch to load (1-4 for 10 conversations each, None for all)

    Returns:
        list: Transformed conversation data
    """
    try:
        # Load the data - try as JSON array first, then as JSONL
        all_data = []
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read().strip()

        # Try loading as JSON array first
        try:
            all_data = json.loads(content)
            if not isinstance(all_data, list):
                all_data = [all_data]
        except json.JSONDecodeError:
            # Try loading as JSONL
            all_data = []
            with open(file_path, 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        all_data.append(json.loads(line))

        logger.info(f"✅ Loaded {len(all_data)} total conversation entries from {file_path}")

        # Select batch if specified
        if batch_number is not None:
            if batch_number < 1 or batch_number > 4:
                raise ValueError(f"Batch number must be between 1 and 4, got {batch_number}")

            start_idx = (batch_number - 1) * 10
            end_idx = min(start_idx + 10, len(all_data))
            selected_data = all_data[start_idx:end_idx]

            logger.info(f"📦 Batch {batch_number}: Selecting conversations {start_idx+1} to {end_idx}")
            user_id = BATCH_USER_IDS[batch_number]
            logger.info(f"📋 Using user_id: {user_id}")
        else:
            selected_data = all_data
            user_id = FIXED_USER_ID
            logger.info(f"📋 Using original user_id: {user_id}")

        # Transform the data to match the API schema
        transformed_data = []

        for i, entry in enumerate(selected_data):
            # The data already has proper fields, just ensure user_id is correct
            # Handle both 'timestamp' and 'time-stamp' field names
            timestamp = entry.get('timestamp') or entry.get('time-stamp') or datetime.now(timezone.utc).isoformat()
            transformed_entry = {
                'user_id': user_id,
                'user_input': entry.get('user_input', ''),
                'response': entry.get('response', ''),
                'timestamp': timestamp
            }

            transformed_data.append(transformed_entry)

            # Log first few entries for verification
            if i < 3:
                logger.info(f"📝 Entry {i+1}:")
                logger.info(f"   User Input: {transformed_entry['user_input'][:50]}...")
                logger.info(f"   Response: {transformed_entry['response'][:50]}...")
                logger.info(f"   Timestamp: {transformed_entry['timestamp']}")

        logger.info(f"✅ Successfully transformed {len(transformed_data)} conversation entries")
        return transformed_data

    except Exception as e:
        logger.error(f"❌ Error loading and transforming chat data: {e}")
        raise

def check_api_health() -> bool:
    """
    Check if the API is healthy before sending data
    
    Returns:
        bool: True if API is healthy
    """
    try:
        url = f"{API_BASE_URL}/conversation/health"
        logger.info(f"🏥 Checking API health: {url}")
        
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            logger.info(f"✅ API is healthy: {result.get('message', 'Unknown')}")
            return True
        else:
            logger.error(f"❌ API health check failed. Status: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error checking API health: {e}")
        return False

def send_single_conversation(conversation_entry: dict, index: int, total: int) -> str:
    """
    Send a single conversation entry to the API
    
    Args:
        conversation_entry (dict): Single conversation entry
        index (int): Current index (1-based)
        total (int): Total number of conversations to send
        
    Returns:
        str: Task ID if successful, None if failed
    """
    try:
        url = f"{API_BASE_URL}/conversation/add"
        
        # Prepare the request payload with single entry
        payload = {
            "data": [conversation_entry]
        }
        
        logger.info(f"📤 [{index}/{total}] Sending conversation to: {url}")
        logger.info(f"   User Input: {conversation_entry['user_input'][:50]}...")
        
        # Send the request
        response = requests.post(url, json=payload, timeout=30)
        
        # Check response
        if response.status_code == 200:
            result = response.json()
            task_id = result.get('task_id')
            logger.info(f"   ✅ Successfully sent conversation {index}/{total}")
            return task_id
        else:
            logger.error(f"   ❌ Failed to send conversation {index}/{total}. Status: {response.status_code}")
            return None
            
    except Exception as e:
        logger.error(f"   ❌ Error sending conversation {index}/{total}: {e}")
        return None

def send_conversations_batch(conversation_data: list, delay_seconds: float = 0.5) -> list:
    """
    Send all conversations in the batch with delay

    Args:
        conversation_data (list): List of conversation entries
        delay_seconds (float): Delay between each send in seconds

    Returns:
        list: List of successful task IDs
    """
    try:
        total_to_send = len(conversation_data)

        logger.info(f"📊 Will send {total_to_send} conversations (one per {delay_seconds} second)")
        logger.info(f"⏱️ Estimated time: {total_to_send * delay_seconds:.1f} seconds")
        logger.info("-" * 40)
        
        task_ids = []
        successful_count = 0
        failed_count = 0
        
        for i, conversation in enumerate(conversation_data, 1):
            # Send single conversation
            task_id = send_single_conversation(conversation, i, total_to_send)
            
            if task_id:
                task_ids.append(task_id)
                successful_count += 1
            else:
                failed_count += 1
            
            # Wait before sending next (except for the last one)
            if i < total_to_send:
                logger.info(f"   ⏳ Waiting {delay_seconds} second(s) before next send...")
                time.sleep(delay_seconds)
        
        logger.info("-" * 40)
        logger.info(f"📊 Sending complete! Success: {successful_count}, Failed: {failed_count}")
        
        return task_ids
            
    except Exception as e:
        logger.error(f"❌ Error in sequential sending: {e}")
        return []

def monitor_task_progress(task_id: str, max_wait_time: int = 300) -> dict:
    """
    Monitor task progress until completion
    
    Args:
        task_id (str): Task ID to monitor
        max_wait_time (int): Maximum wait time in seconds
        
    Returns:
        dict: Final task result
    """
    try:
        url = f"{API_BASE_URL}/conversation/task/{task_id}"
        logger.info(f"🔍 Monitoring task progress: {task_id}")
        
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                status = result.get('status', 'UNKNOWN')
                
                logger.info(f"📊 Task status: {status}")
                
                if status in ['SUCCESS', 'FAILURE', 'REVOKED']:
                    logger.info(f"✅ Task completed with status: {status}")
                    if result.get('result'):
                        logger.info(f"📋 Task result: {result['result']}")
                    return result
                elif status == 'PENDING':
                    logger.info(f"⏳ Task is still pending... waiting 5 seconds")
                    time.sleep(5)
                else:
                    logger.info(f"⚙️ Task is {status}... waiting 5 seconds")
                    time.sleep(5)
            else:
                logger.error(f"❌ Failed to get task status. Status: {response.status_code}")
                break
        
        logger.warning(f"⏰ Task monitoring timed out after {max_wait_time} seconds")
        return None
        
    except Exception as e:
        logger.error(f"❌ Error monitoring task progress: {e}")
        return None

def main(batch_number=None):
    """
    Main function to execute the test

    Args:
        batch_number (int): Which batch to send (1-4), or None to send all
    """
    logger.info("🚀 Starting Memory Server Data Send Test")
    logger.info("=" * 60)
    if batch_number:
        logger.info(f"📦 Running Batch {batch_number} (conversations {(batch_number-1)*10+1} to {batch_number*10})")
    else:
        logger.info("📦 Running all conversations")
    
    # Step 1: Check API health
    logger.info("\n📋 Step 1: Checking API Health")
    logger.info("-" * 40)
    
    if not check_api_health():
        logger.error("❌ API health check failed. Make sure the server is running.")
        logger.error("💡 Try: docker-compose up -d")
        return 1
    
    # Step 2: Load and transform chat data
    logger.info("\n📋 Step 2: Loading and Transforming Chat Data")
    logger.info("-" * 40)

    try:
        conversation_data = load_and_transform_chat_data(CHAT_DATA_FILE, batch_number)

        if not conversation_data:
            logger.error("❌ No conversation data loaded. Exiting.")
            return 1

    except Exception as e:
        logger.error(f"❌ Failed to load chat data: {e}")
        return 1
    
    # Step 3: Send conversation data
    logger.info(f"\n📋 Step 3: Sending {len(conversation_data)} Conversations to Server")
    logger.info("-" * 40)

    # Send conversations with shorter delay for batches
    task_ids = send_conversations_batch(conversation_data, delay_seconds=0.5)
    
    if not task_ids:
        logger.error("❌ No conversations were successfully sent. Exiting.")
        return 1
    
    logger.info(f"\n✅ Successfully sent {len(task_ids)} conversations")
    
    # Step 4: Summary and next steps
    logger.info("\n📋 Step 4: Summary")
    logger.info("-" * 40)

    # Calculate which user_id was used
    user_id_used = f"{FIXED_USER_ID}-{batch_number}" if batch_number else FIXED_USER_ID

    logger.info(f"✅ Processing Summary:")
    logger.info(f"   - User ID: {user_id_used}")
    logger.info(f"   - Conversations sent: {len(task_ids)}")
    logger.info(f"   - Batch: {batch_number if batch_number else 'All'}")

    # Check the last few task results
    if len(task_ids) >= 3:
        logger.info("\n📊 Last 3 task IDs:")
        for i, task_id in enumerate(task_ids[-3:], start=len(task_ids)-2):
            logger.info(f"   Task {i}: {task_id}")

    logger.info("\n💡 Next Steps:")
    logger.info("   - Check memory processing status:")
    logger.info(f"     redis-cli get 'memory_processing:{user_id_used}:status'")
    logger.info("   - Check conversation count:")
    logger.info(f"     curl http://localhost:9000/conversation/count/{user_id_used}")
    logger.info("   - Monitor logs:")
    logger.info(f"     docker-compose logs -f celery-worker")
    
    return 0

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Send test conversations to Memory Server")
    parser.add_argument(
        "-b", "--batch",
        type=int,
        choices=[1, 2, 3, 4],
        help="Which batch to send (1-4 for 10 conversations each)"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Send all conversations at once (default if no batch specified)"
    )

    args = parser.parse_args()

    # Determine batch number
    batch_number = None
    if args.batch:
        batch_number = args.batch
    elif not args.all:
        # Interactive mode if no arguments
        print("\n" + "="*60)
        print("Memory Server Test Data Sender")
        print("="*60)
        print("\nSelect an option:")
        print("  1) Send Batch 1 (conversations 1-10)")
        print("  2) Send Batch 2 (conversations 11-20)")
        print("  3) Send Batch 3 (conversations 21-30)")
        print("  4) Send Batch 4 (conversations 31-40)")
        print("  5) Send all conversations")
        print()

        try:
            choice = input("Enter your choice (1-5): ").strip()
            if choice in ['1', '2', '3', '4']:
                batch_number = int(choice)
            elif choice == '5':
                batch_number = None
            else:
                print("Invalid choice. Exiting.")
                sys.exit(1)
        except KeyboardInterrupt:
            print("\n\nExiting...")
            sys.exit(0)

    exit_code = main(batch_number)
    sys.exit(exit_code) 