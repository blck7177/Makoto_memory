"""
Entity Search Engine Module
===========================
Entity search with spread algorithm for memory node collection.
Uses Qdrant for vector search and implements intelligent spreading.
"""

import os
import sys
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import numpy as np

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from database.qdrant_client import QdrantLocalClient
from database.qdrant_model import QdrantModel
from core.embedding_engine import embedding_engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EntitySearchEngine:
    """
    Entity search engine with spread algorithm for node collection.
    """
    
    def __init__(self, user_id: str, api_key: Optional[str] = None):
        """
        Initialize the EntitySearchEngine.
        
        Args:
            user_id: User ID for Qdrant collection
            api_key: Optional API key for embeddings
        """
        self.user_id = user_id
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        
        # Initialize Qdrant model
        try:
            qdrant_client = QdrantLocalClient(
                host=os.getenv("QDRANT_HOST", "qdrant"),
                port=int(os.getenv("QDRANT_HTTP_PORT", "6333"))
            )
            self.qdrant_model = QdrantModel(
                client=qdrant_client,
                user_id=user_id,
                openai_api_key=self.api_key
            )
            logger.info(f"Initialized EntitySearchEngine for user {user_id}")
        except Exception as e:
            logger.error(f"Failed to initialize Qdrant: {e}")
            raise
    
    def search_and_collect(
        self,
        keywords: List[str],
        min_nodes: int = 5,
        max_nodes: int = 20,
        entity_threshold: float = 0.6
    ) -> Dict[str, Any]:
        """
        Search for entities and collect nodes through spreading.
        
        Args:
            keywords: Search keywords (max 2)
            min_nodes: Minimum nodes to collect
            max_nodes: Maximum nodes to collect
            entity_threshold: Similarity threshold for entity matching
            
        Returns:
            Dict containing matched entities and collected nodes
        """
        import time
        overall_start = time.time()
        
        logger.info(f"Starting entity search: keywords={keywords}, min={min_nodes}, max={max_nodes}")
        
        matched_entities = []
        all_collected_nodes = []
        
        # Process each keyword
        for keyword in keywords[:2]:  # Limit to 2 keywords
            keyword_start = time.time()
            logger.info(f"\n--- Processing keyword: {keyword} ---")
            
            # Step 1: Search for entities with the keyword
            entity_search_start = time.time()
            entities = self._search_entities(keyword, entity_threshold)
            entity_search_time = time.time() - entity_search_start
            logger.info(f"⏱️ Entity search took {entity_search_time:.2f}s, found {len(entities)} entities")
            
            if not entities:
                logger.warning(f"No entities found for keyword: {keyword}")
                continue
            
            # Step 2: Select highest similarity entity
            best_entity = max(entities, key=lambda x: x['similarity'])
            logger.info(f"Best entity for '{keyword}': {best_entity['label']} (similarity: {best_entity['similarity']:.3f})")
            
            matched_entities.append({
                "keyword": keyword,
                "entity": best_entity['label'],
                "similarity": best_entity['similarity'],
                "type": best_entity.get('entity_type', 'unknown'),
                "perception": best_entity.get('perception', '')
            })
            
            # Step 3: Collect nodes through spreading
            spread_start = time.time()
            nodes = self._spread_from_entity(
                entity_label=best_entity['label'],
                entity_type=best_entity.get('entity_type'),
                target_count=min_nodes,
                max_count=max_nodes
            )
            spread_time = time.time() - spread_start
            logger.info(f"⏱️ Spreading took {spread_time:.2f}s")
            
            all_collected_nodes.extend(nodes)
            
            keyword_total_time = time.time() - keyword_start
            logger.info(f"Collected {len(nodes)} nodes from entity: {best_entity['label']}")
            logger.info(f"⏱️ Total time for keyword '{keyword}': {keyword_total_time:.2f}s")
        
        # Remove duplicate nodes
        dedup_start = time.time()
        unique_nodes = self._deduplicate_nodes(all_collected_nodes)
        dedup_time = time.time() - dedup_start
        logger.info(f"⏱️ Deduplication took {dedup_time:.2f}s, reduced from {len(all_collected_nodes)} to {len(unique_nodes)} nodes")
        
        # Ensure we have at least min_nodes
        if len(unique_nodes) < min_nodes:
            logger.info(f"Need more nodes: have {len(unique_nodes)}, need {min_nodes}")
            secondary_start = time.time()
            # Try to spread from secondary entities
            for entity_info in matched_entities:
                if len(unique_nodes) >= min_nodes:
                    break
                additional_nodes = self._secondary_spread(
                    entity_label=entity_info['entity'],
                    existing_nodes=unique_nodes,
                    target_count=min_nodes - len(unique_nodes)
                )
                unique_nodes.extend(additional_nodes)
                unique_nodes = self._deduplicate_nodes(unique_nodes)
            secondary_time = time.time() - secondary_start
            logger.info(f"⏱️ Secondary spreading took {secondary_time:.2f}s")
        
        # Limit to max_nodes
        if len(unique_nodes) > max_nodes:
            logger.info(f"Trimming nodes from {len(unique_nodes)} to {max_nodes}")
            unique_nodes = unique_nodes[:max_nodes]
        
        overall_time = time.time() - overall_start
        logger.info(f"\n📊 FINAL RESULT: {len(unique_nodes)} nodes collected")
        logger.info(f"⏱️ TOTAL TIME: {overall_time:.2f}s")
        
        return {
            "matched_entities": matched_entities,
            "nodes": unique_nodes,
            "total_nodes": len(unique_nodes)
        }
    
    def _search_entities(self, keyword: str, threshold: float) -> List[Dict[str, Any]]:
        """
        Search for entities matching the keyword using vector similarity.
        
        Args:
            keyword: Search keyword
            threshold: Similarity threshold
            
        Returns:
            List of matching entities with similarity scores
        """
        import time
        try:
            # Generate embedding for the keyword
            embed_start = time.time()
            embedding = embedding_engine(keyword)
            embed_time = time.time() - embed_start
            logger.info(f"  ⏱️ Embedding generation: {embed_time:.3f}s")
            if not embedding:
                logger.error(f"Failed to generate embedding for keyword: {keyword}")
                return []
            
            # Search in Qdrant
            qdrant_start = time.time()
            search_results = self.qdrant_model.similarity_search_node(
                embedding=embedding,
                threshold=threshold,
                limit=10  # Get top 10 entities
            )
            qdrant_time = time.time() - qdrant_start
            logger.info(f"  ⏱️ Qdrant search: {qdrant_time:.3f}s, found {len(search_results)} results")
            
            # Filter for entity records only
            entities = []
            for result in search_results:
                payload = result.get('payload', {})
                if payload.get('record_type') == 'entity':
                    entities.append({
                        'label': payload.get('label', ''),
                        'entity_type': payload.get('entity_type', ''),
                        'perception': payload.get('perception', ''),
                        'similarity': result.get('score', 0.0)
                    })
            
            # If no entities found, return empty list
            # NOTE: Disabled node entity search to avoid false positives from substring matching
            if not entities:
                logger.info(f"No entity records found for keyword '{keyword}', returning empty list")
                # Commented out to prevent returning unrelated nodes due to loose substring matching
                # node_search_start = time.time()
                # entities = self._search_entities_in_nodes(keyword, threshold)
                # node_search_time = time.time() - node_search_start
                # logger.info(f"  ⏱️ Node entity field search: {node_search_time:.3f}s")
            
            logger.info(f"Found {len(entities)} entities for keyword '{keyword}'")
            return entities
            
        except Exception as e:
            logger.error(f"Error searching entities: {e}")
            return []
    
    def _search_entities_in_nodes(self, keyword: str, threshold: float) -> List[Dict[str, Any]]:
        """
        Search for entities within node records (Person, Tool, Concept, Emotion fields).
        
        Args:
            keyword: Search keyword
            threshold: Similarity threshold
            
        Returns:
            List of unique entities found in nodes
        """
        import time
        try:
            # Search for nodes containing the keyword
            embed_start = time.time()
            embedding = embedding_engine(keyword)
            embed_time = time.time() - embed_start
            logger.info(f"    ⏱️ Embedding for node search: {embed_time:.3f}s")
            if not embedding:
                return []
            
            qdrant_start = time.time()
            search_results = self.qdrant_model.similarity_search_node(
                embedding=embedding,
                threshold=threshold,
                limit=20
            )
            qdrant_time = time.time() - qdrant_start
            logger.info(f"    ⏱️ Qdrant node search: {qdrant_time:.3f}s, found {len(search_results)} nodes")
            
            # Extract entities from nodes
            entity_map = {}  # entity -> (type, max_similarity)
            
            for result in search_results:
                payload = result.get('payload', {})
                if payload.get('record_type') != 'node':
                    continue
                
                score = result.get('score', 0.0)
                
                # Check entity fields
                for field in ['Person', 'Tool', 'Concept', 'Emotion']:
                    entities_in_field = payload.get(field, [])
                    if isinstance(entities_in_field, list):
                        for entity in entities_in_field:
                            if entity and keyword.lower() in entity.lower():
                                # Update if new or higher similarity
                                if entity not in entity_map or entity_map[entity][1] < score:
                                    entity_map[entity] = (field, score)
            
            # Convert to list format
            entities = [
                {
                    'label': entity,
                    'entity_type': entity_type,
                    'similarity': similarity
                }
                for entity, (entity_type, similarity) in entity_map.items()
            ]
            
            # Sort by similarity
            entities.sort(key=lambda x: x['similarity'], reverse=True)
            
            return entities[:5]  # Return top 5
            
        except Exception as e:
            logger.error(f"Error searching entities in nodes: {e}")
            return []
    
    def _spread_from_entity(
        self,
        entity_label: str,
        entity_type: Optional[str],
        target_count: int,
        max_count: int
    ) -> List[Dict[str, Any]]:
        """
        Collect nodes by spreading from an entity.
        
        Args:
            entity_label: Entity to spread from
            entity_type: Type of entity
            target_count: Target number of nodes to collect
            max_count: Maximum nodes to collect
            
        Returns:
            List of collected nodes
        """
        import time
        logger.info(f"Spreading from entity: {entity_label} (type: {entity_type})")
        
        collected_nodes = []
        visited_entities = {entity_label}
        
        # Step 1: Direct search for nodes with this entity
        direct_start = time.time()
        direct_nodes = self._search_nodes_with_entity(entity_label, entity_type)
        collected_nodes.extend(direct_nodes)
        direct_time = time.time() - direct_start
        logger.info(f"  ⏱️ Direct node search: {direct_time:.3f}s, found {len(direct_nodes)} nodes")
        
        # If we have enough nodes, return
        if len(collected_nodes) >= target_count:
            return collected_nodes[:max_count]
        
        # Step 2: Spread to related entities
        current_hop = 1
        max_hops = 3  # Maximum spreading depth
        
        while len(collected_nodes) < target_count and current_hop <= max_hops:
            hop_start = time.time()
            logger.info(f"Spreading hop {current_hop}")
            
            # Extract entities from current nodes
            extract_start = time.time()
            related_entities = self._extract_entities_from_nodes(collected_nodes)
            new_entities = [e for e in related_entities if e not in visited_entities]
            extract_time = time.time() - extract_start
            logger.info(f"  ⏱️ Entity extraction: {extract_time:.3f}s, found {len(new_entities)} new entities")
            
            if not new_entities:
                logger.info("No new entities to explore")
                break
            
            logger.info(f"Found {len(new_entities)} new entities")
            
            # Search nodes for each new entity
            entity_batch_start = time.time()
            for entity in new_entities[:5]:  # Limit to 5 entities per hop
                if len(collected_nodes) >= max_count:
                    break
                    
                entity_nodes = self._search_nodes_with_entity(entity, None)
                
                # Add new nodes (avoid duplicates)
                for node in entity_nodes:
                    if not self._node_in_list(node, collected_nodes):
                        collected_nodes.append(node)
                        if len(collected_nodes) >= max_count:
                            break
                
                visited_entities.add(entity)
            
            entity_batch_time = time.time() - entity_batch_start
            hop_time = time.time() - hop_start
            logger.info(f"  ⏱️ Entity batch search: {entity_batch_time:.3f}s")
            logger.info(f"  ⏱️ Total hop {current_hop} time: {hop_time:.3f}s")
            
            current_hop += 1
        
        logger.info(f"Collected total {len(collected_nodes)} nodes after spreading")
        return collected_nodes[:max_count]
    
    def _search_nodes_with_entity(
        self,
        entity_label: str,
        entity_type: Optional[str]
    ) -> List[Dict[str, Any]]:
        """
        Search for nodes containing the specified entity.
        
        Args:
            entity_label: Entity to search for
            entity_type: Optional entity type filter
            
        Returns:
            List of nodes containing the entity
        """
        if not entity_label:
            return []
        
        try:
            # Define entity fields to search
            if entity_type:
                fields = [entity_type]
            else:
                fields = ["Person", "Tool", "Concept", "Emotion"]
            
            # Use QdrantModel's search_entity_in_fields method
            import time
            search_start = time.time()
            results = self.qdrant_model.search_entity_in_fields(
                entity_value=entity_label,
                fields=fields,
                limit=20
            )
            search_time = time.time() - search_start
            # Only log if search is slow
            if search_time > 0.5:
                logger.info(f"    ⏱️ Slow Qdrant entity_in_fields search: {search_time:.3f}s")
            
            # Filter for nodes only
            nodes = []
            for result in results:
                if isinstance(result, dict):
                    payload = result.get("payload", result)
                    if payload.get("record_type") == "node":
                        nodes.append(payload)
            
            # Don't log for every call since it's called frequently
            if len(nodes) > 0:
                logger.debug(f"Found {len(nodes)} nodes for entity '{entity_label}'")
            return nodes
            
        except Exception as e:
            logger.error(f"Error searching nodes with entity: {e}")
            return []
    
    def _secondary_spread(
        self,
        entity_label: str,
        existing_nodes: List[Dict[str, Any]],
        target_count: int
    ) -> List[Dict[str, Any]]:
        """
        Secondary spreading when primary spread doesn't yield enough nodes.
        
        Args:
            entity_label: Entity to spread from
            existing_nodes: Already collected nodes
            target_count: Number of additional nodes needed
            
        Returns:
            Additional nodes collected
        """
        logger.info(f"Secondary spread from {entity_label}, need {target_count} more nodes")
        
        # Extract all entities from existing nodes
        all_entities = self._extract_entities_from_nodes(existing_nodes)
        
        additional_nodes = []
        
        for entity in all_entities[:10]:  # Check up to 10 entities
            if len(additional_nodes) >= target_count:
                break
                
            if entity == entity_label:  # Skip the original entity
                continue
            
            entity_nodes = self._search_nodes_with_entity(entity, None)
            
            for node in entity_nodes:
                if not self._node_in_list(node, existing_nodes) and \
                   not self._node_in_list(node, additional_nodes):
                    additional_nodes.append(node)
                    if len(additional_nodes) >= target_count:
                        break
        
        logger.info(f"Secondary spread collected {len(additional_nodes)} additional nodes")
        return additional_nodes
    
    def _extract_entities_from_nodes(self, nodes: List[Dict[str, Any]]) -> List[str]:
        """
        Extract all entities from a list of nodes.
        
        Args:
            nodes: List of node dictionaries
            
        Returns:
            List of unique entity labels
        """
        entities = set()
        
        for node in nodes:
            for field in ["Person", "Tool", "Concept", "Emotion"]:
                if field in node and node[field]:
                    if isinstance(node[field], list):
                        entities.update(node[field])
                    else:
                        entities.add(node[field])
        
        return list(entities)
    
    def _node_in_list(self, node: Dict[str, Any], node_list: List[Dict[str, Any]]) -> bool:
        """
        Check if a node is already in the list (by UUID or label).
        
        Args:
            node: Node to check
            node_list: List of nodes
            
        Returns:
            True if node is in list
        """
        node_uuid = node.get("original_uuid", "")
        node_label = node.get("label", "")
        
        for existing_node in node_list:
            # Check UUID match
            if node_uuid and existing_node.get("original_uuid", "") == node_uuid:
                return True
            # Check exact label match (fallback)
            if node_label and existing_node.get("label", "") == node_label:
                return True
        
        return False
    
    def _deduplicate_nodes(self, nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Remove duplicate nodes from the list.
        
        Args:
            nodes: List of nodes possibly containing duplicates
            
        Returns:
            List of unique nodes
        """
        seen_uuids = set()
        seen_labels = set()
        unique_nodes = []
        
        for node in nodes:
            uuid = node.get("original_uuid", "")
            label = node.get("label", "")
            
            # Skip if we've seen this UUID
            if uuid and uuid in seen_uuids:
                continue
            
            # Skip if we've seen this exact label (for nodes without UUID)
            if not uuid and label in seen_labels:
                continue
            
            unique_nodes.append(node)
            
            if uuid:
                seen_uuids.add(uuid)
            if label:
                seen_labels.add(label)
        
        return unique_nodes