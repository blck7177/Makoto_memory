#!/usr/bin/env python3
"""
Test script to verify agent collection restoration from backup
"""

import os
import sys
import logging

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.qdrant_client import QdrantLocalClient
from database.qdrant_model import QdrantModel

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def test_agent_collection():
    """Test the agent collection restoration"""
    
    try:
        # Initialize Qdrant client
        client = QdrantLocalClient()
        
        # Test user ID
        test_user_id = "test_user_123"
        
        logger.info(f"Testing agent collection for user: {test_user_id}")
        
        # Initialize QdrantModel for the test user
        # This should automatically check and restore the agent collection
        model = QdrantModel(client, test_user_id)
        
        # Check if agent collection was created
        collections = model.client.get_collections()
        collection_names = [col.name for col in collections.collections]
        
        agent_collection_name = f"{test_user_id}_agent"
        
        if agent_collection_name in collection_names:
            logger.info(f"✅ Agent collection '{agent_collection_name}' exists!")
            
            # Get collection info
            collection_info = model.client.get_collection(agent_collection_name)
            point_count = model.client.count(agent_collection_name).count
            
            logger.info(f"Collection info:")
            logger.info(f"  - Points count: {point_count}")
            logger.info(f"  - Vector size: {collection_info.config.params.vectors.size}")
            
            # Try to search in the agent collection
            # Create a new model for the agent collection
            agent_model = QdrantModel(client, test_user_id)
            agent_model.collection_name = agent_collection_name
            
            # Test search with a sample query
            test_query = "什么是家庭成员？"
            logger.info(f"\nTesting search with query: '{test_query}'")
            
            results = agent_model.search_chunks(test_query, limit=3, score_threshold=0.5)
            
            if results:
                logger.info(f"Found {len(results)} results:")
                for i, result in enumerate(results, 1):
                    logger.info(f"  {i}. Score: {result['score']:.3f}")
                    logger.info(f"     Label: {result['payload'].get('label', 'N/A')}")
                    logger.info(f"     Question: {result['payload'].get('question', 'N/A')}")
                    logger.info(f"     Explanation: {result['payload'].get('explanation', 'N/A')[:100]}...")
            else:
                logger.warning("No search results found")
                
        else:
            logger.error(f"❌ Agent collection '{agent_collection_name}' was not created")
            
        # List all collections
        logger.info("\nAll collections in Qdrant:")
        for col_name in collection_names:
            count = model.client.count(col_name).count
            logger.info(f"  - {col_name}: {count} points")
            
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    test_agent_collection()