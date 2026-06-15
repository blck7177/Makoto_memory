"""
Step 5: Node Deduplication for Memory Processing Graph
This step performs duplication checking for nodes only against existing data in Qdrant.
Entity deduplication has been moved to Step 3C.

Key Features:
- Node duplication check with dropping (>0.85 similarity)
- Read-only state access (cannot modify state directly)
- Simplified logic focusing only on node deduplication
"""

import os
import sys
from typing import List, Dict, Any, Tuple, Set
from datetime import datetime
import asyncio

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from database.qdrant_model import QdrantModel


class DuplicationCheckNode:
    """
    Node responsible for checking duplications in nodes only.
    Entity deduplication has been moved to Step 3C.
    Follows read-only state access principle - cannot modify state directly.
    """
    
    def __init__(self):
        """Initialize the duplication check node"""
        pass
        
    def initialize_qdrant(self, user_id: str):
        """
        Initialize Qdrant model for the user
        
        Args:
            user_id: User ID for collection
            
        Returns:
            QdrantModel instance
        """
        try:
            # Import QdrantLocalClient to get the client instance
            from database.qdrant_client import QdrantLocalClient
            
            # Initialize Qdrant client with proper host for Docker
            qdrant_client = QdrantLocalClient(host="qdrant", port=6334)
            
            # Initialize QdrantModel with client
            qdrant_model = QdrantModel(client=qdrant_client, user_id=user_id)
            print(f"[Step 5] Initialized Qdrant model for user {user_id}")
            return qdrant_model
        except Exception as e:
            print(f"[Step 5 Error] Failed to initialize Qdrant: {e}")
            raise
            
    def check_data_volume(self, qdrant_model: QdrantModel) -> bool:
        """
        Check if database has enough data to warrant duplication check
        
        Args:
            qdrant_model: Initialized Qdrant model
            
        Returns:
            bool: True if duplication check should proceed, False if should skip
        """
        try:
            # Get total record count
            collection_info = qdrant_model.get_collection_info()
            total_records = collection_info.get('total_chunks', 0)
            
            print(f"[Step 5] Total records in collection: {total_records}")
            
            # Skip if only preset schemas exist (14 or fewer records)
            if total_records <= 14:
                print("[Step 5] Skipping duplication check - new database with only preset schemas")
                return False
                
            return True
            
        except Exception as e:
            print(f"[Step 5 Error] Failed to check data volume: {e}")
            # If we can't check, proceed with duplication check to be safe
            return True
            
    def check_node_duplicates(self, 
                             new_nodes: List[str], 
                             current_nodes: List[Dict[str, Any]],
                             qdrant_model: QdrantModel) -> Tuple[List[str], List[Dict[str, Any]]]:
        """
        Phase 3: Check for duplicate nodes and mark them for dropping
        
        Args:
            new_nodes: List of node labels to check
            current_nodes: Full node objects from current processing
            qdrant_model: Initialized Qdrant model
            
        Returns:
            Tuple of (dropped_node_ids, node_comparison_matrix)
        """
        print(f"\n[Step 5 Phase 3] Starting node duplication check for {len(new_nodes)} nodes")
        
        dropped_node_ids = []
        node_comparison_matrix = []
        
        # Pre-build label-to-ID mapping for efficiency
        label_to_id = {node['label']: node['id'] for node in current_nodes}
        
        # Process each node
        for i, node_label in enumerate(new_nodes):
            if (i + 1) % 10 == 0:
                print(f"[Step 5 Phase 3] Processing node {i + 1}/{len(new_nodes)}")
            
            try:
                # Generate embedding for the node label
                node_embedding = qdrant_model._get_embedding(node_label)
                
                # Search for similar nodes
                search_results = qdrant_model.similarity_search_node(
                    embedding=node_embedding,
                    threshold=0.8,  # Base threshold
                    limit=5
                )
                
                # No results - node is unique
                if not search_results:
                    continue
                
                # Filter results to only include node records
                # Check if payload has record_type field
                node_results = []
                for r in search_results:
                    payload = r.get('payload', {})
                    # If no record_type field or it's "node", consider it a node
                    record_type = payload.get('record_type', 'node')
                    if record_type == 'node':
                        node_results.append(r)
                
                if not node_results:
                    continue
                
                # Use highest similarity match
                best_match = node_results[0]
                
                # Record comparison for analysis
                node_comparison_matrix.append({
                    "new_node": node_label,
                    "matched_node": best_match['payload'].get('label', ''),
                    "similarity": best_match['similarity']
                })
                
                # If similarity > 0.85, mark node for dropping
                if best_match['similarity'] > 0.85:
                    node_id = label_to_id.get(node_label)
                    if node_id:
                        dropped_node_ids.append(node_id)
                        print(f"[Step 5 Phase 3] Dropping duplicate node: {node_label[:50]}... (similarity: {best_match['similarity']:.3f})")
                        
            except Exception as e:
                print(f"[Step 5 Phase 3 Warning] Error processing node '{node_label[:50]}...': {e}")
                continue
        
        print(f"[Step 5 Phase 3] Completed. Dropped {len(dropped_node_ids)} duplicate nodes")
        return dropped_node_ids, node_comparison_matrix
        
    # Entity deduplication has been moved to Step 3C
    # This method is no longer needed
        
    # Entity remapping has been moved to Step 3C and is applied in memory_graph_new.py
    # This method is no longer needed
        
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the duplication check step
        
        Args:
            state: Current state dictionary (read-only)
            
        Returns:
            Dict with duplication check results
        """
        # Record step start time
        start_time = datetime.now()
        
        try:
            # Extract required data from state
            user_id = state.get('user_id')
            if not user_id:
                raise ValueError("user_id not found in state")
            
            # Get data from step2
            step2_data = state.get('step2', {})
            new_nodes = step2_data.get('new_nodes', [])

            # Get current nodes
            current_nodes = state.get('current_nodes', [])

            if not new_nodes:
                print("[Step 5] No new nodes to check")
                return self._create_empty_result()

            print(f"[Step 5] Starting node deduplication:")
            print(f"  - New nodes to check: {len(new_nodes)}")
            print(f"  - Current nodes: {len(current_nodes)}")
            
            # Phase 1: Initialize Qdrant
            qdrant_model = self.initialize_qdrant(user_id)
            
            # Phase 2: Check data volume
            should_proceed = self.check_data_volume(qdrant_model)
            if not should_proceed:
                return self._create_early_exit_result()
            
            # Phase 3: Node duplication check (synchronous)
            dropped_node_ids, node_comparison_matrix = self.check_node_duplicates(
                new_nodes, current_nodes, qdrant_model
            )
            
            # Calculate statistics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            statistics = {
                "total_nodes_checked": len(new_nodes),
                "nodes_dropped": len(dropped_node_ids),
                "duration": duration
            }

            print(f"\n[Step 5] Node deduplication completed in {duration:.2f} seconds")
            print(f"  - Nodes dropped: {statistics['nodes_dropped']}")
            
            # Return results (cannot modify state directly)
            return {
                "dropped_node_ids": dropped_node_ids,
                "comparison_matrix": {
                    "nodes": node_comparison_matrix
                },
                "statistics": statistics
            }
            
        except Exception as e:
            # Record error
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[Step 5 Error] {str(e)}")
            
            return {
                "dropped_node_ids": [],
                "comparison_matrix": {
                    "nodes": []
                },
                "statistics": {
                    "total_nodes_checked": 0,
                    "nodes_dropped": 0,
                    "duration": duration
                },
                "error": str(e)
            }
    
    def _create_empty_result(self) -> Dict[str, Any]:
        """Create empty result when there's nothing to check"""
        return {
            "dropped_node_ids": [],
            "comparison_matrix": {
                "nodes": []
            },
            "statistics": {
                "total_nodes_checked": 0,
                "nodes_dropped": 0,
                "duration": 0
            }
        }
    
    def _create_early_exit_result(self) -> Dict[str, Any]:
        """Create result for early exit when database is too small"""
        return {
            "dropped_node_ids": [],
            "comparison_matrix": {
                "nodes": []
            },
            "statistics": {
                "total_nodes_checked": 0,
                "nodes_dropped": 0,
                "duration": 0,
                "skipped_reason": "Database has 14 or fewer records (only preset schemas)"
            }
        }


def create_duplication_check_node() -> DuplicationCheckNode:
    """
    Factory function to create a duplication check node
    
    Returns:
        DuplicationCheckNode: Configured duplication check node
    """
    return DuplicationCheckNode()