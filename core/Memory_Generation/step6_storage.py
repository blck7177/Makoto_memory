"""
Step 6: Optimized Qdrant Storage with Batch Processing
This version uses batch operations for improved performance.

Key Optimizations:
- Batch embedding generation (respecting Alibaba's 10-item limit)
- Batch storage to Qdrant using upsert operations
- Parallel processing where possible
- Reduced database queries through batch operations
"""

import os
import sys
import uuid
import asyncio
from typing import List, Dict, Any, Tuple, Set, Optional
from datetime import datetime
import logging

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from database.qdrant_model import QdrantModel
from database.qdrant_client import QdrantLocalClient
from core.embedding_engine import embedding_engine
from qdrant_client.http.models import PointStruct

logger = logging.getLogger(__name__)


class QdrantStorageNode:
    """
    Optimized storage node with batch processing capabilities.
    Significantly reduces processing time through batch operations.
    """
    
    def __init__(self):
        """Initialize the storage node"""
        # Get batch sizes based on provider
        self.embedding_provider = os.getenv('EMBEDDING_PROVIDER', 'OPENAI').upper()
        
        # Set batch size based on provider limitations
        if self.embedding_provider == 'ALIBABA':
            self.embedding_batch_size = 10  # Alibaba limit
        else:
            self.embedding_batch_size = 100  # OpenAI can handle larger batches
        
        self.qdrant_batch_size = 100  # Qdrant batch upsert size
    
    def generate_label_id(self, label: str, record_type: str) -> str:
        """
        Generate a deterministic UUID from a label.
        
        Args:
            label: The label text to hash
            record_type: Type prefix (schema/topic/entity) for namespace separation
            
        Returns:
            str: Valid UUID v5 based on label
        """
        unique_string = f"{record_type}:{label}"
        namespace_uuid = uuid.NAMESPACE_DNS
        generated_uuid = uuid.uuid5(namespace_uuid, unique_string)
        return str(generated_uuid)
    
    def initialize_qdrant(self, user_id: str) -> Tuple[QdrantModel, Any]:
        """
        Initialize Qdrant model and get direct client for batch operations.
        
        Args:
            user_id: User ID for collection
            
        Returns:
            Tuple of (QdrantModel instance, raw client)
        """
        try:
            # Initialize Qdrant client
            qdrant_client = QdrantLocalClient(host="qdrant", port=6334)
            
            # Initialize QdrantModel
            qdrant_model = QdrantModel(client=qdrant_client, user_id=user_id)
            
            # Get raw client for batch operations
            raw_client = qdrant_model.client
            
            print(f"[Step 6 Optimized] Initialized Qdrant for user {user_id}")
            return qdrant_model, raw_client
        except Exception as e:
            logger.error(f"Failed to initialize Qdrant: {e}")
            raise
    
    def batch_generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings in batches, respecting provider limits.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        if not texts:
            return []
        
        print(f"[Step 6 Optimized] Generating {len(texts)} embeddings in batches of {self.embedding_batch_size}")
        
        all_embeddings = []
        
        # Process in batches
        for i in range(0, len(texts), self.embedding_batch_size):
            batch = texts[i:i + self.embedding_batch_size]
            
            try:
                # Use the unified embedding engine which handles provider-specific batching
                if len(batch) == 1:
                    # Single item
                    embedding = embedding_engine(batch[0])
                    batch_embeddings = [embedding]
                else:
                    # Batch processing
                    batch_embeddings = embedding_engine(batch)
                
                all_embeddings.extend(batch_embeddings)
                
                # Progress indicator
                processed = min(i + self.embedding_batch_size, len(texts))
                if processed % 50 == 0 or processed == len(texts):
                    print(f"[Step 6 Optimized] Generated {processed}/{len(texts)} embeddings")
                    
            except Exception as e:
                logger.error(f"Error generating embeddings for batch {i//self.embedding_batch_size}: {e}")
                # Fall back to individual processing for this batch
                for text in batch:
                    try:
                        embedding = embedding_engine(text)
                        all_embeddings.append(embedding)
                    except Exception as e2:
                        logger.error(f"Failed to generate embedding for text: {e2}")
                        # Use zero vector as fallback
                        all_embeddings.append([0.0] * 1536)
        
        return all_embeddings
    
    def prepare_batch_points(self, items: List[Dict[str, Any]], embeddings: List[List[float]], 
                            record_type: str) -> List[PointStruct]:
        """
        Prepare batch points for Qdrant upsert.
        
        Args:
            items: List of items to store
            embeddings: Corresponding embeddings
            record_type: Type of record (schema/topic/entity/node)
            
        Returns:
            List of PointStruct for batch upsert
        """
        points = []
        
        for item, embedding in zip(items, embeddings):
            # Generate or use existing ID
            if 'id' in item:
                point_id = item['id']
            elif 'label' in item:
                point_id = self.generate_label_id(item['label'], record_type)
            else:
                point_id = str(uuid.uuid4())
            
            # Create payload
            payload = {
                'record_type': record_type,
                'created_at': datetime.now().isoformat(),
                **item
            }
            
            # Create point
            point = PointStruct(
                id=point_id,
                vector=embedding,
                payload=payload
            )
            points.append(point)
        
        return points
    
    async def batch_store_schemas(self, schemas: Set[str], raw_client, collection_name: str) -> Dict[str, str]:
        """
        Batch store schemas in Qdrant.
        
        Args:
            schemas: Set of unique schema names
            raw_client: Raw Qdrant client
            collection_name: Collection name
            
        Returns:
            Dict mapping schema name to stored ID
        """
        if not schemas:
            return {}
        
        print(f"\n[Step 6 Optimized] Batch storing {len(schemas)} schemas")
        schema_list = list(schemas)
        
        # Prepare schema data
        schema_items = []
        for schema in schema_list:
            schema_items.append({
                'label': schema,
                'description': f"Schema category: {schema}",
                'node_count': 0,
                'topic_count': 0
            })
        
        # Generate embeddings in batch
        schema_texts = [f"{item['label']} {item['description']}" for item in schema_items]
        embeddings = self.batch_generate_embeddings(schema_texts)
        
        # Prepare points
        points = self.prepare_batch_points(schema_items, embeddings, 'schema')
        
        # Batch upsert to Qdrant
        try:
            raw_client.upsert(
                collection_name=collection_name,
                points=points
            )
            print(f"[Step 6 Optimized] Successfully stored {len(points)} schemas")
        except Exception as e:
            logger.error(f"Failed to batch store schemas: {e}")
            raise
        
        # Return ID mapping
        return {item['label']: point.id for item, point in zip(schema_items, points)}
    
    async def batch_store_topics(self, topics: Dict[str, str], raw_client, collection_name: str) -> Dict[str, str]:
        """
        Batch store topics in Qdrant.
        
        Args:
            topics: Dict mapping topic name to parent schema
            raw_client: Raw Qdrant client
            collection_name: Collection name
            
        Returns:
            Dict mapping topic name to stored ID
        """
        if not topics:
            return {}
        
        print(f"\n[Step 6 Optimized] Batch storing {len(topics)} topics")
        
        # Prepare topic data
        topic_items = []
        for topic, schema in topics.items():
            topic_items.append({
                'label': topic,
                'schema': schema,
                'node_count': 0
            })
        
        # Generate embeddings in batch
        topic_texts = [item['label'] for item in topic_items]
        embeddings = self.batch_generate_embeddings(topic_texts)
        
        # Prepare points
        points = self.prepare_batch_points(topic_items, embeddings, 'topic')
        
        # Batch upsert to Qdrant
        try:
            raw_client.upsert(
                collection_name=collection_name,
                points=points
            )
            print(f"[Step 6 Optimized] Successfully stored {len(points)} topics")
        except Exception as e:
            logger.error(f"Failed to batch store topics: {e}")
            raise
        
        # Return ID mapping
        return {item['label']: point.id for item, point in zip(topic_items, points)}
    
    async def batch_store_entities_prebuilt(self, entity_payloads: Dict[str, Dict[str, Any]], current_nodes: List[Dict[str, Any]],
                                           raw_client, collection_name: str) -> Dict[str, str]:
        """
        Batch store pre-built entity payloads from Step 3C.

        Args:
            entity_payloads: Pre-built entity payloads from Step 3C
            current_nodes: List of current nodes (for frequency update)
            raw_client: Raw Qdrant client
            collection_name: Collection name

        Returns:
            Dict mapping entity name to stored ID
        """
        if not entity_payloads:
            return {}

        print(f"\n[Step 6 Optimized] Storing {len(entity_payloads)} pre-built entities")

        # Update frequency counts based on current batch
        for node in current_nodes:
            for entity_type in ['Person', 'Emotion', 'Concept', 'Tool']:
                for entity in node.get(entity_type, []):
                    if entity in entity_payloads:
                        # Increment frequency for this batch
                        entity_payloads[entity]['payload']['frequency'] += 1
                        # Update last mention if we have timestamp
                        node_timestamp = node.get('log_time_stamp', '')
                        if node_timestamp:
                            entity_payloads[entity]['payload']['last_mention'] = node_timestamp

        # Prepare entity items and embeddings
        entity_items = []
        entity_labels = []
        entity_ids = []

        for entity_name, entity_data in entity_payloads.items():
            entity_items.append(entity_data['payload'])
            entity_labels.append(entity_name)
            entity_ids.append(entity_data['id'])

        # Generate embeddings in batch
        embeddings = self.batch_generate_embeddings(entity_labels)

        # Prepare points with pre-built payloads
        points = []
        for entity_id, payload, embedding in zip(entity_ids, entity_items, embeddings):
            point = PointStruct(
                id=entity_id,
                vector=embedding,
                payload=payload
            )
            points.append(point)

        # Batch upsert to Qdrant (in chunks if needed)
        entity_id_map = {}
        for i in range(0, len(points), self.qdrant_batch_size):
            batch = points[i:i + self.qdrant_batch_size]
            batch_labels = entity_labels[i:i + self.qdrant_batch_size]

            try:
                raw_client.upsert(
                    collection_name=collection_name,
                    points=batch
                )
                # Update mapping
                for label, point in zip(batch_labels, batch):
                    entity_id_map[label] = point.id

                if (i + self.qdrant_batch_size) % 200 == 0 or (i + self.qdrant_batch_size) >= len(points):
                    print(f"[Step 6 Optimized] Stored {min(i + self.qdrant_batch_size, len(points))}/{len(points)} entities")
            except Exception as e:
                logger.error(f"Failed to batch store entities chunk {i//self.qdrant_batch_size}: {e}")
                raise

        return entity_id_map

    async def batch_store_entities(self, entities: Dict[str, Set[str]], current_nodes: List[Dict[str, Any]],
                                  raw_client, collection_name: str) -> Dict[str, str]:
        """
        Legacy method for backward compatibility - builds entity payloads from scratch.
        This method is kept for fallback when Step 3C data is not available.

        Args:
            entities: Dict mapping entity type to set of entity names
            current_nodes: List of current nodes (for frequency counting)
            raw_client: Raw Qdrant client
            collection_name: Collection name

        Returns:
            Dict mapping entity name to stored ID
        """
        print(f"\n[Step 6 Optimized] Preparing entity storage (legacy mode)")

        # Calculate entity statistics
        entity_frequencies = {}
        entity_node_counts = {}
        entity_first_mentions = {}
        entity_last_mentions = {}

        for node in current_nodes:
            node_timestamp = node.get('log_time_stamp', '')

            for entity_type in ['Person', 'Emotion', 'Concept', 'Tool']:
                for entity in node.get(entity_type, []):
                    key = f"{entity_type}:{entity}"

                    entity_frequencies[key] = entity_frequencies.get(key, 0) + 1

                    if key not in entity_node_counts:
                        entity_node_counts[key] = set()
                    entity_node_counts[key].add(node.get('id'))

                    if node_timestamp:
                        if key not in entity_first_mentions or node_timestamp < entity_first_mentions[key]:
                            entity_first_mentions[key] = node_timestamp
                        if key not in entity_last_mentions or node_timestamp > entity_last_mentions[key]:
                            entity_last_mentions[key] = node_timestamp

        # Prepare entity data
        entity_items = []
        for entity_type, entity_set in entities.items():
            for entity in entity_set:
                key = f"{entity_type}:{entity}"
                entity_items.append({
                    'id': self.generate_label_id(key, "entity"),
                    'label': entity,
                    'name': entity,
                    'entity_type': entity_type,
                    'frequency': entity_frequencies.get(key, 0),
                    'node_count': len(entity_node_counts.get(key, set())),
                    'first_mention': entity_first_mentions.get(key, ''),
                    'last_mention': entity_last_mentions.get(key, '')
                })

        if not entity_items:
            return {}

        print(f"[Step 6 Optimized] Batch storing {len(entity_items)} entities")

        # Generate embeddings in batch
        entity_texts = [item['name'] for item in entity_items]
        embeddings = self.batch_generate_embeddings(entity_texts)

        # Prepare points
        points = self.prepare_batch_points(entity_items, embeddings, 'entity')

        # Batch upsert to Qdrant (in chunks if needed)
        entity_id_map = {}
        for i in range(0, len(points), self.qdrant_batch_size):
            batch = points[i:i + self.qdrant_batch_size]
            try:
                raw_client.upsert(
                    collection_name=collection_name,
                    points=batch
                )
                # Update mapping
                for item, point in zip(entity_items[i:i + self.qdrant_batch_size], batch):
                    entity_id_map[item['name']] = point.id

                if (i + self.qdrant_batch_size) % 200 == 0 or (i + self.qdrant_batch_size) >= len(points):
                    print(f"[Step 6 Optimized] Stored {min(i + self.qdrant_batch_size, len(points))}/{len(points)} entities")
            except Exception as e:
                logger.error(f"Failed to batch store entities chunk {i//self.qdrant_batch_size}: {e}")
                raise

        return entity_id_map
    
    async def batch_store_nodes(self, current_nodes: List[Dict[str, Any]], raw_client, collection_name: str) -> List[str]:
        """
        Batch store memory nodes in Qdrant.
        
        Args:
            current_nodes: List of nodes to store
            raw_client: Raw Qdrant client
            collection_name: Collection name
            
        Returns:
            List of stored node IDs
        """
        if not current_nodes:
            return []
        
        print(f"\n[Step 6 Optimized] Batch storing {len(current_nodes)} nodes")
        
        # Prepare node data with proper IDs
        node_items = []
        for node in current_nodes:
            node_label = node.get('label', '')
            if node_label:
                node_copy = node.copy()
                node_copy['id'] = self.generate_label_id(node_label, "node")
                node_items.append(node_copy)
        
        # Generate embeddings in batch
        node_texts = [node.get('label', '') for node in node_items]
        embeddings = self.batch_generate_embeddings(node_texts)
        
        # Prepare points
        points = []
        for node, embedding in zip(node_items, embeddings):
            payload = {
                'record_type': 'node',
                'label': node.get('label', ''),
                'node_type': node.get('node_type', ''),
                'is_fact': node.get('is_fact', False),  # Added from step3
                'source_conversation_id': node.get('source_conversation_id', ''),
                'original_uuid': node.get('original_uuid', ''),
                'log_time_stamp': node.get('log_time_stamp', ''),
                'start_time_stamp': node.get('start_time_stamp', ''),
                'end_time_stamp': node.get('end_time_stamp', ''),
                'time_series_note': node.get('time_series_note', ''),
                'schema': node.get('schema', ''),
                'topic': node.get('topic', ''),
                'Person': node.get('Person', []),
                'Emotion': node.get('Emotion', []),
                'Concept': node.get('Concept', []),
                'Tool': node.get('Tool', []),
                'created_at': datetime.now().isoformat()
            }
            
            point = PointStruct(
                id=node['id'],
                vector=embedding,
                payload=payload
            )
            points.append(point)
        
        # Batch upsert to Qdrant (in chunks if needed)
        stored_ids = []
        for i in range(0, len(points), self.qdrant_batch_size):
            batch = points[i:i + self.qdrant_batch_size]
            try:
                raw_client.upsert(
                    collection_name=collection_name,
                    points=batch
                )
                stored_ids.extend([point.id for point in batch])
                
                if (i + self.qdrant_batch_size) % 100 == 0 or (i + self.qdrant_batch_size) >= len(points):
                    print(f"[Step 6 Optimized] Stored {min(i + self.qdrant_batch_size, len(points))}/{len(points)} nodes")
            except Exception as e:
                logger.error(f"Failed to batch store nodes chunk {i//self.qdrant_batch_size}: {e}")
                raise
        
        return stored_ids
    
    def restore_conversation_ids(self, nodes: List[Dict[str, Any]], 
                                 conversation_id_mapping: Dict[str, str]) -> List[Dict[str, Any]]:
        """
        Restore real conversation UUIDs from simplified IDs.
        
        Args:
            nodes: List of nodes with simplified source_conversation_id
            conversation_id_mapping: Mapping from simple ID to real UUID
            
        Returns:
            List of nodes with restored conversation UUIDs
        """
        print(f"[Step 6 Optimized] Restoring conversation UUIDs for {len(nodes)} nodes")
        
        restored_nodes = []
        for node in nodes:
            node_copy = node.copy()
            simple_id = node_copy.get('source_conversation_id')
            
            if simple_id is not None:
                simple_id_str = str(simple_id)
                real_uuid = conversation_id_mapping.get(simple_id_str)
                
                if real_uuid:
                    node_copy['source_conversation_id'] = real_uuid
            
            restored_nodes.append(node_copy)
        
        return restored_nodes
    
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the optimized Qdrant storage step.
        
        Args:
            state: Current state dictionary
            
        Returns:
            Dict with storage results
        """
        start_time = datetime.now()
        
        try:
            # Extract required data
            user_id = state.get('user_id')
            if not user_id:
                raise ValueError("user_id not found in state")
            
            current_nodes = state.get('current_nodes', [])
            if not current_nodes:
                print("[Step 6 Optimized] No nodes to store")
                return self._create_empty_result()
            
            # Get conversation ID mapping
            step1a_data = state.get('step1a', {})
            conversation_id_mapping = step1a_data.get('conversation_id_mapping', {})
            
            # Restore conversation IDs
            if conversation_id_mapping:
                current_nodes = self.restore_conversation_ids(current_nodes, conversation_id_mapping)
            
            print(f"[Step 6 Optimized] Starting batch storage for {len(current_nodes)} nodes")
            
            # Initialize Qdrant
            qdrant_model, raw_client = self.initialize_qdrant(user_id)
            collection_name = user_id
            
            # Extract unique schemas and topics
            schemas = set()
            topics = {}

            for node in current_nodes:
                schema = node.get('schema', '')
                if schema:
                    schemas.add(schema)

                topic = node.get('topic', '')
                if topic and schema:
                    topics[topic] = schema

            # Check if we have pre-built entity payloads from Step 3C and 4B
            step3c_data = state.get('step3c', {})
            step4b_data = state.get('step4b', {})  # Fixed: was looking for 'step4b_perception_generation'

            # Prefer entity payloads with perceptions from Step 4B
            entity_payloads = step4b_data.get('entity_payloads_with_perceptions', {})

            if not entity_payloads:
                # Fall back to Step 3C payloads without perceptions
                entity_payloads = step3c_data.get('entity_payloads', {})

            if entity_payloads:
                # Use pre-built entity payloads
                source = "Step 4B" if 'entity_payloads_with_perceptions' in step4b_data else "Step 3C"
                print(f"[Step 6 Optimized] Found {len(schemas)} schemas, {len(topics)} topics, "
                      f"{len(entity_payloads)} pre-built entities from {source}")

                # Batch store all data types concurrently
                schema_task = self.batch_store_schemas(schemas, raw_client, collection_name)
                topic_task = self.batch_store_topics(topics, raw_client, collection_name)
                entity_task = self.batch_store_entities_prebuilt(entity_payloads, current_nodes, raw_client, collection_name)
            else:
                # Fallback to legacy entity extraction
                entities = {'Person': set(), 'Emotion': set(), 'Concept': set(), 'Tool': set()}

                for node in current_nodes:
                    for entity_type in ['Person', 'Emotion', 'Concept', 'Tool']:
                        for entity in node.get(entity_type, []):
                            entities[entity_type].add(entity)

                print(f"[Step 6 Optimized] Found {len(schemas)} schemas, {len(topics)} topics, "
                      f"{sum(len(e) for e in entities.values())} entities (legacy mode)")

                # Batch store all data types concurrently
                schema_task = self.batch_store_schemas(schemas, raw_client, collection_name)
                topic_task = self.batch_store_topics(topics, raw_client, collection_name)
                entity_task = self.batch_store_entities(entities, current_nodes, raw_client, collection_name)
            
            # Wait for schema and topic storage first (they're smaller)
            schema_id_map = await schema_task
            topic_id_map = await topic_task
            entity_id_map = await entity_task
            
            # Store nodes last (they depend on other entities)
            stored_node_ids = await self.batch_store_nodes(current_nodes, raw_client, collection_name)
            
            # Calculate statistics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            statistics = {
                "nodes_stored": len(stored_node_ids),
                "schemas_stored": len(schema_id_map),
                "topics_stored": len(topic_id_map),
                "entities_stored": len(entity_id_map),
                "duration": duration
            }
            
            print(f"\n[Step 6] Storage completed in {duration:.2f} seconds")
            print(f"  - Nodes: {statistics['nodes_stored']}")
            print(f"  - Schemas: {statistics['schemas_stored']}")
            print(f"  - Topics: {statistics['topics_stored']}")
            print(f"  - Entities: {statistics['entities_stored']}")
            
            return {
                "stored_node_ids": stored_node_ids,
                "schema_id_map": schema_id_map,
                "topic_id_map": topic_id_map,
                "entity_id_map": entity_id_map,
                "statistics": statistics
            }
            
        except Exception as e:
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[Step 6 Error] {str(e)}")
            
            return {
                "stored_node_ids": [],
                "schema_id_map": {},
                "topic_id_map": {},
                "entity_id_map": {},
                "statistics": {
                    "nodes_stored": 0,
                    "schemas_stored": 0,
                    "topics_stored": 0,
                    "entities_stored": 0,
                    "duration": duration
                },
                "error": str(e)
            }
    
    def _create_empty_result(self) -> Dict[str, Any]:
        """Create empty result structure"""
        return {
            "stored_node_ids": [],
            "schema_id_map": {},
            "topic_id_map": {},
            "entity_id_map": {},
            "statistics": {
                "nodes_stored": 0,
                "schemas_stored": 0,
                "topics_stored": 0,
                "entities_stored": 0,
                "duration": 0
            }
        }


def create_storage_node() -> QdrantStorageNode:
    """
    Factory function to create a storage node.
    
    Returns:
        QdrantStorageNode: Configured storage node
    """
    return QdrantStorageNode()