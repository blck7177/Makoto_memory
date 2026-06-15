"""
Step 8: Analytics Update (K-means Clustering)

This module handles analytics updates using K-means clustering.
Key features:
- Extract affected topics and schemas from stored nodes
- Retrieve vectors from Qdrant for clustering
- Use K-means clustering to create cluster centroids
- Store centroids in conversation database
"""

from typing import List, Dict, Any, Set
from datetime import datetime
import os
import sys

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from core.kmeans_integration_manager import KMeansIntegrationManager
from database.qdrant_model import QdrantModel
from database.qdrant_client import QdrantLocalClient


class AnalyticsUpdateStep:
    """
    Step 8: Update analytics (K-means centroids) for topics and schemas
    
    This step:
    1. Extracts affected topics and schemas from step6 storage results
    2. Retrieves all vectors for each topic/schema from Qdrant
    3. Performs K-means clustering to create centroids
    4. Stores centroids in the conversation database for optimized search
    """
    
    def __init__(self):
        # K-means integration manager will be initialized in execute
        self.kmeans_manager = None
        self.qdrant_model = None
        
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the analytics update step
        
        Args:
            state: Current state dictionary (read-only)
            
        Returns:
            Dict[str, Any]: Step8 output with analytics results
        """
        # Record step start time
        start_time = datetime.now()
        
        try:
            # Get user_id from state
            user_id = state.get('user_id')
            if not user_id:
                raise ValueError("user_id not found in state")
            
            # Extract affected topics and schemas from step6 results
            step6_data = state.get('step6', {})
            schema_id_map = step6_data.get('schema_id_map', {})
            topic_id_map = step6_data.get('topic_id_map', {})
            
            # Get unique schema and topic labels
            affected_schemas = set(schema_id_map.keys())
            affected_topics = set(topic_id_map.keys())
            
            if not affected_schemas and not affected_topics:
                print("[Step 8] No schemas or topics to update")
                return {
                    "success": True,
                    "message": "No schemas or topics to update",
                    "topics_updated": 0,
                    "schemas_updated": 0,
                    "total_clusters_created": 0,
                    "duration": (datetime.now() - start_time).total_seconds()
                }
            
            print(f"[Step 8] Processing analytics for {len(affected_topics)} topics and {len(affected_schemas)} schemas")
            
            # Initialize K-means integration manager
            api_key = os.getenv('OPENAI_API_KEY')
            self.kmeans_manager = KMeansIntegrationManager(
                user_id=user_id,
                api_key=api_key
            )
            print(f"[Step 8] K-means integration manager initialized for user {user_id}")
            
            # Initialize Qdrant client
            qdrant_client = QdrantLocalClient(host="qdrant", port=6334)
            self.qdrant_model = QdrantModel(client=qdrant_client, user_id=user_id)
            print(f"[Step 8] Qdrant client initialized")
            
            # Process topics
            topic_results = await self._process_topics(affected_topics, user_id)
            
            # Process schemas
            schema_results = await self._process_schemas(affected_schemas, user_id)
            
            # Calculate statistics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            # Compile results
            result = {
                "success": True,
                "topics_processed": topic_results["processed"],
                "topics_updated": topic_results["updated"],
                "topics_failed": topic_results["failed"],
                "schemas_processed": schema_results["processed"],
                "schemas_updated": schema_results["updated"],
                "schemas_failed": schema_results["failed"],
                "total_clusters_created": topic_results["clusters_created"] + schema_results["clusters_created"],
                "duration": duration,
                "message": f"Updated {topic_results['updated']} topics and {schema_results['updated']} schemas"
            }
            
            print(f"[Step 8] Analytics update complete: {result['message']} in {duration:.2f} seconds")
            
            return result
            
        except Exception as e:
            # Record error
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            error_msg = f"Error in analytics update: {str(e)}"
            print(f"[Step 8 Error] {error_msg}")
            
            return {
                "success": False,
                "error": error_msg,
                "topics_processed": 0,
                "topics_updated": 0,
                "topics_failed": 0,
                "schemas_processed": 0,
                "schemas_updated": 0,
                "schemas_failed": 0,
                "total_clusters_created": 0,
                "duration": duration
            }
    
    async def _process_topics(self, affected_topics: Set[str], user_id: str) -> Dict[str, Any]:
        """
        Process analytics updates for topics
        
        Args:
            affected_topics: Set of topic labels to update
            user_id: User ID
            
        Returns:
            Processing results
        """
        print(f"[Step 8] Processing {len(affected_topics)} topics for analytics update")
        
        processed = 0
        updated = 0
        failed = 0
        clusters_created = 0
        
        for topic_label in affected_topics:
            processed += 1
            
            try:
                print(f"[Step 8] Processing topic: '{topic_label}'")
                
                # Query Qdrant for all nodes with this topic
                filter_conditions = {
                    "record_type": "node",
                    "topic": topic_label
                }
                topic_nodes = self.qdrant_model.search_by_filter(
                    filter_conditions=filter_conditions,
                    limit=10000,  # Get all nodes for this topic
                    with_vectors=True  # Need vectors for clustering
                )
                
                print(f"[Step 8] Found {len(topic_nodes)} nodes for topic '{topic_label}'")
                
                if topic_nodes:
                    # Extract vectors from nodes
                    vectors = []
                    for point in topic_nodes:
                        if hasattr(point, 'vector') and point.vector:
                            vectors.append(point.vector)
                        elif isinstance(point, dict) and 'vector' in point:
                            vectors.append(point['vector'])
                    
                    if vectors:
                        print(f"[Step 8] Updating centroids for topic '{topic_label}' with {len(vectors)} vectors")
                        
                        # Use K-means integration manager to update centroids
                        update_result = self.kmeans_manager.update_centroids_for_parent(
                            parent_type="topic",
                            parent_label=topic_label,
                            vectors=vectors,
                            force_recalculation=True  # Always recalculate for new data
                        )
                        
                        if update_result.get("success", False):
                            updated += 1
                            clusters_created += update_result.get("clusters_created", 0)
                            print(f"[Step 8] Updated topic '{topic_label}' - {update_result.get('clusters_created', 0)} clusters")
                        else:
                            failed += 1
                            print(f"[Step 8] Failed to update topic '{topic_label}': {update_result.get('error', 'Unknown error')}")
                    else:
                        print(f"[Step 8] No valid vectors found for topic '{topic_label}'")
                else:
                    print(f"[Step 8] No nodes found for topic '{topic_label}'")
                    
            except Exception as e:
                failed += 1
                print(f"[Step 8 Error] Error processing topic '{topic_label}': {str(e)}")
        
        return {
            "processed": processed,
            "updated": updated,
            "failed": failed,
            "clusters_created": clusters_created
        }
    
    async def _process_schemas(self, affected_schemas: Set[str], user_id: str) -> Dict[str, Any]:
        """
        Process analytics updates for schemas
        
        Args:
            affected_schemas: Set of schema labels to update
            user_id: User ID
            
        Returns:
            Processing results
        """
        print(f"[Step 8] Processing {len(affected_schemas)} schemas for analytics update")
        
        processed = 0
        updated = 0
        failed = 0
        clusters_created = 0
        
        for schema_label in affected_schemas:
            processed += 1
            
            try:
                print(f"[Step 8] Processing schema: '{schema_label}'")
                
                # Query Qdrant for all nodes with this schema
                filter_conditions = {
                    "record_type": "node",
                    "schema": schema_label
                }
                schema_nodes = self.qdrant_model.search_by_filter(
                    filter_conditions=filter_conditions,
                    limit=10000,  # Get all nodes for this schema
                    with_vectors=True  # Need vectors for clustering
                )
                
                print(f"[Step 8] Found {len(schema_nodes)} nodes for schema '{schema_label}'")
                
                if schema_nodes:
                    # Extract vectors from nodes
                    vectors = []
                    for point in schema_nodes:
                        if hasattr(point, 'vector') and point.vector:
                            vectors.append(point.vector)
                        elif isinstance(point, dict) and 'vector' in point:
                            vectors.append(point['vector'])
                    
                    if vectors:
                        print(f"[Step 8] Updating centroids for schema '{schema_label}' with {len(vectors)} vectors")
                        
                        # Use K-means integration manager to update centroids
                        update_result = self.kmeans_manager.update_centroids_for_parent(
                            parent_type="schema",
                            parent_label=schema_label,
                            vectors=vectors,
                            force_recalculation=True  # Always recalculate for new data
                        )
                        
                        if update_result.get("success", False):
                            updated += 1
                            clusters_created += update_result.get("clusters_created", 0)
                            print(f"[Step 8] Updated schema '{schema_label}' - {update_result.get('clusters_created', 0)} clusters")
                        else:
                            failed += 1
                            print(f"[Step 8] Failed to update schema '{schema_label}': {update_result.get('error', 'Unknown error')}")
                    else:
                        print(f"[Step 8] No valid vectors found for schema '{schema_label}'")
                else:
                    print(f"[Step 8] No nodes found for schema '{schema_label}'")
                    
            except Exception as e:
                failed += 1
                print(f"[Step 8 Error] Error processing schema '{schema_label}': {str(e)}")
        
        return {
            "processed": processed,
            "updated": updated,
            "failed": failed,
            "clusters_created": clusters_created
        }


def create_analytics_update_node():
    """Factory function to create analytics update step"""
    return AnalyticsUpdateStep()