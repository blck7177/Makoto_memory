#!/usr/bin/env python3
"""
Test script for verifying KeywordRecommendationService usage reporting
Tests that the service correctly reports LLM usage to the broker
"""

import sys
import os
import json
import time
from datetime import datetime

# Add parent directories to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))
sys.path.append(os.path.join(os.path.dirname(__file__), '../../utils'))

from keyword_recommendation_service import KeywordRecommendationService


def test_usage_reporting():
    """
    Test the keyword recommendation service with usage reporting
    """
    # Test user ID
    test_user_id = "c33498ee-2363-484f-b996-94c85295996b"

    print("\n" + "="*60)
    print("TESTING KEYWORD RECOMMENDATION SERVICE USAGE REPORTING")
    print("="*60)
    print(f"User ID: {test_user_id}")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print()

    # Initialize service
    print("Initializing KeywordRecommendationService...")
    service = KeywordRecommendationService(test_user_id)

    # Generate recommendations
    print("Generating recommendations (this will trigger LLM call)...")
    print()

    start_time = time.time()
    result = service.generate()
    end_time = time.time()

    # Display results
    print("\n" + "="*60)
    print("RESULTS")
    print("="*60)

    # Check status
    print(f"Status: {result.get('status')}")
    print(f"Processing Time: {end_time - start_time:.2f} seconds")
    print()

    # Display recommendations
    recommendations = result.get("recommendations", [])
    print(f"Recommendations ({len(recommendations)} keywords):")
    for i, keyword in enumerate(recommendations, 1):
        print(f"  {i}. {keyword}")
    print()

    # Display token usage (this is the key part we're testing)
    token_usage = result.get("token_usage", {})
    if token_usage:
        print("TOKEN USAGE (Successfully captured!):")
        print(f"  Input Tokens: {token_usage.get('input_tokens', 0)}")
        print(f"  Output Tokens: {token_usage.get('output_tokens', 0)}")
        print(f"  Total Tokens: {token_usage.get('total_tokens', 0)}")
        print(f"  Cached Tokens: {token_usage.get('cached_tokens', 0)}")
        print("\n✅ Token usage is being tracked correctly!")
    else:
        print("❌ WARNING: No token usage information captured!")
    print()

    # Display data sources
    data_sources = result.get("data_sources", {})
    print("Data Sources:")
    print(f"  Podcast Keywords: {data_sources.get('podcast_keywords_count', 0)}")
    print(f"  Entities: {data_sources.get('entities_count', 0)}")
    print(f"  Has Profile: {data_sources.get('has_profile', False)}")
    print(f"  Conversations: {data_sources.get('conversations_count', 0)}")
    print()

    # Check broker reporting (indirect verification)
    print("BROKER REPORTING VERIFICATION:")
    print("The following should have been sent to broker:")
    print(f"  user_id: {test_user_id}")
    print(f"  request_type: service-podcast_keyword_recommendation")
    print(f"  provider: gemini")
    print(f"  model: gemini-2.5-flash")
    if token_usage:
        print(f"  input_tokens: {token_usage.get('input_tokens', 0)}")
        print(f"  output_tokens: {token_usage.get('output_tokens', 0)}")
    print()
    print("Note: Check broker logs at /report/token-usage endpoint to verify")
    print("      that the usage was properly reported.")

    # Return result for further analysis if needed
    return result


def main():
    """
    Main test function
    """
    try:
        # Run the test
        result = test_usage_reporting()

        # Save result to file for inspection
        output_file = f"test_usage_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        print("\n" + "="*60)
        print(f"Test complete! Results saved to: {output_file}")
        print("="*60)

    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    exit(main())