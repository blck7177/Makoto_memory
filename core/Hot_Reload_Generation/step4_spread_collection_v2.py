"""
Step 4: Spread Collection V2
Returns independent result without modifying state

Changes:
- Implements StepInterface pattern
- Returns Step4Result dict
- Doesn't modify input state
"""

import asyncio
import logging
from typing import Dict, Any, List, Set, Optional
from dataclasses import dataclass
import numpy as np
from datetime import datetime
import json
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Try to import database model
try:
    from database.qdrant_model import QdrantModel
    from database.qdrant_client import QdrantLocalClient
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False
    # Mock for testing
    class QdrantModel:
        def __init__(self, *args, **kwargs):
            pass
        def similarity_search_node(self, embedding, threshold, limit):
            return []
        def search_by_payload(self, payload_key, payload_value, limit):
            return []
        def search_by_filter(self, filter_conditions, limit, with_vectors):
            return []
    class QdrantLocalClient:
        def __init__(self, *args, **kwargs):
            pass
        def get_client(self):
            return None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class SpreadResult:
    """Result of spreading for a single keyword"""
    keyword: str
    entity_label: str
    required_jumps: int
    collected_nodes: List[Dict[str, Any]]
    actual_jumps: int
    spread_path: List[str]
    stopped_early: bool


class Step4SpreadCollection:
    """
    Step 4: Collect nodes for keywords with spreading mechanism
    Returns independent result dict
    """
    
    def __init__(self):
        self.qdrant_model = None  # Will be initialized per user in execute()
        
    async def execute(self, user_id: str, dependencies: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute step 4: Collect nodes with spreading
        
        Args:
            user_id: User identifier
            dependencies: Should contain 'keywords' and 'jump_allocations' from step 3
            
        Returns:
            Step4Result dict with collected nodes and metadata
        """
        logger.info(f"Collecting nodes for user: {user_id}")
        
        # Get dependencies
        keywords = dependencies.get("keywords", [])
        jump_allocations = dependencies.get("jump_allocations", [])
        
        if not keywords or not jump_allocations:
            logger.warning("Missing keywords or jump allocations")
            return {
                "spread_results": [],
                "collected_nodes": [],
                "total_required": 0,
                "total_collected": 0,
                "collection_rate": 0.0,
                "stopped_early_count": 0,
                "error": "Missing dependencies"
            }
        
        if len(keywords) != len(jump_allocations):
            logger.error(f"Mismatch: {len(keywords)} keywords vs {len(jump_allocations)} jumps")
            return {
                "spread_results": [],
                "collected_nodes": [],
                "total_required": 0,
                "total_collected": 0,
                "collection_rate": 0.0,
                "stopped_early_count": 0,
                "error": "Keywords and jump allocations mismatch"
            }
        
        logger.info(f"Processing {len(keywords)} keywords")
        
        try:
            # Initialize QdrantModel for this user if available
            if QDRANT_AVAILABLE:
                try:
                    qdrant_client = QdrantLocalClient(host="qdrant", port=6333)  # Use Docker service name
                    self.qdrant_model = QdrantModel(
                        client=qdrant_client,
                        user_id=user_id,
                        openai_api_key=os.getenv('OPENAI_API_KEY')
                    )
                except Exception as e:
                    logger.warning(f"Failed to initialize Qdrant: {e}")
                    self.qdrant_model = None
            
            # Process each keyword
            spread_results = []
            all_collected_nodes = []
            
            for i, (keyword_obj, required_jumps) in enumerate(zip(keywords, jump_allocations)):
                logger.info(f"\n--- Keyword {i+1}/{len(keywords)} ---")
                logger.info(f"Keyword: {keyword_obj.get('keyword', 'Unknown')}")
                logger.info(f"Entity: {keyword_obj.get('entity_label', 'None')}")
                logger.info(f"Required jumps: {required_jumps}")
                
                # Spread for this keyword
                result = await self._spread_for_keyword(
                    keyword_obj=keyword_obj,
                    required_jumps=required_jumps,
                    user_id=user_id
                )
                
                spread_results.append(result)
                all_collected_nodes.extend(result.collected_nodes)
                
                # Log result
                logger.info(f"Collected {result.actual_jumps}/{result.required_jumps} nodes")
                if result.stopped_early:
                    logger.warning(f"⚠️ Spreading stopped early")
            
            # Remove duplicate nodes
            unique_nodes = self._deduplicate_nodes(all_collected_nodes)
            
            # Calculate statistics
            total_required = sum(jump_allocations)
            total_collected = sum(r.actual_jumps for r in spread_results)
            collection_rate = total_collected / total_required if total_required > 0 else 0
            stopped_count = sum(1 for r in spread_results if r.stopped_early)
            
            # Prepare result
            result = {
                "spread_results": [self._serialize_spread_result(r) for r in spread_results],
                "collected_nodes": unique_nodes,
                "total_required": total_required,
                "total_collected": total_collected,
                "collection_rate": collection_rate,
                "stopped_early_count": stopped_count,
                "unique_node_count": len(unique_nodes),
                "keyword_count": len(keywords)
            }
            
            logger.info("\n" + "=" * 80)
            logger.info("STEP 4 SUMMARY")
            logger.info("=" * 80)
            logger.info(f"Total nodes required: {total_required}")
            logger.info(f"Total nodes collected: {total_collected}")
            logger.info(f"Unique nodes: {len(unique_nodes)}")
            logger.info(f"Collection rate: {collection_rate*100:.1f}%")
            if stopped_count > 0:
                logger.warning(f"⚠️ {stopped_count} keywords stopped early")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in node collection: {e}")
            
            return {
                "spread_results": [],
                "collected_nodes": [],
                "total_required": sum(jump_allocations),
                "total_collected": 0,
                "collection_rate": 0.0,
                "stopped_early_count": 0,
                "error": str(e)
            }
    
    async def _spread_for_keyword(
        self, 
        keyword_obj: Dict[str, Any], 
        required_jumps: int,
        user_id: str
    ) -> SpreadResult:
        """
        Collect nodes for a single keyword with spreading if needed
        """
        keyword = keyword_obj.get("keyword", "")
        entity_label = keyword_obj.get("entity_label", "")
        entity_type = keyword_obj.get("entity_type", "")
        
        spread_path = [entity_label if entity_label else keyword]
        
        # ========== Direct search ==========
        logger.info(f"🔍 Direct search for: {entity_label or keyword}")
        direct_nodes = await self._search_nodes_with_entity(
            entity_label=entity_label,
            entity_type=entity_type,
            user_id=user_id
        )
        
        logger.info(f"Found {len(direct_nodes)} direct nodes")
        
        # ========== Case 1: Enough nodes ==========
        if len(direct_nodes) >= required_jumps:
            logger.info(f"✅ Enough nodes, performing rerank")
            selected_nodes = await self._rerank_and_select(
                nodes=direct_nodes,
                required_count=required_jumps
            )
            
            return SpreadResult(
                keyword=keyword,
                entity_label=entity_label,
                required_jumps=required_jumps,
                collected_nodes=selected_nodes,
                actual_jumps=len(selected_nodes),
                spread_path=spread_path,
                stopped_early=False
            )
        
        # ========== Case 2: Need spreading ==========
        logger.info(f"⚠️ Not enough nodes ({len(direct_nodes)}/{required_jumps}), spreading")
        
        # Keep track of direct nodes separately (they should not be reranked)
        primary_nodes = direct_nodes.copy()
        collected_nodes = direct_nodes.copy()
        visited_entities = {entity_label if entity_label else keyword}
        current_hop = 1
        max_hops = required_jumps  # Max hops = required jumps
        
        while len(collected_nodes) < required_jumps and current_hop <= max_hops:
            logger.info(f"\n🔄 Spreading hop {current_hop}")
            
            # Extract related entities
            related_entities = self._extract_entities_from_nodes(collected_nodes)
            new_entities = [e for e in related_entities if e not in visited_entities]
            
            # ========== Stopping mechanism ==========
            if not new_entities:
                logger.warning(f"❌ STOP: No new entities to spread")
                return SpreadResult(
                    keyword=keyword,
                    entity_label=entity_label,
                    required_jumps=required_jumps,
                    collected_nodes=collected_nodes,
                    actual_jumps=len(collected_nodes),
                    spread_path=spread_path,
                    stopped_early=True
                )
            
            logger.info(f"Found {len(new_entities)} new entities")
            
            # ========== Overhop mechanism ==========
            # Check if these entities are co-occurring (from same node)
            # If yes, allow overhop when each has only 1 additional node
            co_occurring = len(collected_nodes) > 0  # We have source nodes
            entity_families = {}  # entity -> list of nodes
            
            # First pass: collect all family nodes for each entity
            for entity in new_entities:
                family_nodes = await self._search_nodes_with_entity(
                    entity_label=entity,
                    entity_type=None,
                    user_id=user_id
                )
                
                # Filter out nodes already in collected_nodes
                new_nodes = [n for n in family_nodes if not self._node_in_list(n, collected_nodes)]
                entity_families[entity] = new_nodes
                
                if new_nodes:
                    logger.info(f"  Entity '{entity}': found {len(new_nodes)} new nodes")
            
            # Second pass: decide how to handle each entity
            for entity, family_nodes in entity_families.items():
                if not family_nodes:
                    visited_entities.add(entity)
                    continue
                    
                # ========== Overhop: Single node case ==========
                if len(family_nodes) == 1:
                    # If entity has only 1 additional node, always add it (overhop allowed)
                    logger.info(f"  ✅ Adding single node from {entity} (overhop allowed)")
                    collected_nodes.extend(family_nodes)
                    spread_path.append(entity)
                    
                # ========== Multiple nodes: Need rerank ==========
                elif len(family_nodes) > 1:
                    # Entity has multiple nodes, need to select
                    if len(collected_nodes) < required_jumps:
                        # Still need more nodes, select the best one
                        logger.info(f"  🎯 Entity '{entity}' has {len(family_nodes)} nodes, selecting best one")
                        selected = await self._rerank_and_select(
                            nodes=family_nodes,
                            required_count=1
                        )
                        collected_nodes.extend(selected)
                        spread_path.append(entity)
                    else:
                        # Already have enough, but due to overhop we might still add
                        if co_occurring:
                            # If co-occurring with other entities, still select one
                            logger.info(f"  🎯 Entity '{entity}' has {len(family_nodes)} nodes (overhop), selecting best one")
                            selected = await self._rerank_and_select(
                                nodes=family_nodes,
                                required_count=1
                            )
                            collected_nodes.extend(selected)
                            spread_path.append(entity)
                        else:
                            logger.info(f"  ⏭️ Skipping {entity} (enough nodes collected)")
                
                visited_entities.add(entity)
            
            current_hop += 1
        
        # ========== Final handling ==========
        # With overhop mechanism, we may intentionally exceed required_jumps
        # Only apply final rerank if we significantly exceed the limit
        overhop_tolerance = 2  # Allow up to 2 extra nodes from overhop
        
        if len(collected_nodes) > required_jumps + overhop_tolerance:
            # Too many nodes even with overhop tolerance, need to trim
            logger.info(f"⚠️ Collected {len(collected_nodes)} nodes, exceeds overhop tolerance ({required_jumps} + {overhop_tolerance})")
            
            # Separate primary nodes (direct) from spread nodes
            spread_nodes = [n for n in collected_nodes if not self._node_in_list(n, primary_nodes)]
            
            # Calculate how many spread nodes we can keep
            max_spread = required_jumps + overhop_tolerance - len(primary_nodes)
            
            if len(spread_nodes) > max_spread:
                logger.info(f"🎯 Reranking {len(spread_nodes)} spread nodes to select {max_spread} (keeping {len(primary_nodes)} primary nodes)")
                # Rerank only the spread nodes
                selected_spread_nodes = await self._rerank_and_select(
                    nodes=spread_nodes,
                    required_count=max_spread
                )
                # Combine primary nodes with selected spread nodes
                selected_nodes = primary_nodes + selected_spread_nodes
            else:
                # Keep all nodes
                selected_nodes = collected_nodes
        else:
            # Within overhop tolerance, keep all
            if len(collected_nodes) > required_jumps:
                logger.info(f"✅ Overhop: returning {len(collected_nodes)} nodes (required: {required_jumps})")
            selected_nodes = collected_nodes
        
        return SpreadResult(
            keyword=keyword,
            entity_label=entity_label,
            required_jumps=required_jumps,
            collected_nodes=selected_nodes,
            actual_jumps=len(selected_nodes),
            spread_path=spread_path,
            stopped_early=(len(selected_nodes) < required_jumps)
        )
    
    async def _search_nodes_with_entity(
        self, 
        entity_label: str, 
        entity_type: Optional[str],
        user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Search for nodes containing the specified entity
        Optimized to use OR condition search and exclude topic/schema
        """
        if not entity_label or not self.qdrant_model:
            return []
        
        try:
            # Define entity fields to search (excluding topic and schema)
            entity_fields = ["Person", "Tool", "Concept", "Emotion"]
            
            # If a specific entity type is provided, search only in that field
            if entity_type and entity_type in entity_fields:
                search_fields = [entity_type]
            else:
                # Search in all entity fields
                search_fields = entity_fields
            
            # Use the new optimized search method with OR conditions
            results = await asyncio.to_thread(
                self.qdrant_model.search_entity_in_fields,
                entity_value=entity_label,
                fields=search_fields,
                limit=20
            )
            
            # Extract payloads from results
            node_results = []
            for result in results:
                if isinstance(result, dict):
                    payload = result.get("payload", result)
                    # Double check it's a node (should already be filtered by search_entity_in_fields)
                    if payload.get("record_type") == "node":
                        node_results.append(payload)
            
            logger.info(f"Found {len(node_results)} nodes for entity '{entity_label}' in fields {search_fields}")
            return node_results
            
        except Exception as e:
            logger.error(f"Error searching nodes for entity '{entity_label}': {e}")
            return []
    
    def _extract_entities_from_nodes(self, nodes: List[Dict[str, Any]]) -> List[str]:
        """
        Extract all entities from nodes
        Only extracts from entity fields (Person, Tool, Concept, Emotion)
        Does not extract topic/schema as they are different hierarchy levels
        """
        entities = set()
        
        for node in nodes:
            # Extract only from entity fields
            for field in ["Person", "Tool", "Concept", "Emotion"]:
                if field in node and node[field]:
                    if isinstance(node[field], list):
                        entities.update(node[field])
                    else:
                        entities.add(node[field])
        
        return list(entities)
    
    async def _rerank_and_select(
        self, 
        nodes: List[Dict[str, Any]], 
        required_count: int
    ) -> List[Dict[str, Any]]:
        """
        Rerank nodes by similarity to centroid
        """
        if len(nodes) <= required_count:
            return nodes
        
        try:
            # Get embeddings
            embeddings = []
            valid_nodes = []
            
            for node in nodes:
                if "embedding" in node and node["embedding"]:
                    embeddings.append(np.array(node["embedding"]))
                    valid_nodes.append(node)
            
            if not embeddings:
                return nodes[:required_count]
            
            # Calculate centroid
            centroid = np.mean(embeddings, axis=0)
            
            # Calculate similarities
            similarities = []
            for emb in embeddings:
                sim = np.dot(centroid, emb) / (np.linalg.norm(centroid) * np.linalg.norm(emb))
                similarities.append(sim)
            
            # Sort and select
            ranked_indices = np.argsort(similarities)[::-1]
            selected_nodes = [valid_nodes[i] for i in ranked_indices[:required_count]]
            
            return selected_nodes
            
        except Exception as e:
            logger.error(f"Error in reranking: {e}")
            return nodes[:required_count]
    
    def _node_in_list(self, node: Dict[str, Any], node_list: List[Dict[str, Any]]) -> bool:
        """Check if node is already in list"""
        node_uuid = node.get("original_uuid", "")
        if not node_uuid:
            return False
        
        for existing_node in node_list:
            if existing_node.get("original_uuid", "") == node_uuid:
                return True
        return False
    
    def _deduplicate_nodes(self, nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate nodes by UUID"""
        seen_uuids = set()
        unique_nodes = []
        
        for node in nodes:
            uuid = node.get("original_uuid", "")
            if uuid and uuid not in seen_uuids:
                seen_uuids.add(uuid)
                unique_nodes.append(node)
        
        return unique_nodes
    
    def _serialize_spread_result(self, result: SpreadResult) -> Dict[str, Any]:
        """Serialize SpreadResult for storage"""
        return {
            "keyword": result.keyword,
            "entity_label": result.entity_label,
            "required_jumps": result.required_jumps,
            "actual_jumps": result.actual_jumps,
            "spread_path": result.spread_path,
            "stopped_early": result.stopped_early,
            "nodes": [
                {
                    "uuid": n.get("original_uuid", ""),
                    "label": n.get("label", ""),
                    "schema": n.get("schema", ""),
                    "topic": n.get("topic", ""),
                    "node_type": n.get("node_type", "")
                }
                for n in result.collected_nodes
            ]
        }


async def test_step4():
    """Test Step 4 independently"""
    
    step4 = Step4SpreadCollection()
    
    # Mock dependencies from step 3
    mock_keywords = [
        {
            "keyword": "AI Agent",
            "entity_label": "Claude",
            "entity_type": "Tool",
            "unified": True,
            "score": 7
        },
        {
            "keyword": "困难",
            "entity_label": "艰难",
            "entity_type": "Emotion",
            "unified": True,
            "score": 5
        },
        {
            "keyword": "Makoto",
            "entity_label": "Makoto项目",
            "entity_type": "Concept",
            "unified": True,
            "score": 6
        }
    ]
    
    mock_jump_allocations = [3, 2, 2]
    
    # Execute with dependencies
    result = await step4.execute(
        user_id="test_user",
        dependencies={
            "keywords": mock_keywords,
            "jump_allocations": mock_jump_allocations
        }
    )
    
    # Save result
    output_file = "test_data/step4_result_v2.json"
    os.makedirs("test_data", exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"✅ Step 4 result saved to {output_file}")
    
    # Print summary
    print("\n" + "=" * 60)
    print("STEP 4 RESULT SUMMARY")
    print("=" * 60)
    print(f"Total required: {result['total_required']} nodes")
    print(f"Total collected: {result['total_collected']} nodes")
    print(f"Unique nodes: {result.get('unique_node_count', 0)}")
    print(f"Collection rate: {result['collection_rate']*100:.1f}%")
    
    if result.get('spread_results'):
        print("\nSpread Results:")
        for sr in result['spread_results']:
            print(f"  {sr['keyword']}: {sr['actual_jumps']}/{sr['required_jumps']} nodes")
            print(f"    Path: {' -> '.join(sr['spread_path'])}")
            if sr['stopped_early']:
                print(f"    ⚠️ Stopped early")


if __name__ == "__main__":
    asyncio.run(test_step4())