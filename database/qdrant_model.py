from qdrant_client.http import models
from qdrant_client.http.models import Distance, VectorParams, PointStruct, PayloadSchemaType
import openai
import os
import sys
import uuid
import logging
from datetime import datetime
from typing import List, Dict, Optional, Any

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from .qdrant_client import QdrantLocalClient

# ProcessingStage import removed
ProcessingStage = None

logger = logging.getLogger(__name__)

class QdrantModel:
    """
    A simplified model class to handle memory storage and retrieval using Qdrant vector database.
    Each user gets their own collection (collection_name = user_id).
    """
    
    def __init__(self, client: QdrantLocalClient, user_id: str, openai_api_key: Optional[str] = None):
        """
        Initialize the QdrantModel.
        
        Args:
            client (QdrantLocalClient): The Qdrant client instance
            user_id (str): User ID which will be used as the collection name
            openai_api_key (Optional[str]): OpenAI API key, if not provided will use OPENAI_API_KEY env var
        """
        self.client = client.get_client()
        self.user_id = user_id
        self.collection_name = user_id  # Use user_id as collection name
        
        # Configure embedding provider and model
        self.embedding_provider = os.getenv('EMBEDDING_PROVIDER', 'OPENAI').upper()
        self.embedding_model = os.getenv('EMBEDDING_MODEL', 'text-embedding-3-small')
        self.vector_size = int(os.getenv('EMBEDDING_DIMENSIONS', '1024'))
        
        # Configure API key based on provider
        if self.embedding_provider == 'OPENAI':
            if openai_api_key:
                openai.api_key = openai_api_key
            else:
                openai.api_key = os.getenv('OPENAI_API_KEY')
                if not openai.api_key:
                    raise ValueError("OpenAI API key must be provided either as parameter or OPENAI_API_KEY environment variable")
        elif self.embedding_provider == 'ANTHROPIC':
            logger.warning("Anthropic does not provide embedding service, falling back to OpenAI")
            self.embedding_provider = 'OPENAI'
            self.embedding_model = 'text-embedding-3-small'
            self.vector_size = 1024
            fallback_key = openai_api_key or os.getenv('OPENAI_API_KEY')
            if not fallback_key:
                raise ValueError("OPENAI_API_KEY is required for embedding (fallback from Anthropic)")
            openai.api_key = fallback_key
        elif self.embedding_provider == 'DEEPSEEK':
            logger.warning("DeepSeek does not provide embedding service, falling back to OpenAI")
            self.embedding_provider = 'OPENAI'
            self.embedding_model = 'text-embedding-3-small'
            self.vector_size = 1024
            fallback_key = openai_api_key or os.getenv('OPENAI_API_KEY')
            if not fallback_key:
                raise ValueError("OPENAI_API_KEY is required for embedding (fallback from DeepSeek)")
            openai.api_key = fallback_key
        elif self.embedding_provider == 'ALIBABA':
            # Alibaba/DashScope provider - no special initialization needed here
            # The embedding_engine will handle the API key from QWEN_API_KEY
            logger.info("Using Alibaba DashScope for embeddings")
            self.embedding_model = os.getenv('EMBEDDING_MODEL', 'text-embedding-v4')
            self.vector_size = int(os.getenv('EMBEDDING_DIMENSIONS', '1024'))
        elif self.embedding_provider == 'OLLAMA':
            # Ollama provider for local embeddings
            logger.info("Using Ollama for local embeddings")
            self.embedding_model = os.getenv('OLLAMA_MODEL', 'nomic-embed-text')
            self.vector_size = int(os.getenv('EMBEDDING_DIMENSIONS', '1024'))
            # No API key needed for Ollama
        elif self.embedding_provider == 'MAKOTO':
            # Makoto Self-Provider for embeddings
            logger.info("Using Makoto Self-Provider for embeddings")
            self.embedding_model = os.getenv('EMBEDDING_MODEL', 'bge-m3')
            self.vector_size = int(os.getenv('EMBEDDING_DIMENSIONS', '1024'))
            # No API key needed for Makoto (uses MAKOTO_PROVIDER_URL)
        else:
            raise ValueError(f"Unsupported embedding provider: {self.embedding_provider}")
        
        logger.info(f"Embedding configured: {self.embedding_provider}/{self.embedding_model} ({self.vector_size}d)")
        
        # Ensure collection exists
        self._ensure_collection_exists()
    
    def _ensure_collection_exists(self):
        """
        Ensure the collection for this user exists. Creates it if it doesn't exist.
        Also checks for agent collection and restores from backup if needed.
        """
        try:
            logger.info(f"Ensuring collection exists for user: {self.collection_name}")
            
            # Get existing collections
            collections = self.client.get_collections()
            collection_names = [col.name for col in collections.collections]

            # Agent collection logic disabled - no longer generating _agent databases
            # # Check for agent collection (user_id + "_agent")
            # # Skip agent collection check if user_id already contains "agent" to prevent infinite recursion
            # if "agent" not in self.user_id.lower():
            #     agent_collection_name = f"{self.user_id}_agent"
            #     if agent_collection_name not in collection_names:
            #         logger.info(f"Agent collection '{agent_collection_name}' not found, attempting to restore from backup...")
            #         self._restore_agent_collection(agent_collection_name)

            if self.collection_name not in collection_names:
                # Create the collection if it doesn't exist
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=self.vector_size,
                        distance=Distance.COSINE
                    )
                )
                logger.info(f"Collection '{self.collection_name}' created successfully")
                
                # Create payload indexes for better search performance
                # This defines the field types for indexing and searching
                try:
                    # Define field schemas for new unified structure
                    field_schemas = {
                        # Universal fields for all record types
                        "record_type": PayloadSchemaType.KEYWORD,  # Critical for filtering record types
                        "label": PayloadSchemaType.TEXT,  # Universal text field for all content
                        "user_id": PayloadSchemaType.KEYWORD,  # User identification
                        
                        # Node-specific fields
                        "node_type": PayloadSchemaType.KEYWORD,  # Events/States/Thoughts etc
                        "schema": PayloadSchemaType.KEYWORD,   # Schema category
                        "topic": PayloadSchemaType.KEYWORD,    # Topic name
                        "is_fact": PayloadSchemaType.KEYWORD,  # Boolean as keyword
                        "has_time_value": PayloadSchemaType.KEYWORD,  # Boolean as keyword
                        
                        # Entity fields (for nodes)
                        "Person": PayloadSchemaType.KEYWORD,  # Array of keywords
                        "Emotion": PayloadSchemaType.KEYWORD,  # Array of keywords
                        "Concept": PayloadSchemaType.KEYWORD,  # Array of keywords
                        "Tool": PayloadSchemaType.KEYWORD,     # Array of keywords
                        
                        # Entity-specific fields
                        "entity_type": PayloadSchemaType.KEYWORD,  # Person/Emotion/Concept/Tool
                        "frequency": PayloadSchemaType.INTEGER,  # Occurrence count
                        
                        # Time fields
                        "log_time_stamp": PayloadSchemaType.TEXT,
                        "start_time_stamp": PayloadSchemaType.TEXT,
                        "end_time_stamp": PayloadSchemaType.TEXT,
                        "time_series_note": PayloadSchemaType.TEXT,
                        
                        # Metadata
                        "created_at": PayloadSchemaType.TEXT,
                        "updated_at": PayloadSchemaType.TEXT,
                        "processing_version": PayloadSchemaType.TEXT
                    }
                    
                    # Create index for each field
                    for field_name, field_type in field_schemas.items():
                        self.client.create_payload_index(
                            collection_name=self.collection_name,
                            field_name=field_name,
                            field_schema=field_type,
                            wait=True
                        )
                        logger.info(f"Created payload index for field '{field_name}' with type '{field_type}'")
                    
                    logger.info(f"All payload indexes created successfully for collection '{self.collection_name}'")
                except Exception as e:
                    logger.warning(f"Failed to create some payload indexes: {e}")
                    # Continue even if index creation fails - the collection is still usable
            else:
                logger.info(f"Collection '{self.collection_name}' already exists")
                # Ensure indexes exist for existing collection too
                self._ensure_payload_indexes()
                
        except Exception as e:
            logger.error(f"Error ensuring collection exists: {e}")
            raise
    
    def _ensure_payload_indexes(self):
        """
        Ensure payload indexes exist for the collection.
        This method can be called separately to add indexes to existing collections.
        """
        logger.info(f"Checking payload indexes for collection '{self.collection_name}'")
        
        try:
            # Get current collection info to check existing indexes
            collection_info = self.client.get_collection(self.collection_name)
            existing_indexes = set(collection_info.payload_schema.keys())
            
            # Define field schemas for new unified structure
            field_schemas = {
                # Universal fields for all record types
                "record_type": PayloadSchemaType.KEYWORD,  # Critical for filtering record types
                "label": PayloadSchemaType.TEXT,  # Universal text field for all content
                "user_id": PayloadSchemaType.KEYWORD,  # User identification
                
                # Node-specific fields
                "node_type": PayloadSchemaType.KEYWORD,  # Events/States/Thoughts etc
                "schema": PayloadSchemaType.KEYWORD,   # Schema category
                "topic": PayloadSchemaType.KEYWORD,    # Topic name
                "is_fact": PayloadSchemaType.KEYWORD,  # Boolean as keyword
                "has_time_value": PayloadSchemaType.KEYWORD,  # Boolean as keyword
                
                # Entity fields (for nodes)
                "Person": PayloadSchemaType.KEYWORD,  # Array of keywords
                "Emotion": PayloadSchemaType.KEYWORD,  # Array of keywords
                "Concept": PayloadSchemaType.KEYWORD,  # Array of keywords
                "Tool": PayloadSchemaType.KEYWORD,     # Array of keywords
                
                # Entity-specific fields
                "entity_type": PayloadSchemaType.KEYWORD,  # Person/Emotion/Concept/Tool
                "frequency": PayloadSchemaType.INTEGER,  # Occurrence count
                
                # Time fields
                "log_time_stamp": PayloadSchemaType.TEXT,
                "start_time_stamp": PayloadSchemaType.TEXT,
                "end_time_stamp": PayloadSchemaType.TEXT,
                "time_series_note": PayloadSchemaType.TEXT,
                
                # Metadata
                "created_at": PayloadSchemaType.TEXT,
                "updated_at": PayloadSchemaType.TEXT,
                "processing_version": PayloadSchemaType.TEXT
            }
            
            # Create indexes for fields that don't have them yet
            indexes_created = 0
            for field_name, field_type in field_schemas.items():
                if field_name not in existing_indexes:
                    try:
                        self.client.create_payload_index(
                            collection_name=self.collection_name,
                            field_name=field_name,
                            field_schema=field_type,
                            wait=True
                        )
                        logger.info(f"Created payload index for field '{field_name}' with type '{field_type}'")
                        indexes_created += 1
                    except Exception as e:
                        logger.warning(f"Failed to create index for field '{field_name}': {e}")
                else:
                    logger.debug(f"Index for field '{field_name}' already exists")
            
            if indexes_created > 0:
                logger.info(f"Created {indexes_created} new payload indexes for collection '{self.collection_name}'")
            else:
                logger.info(f"All required payload indexes already exist for collection '{self.collection_name}'")
                
        except Exception as e:
            logger.warning(f"Failed to ensure payload indexes: {e}")
            # Continue even if index checking fails - the collection is still usable
    
    def _get_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for the given text using unified embedding engine.
        Uses cache to avoid duplicate API calls within the same processing session.
        
        Args:
            text (str): The text to generate embedding for
            
        Returns:
            List[float]: The embedding vector
        """
        # Try to get from cache first
        try:
            from core.Memory_Generation.embedding_cache import get_embedding_cache
            cache = get_embedding_cache()
            
            # Check cache
            cached_embedding = cache.get(text)
            if cached_embedding is not None:
                return cached_embedding
        except ImportError:
            # If cache module not available, proceed without caching
            pass
        
        try:
            # Use unified embedding engine
            from core.embedding_engine import embedding_engine
            embedding = embedding_engine(text, dimension=self.vector_size)
            
            # Store in cache if available
            try:
                from core.Memory_Generation.embedding_cache import get_embedding_cache
                cache = get_embedding_cache()
                cache.set(text, embedding)
            except ImportError:
                pass
            
            return embedding
            
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            raise
    
    def _create_simple_payload(self, label: str, record_type: str, **additional_fields) -> Dict[str, Any]:
        """
        Create a payload with label, record_type, and any additional fields.
        Follows the new unified schema structure.
        
        Args:
            label (str): The text content (using 'label' consistently for all text)
            record_type (str): The type of record (node/schema/topic/entity)
            **additional_fields: Any additional metadata fields to include
            
        Returns:
            Dict[str, Any]: Payload structure with all provided fields
        """
        # Start with the required base fields
        payload = {
            "record_type": record_type,
            "label": label
        }
        
        # Add any additional fields provided
        for key, value in additional_fields.items():
            payload[key] = value
            
        return payload
    
    def add_chunk(self, label: str, chunk_type: str, original_label=None) -> str:
        """
        Add a chunk to the Qdrant database.
        
        Args:
            label (str): The text content of the chunk
            chunk_type (str): Type of chunk (e.g., 'actor', 'emotion', 'event', 'action', 'tool_use', 'cognition')
            
        Returns:
            str: The unique ID of the stored chunk
        """
        try:
            # Generate a unique ID for this chunk
            chunk_id = str(uuid.uuid4())
            
            # Generate embedding for the label text using OpenAI
            embedding = self._get_embedding(label)
            
            # Create simple payload
            payload = self._create_simple_payload(label, chunk_type, original_label)
            
            # Create the point to insert
            point = PointStruct(
                id=chunk_id,
                vector=embedding,
                payload=payload
            )
            
            # Insert the point into the collection
            self.client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )
            
            logger.info(f"Chunk added successfully with ID: {chunk_id}, type: {chunk_type}")
            return chunk_id
            
        except Exception as e:
            logger.error(f"Error adding chunk: {e}")
            raise
    
    def search_chunks(self, query_text: str, limit: int = 5, score_threshold: float = 0.7) -> List[Dict[str, Any]]:
        """
        Search for chunks similar to the query text.
        Prioritizes HTTP REST API over gRPC for better search performance.
        
        Args:
            query_text (str): The text to search for
            limit (int): Maximum number of results to return
            score_threshold (float): Minimum similarity score threshold
            
        Returns:
            List[Dict[str, Any]]: List of matching chunks with scores
        """
        try:
            # Generate embedding for the query using OpenAI
            query_embedding = self._get_embedding(query_text)
            
            # Use the similarity_search_node method which already handles HTTP/gRPC fallback
            search_results = self.similarity_search_node(
                embedding=query_embedding,
                threshold=score_threshold,
                limit=limit
            )
            
            # Format results to match the expected format (using 'score' instead of 'similarity')
            results = []
            for result in search_results:
                results.append({
                    "id": result["id"],
                    "score": result["similarity"],  # Convert back to 'score' for backward compatibility
                    "payload": result["payload"]
                })
            
            logger.info(f"Found {len(results)} chunks for query: '{query_text}' for user: {self.user_id}")
            return results
            
        except Exception as e:
            logger.error(f"Error searching chunks: {e}")
            raise
    
    def similarity_search_node(self, embedding: List[float], threshold: float = 0.85, limit: int = 10, filter_conditions: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """
        Search for similar nodes using a provided embedding vector.
        Prioritizes HTTP REST API over gRPC for better search performance.
        
        Args:
            embedding (List[float]): The embedding vector to search with
            threshold (float): Minimum similarity threshold (0-1)
            limit (int): Maximum number of results to return
            filter_conditions (Dict[str, Any], optional): Qdrant filter conditions to apply
            
        Returns:
            List[Dict[str, Any]]: List of similar nodes with similarity scores
        """
        # Method 1: Try HTTP REST API first (PRIMARY METHOD)
        try:
            import requests
            
            qdrant_host = os.getenv("QDRANT_HOST", "localhost")
            qdrant_port = int(os.getenv("QDRANT_HTTP_PORT", "6333"))
            base_url = f"http://{qdrant_host}:{qdrant_port}"
            
            # Construct search URL
            url = f"{base_url}/collections/{self.collection_name}/points/search"
            
            # Prepare search payload
            search_payload = {
                "vector": embedding,
                "limit": limit,
                "with_payload": True,
                "with_vector": False,
                "score_threshold": threshold
            }
            
            # Add filter if provided
            if filter_conditions:
                search_payload["filter"] = filter_conditions
            
            # Send HTTP request
            response = requests.post(url, json=search_payload, timeout=10)
            
            if response.status_code == 200:
                search_results = response.json()['result']
                
                # Format results with consistent structure
                results = []
                for result in search_results:
                    results.append({
                        "id": result["id"],
                        "similarity": result["score"],  # Using 'similarity' for consistency with SQL methods
                        "payload": result["payload"]
                    })
                
                logger.info(f"HTTP search: Found {len(results)} similar nodes for user {self.user_id} with threshold {threshold}")
                return results
            else:
                logger.warning(f"HTTP search failed with status {response.status_code}: {response.text}")
                # Continue to gRPC fallback
                
        except ImportError:
            logger.warning("requests module not available, falling back to gRPC method")
            # Continue to gRPC fallback
        except Exception as e:
            logger.warning(f"HTTP search failed: {e}, falling back to gRPC method")
            # Continue to gRPC fallback
        
        # Method 2: Fallback to gRPC method (FALLBACK METHOD)
        try:
            logger.info("Using gRPC fallback for similarity search")
            
            # Use the native Qdrant client for search
            query_kwargs = {
                "collection_name": self.collection_name,
                "query": embedding,
                "limit": limit,
                "with_payload": True,
                "score_threshold": threshold
            }
            
            # Add query filter if provided
            if filter_conditions:
                query_kwargs["query_filter"] = filter_conditions
                
            search_results = self.client.query_points(**query_kwargs).points
            
            # Format results with consistent structure  
            results = []
            for result in search_results:
                results.append({
                    "id": result.id,
                    "similarity": result.score,
                    "payload": result.payload
                })
            
            logger.info(f"gRPC search: Found {len(results)} similar nodes for user {self.user_id} with threshold {threshold}")
            return results
            
        except Exception as e:
            logger.error(f"Both HTTP and gRPC search methods failed: {e}")
            return []
    
    def similarity_search_node_with_vectors(self, embedding: List[float], threshold: float = 0.5, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Search for similar nodes using a provided embedding vector, including result vectors for MMR.
        Prioritizes HTTP REST API over gRPC for better search performance.
        
        Args:
            embedding (List[float]): The embedding vector to search with
            threshold (float): Minimum similarity threshold (0-1)
            limit (int): Maximum number of results to return
            
        Returns:
            List[Dict[str, Any]]: List of similar nodes with similarity scores and vectors
        """
        # Method 1: Try HTTP REST API first (PRIMARY METHOD)
        try:
            import requests
            
            qdrant_host = os.getenv("QDRANT_HOST", "localhost")
            qdrant_port = int(os.getenv("QDRANT_HTTP_PORT", "6333"))
            base_url = f"http://{qdrant_host}:{qdrant_port}"
            
            # Construct search URL
            url = f"{base_url}/collections/{self.collection_name}/points/search"
            
            # Prepare search payload - INCLUDE VECTORS for MMR
            search_payload = {
                "vector": embedding,
                "limit": limit,
                "with_payload": True,
                "with_vector": True,  # Include vectors for MMR calculation
                "score_threshold": threshold
            }
            
            # Send HTTP request
            response = requests.post(url, json=search_payload, timeout=10)
            
            if response.status_code == 200:
                search_results = response.json()['result']
                
                # Format results with consistent structure including vectors
                results = []
                for result in search_results:
                    results.append({
                        "id": result["id"],
                        "similarity": result["score"],  # Using 'similarity' for consistency with SQL methods
                        "payload": result["payload"],
                        "vector": result.get("vector", None)  # Include vector for MMR
                    })
                
                logger.info(f"HTTP search with vectors: Found {len(results)} similar nodes for user {self.user_id} with threshold {threshold}")
                return results
            else:
                logger.warning(f"HTTP search failed with status {response.status_code}: {response.text}")
                # Continue to gRPC fallback
                
        except ImportError:
            logger.warning("requests module not available, falling back to gRPC method")
            # Continue to gRPC fallback
        except Exception as e:
            logger.warning(f"HTTP search failed: {e}, falling back to gRPC method")
            # Continue to gRPC fallback
        
        # Method 2: Fallback to gRPC method (FALLBACK METHOD)
        try:
            logger.info("Using gRPC fallback for similarity search with vectors")
            
            # Use the native Qdrant client for search
            search_results = self.client.query_points(
                collection_name=self.collection_name,
                query=embedding,
                limit=limit,
                with_payload=True,
                with_vectors=True,  # Include vectors for MMR calculation
                score_threshold=threshold
            ).points
            
            # Format results with consistent structure including vectors
            results = []
            for result in search_results:
                results.append({
                    "id": result.id,
                    "similarity": result.score,
                    "payload": result.payload,
                    "vector": result.vector  # Include vector for MMR
                })
            
            logger.info(f"gRPC search with vectors: Found {len(results)} similar nodes for user {self.user_id} with threshold {threshold}")
            return results
            
        except Exception as e:
            logger.error(f"Both HTTP and gRPC search methods failed: {e}")
            return []

    def get_chunk_by_id(self, chunk_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a specific chunk by its ID.
        
        Args:
            chunk_id (str): The unique ID of the chunk
            
        Returns:
            Optional[Dict[str, Any]]: The chunk data if found, None otherwise
        """
        try:
            points = self.client.retrieve(
                collection_name=self.collection_name,
                ids=[chunk_id]
            )
            
            if points:
                return {
                    "id": points[0].id,
                    "payload": points[0].payload
                }
            else:
                logger.warning(f"Chunk with ID {chunk_id} not found for user {self.user_id}")
                return None
                
        except Exception as e:
            logger.error(f"Error retrieving chunk by ID: {e}")
            raise
    
        """
        Delete a chunk by its ID.
        
        Args:
            chunk_id (str): The unique ID of the chunk to delete
            
        Returns:
            bool: True if deletion was successful, False otherwise
        """
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=models.PointIdsList(
                    points=[chunk_id]
                )
            )
            
            logger.info(f"Chunk with ID {chunk_id} deleted successfully for user {self.user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting chunk: {e}")
            return False
    
    def get_collection_info(self) -> Dict[str, Any]:
        """
        Get information about the user's collection.
        
        Returns:
            Dict[str, Any]: Collection information including count and configuration
        """
        try:
            info = self.client.get_collection(self.collection_name)
            count = self.client.count(self.collection_name)
            
            return {
                "user_id": self.user_id,
                "collection_name": self.collection_name,
                "vector_size": self.vector_size,
                "distance_metric": "COSINE",
                "total_chunks": count.count
            }
            
        except Exception as e:
            logger.error(f"Error getting collection info: {e}")
            raise
    
    def list_all_chunks(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        List all chunks in the user's collection.
        
        Args:
            limit (int): Maximum number of chunks to return
            
        Returns:
            List[Dict[str, Any]]: List of all chunks
        """
        try:
            # Use scroll to get all points
            points, _ = self.client.scroll(
                collection_name=self.collection_name,
                limit=limit
            )
            
            chunks = []
            for point in points:
                chunks.append({
                    "id": point.id,
                    "payload": point.payload
                })
            
            logger.info(f"Retrieved {len(chunks)} chunks for user {self.user_id}")
            return chunks
            
        except Exception as e:
            logger.error(f"Error listing chunks: {e}")
            raise
    
    def add_chunks_batch(self, chunks_data: List[Dict[str, Any]], chunk_table: Dict[str, Dict[str, str]] = None, mp_logger=None) -> List[str]:
        """
        Add multiple chunks in a batch operation using predefined UUIDs when available.
        
        Args:
            chunks_data (List[Dict[str, Any]]): List of chunks with 'label', 'type' keys and any additional metadata
            chunk_table (Dict[str, Dict[str, str]], optional): Hash table with UUIDs as keys and chunk info as values
            mp_logger: Optional logger for detailed progress tracking
            
        Returns:
            List[str]: List of chunk IDs that were successfully added
        """
        try:
            points = []
            chunk_ids = []
            failed_chunks = []
            
            # Log batch processing start
            logger.info(f"Starting batch processing of {len(chunks_data)} chunks for user {self.user_id}")
            if mp_logger and ProcessingStage:
                mp_logger.log_stage(
                    ProcessingStage.QDRANT_STORAGE,
                    f"Starting embedding generation for {len(chunks_data)} memory nodes",
                    {"total_nodes": len(chunks_data)},
                    progress_increment=0
                )
            
            # Process each chunk
            for i, chunk in enumerate(chunks_data):
                try:
                    chunk_label = chunk['label']
                    
                    # Find the predefined UUID for this chunk by matching labels
                    chunk_id = None
                    if chunk_table:
                        for uuid_key, chunk_info in chunk_table.items():
                            if chunk_info['label'] == chunk_label:
                                chunk_id = uuid_key
                                break
                    
                    # If no predefined UUID found, generate a new one
                    if not chunk_id:
                        chunk_id = str(uuid.uuid4())
                    
                    # Log embedding progress every 5 chunks
                    if mp_logger and ProcessingStage and i % 5 == 0:
                        mp_logger.log_stage(
                            ProcessingStage.QDRANT_STORAGE,
                            f"Generating embeddings: {i+1}/{len(chunks_data)} completed",
                            {
                                "progress": i+1,
                                "total": len(chunks_data),
                                "current_chunk_type": chunk.get('type', 'unknown')
                            },
                            progress_increment=0
                        )
                    
                    # Generate embedding for the label text
                    embedding = self._get_embedding(chunk['label'])
                    
                    # Extract basic fields
                    label = chunk['label']
                    chunk_type = chunk['type']
                    original_label = chunk.get('original_label')
                    
                    # Extract all additional fields (excluding the basic ones)
                    additional_fields = {k: v for k, v in chunk.items() 
                                       if k not in ['label', 'type', 'original_label']}
                    
                    # Create payload with all fields
                    payload = self._create_simple_payload(
                        label=label, 
                        chunk_type=chunk_type, 
                        original_label=original_label,
                        **additional_fields
                    )
                    
                    # Create the point
                    point = PointStruct(
                        id=chunk_id,
                        vector=embedding,
                        payload=payload
                    )
                    points.append(point)
                    chunk_ids.append(chunk_id)
                    
                except Exception as e:
                    logger.error(f"Failed to process chunk {i}: {e}")
                    failed_chunks.append({
                        "index": i,
                        "label": chunk.get('label', 'unknown'),
                        "error": str(e)
                    })
                    # Continue processing other chunks
            
            # Log embedding completion
            if mp_logger and ProcessingStage:
                mp_logger.log_stage(
                    ProcessingStage.QDRANT_STORAGE,
                    f"Embedding generation completed. Successfully processed {len(points)}/{len(chunks_data)} nodes",
                    {
                        "successful_embeddings": len(points),
                        "failed_embeddings": len(failed_chunks),
                        "total_nodes": len(chunks_data)
                    },
                    progress_increment=0
                )
            
            # Batch insert all points
            if points:
                logger.info(f"Inserting {len(points)} points into Qdrant collection '{self.collection_name}'")
                if mp_logger and ProcessingStage:
                    mp_logger.log_stage(
                        ProcessingStage.QDRANT_STORAGE,
                        f"Inserting {len(points)} nodes into Qdrant collection",
                        {"collection_name": self.collection_name},
                        progress_increment=0
                    )
                
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=points
                )
                
                logger.info(f"Successfully added {len(chunk_ids)} chunks in batch for user {self.user_id}")
                
                # Log final storage result
                if mp_logger and ProcessingStage:
                    mp_logger.log_stage(
                        ProcessingStage.QDRANT_STORAGE,
                        f"Successfully stored {len(chunk_ids)} nodes in Qdrant",
                        {
                            "stored_count": len(chunk_ids),
                            "failed_count": len(failed_chunks),
                            "collection_name": self.collection_name
                        },
                        progress_increment=0
                    )
            else:
                logger.warning(f"No valid points to insert for user {self.user_id}")
                if mp_logger and ProcessingStage:
                    mp_logger.log_stage(
                        ProcessingStage.QDRANT_STORAGE,
                        "No valid nodes to store in Qdrant",
                        {"failed_count": len(failed_chunks)},
                        is_error=True,
                        progress_increment=0
                    )
            
            # Log any failures
            if failed_chunks:
                logger.error(f"Failed to process {len(failed_chunks)} chunks: {failed_chunks}")
            
            return chunk_ids
            
        except Exception as e:
            logger.error(f"Error adding chunks in batch: {e}")
            if mp_logger and ProcessingStage:
                mp_logger.log_stage(
                    ProcessingStage.QDRANT_STORAGE,
                    f"Failed to store nodes in Qdrant: {str(e)}",
                    {"error": str(e)},
                    is_error=True,
                    progress_increment=0
                )
            raise

    def search_by_payload(self, payload_key: str, payload_value: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search for chunks that contain a specific value in a given payload field.
        
        Args:
            payload_key (str): The key of the payload to search for
            payload_value (str): The value of the payload to search for
            limit (int): Maximum number of results to return
            
        Returns:
            List[Dict[str, Any]]: List of matching chunks
        """
        try:
            # Create filter for the specified payload field
            payload_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key=payload_key,
                        match=models.MatchValue(value=payload_value)
                    )
                ]
            )
            
            # Search using the filter without vector similarity (using scroll with filter)
            points, _ = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=payload_filter,
                limit=limit,
                with_payload=True
            )
            
            # Format results
            results = []
            for point in points:
                results.append({
                    "id": point.id,
                    "payload": point.payload
                })
            
            logger.info(f"Found {len(results)} chunks with payload key '{payload_key}' and value '{payload_value}' for user: {self.user_id}")
            return results
            
        except Exception as e:
            logger.error(f"Error searching chunks by payload key '{payload_key}' and value '{payload_value}': {e}")
            raise

    def search_entity_in_fields(self, entity_value: str, fields: List[str], limit: int = 20) -> List[Dict[str, Any]]:
        """
        Search for entities across multiple fields using OR condition.
        Optimized method to search in multiple entity fields with a single query.
        
        Args:
            entity_value (str): The entity value to search for
            fields (List[str]): List of field names to search in (e.g., ["Person", "Tool", "Concept", "Emotion"])
            limit (int): Maximum number of results to return
            
        Returns:
            List[Dict[str, Any]]: List of matching records
        """
        try:
            # For now, fallback to the working method with multiple queries
            # This is because Qdrant's OR (should) conditions might not work as expected with array fields
            results = []
            seen_ids = set()
            
            # Search in each field separately
            for field in fields:
                try:
                    # Use the existing search_by_payload method which we know works
                    field_results = self.search_by_payload(
                        payload_key=field,
                        payload_value=entity_value,
                        limit=limit
                    )
                    
                    # Add unique results
                    for result in field_results:
                        if isinstance(result, dict):
                            payload = result.get("payload", {})
                            result_id = result.get("id", payload.get("original_uuid", ""))
                            
                            # Only add nodes that we haven't seen
                            if payload.get("record_type") == "node" and result_id not in seen_ids:
                                seen_ids.add(result_id)
                                results.append(result)
                                
                except Exception as e:
                    logger.debug(f"No results in field {field} for value '{entity_value}': {e}")
                    continue
            
            logger.info(f"Found {len(results)} nodes containing entity '{entity_value}' across fields {fields} for user: {self.user_id}")
            return results
            
        except Exception as e:
            logger.error(f"Error searching entity '{entity_value}' across fields {fields}: {e}")
            return []
    
    def list_all_payload_values(self, payload_key: str = None) -> Dict[str, List[str]]:
        """
        List all unique values for a given payload key, or all payload keys and their values if no key specified.
        
        Args:
            payload_key (str, optional): The specific payload key to get values for. If None, returns all keys and values.
            
        Returns:
            Dict[str, List[str]]: Dictionary with payload keys and their unique values
        """
        try:
            # Get all points in the collection
            points, _ = self.client.scroll(
                collection_name=self.collection_name,
                limit=1000,
                with_payload=True
            )
            
            if payload_key:
                # Extract all unique values for the specific payload key
                unique_values = set()
                for point in points:
                    if payload_key in point.payload:
                        value = point.payload[payload_key]
                        if isinstance(value, list):
                            unique_values.update(value)
                        else:
                            unique_values.add(value)
                
                return {payload_key: list(unique_values)}
            else:
                # Extract all unique values for all payload keys
                all_payload_data = {}
                for point in points:
                    for key, value in point.payload.items():
                        if key not in all_payload_data:
                            all_payload_data[key] = set()
                        
                        if isinstance(value, list):
                            all_payload_data[key].update(value)
                        else:
                            all_payload_data[key].add(value)
                
                # Convert sets to lists
                return {key: list(values) for key, values in all_payload_data.items()}
            
        except Exception as e:
            logger.error(f"Error listing payload values: {e}")
            raise

    def search_by_filter(self, filter_conditions: Dict[str, Any], limit: int = 10, with_vectors: bool = True) -> List[Any]:
        """
        Search for vectors in the collection based on filter conditions.
        
        Args:
            filter_conditions (Dict[str, Any]): Dictionary of filter conditions
            limit (int): Maximum number of results to return
            with_vectors (bool): Whether to include vectors in the results (default: True)
            
        Returns:
            List[Any]: List of search results
        """
        try:
            # Build filter conditions
            filters = []
            for field, value in filter_conditions.items():
                filters.append(models.FieldCondition(
                    key=field,
                    match=models.MatchValue(value=value)
                ))
            
            # Combine filters with AND logic
            filter_obj = models.Filter(
                must=filters
            )
            
            # Search using scroll to get all matching points
            scroll_result = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filter_obj,
                limit=limit,
                with_payload=True,
                with_vectors=with_vectors
            )
            
            # Convert points to objects
            results = []
            for point in scroll_result[0]:  # scroll_result is a tuple (points, next_page_offset)
                result_attrs = {
                    'id': point.id,
                    'payload': point.payload
                }
                # Only include vector if requested
                if with_vectors and hasattr(point, 'vector'):
                    result_attrs['vector'] = point.vector
                else:
                    result_attrs['vector'] = None
                    
                result = type('SearchResult', (), result_attrs)()
                results.append(result)
            
            logger.info(f"Found {len(results)} points matching filter: {filter_conditions}")
            return results
            
        except Exception as e:
            logger.error(f"Error searching by filter: {e}")
            return []
    
    def update_node(self, node_id: str, update_data: Dict[str, Any]) -> bool:
        """
        Update an existing node in Qdrant with new data.
        
        Args:
            node_id (str): The ID of the node to update
            update_data (Dict[str, Any]): Dictionary containing the fields to update
            
        Returns:
            bool: True if update was successful, False otherwise
        """
        try:
            # Prepare the payload update
            payload = {}
            
            # Fields that can be updated
            updateable_fields = [
                "label", "topic", "schema", "is_fact",
                "Person", "Emotion", "Concept", "Tool",
                "start-time-stamp", "end-time-stamp",
                "log-time-stamp", "time-series-note", 
                "time-series-index", "created_at"
            ]
            
            # Add only the fields that are in update_data
            for field in updateable_fields:
                if field in update_data:
                    payload[field] = update_data[field]
            
            # If label is being updated, we need to update the embedding as well
            if "label" in update_data:
                # Generate new embedding for the updated label
                embedding = self._get_embedding(update_data["label"])
                
                # Update both payload and vector
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=[
                        PointStruct(
                            id=node_id,
                            vector=embedding,
                            payload=payload
                        )
                    ]
                )
                logger.info(f"Updated node {node_id} with new label and embedding")
            else:
                # Just update the payload without changing the vector
                self.client.set_payload(
                    collection_name=self.collection_name,
                    payload=payload,
                    points=[node_id]
                )
                logger.info(f"Updated node {node_id} payload fields: {list(payload.keys())}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error updating node {node_id}: {e}")
            return False
    
    def batch_update_nodes(self, updates: List[Dict[str, Any]]) -> Dict[str, bool]:
        """
        Update multiple nodes in batch.
        
        Args:
            updates (List[Dict[str, Any]]): List of update dictionaries, 
                                           each must contain 'id' and other fields to update
            
        Returns:
            Dict[str, bool]: Dictionary mapping node_id to success status
        """
        results = {}
        
        for update in updates:
            if 'id' not in update:
                logger.warning(f"Skipping update without 'id' field: {update}")
                continue
                
            node_id = update['id']
            update_data = {k: v for k, v in update.items() if k != 'id'}
            
            success = self.update_node(node_id, update_data)
            results[node_id] = success
        
        # Log summary
        successful = sum(1 for success in results.values() if success)
        logger.info(f"Batch update completed: {successful}/{len(updates)} nodes updated successfully")
        
        return results
    
    def get_fact_nodes_count(self) -> int:
        """
        Get the total count of fact nodes (is_fact=True) in the collection.
        
        Returns:
            int: Total number of fact nodes for this user
        """
        try:
            # Build filter for fact nodes
            filter_obj = models.Filter(
                must=[
                    models.FieldCondition(
                        key="record_type",
                        match=models.MatchValue(value="node")
                    ),
                    models.FieldCondition(
                        key="is_fact",
                        match=models.MatchValue(value=True)
                    )
                ]
            )
            
            # Use scroll to count all matching points
            scroll_result = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filter_obj,
                limit=10000,  # High limit for counting
                with_payload=False,  # Don't need payload for counting
                with_vectors=False   # Don't need vectors for counting
            )
            
            count = len(scroll_result[0])
            logger.info(f"Found {count} fact nodes for user {self.user_id}")
            return count
            
        except Exception as e:
            logger.error(f"Error counting fact nodes: {e}")
            return 0
    
    # ==================== New Methods for Unified Schema ====================
    
    def store_memory_node(self, node_data: Dict[str, Any]) -> str:
        """
        Store a memory node record in Qdrant.
        
        Args:
            node_data: Dictionary containing node information from current_nodes
            
        Returns:
            str: The ID of the stored node
        """
        try:
            # Use the existing ID from the node data
            node_id = node_data.get('id')
            if not node_id:
                raise ValueError("Node must have an 'id' field")
            
            # Generate embedding from label
            embedding = self._get_embedding(node_data.get('label', ''))
            
            # Create payload with new structure
            payload = self._create_simple_payload(
                label=node_data.get('label', ''),
                record_type="node",
                node_type=node_data.get('node_type', ''),
                source_conversation_id=node_data.get('source_conversation_id', ''),
                original_uuid=node_data.get('original_uuid', ''),
                log_time_stamp=node_data.get('log_time_stamp', ''),
                start_time_stamp=node_data.get('start_time_stamp', ''),
                end_time_stamp=node_data.get('end_time_stamp', ''),
                time_series_note=node_data.get('time_series_note', ''),
                schema=node_data.get('schema', ''),
                topic=node_data.get('topic', ''),
                Person=node_data.get('Person', []),
                Emotion=node_data.get('Emotion', []),
                Concept=node_data.get('Concept', []),
                Tool=node_data.get('Tool', []),
                is_fact=node_data.get('is_fact', False),
                has_time_value=node_data.get('has_time_value', False),
                created_at=datetime.now().isoformat(),
                updated_at=datetime.now().isoformat(),
                processing_version="v2.0"
            )
            
            # Create point
            point = PointStruct(
                id=node_id,
                vector=embedding,
                payload=payload
            )
            
            # Store in Qdrant
            self.client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )
            
            logger.info(f"Stored memory node {node_id} for user {self.user_id}")
            return node_id
            
        except Exception as e:
            logger.error(f"Error storing memory node: {e}")
            raise
    
    def store_schema_record(self, schema_name: str, description: str = "", node_count: int = 0, topic_count: int = 0) -> str:
        """
        Store a schema record in Qdrant.
        
        Args:
            schema_name: Name of the schema
            description: Description of the schema
            node_count: Number of nodes in this schema
            topic_count: Number of topics in this schema
            
        Returns:
            str: The ID of the stored schema
        """
        try:
            # Generate UUID for this schema
            schema_id = str(uuid.uuid4())
            
            # Generate embedding from label + description
            embedding_text = f"{schema_name} {description}" if description else schema_name
            embedding = self._get_embedding(embedding_text)
            
            # Create payload
            payload = self._create_simple_payload(
                label=schema_name,
                record_type="schema",
                description=description,
                node_count=node_count,
                topic_count=topic_count,
                created_at=datetime.now().isoformat(),
                updated_at=datetime.now().isoformat()
            )
            
            # Create point
            point = PointStruct(
                id=schema_id,
                vector=embedding,
                payload=payload
            )
            
            # Store in Qdrant
            self.client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )
            
            logger.info(f"Stored schema '{schema_name}' with ID {schema_id}")
            return schema_id
            
        except Exception as e:
            logger.error(f"Error storing schema record: {e}")
            raise
    
    def store_topic_record(self, topic_name: str, schema: str, node_count: int = 0) -> str:
        """
        Store a topic record in Qdrant.
        
        Args:
            topic_name: Name of the topic
            schema: Parent schema name
            node_count: Number of nodes in this topic
            
        Returns:
            str: The ID of the stored topic
        """
        try:
            # Generate UUID for this topic
            topic_id = str(uuid.uuid4())
            
            # Generate embedding from topic name
            embedding = self._get_embedding(topic_name)
            
            # Create payload
            payload = self._create_simple_payload(
                label=topic_name,
                record_type="topic",
                schema=schema,
                node_count=node_count,
                created_at=datetime.now().isoformat(),
                updated_at=datetime.now().isoformat()
            )
            
            # Create point
            point = PointStruct(
                id=topic_id,
                vector=embedding,
                payload=payload
            )
            
            # Store in Qdrant
            self.client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )
            
            logger.info(f"Stored topic '{topic_name}' under schema '{schema}' with ID {topic_id}")
            return topic_id
            
        except Exception as e:
            logger.error(f"Error storing topic record: {e}")
            raise
    
    def store_entity_record(self, entity_data: Dict[str, Any]) -> str:
        """
        Store an entity record in Qdrant using existing UUID.
        
        Args:
            entity_data: Dictionary containing entity data including:
                - id: Existing UUID for the entity
                - name: Name of the entity
                - entity_type: Type of entity (Person/Emotion/Concept/Tool)
                - frequency: How many times the entity appears (optional)
                - node_count: How many nodes contain this entity (optional)
                - first_mention: Timestamp of first mention (optional)
                - last_mention: Timestamp of last mention (optional)
            
        Returns:
            str: The ID of the stored entity
        """
        try:
            # Use the existing ID from the entity data
            entity_id = entity_data.get('id')
            if not entity_id:
                raise ValueError("Entity must have an 'id' field")
            
            entity_name = entity_data.get('name', '')
            entity_type = entity_data.get('entity_type', '')
            
            # Generate embedding from entity name
            embedding = self._get_embedding(entity_name)
            
            # Create payload
            payload = self._create_simple_payload(
                label=entity_name,
                record_type="entity",
                entity_type=entity_type,
                frequency=entity_data.get('frequency', 0),
                node_count=entity_data.get('node_count', 0),
                first_mention=entity_data.get('first_mention') or datetime.now().isoformat(),
                last_mention=entity_data.get('last_mention') or datetime.now().isoformat(),
                created_at=datetime.now().isoformat(),
                updated_at=datetime.now().isoformat()
            )
            
            # Create point
            point = PointStruct(
                id=entity_id,
                vector=embedding,
                payload=payload
            )
            
            # Store in Qdrant
            self.client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )
            
            logger.info(f"Stored entity '{entity_name}' of type '{entity_type}' with ID {entity_id}")
            return entity_id
            
        except Exception as e:
            logger.error(f"Error storing entity record: {e}")
            raise
    
    def get_all_nodes(self, limit: int = 1000) -> List[Dict[str, Any]]:
        """
        Get all memory node records from the collection.
        
        Args:
            limit: Maximum number of nodes to return
            
        Returns:
            List of node records
        """
        try:
            filter_obj = models.Filter(
                must=[
                    models.FieldCondition(
                        key="record_type",
                        match=models.MatchValue(value="node")
                    )
                ]
            )
            
            points, _ = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filter_obj,
                limit=limit,
                with_payload=True
            )
            
            nodes = []
            for point in points:
                nodes.append({
                    "id": point.id,
                    "payload": point.payload
                })
            
            logger.info(f"Retrieved {len(nodes)} nodes for user {self.user_id}")
            return nodes
            
        except Exception as e:
            logger.error(f"Error getting all nodes: {e}")
            return []
    
    def get_all_schemas(self) -> List[Dict[str, Any]]:
        """
        Get all schema records from the collection.
        
        Returns:
            List of schema records
        """
        try:
            filter_obj = models.Filter(
                must=[
                    models.FieldCondition(
                        key="record_type",
                        match=models.MatchValue(value="schema")
                    )
                ]
            )
            
            points, _ = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filter_obj,
                limit=100,
                with_payload=True
            )
            
            schemas = []
            for point in points:
                schemas.append({
                    "id": point.id,
                    "payload": point.payload
                })
            
            logger.info(f"Retrieved {len(schemas)} schemas for user {self.user_id}")
            return schemas
            
        except Exception as e:
            logger.error(f"Error getting all schemas: {e}")
            return []
    
    def get_all_topics(self, schema: str = None) -> List[Dict[str, Any]]:
        """
        Get all topic records, optionally filtered by schema.
        
        Args:
            schema: Optional schema name to filter by
            
        Returns:
            List of topic records
        """
        try:
            must_conditions = [
                models.FieldCondition(
                    key="record_type",
                    match=models.MatchValue(value="topic")
                )
            ]
            
            if schema:
                must_conditions.append(
                    models.FieldCondition(
                        key="schema",
                        match=models.MatchValue(value=schema)
                    )
                )
            
            filter_obj = models.Filter(must=must_conditions)
            
            points, _ = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filter_obj,
                limit=500,
                with_payload=True
            )
            
            topics = []
            for point in points:
                topics.append({
                    "id": point.id,
                    "payload": point.payload
                })
            
            logger.info(f"Retrieved {len(topics)} topics for user {self.user_id}")
            return topics
            
        except Exception as e:
            logger.error(f"Error getting all topics: {e}")
            return []
    
    def get_all_entities(self, entity_type: str = None) -> List[Dict[str, Any]]:
        """
        Get all entity records, optionally filtered by type.
        
        Args:
            entity_type: Optional entity type to filter by (Person/Emotion/Concept/Tool)
            
        Returns:
            List of entity records
        """
        try:
            must_conditions = [
                models.FieldCondition(
                    key="record_type",
                    match=models.MatchValue(value="entity")
                )
            ]
            
            if entity_type:
                must_conditions.append(
                    models.FieldCondition(
                        key="entity_type",
                        match=models.MatchValue(value=entity_type)
                    )
                )
            
            filter_obj = models.Filter(must=must_conditions)
            
            points, _ = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filter_obj,
                limit=5000,
                with_payload=True
            )
            
            entities = []
            for point in points:
                entities.append({
                    "id": point.id,
                    "payload": point.payload
                })
            
            logger.info(f"Retrieved {len(entities)} entities for user {self.user_id}")
            return entities
            
        except Exception as e:
            logger.error(f"Error getting all entities: {e}")
            return []
    
    def _restore_agent_collection(self, agent_collection_name: str):
        """
        Restore agent collection from pre-generated backup file.
        
        Args:
            agent_collection_name: Name of the agent collection to create (e.g., "user_123_agent")
        """
        try:
            import json
            
            # Try to find the backup file in multiple possible locations
            possible_paths = [
                os.path.join(os.path.dirname(__file__), '..', 'agent_memory', 'agent_qdrant_backup.json'),
                os.path.join(os.path.dirname(__file__), 'agent_qdrant_backup.json'),
                '/Users/jieye/Memory/container/agent_memory/agent_qdrant_backup.json'
            ]
            
            backup_file = None
            for path in possible_paths:
                if os.path.exists(path):
                    backup_file = path
                    break
            
            if not backup_file:
                logger.warning(f"Agent backup file not found in any of the expected locations")
                return False
            
            logger.info(f"Loading agent backup from {backup_file}")
            
            # Load the backup data
            with open(backup_file, 'r', encoding='utf-8') as f:
                backup_data = json.load(f)
            
            # Extract configuration
            collection_config = backup_data.get('collection_config', {})
            vector_size = collection_config.get('vector_size', 1024)
            
            # Create the agent collection
            logger.info(f"Creating agent collection '{agent_collection_name}' with vector size {vector_size}")
            self.client.create_collection(
                collection_name=agent_collection_name,
                vectors_config=VectorParams(
                    size=vector_size,
                    distance=Distance.COSINE
                )
            )
            
            # Create payload indexes for the agent collection
            field_schemas = {
                "record_type": PayloadSchemaType.KEYWORD,
                "label": PayloadSchemaType.TEXT,
                "question": PayloadSchemaType.TEXT,
                "explanation": PayloadSchemaType.TEXT,
                "type": PayloadSchemaType.KEYWORD,
                "level": PayloadSchemaType.KEYWORD,
                "parent": PayloadSchemaType.KEYWORD,
                "created_at": PayloadSchemaType.TEXT,
                "embedding_text": PayloadSchemaType.TEXT
            }
            
            for field_name, field_type in field_schemas.items():
                try:
                    self.client.create_payload_index(
                        collection_name=agent_collection_name,
                        field_name=field_name,
                        field_schema=field_type,
                        wait=True
                    )
                except Exception as e:
                    logger.debug(f"Could not create index for {field_name}: {e}")
            
            # Prepare points for insertion
            points = []
            nodes = backup_data.get('nodes', [])
            
            logger.info(f"Restoring {len(nodes)} nodes to agent collection")
            
            for node in nodes:
                point = PointStruct(
                    id=node['id'],
                    vector=node['vector'],
                    payload=node['payload']
                )
                points.append(point)
            
            # Insert points in batches
            batch_size = 100
            for i in range(0, len(points), batch_size):
                batch = points[i:i+batch_size]
                self.client.upsert(
                    collection_name=agent_collection_name,
                    points=batch
                )
                logger.info(f"Restored batch {i//batch_size + 1}/{(len(points) + batch_size - 1)//batch_size}")
            
            logger.info(f"Successfully restored {len(nodes)} nodes to agent collection '{agent_collection_name}'")
            return True
            
        except Exception as e:
            logger.error(f"Failed to restore agent collection: {e}")
            return False