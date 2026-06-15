"""
Step 1: Data Pulling Node for Memory Processing Graph

This module handles the first step of the memory processing workflow:
1. Pull existing topic labels from Qdrant for the user
2. Define static schema pool with predefined categories
3. Prepare data for next step in the processing state
"""

import os
import sys
from typing import List, Dict, Any, Optional
from datetime import datetime

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from database.qdrant_model import QdrantModel
from database.qdrant_client import QdrantLocalClient
from core.schema_pool import SCHEMA_POOL

class DataPullingNode:
    """
    Node responsible for pulling existing data from Qdrant
    """
    
    def __init__(self):
        """
        Initialize the data pulling node
        """
        self.qdrant_model = None
    
    def initialize_qdrant(self, user_id: str) -> QdrantModel:
        """
        Initialize Qdrant model for the user
        
        Args:
            user_id: User ID for collection
            
        Returns:
            QdrantModel instance
        """
        try:
            # Initialize Qdrant client with proper host for Docker
            qdrant_client = QdrantLocalClient(host="qdrant", port=6334)
            
            # Initialize QdrantModel with client
            qdrant_model = QdrantModel(client=qdrant_client, user_id=user_id)
            print(f"[Step 1] Initialized Qdrant model for user {user_id}")
            return qdrant_model
        except Exception as e:
            print(f"[Step 1 Error] Failed to initialize Qdrant: {e}")
            raise
    
    def get_unique_topic_labels(self, user_id: str, state=None) -> List[str]:
        """
        Get unique topic labels for a specific user from Qdrant
        
        Args:
            user_id (str): The user ID to query for
            state: ProcessingState object for error recording
            
        Returns:
            List[str]: List of unique topic labels for the user
        """
        try:
            # Initialize Qdrant if not already done
            if not self.qdrant_model:
                self.qdrant_model = self.initialize_qdrant(user_id)
            
            unique_labels = self._fetch_unique_topic_labels_from_qdrant(user_id)
            return unique_labels
            
        except Exception as e:
            error_msg = f"Error fetching topic labels for user {user_id}: {str(e)}"
            print(f"[Step 1 Error] {error_msg}")
            return []
    
    def _fetch_unique_topic_labels_from_qdrant(self, user_id: str) -> List[str]:
        """
        Internal method to fetch unique topic labels from Qdrant
        
        Args:
            user_id (str): The user ID to query for
            
        Returns:
            List[str]: List of unique topic labels
        """
        try:
            # Search for all topic records in Qdrant
            filter_conditions = {
                "record_type": "topic"
            }
            
            # Get all topics (set a high limit to get all)
            topic_records = self.qdrant_model.search_by_filter(
                filter_conditions=filter_conditions,
                limit=10000,  # High limit to get all topics
                with_vectors=False  # Don't need vectors, just labels
            )
            
            # Extract unique topic labels
            unique_labels = set()
            for record in topic_records:
                # Handle both dict and object responses
                if isinstance(record, dict):
                    payload = record.get('payload', {})
                else:
                    payload = record.payload if hasattr(record, 'payload') else {}
                
                topic_label = payload.get('label', '') or payload.get('topic_label', '')
                if topic_label:
                    unique_labels.add(topic_label)
            
            # Convert to sorted list
            unique_labels = sorted(list(unique_labels))
            
            print(f"[Step 1] Found {len(unique_labels)} unique topics from Qdrant")
            return unique_labels
                    
        except Exception as e:
            # Re-raise exception to be caught by calling method
            raise Exception(f"Qdrant query error: {str(e)}")
    
    def get_unique_schema_labels(self, user_id: str, state=None) -> List[str]:
        """
        Get unique schema labels for a specific user from Qdrant
        
        Args:
            user_id (str): The user ID to query for
            state: ProcessingState object for error recording
            
        Returns:
            List[str]: List of unique schema labels for the user
        """
        try:
            # Initialize Qdrant if not already done
            if not self.qdrant_model:
                self.qdrant_model = self.initialize_qdrant(user_id)
            
            unique_labels = self._fetch_unique_schema_labels_from_qdrant(user_id)
            return unique_labels
            
        except Exception as e:
            error_msg = f"Error fetching schema labels for user {user_id}: {str(e)}"
            print(f"[Step 1 Error] {error_msg}")
            return []
    
    def _fetch_unique_schema_labels_from_qdrant(self, user_id: str) -> List[str]:
        """
        Internal method to fetch unique schema labels from Qdrant
        
        Args:
            user_id (str): The user ID to query for
            
        Returns:
            List[str]: List of unique schema labels
        """
        try:
            # Search for all schema records in Qdrant
            filter_conditions = {
                "record_type": "schema"
            }
            
            # Get all schemas (set a high limit to get all)
            schema_records = self.qdrant_model.search_by_filter(
                filter_conditions=filter_conditions,
                limit=10000,  # High limit to get all schemas
                with_vectors=False  # Don't need vectors, just labels
            )
            
            # Extract unique schema labels
            unique_labels = set()
            for record in schema_records:
                # Handle both dict and object responses
                if isinstance(record, dict):
                    payload = record.get('payload', {})
                else:
                    payload = record.payload if hasattr(record, 'payload') else {}
                
                schema_label = payload.get('label', '') or payload.get('schema_label', '')
                if schema_label:
                    unique_labels.add(schema_label)
            
            # Convert to sorted list
            unique_labels = sorted(list(unique_labels))
            
            print(f"[Step 1] Found {len(unique_labels)} unique schemas from Qdrant")
            return unique_labels
                    
        except Exception as e:
            # Re-raise exception to be caught by calling method
            raise Exception(f"Qdrant query error: {str(e)}")
    
    def get_schema_pool(self) -> List[str]:
        """
        Get the static schema pool (life categories)
        
        Returns:
            List[str]: List of predefined schema categories
        """
        return SCHEMA_POOL.copy()  # Return a copy to prevent modification
    
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the data pulling step with proper error handling
        
        Args:
            state: Current state dictionary
            
        Returns:
            Dict[str, Any]: Step1 output with pulled data and monitoring info
        """
        # Record step start time
        start_time = datetime.now()
        
        try:
            # Get user_id from state
            user_id = state.get('user_id')
            if not user_id:
                raise ValueError("user_id not found in state")
            
            # Pull unique topic labels from Qdrant
            existing_topics = self.get_unique_topic_labels(user_id)
            
            # Pull unique schema labels from Qdrant
            existing_schemas = self.get_unique_schema_labels(user_id)
            
            # Get schema pool
            schema_pool = self.get_schema_pool()
            
            # Merge existing schemas with schema pool
            all_schemas = list(set(existing_schemas + schema_pool))
            all_schemas.sort()
            
            # Calculate statistics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[Step 1] Data pulling completed:")
            print(f"  - Existing topics: {len(existing_topics)}")
            print(f"  - Existing schemas: {len(existing_schemas)}")
            print(f"  - Schema pool: {len(schema_pool)}")
            print(f"  - Total schemas: {len(all_schemas)}")
            
            # Return step1 output
            return {
                "existing_topics": existing_topics,
                "existing_schemas": existing_schemas,
                "schema_pool": schema_pool,
                "all_schemas": all_schemas,
                "statistics": {
                    "topics_count": len(existing_topics),
                    "schemas_count": len(existing_schemas),
                    "schema_pool_count": len(schema_pool),
                    "total_schemas_count": len(all_schemas),
                    "duration": duration
                }
            }
            
        except Exception as e:
            # Record error
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[Step 1 Error] {str(e)}")
            
            # Return error state with empty data
            return {
                "existing_topics": [],
                "existing_schemas": [],
                "schema_pool": self.get_schema_pool(),
                "all_schemas": self.get_schema_pool(),
                "statistics": {
                    "topics_count": 0,
                    "schemas_count": 0,
                    "schema_pool_count": len(self.get_schema_pool()),
                    "total_schemas_count": len(self.get_schema_pool()),
                    "duration": duration
                },
                "error": str(e)
            }


def create_data_pulling_node() -> DataPullingNode:
    """
    Factory function to create a data pulling node
        
    Returns:
        DataPullingNode: Configured data pulling node
    """
    return DataPullingNode()