#!/usr/bin/env python3
"""
Test script for verifying token reporting to broker
"""

import os
import sys
import asyncio
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set up environment variables from .env if available
from dotenv import load_dotenv
load_dotenv()

async def test_direct_broker_report():
    """Test direct token reporting using BrokerClient"""
    print("\n" + "="*60)
    print("Testing Direct BrokerClient Token Reporting")
    print("="*60)

    try:
        from utils.broker_client import BrokerClient

        # Create broker client
        client = BrokerClient()
        print(f"✓ BrokerClient initialized")
        print(f"  - Broker URL: {client.broker_url}")
        print(f"  - Container ID: {client.container_id}")
        print(f"  - HMAC Enabled: {client.enable_hmac}")

        # Prepare test token usage data
        test_data = {
            "model": "gemini-2.5-flash",
            "provider": "gemini",
            "input_tokens": 1813,
            "output_tokens": 890,
            "total_tokens": 2703,
            "cached_tokens": 0,
            "task_id": "test_task_001",
            "user_id": "test_user_123",
            "request_type": "memory-generation",
            "worker_id": client.container_id,
            "success": True,
            "response_time_ms": 5432.1
        }

        print(f"\n📊 Reporting token usage:")
        print(f"  - Model: {test_data['model']}")
        print(f"  - Tokens: {test_data['input_tokens']} in / {test_data['output_tokens']} out")

        # Send token report
        success, response, error = client.report_token_usage(test_data)

        if success:
            print(f"✅ Token usage reported successfully!")
            print(f"  - Response: {response}")
        else:
            print(f"❌ Failed to report token usage")
            print(f"  - Error: {error}")

        return success

    except Exception as e:
        print(f"❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_llm_client_integration():
    """Test token reporting through llm_client.py"""
    print("\n" + "="*60)
    print("Testing LLM Client Integration")
    print("="*60)

    try:
        from utils.llm_client import send_llm_request

        # Ensure monitoring is enabled
        os.environ['ENABLE_LLM_MONITORING'] = 'true'
        print(f"✓ LLM monitoring enabled: {os.getenv('ENABLE_LLM_MONITORING')}")

        # Prepare a simple test payload
        payload = {
            "model": "gemini-1.5-flash-latest",
            "messages": [
                {"role": "user", "content": "Say 'Token reporting test successful' in exactly 5 words."}
            ],
            "max_tokens": 50,
            "temperature": 0.1
        }

        print(f"\n🤖 Sending test request to Gemini...")
        print(f"  - Model: {payload['model']}")

        # Make the request (this should trigger token reporting)
        response = send_llm_request(
            payload=payload,
            provider="gemini",
            api_key=os.getenv('GEMINI_API_KEY'),
            user_id="test_user_456",
            request_type="test_token_reporting"
        )

        print(f"✅ LLM request completed")
        print(f"  - Response: {response.content[:100]}...")
        print(f"  - Tokens used: {response.usage}")

        # Give async reporting time to complete
        await asyncio.sleep(2)
        print(f"\n📨 Token reporting should have been triggered asynchronously")

        return True

    except Exception as e:
        print(f"❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("🧪 TOKEN REPORTING TEST SUITE")
    print("="*60)
    print(f"Timestamp: {datetime.now().isoformat()}")
    print(f"Container ID: {os.getenv('CONTAINER_ID', 'unknown')}")
    print(f"Broker URL: {os.getenv('CONTAINER_BROKER_URL', 'not configured')}")

    # Run tests
    results = []

    # Test 1: Direct broker reporting
    result1 = await test_direct_broker_report()
    results.append(("Direct BrokerClient", result1))

    # Test 2: LLM client integration (only if API key is available)
    if os.getenv('GEMINI_API_KEY'):
        result2 = await test_llm_client_integration()
        results.append(("LLM Client Integration", result2))
    else:
        print("\n⚠️ Skipping LLM client test - GEMINI_API_KEY not configured")

    # Summary
    print("\n" + "="*60)
    print("📋 TEST SUMMARY")
    print("="*60)
    for test_name, passed in results:
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{test_name}: {status}")

    all_passed = all(r[1] for r in results)
    if all_passed:
        print("\n🎉 All tests passed! Token reporting is working correctly.")
    else:
        print("\n⚠️ Some tests failed. Please check the configuration and broker connectivity.")

    return all_passed

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)