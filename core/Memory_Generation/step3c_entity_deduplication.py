"""
Step 3C: Entity Deduplication Node
This step handles entity deduplication against existing entities in Qdrant.
Runs in parallel with step3a (fact filter) and step3b (time filter).

Key Features:
- Entity deduplication against existing entities in Qdrant
- Prepares entity payload structure for later perception generation
- Returns entity remapping for node updates
- No LLM calls - only similarity search
"""

import os
import sys
from typing import List, Dict, Any, Tuple
from datetime import datetime
import uuid

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from database.qdrant_model import QdrantModel


class EntityDeduplicationNode:
    """
    Node responsible for entity deduplication only.
    Perception generation happens in Step 4B.
    Follows read-only state access principle - returns own dict without modifying state.
    """

    def __init__(self):
        """Initialize the entity deduplication node"""
        self.similarity_threshold = 0.85  # For entity deduplication

    def initialize_qdrant(self, user_id: str) -> QdrantModel:
        """
        Initialize Qdrant model for the user

        Args:
            user_id: User ID for collection

        Returns:
            QdrantModel instance
        """
        try:
            from database.qdrant_client import QdrantLocalClient

            # Initialize Qdrant client with proper host for Docker
            qdrant_client = QdrantLocalClient(host="qdrant", port=6334)

            # Initialize QdrantModel with client
            qdrant_model = QdrantModel(client=qdrant_client, user_id=user_id)
            print(f"[Step 3C] Initialized Qdrant model for user {user_id}")
            return qdrant_model
        except Exception as e:
            print(f"[Step 3C Error] Failed to initialize Qdrant: {e}")
            raise

    def deduplicate_entities(self,
                           entities_by_type: Dict[str, List[str]],
                           new_entities: Dict[str, List[str]],
                           qdrant_model: QdrantModel) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str]]:
        """
        Check for duplicate entities and prepare payload structure

        Args:
            entities_by_type: Entities grouped by type from step2
            new_entities: Entity to node ID mapping from step2
            qdrant_model: Initialized Qdrant model

        Returns:
            Tuple of (entity_payloads, entity_remapping)
        """
        print(f"\n[Step 3C] Starting entity deduplication")

        entity_payloads = {}
        entity_remapping = {}

        # Process each entity type
        for entity_type, entity_list in entities_by_type.items():
            print(f"[Step 3C] Processing {len(entity_list)} {entity_type} entities")

            for entity_name in entity_list:
                if entity_name in entity_payloads:
                    continue  # Already processed

                try:
                    # Generate embedding for the entity
                    entity_embedding = qdrant_model._get_embedding(entity_name)

                    # Search for similar existing entities
                    search_results = qdrant_model.similarity_search_node(
                        embedding=entity_embedding,
                        threshold=self.similarity_threshold,
                        limit=5
                    )

                    # Filter for entity records only
                    entity_results = []
                    for r in search_results:
                        payload = r.get('payload', {})
                        if payload.get('record_type') == 'entity':
                            entity_results.append(r)

                    if entity_results and entity_results[0]['similarity'] > self.similarity_threshold:
                        # Found similar existing entity
                        best_match = entity_results[0]
                        existing_id = best_match['id']
                        existing_payload = best_match['payload']
                        existing_label = existing_payload.get('label', '')

                        print(f"[Step 3C] Found existing entity: '{entity_name}' → '{existing_label}' (similarity: {best_match['similarity']:.3f})")

                        # Store existing entity data for update
                        entity_payloads[entity_name] = {
                            "id": existing_id,
                            "action": "update",
                            "payload": existing_payload,
                            "remapped_to": existing_label if entity_name != existing_label else None,
                            "existing": True  # Mark as existing for Step 4B
                        }

                        # Track remapping if labels differ
                        if entity_name != existing_label:
                            entity_remapping[entity_name] = existing_label
                    else:
                        # New entity - create fresh payload
                        entity_id = str(uuid.uuid4())

                        # Get timestamp from first node that mentions this entity
                        node_ids = new_entities.get(entity_name, [])
                        timestamp = datetime.now().isoformat()

                        entity_payloads[entity_name] = {
                            "id": entity_id,
                            "action": "create",
                            "payload": {
                                "record_type": "entity",
                                "label": entity_name,
                                "entity_type": entity_type,
                                "perception": [],  # Will be filled in Step 4B
                                "frequency": len(node_ids),
                                "first_mention": timestamp,
                                "last_mention": timestamp,
                                "created_at": datetime.now().isoformat(),
                                "updated_at": datetime.now().isoformat()
                            },
                            "remapped_to": None,
                            "existing": False  # Mark as new for Step 4B
                        }

                except Exception as e:
                    print(f"[Step 3C Warning] Error processing entity '{entity_name}': {e}")
                    # Create as new entity on error
                    entity_payloads[entity_name] = {
                        "id": str(uuid.uuid4()),
                        "action": "create",
                        "payload": {
                            "record_type": "entity",
                            "label": entity_name,
                            "entity_type": entity_type,
                            "perception": [],  # Will be filled in Step 4B
                            "frequency": len(new_entities.get(entity_name, [])),
                            "first_mention": datetime.now().isoformat(),
                            "last_mention": datetime.now().isoformat(),
                            "created_at": datetime.now().isoformat(),
                            "updated_at": datetime.now().isoformat()
                        },
                        "remapped_to": None,
                        "existing": False
                    }

        print(f"[Step 3C] Completed. Found {len([e for e in entity_payloads.values() if e['action'] == 'update'])} existing, {len([e for e in entity_payloads.values() if e['action'] == 'create'])} new entities")
        return entity_payloads, entity_remapping

    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the entity deduplication step

        Args:
            state: Current state dictionary (read-only)

        Returns:
            Dict with entity payloads (without perceptions) and remapping information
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
            entities_by_type = step2_data.get('entities_by_type', {})
            new_entities = step2_data.get('new_entities', {})

            if not entities_by_type:
                print("[Step 3C] No entities to process")
                return self._create_empty_result()

            total_entities = sum(len(entities) for entities in entities_by_type.values())
            print(f"[Step 3C] Starting entity deduplication:")
            print(f"  - Total entities: {total_entities}")
            print(f"  - Entity types: {list(entities_by_type.keys())}")

            # Initialize Qdrant and deduplicate entities
            qdrant_model = self.initialize_qdrant(user_id)
            entity_payloads, entity_remapping = self.deduplicate_entities(
                entities_by_type, new_entities, qdrant_model
            )

            # Calculate statistics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            new_entities_count = len([e for e in entity_payloads.values() if e['action'] == 'create'])
            existing_entities_count = len([e for e in entity_payloads.values() if e['action'] == 'update'])

            statistics = {
                "total_entities_checked": len(entity_payloads),
                "new_entities": new_entities_count,
                "existing_entities": existing_entities_count,
                "entities_remapped": len(entity_remapping),
                "duration": duration
            }

            print(f"\n[Step 3C] Entity deduplication completed in {duration:.2f} seconds")
            print(f"  - New entities: {new_entities_count}")
            print(f"  - Existing entities: {existing_entities_count}")
            print(f"  - Entities remapped: {len(entity_remapping)}")

            # Return results (cannot modify state directly)
            return {
                "entity_payloads": entity_payloads,  # Without perceptions yet
                "entity_remapping": entity_remapping,
                "statistics": statistics
            }

        except Exception as e:
            # Record error
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            print(f"[Step 3C Error] {str(e)}")

            return {
                "entity_payloads": {},
                "entity_remapping": {},
                "statistics": {
                    "total_entities_checked": 0,
                    "new_entities": 0,
                    "existing_entities": 0,
                    "entities_remapped": 0,
                    "duration": duration
                },
                "error": str(e)
            }

    def _create_empty_result(self) -> Dict[str, Any]:
        """Create empty result when there's nothing to process"""
        return {
            "entity_payloads": {},
            "entity_remapping": {},
            "statistics": {
                "total_entities_checked": 0,
                "new_entities": 0,
                "existing_entities": 0,
                "entities_remapped": 0,
                "duration": 0
            }
        }


def create_entity_deduplication_node() -> EntityDeduplicationNode:
    """
    Factory function to create an entity deduplication node

    Returns:
        EntityDeduplicationNode: Configured entity deduplication node
    """
    return EntityDeduplicationNode()