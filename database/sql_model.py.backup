import uuid
import logging
import psycopg2
import psycopg2.extras
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import os
import json
from openai import OpenAI

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add parent directory to path to enable imports
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# SCHEMA_POOL will be imported lazily when needed to avoid circular imports
SCHEMA_POOL = None

@dataclass
class Schema:
    """
    Data class representing a schema in the knowledge graph.
    Corresponds to the schemas table in PostgreSQL.
    """
    id: Optional[str] = None
    user_id: str = None
    schema_label: str = None
    schema_vector: Optional[List[float]] = None  # PostgreSQL vector(1536) type - OpenAI embeddings
    n_points: Optional[int] = None  # Number of memory nodes associated with this schema
    
    # ⚠️  LEGACY MIGRATION REFERENCE - CAN BE REMOVED IN DEPLOYMENT ⚠️
    # This field is kept for migration purposes only. The new K-means centroids system
    # uses the dedicated 'centroids' table instead of this single centroid column.
    # In deployment environments where migration is not needed, this field can be removed.
    centroids: Optional[List[float]] = None  # LEGACY: Single centroid vector (replaced by centroids table)
    # ⚠️  END LEGACY FIELD ⚠️
    
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    def __post_init__(self):
        """Generate UUID for id if not provided."""
        if self.id is None:
            self.id = str(uuid.uuid4())

@dataclass
class Topic:
    """
    Data class representing a topic in the knowledge graph.
    Corresponds to the topics table in PostgreSQL.
    """
    id: Optional[str] = None
    user_id: str = None
    topic_label: str = None
    topic_vector: Optional[List[float]] = None  # PostgreSQL vector(1536) type - OpenAI embeddings
    n_points: Optional[int] = None  # Number of memory nodes associated with this topic
    
    # ⚠️  LEGACY MIGRATION REFERENCE - CAN BE REMOVED IN DEPLOYMENT ⚠️
    # This field is kept for migration purposes only. The new K-means centroids system
    # uses the dedicated 'centroids' table instead of this single centroid column.
    # In deployment environments where migration is not needed, this field can be removed.
    centroids: Optional[List[float]] = None  # LEGACY: Single centroid vector (replaced by centroids table)
    # ⚠️  END LEGACY FIELD ⚠️
    
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    def __post_init__(self):
        """Generate UUID for id if not provided."""
        if self.id is None:
            self.id = str(uuid.uuid4())

@dataclass
class Subnode:
    """
    Data class representing a subnode in the knowledge graph.
    Corresponds to the subnodes table in PostgreSQL.
    """
    id: Optional[str] = None
    user_id: str = None
    subnode_label: str = None
    subnode_vector: Optional[List[float]] = None  # PostgreSQL vector(1536) type - OpenAI embeddings
    subnode_type: str = None
    parent: Optional[List[str]] = None  # Parent node references as UUID array
    topic_uuid: Optional[List[str]] = None  # Associated topic UUIDs
    schema_uuid: Optional[List[str]] = None  # Associated schema UUIDs
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    def __post_init__(self):
        """Generate UUID for id if not provided."""
        if self.id is None:
            self.id = str(uuid.uuid4())

@dataclass
class Conversation:
    """
    Data class representing a conversation record.
    Corresponds to the conversations table in PostgreSQL.
    
    Audio fields support two formats:
    1. Single base64 string: "base64_encoded_audio_data"
    2. JSON array of fragments: [{"idx": 0, "data": "base64"}, {"idx": 1, "data": "base64"}]
    """
    id: Optional[str] = None
    user_id: str = None
    user_input: str = None
    response: str = None
    timestamp: Optional[datetime] = None
    processed: bool = False
    user_input_audio: Optional[Any] = None  # Base64 string or list of audio fragments
    response_audio: Optional[Any] = None    # Base64 string or list of audio fragments  
    audio_metadata: Optional[Dict[str, Any]] = None  # JSON metadata about audio
    
    def __post_init__(self):
        """Generate UUID for id if not provided."""
        if self.id is None:
            self.id = str(uuid.uuid4())

class SchemaModel:
    """
    Model class for interacting with the schemas table in vector_db.
    Manages its own database connection to postgres-vector.
    
    IMPORTANT: Schema Initialization
    ================================
    When SchemaModel is instantiated, it automatically initializes predefined schema embeddings
    for a "Sample" user (UUID: 00000000-0000-0000-0000-000000000001) if they don't already exist.
    
    This initialization:
    1. Checks if the Sample user already has schemas in the database
    2. If not, generates embeddings for all schemas defined in SCHEMA_POOL (from core.schema_pool)
    3. Inserts these schemas with their embeddings into the database
    
    The SCHEMA_POOL contains 14 predefined life categories in Chinese:
    - 家庭背景与家庭生活, 教育经历, 工作经历, 亲密关系, 身体健康与变化, etc.
    
    This ensures that the system always has a baseline set of schema embeddings available
    for similarity matching, even for new users or fresh installations.
    """
    
    def __init__(self):
        """
        Initialize the SchemaModel with its own database connection.
        
        Note: This constructor automatically calls _initialize_sample_schemas() to ensure
        predefined schema embeddings are available in the database.
        """
        self.host = os.getenv("POSTGRES_VECTOR_HOST", "postgres-vector")
        self.port = 5432
        self.database = "vector_db"
        self.user = "postgres"
        self.table_name = "schemas"
        logger.info(f"SchemaModel initialized for {self.host}:{self.port}/{self.database}")
        
        # Initialize sample schema embeddings if needed
        # This ensures predefined schemas are always available for similarity matching
        self._initialize_sample_schemas()
    
    def _get_connection(self):
        """
        Get a database connection to the vector database.
        
        Returns:
            psycopg2.connection: Database connection
        """
        return psycopg2.connect(
            host=self.host,
            port=self.port,
            database=self.database,
            user=self.user,
            connect_timeout=5
        )
    
    def insert_schema(self, schema: Schema) -> bool:
        """
        Insert a new schema into the database.
        
        Args:
            schema (Schema): The schema object to insert
            
        Returns:
            bool: True if insertion was successful, False otherwise
        """
        insert_query = '''
        INSERT INTO schemas (id, user_id, schema_label, schema_vector, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        '''
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    params = (
                        schema.id,
                        schema.user_id,
                        schema.schema_label,
                        schema.schema_vector,
                        schema.created_at or current_time,
                        current_time
                    )
                    
                    cursor.execute(insert_query, params)
                    conn.commit()
                    logger.info(f"Schema inserted successfully with ID: {schema.id}")
                    return True
                    
        except Exception as e:
            logger.error(f"Error inserting schema: {e}")
            return False
    
    def check_exists_by_label(self, user_id: str, schema_label: str) -> Optional[Schema]:
        """
        Check if a schema already exists for the user with the given label.
        
        Args:
            user_id (str): The user ID
            schema_label (str): The schema label to check
            
        Returns:
            Optional[Schema]: The schema object if found, None otherwise
        """
        select_query = "SELECT * FROM schemas WHERE user_id = %s AND schema_label = %s"
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (user_id, schema_label))
                    result = cursor.fetchone()
                    if result:
                        return self._dict_to_schema(dict(result))
                    return None
                    
        except Exception as e:
            logger.error(f"Error checking schema existence: {e}")
            return None
    
    def similarity_search_schema(self, user_id: str, embedding: List[float], threshold: Optional[float] = 0.85, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search for similar schemas using vector similarity.
        
        Args:
            user_id (str): The user ID
            embedding (List[float]): The embedding vector to search with
            threshold (Optional[float]): Minimum similarity threshold (0-1). If None, all schemas are returned.
            limit (int): Maximum number of results to return
            
        Returns:
            List[Dict[str, Any]]: List of similar schemas with similarity scores
        """
        # Convert embedding to PostgreSQL array format
        embedding_str = '[' + ','.join(map(str, embedding)) + ']'
        
        # Base query
        query_parts = [
            "SELECT id, user_id, schema_label, created_at, updated_at, 1 - (schema_vector <=> %s::vector) as similarity",
            "FROM schemas",
            "WHERE user_id = %s AND schema_vector IS NOT NULL"
        ]
        params = [embedding_str, user_id]

        # Add threshold condition if provided
        if threshold is not None:
            query_parts.append("AND 1 - (schema_vector <=> %s::vector) > %s")
            params.extend([embedding_str, threshold])

        # Add ordering and limit
        query_parts.append("ORDER BY similarity DESC")
        if limit:
            query_parts.append("LIMIT %s")
            params.append(limit)

        similarity_query = " ".join(query_parts)
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    logger.debug(f"Executing schema similarity search query: {cursor.mogrify(similarity_query, tuple(params)).decode('utf-8')}")
                    cursor.execute(similarity_query, tuple(params))
                    results = cursor.fetchall()
                    logger.debug(f"Schema similarity search returned {len(results)} rows from database.")
                    
                    similar_schemas = []
                    for row in results:
                        similar_schemas.append({
                            "id": str(row['id']),
                            "user_id": str(row['user_id']),
                            "schema_label": row['schema_label'],
                            "similarity": float(row['similarity']),
                            "created_at": row['created_at'],
                            "updated_at": row['updated_at']
                        })
                    
                    logger.info(f"Found {len(similar_schemas)} similar schemas for user {user_id} with threshold {threshold}")
                    return similar_schemas
                    
        except Exception as e:
            logger.error(f"Error in similarity search for schemas: {e}")
            return []
    
    def batch_insert_schemas(self, schemas: List[Schema]) -> List[str]:
        """
        Insert multiple schemas in a batch operation.
        
        Args:
            schemas (List[Schema]): List of schema objects to insert
            
        Returns:
            List[str]: List of successfully inserted schema IDs
        """
        if not schemas:
            return []
        
        insert_query = '''
        INSERT INTO schemas (id, user_id, schema_label, schema_vector, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        '''
        
        successful_ids = []
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    for schema in schemas:
                        try:
                            params = (
                                schema.id,
                                schema.user_id,
                                schema.schema_label,
                                schema.schema_vector,
                                schema.created_at or current_time,
                                current_time
                            )
                            cursor.execute(insert_query, params)
                            successful_ids.append(schema.id)
                        except Exception as e:
                            logger.error(f"Error inserting schema {schema.id}: {e}")
                            continue
                    
                    conn.commit()
                    logger.info(f"Batch inserted {len(successful_ids)} schemas successfully")
                    return successful_ids
                    
        except Exception as e:
            logger.error(f"Error in batch insert schemas: {e}")
            return successful_ids
    
    def _generate_schema_embeddings(self) -> Dict[str, List[float]]:
        """
        Generate schema embeddings on-the-fly using OpenAI API.
        
        Returns:
            Dict[str, List[float]]: Dictionary mapping schema names to embeddings
        """
        try:
            # Lazy import to avoid circular dependency
            global SCHEMA_POOL
            if SCHEMA_POOL is None:
                from core.schema_pool import SCHEMA_POOL as imported_pool
                SCHEMA_POOL = imported_pool
                logger.info(f"Successfully imported SCHEMA_POOL with {len(SCHEMA_POOL)} schemas")
            
            # Get OpenAI API key from environment
            api_key = os.getenv('OPENAI_API_KEY')
            if not api_key:
                logger.error("OPENAI_API_KEY not found in environment variables")
                return {}
            
            # Initialize OpenAI client
            client = OpenAI(api_key=api_key)
            schema_embeddings = {}
            
            logger.info("Generating embeddings for predefined schemas...")
            
            # Generate embeddings for each schema in SCHEMA_POOL
            for schema in SCHEMA_POOL:
                try:
                    response = client.embeddings.create(
                        model="text-embedding-3-small",
                        input=schema
                    )
                    embedding = response.data[0].embedding
                    schema_embeddings[schema] = embedding
                    logger.debug(f"Generated embedding for schema: {schema}")
                except Exception as e:
                    logger.error(f"Error generating embedding for schema '{schema}': {e}")
                    continue
            
            logger.info(f"Generated embeddings for {len(schema_embeddings)} schemas")
            return schema_embeddings
            
        except Exception as e:
            logger.error(f"Error generating schema embeddings: {e}")
            return {}
    
    def _initialize_sample_schemas(self):
        """
        Initialize sample schema embeddings if they don't exist.
        Checks if "Sample" user has schemas, if not, inserts them.
        
        This method is automatically called during SchemaModel initialization to ensure
        that predefined schema embeddings are always available in the database.
        
        The Sample user (UUID: 00000000-0000-0000-0000-000000000001) serves as a
        system-wide repository for predefined schema embeddings that can be used
        as a baseline for similarity matching across all users.
        """
        # Use a fixed UUID for the Sample user
        sample_user_id = "00000000-0000-0000-0000-000000000001"
        
        try:
            # Check if Sample user already has schemas
            check_query = "SELECT COUNT(*) FROM schemas WHERE user_id = %s"
            
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(check_query, (sample_user_id,))
                    count = cursor.fetchone()[0]
                    
                    if count > 0:
                        logger.info(f"Sample user already has {count} schemas")
                        return
                    
                    # Generate embeddings on-the-fly
                    embeddings_data = self._generate_schema_embeddings()
                    if not embeddings_data:
                        logger.warning("No embeddings data generated, skipping initialization")
                        return
                    
                    # Insert schemas for Sample user
                    insert_count = 0
                    # SCHEMA_POOL is already loaded in _generate_schema_embeddings
                    for schema_name in SCHEMA_POOL:
                        if schema_name in embeddings_data:
                            schema = Schema(
                                user_id=sample_user_id,
                                schema_label=schema_name,
                                schema_vector=embeddings_data[schema_name]
                            )
                            if self.insert_schema(schema):
                                insert_count += 1
                        else:
                            logger.warning(f"No embedding found for schema: {schema_name}")
                    
                    logger.info(f"Initialized {insert_count} schemas for Sample user")
                    
        except Exception as e:
            logger.error(f"Error initializing sample schemas: {e}")
    
    def _dict_to_schema(self, row_dict: Dict[str, Any]) -> Schema:
        """
        Convert a dictionary row to a Schema object.
        
        Args:
            row_dict (Dict[str, Any]): Dictionary representation of a database row
            
        Returns:
            Schema: Schema object
        """
        if row_dict.get('n_points') is None:
            row_dict['n_points'] = 0
        if row_dict.get('centroids') is None:
            row_dict['centroids'] = []
        return Schema(
            id=str(row_dict.get('id', '')),
            user_id=str(row_dict.get('user_id', '')),
            schema_label=row_dict.get('schema_label', ''),
            schema_vector=row_dict.get('schema_vector'),
            n_points=row_dict.get('n_points'),
            centroids=row_dict.get('centroids'),
            created_at=row_dict.get('created_at'),
            updated_at=row_dict.get('updated_at')
        )

    def get_schema_by_label(self, user_id: str, schema_label: str) -> Optional[Schema]:
        """
        Get a schema by its label for a specific user.
        
        Args:
            user_id (str): The user ID
            schema_label (str): The schema label to find
            
        Returns:
            Optional[Schema]: The schema object if found, None otherwise
        """
        select_query = "SELECT * FROM schemas WHERE user_id = %s AND schema_label = %s"
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (user_id, schema_label))
                    result = cursor.fetchone()
                    if result:
                        return self._dict_to_schema(dict(result))
                    return None
                    
        except Exception as e:
            logger.error(f"Error getting schema by label: {e}")
            return None

    def update_analytics(self, schema_id: str, n_points: int, centroids: List[float]) -> bool:
        """
        Update the analytics fields (n_points and centroids) for a schema.
        
        ⚠️  LEGACY MIGRATION REFERENCE - CAN BE REMOVED IN DEPLOYMENT ⚠️
        This method updates the legacy 'centroids' column in the schemas table.
        The new K-means centroids system uses the dedicated 'centroids' table instead.
        In deployment environments where migration is not needed, this method can be removed
        or modified to not update the legacy centroids column.
        ⚠️  END LEGACY WARNING ⚠️
        
        Args:
            schema_id (str): The schema ID to update
            n_points (int): Number of points/vectors associated with this schema
            centroids (List[float]): Centroid vector for this schema
            
        Returns:
            bool: True if update was successful, False otherwise
        """
        # ⚠️  LEGACY: This query updates the legacy centroids column for migration reference
        update_query = """
        UPDATE schemas 
        SET n_points = %s, centroids = %s, updated_at = %s
        WHERE id = %s
        """
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    params = (
                        n_points,
                        centroids,  # ⚠️  LEGACY: Writing to legacy centroids column
                        current_time,
                        schema_id
                    )
                    
                    cursor.execute(update_query, params)
                    conn.commit()
                    
                    # Check if any rows were affected
                    if cursor.rowcount > 0:
                        logger.info(f"Schema analytics updated successfully for ID: {schema_id}")
                        return True
                    else:
                        logger.warning(f"No schema found with ID: {schema_id}")
                        return False
                        
        except Exception as e:
            logger.error(f"Error updating schema analytics: {e}")
            return False

    # ============================================================================
    # REMOVED: similarity_search_centroids() method
    # ============================================================================
    # This method was removed to eliminate confusion with the new K-means centroids system.
    # The old method searched using 'schemas.centroids' column (single centroid per schema).
    # The new system uses CentroidsModel.similarity_search_centroids() which searches 
    # the dedicated 'centroids' table (multiple centroids per schema via K-means clustering).
    # 
    # All centroids gate functionality now uses:
    # SearchEngine.centroids_gate() → KMeansSearchEngine → CentroidsModel.similarity_search_centroids()
    # ============================================================================

class TopicModel:
    """
    Model class for interacting with the topics table in vector_db.
    Manages its own database connection to postgres-vector.
    """
    
    def __init__(self):
        """
        Initialize the TopicModel with its own database connection.
        """
        self.host = os.getenv("POSTGRES_VECTOR_HOST", "postgres-vector")
        self.port = 5432
        self.database = "vector_db"
        self.user = "postgres"
        self.table_name = "topics"
        logger.info(f"TopicModel initialized for {self.host}:{self.port}/{self.database}")
    
    def _get_connection(self):
        """
        Get a database connection to the vector database.
        
        Returns:
            psycopg2.connection: Database connection
        """
        return psycopg2.connect(
            host=self.host,
            port=self.port,
            database=self.database,
            user=self.user,
            connect_timeout=5
        )
    
    def insert_topic(self, topic: Topic) -> bool:
        """
        Insert a new topic into the database.
        
        Args:
            topic (Topic): The topic object to insert
            
        Returns:
            bool: True if insertion was successful, False otherwise
        """
        insert_query = '''
        INSERT INTO topics (id, user_id, topic_label, topic_vector, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        '''
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    params = (
                        topic.id,
                        topic.user_id,
                        topic.topic_label,
                        topic.topic_vector,
                        topic.created_at or current_time,
                        current_time
                    )
                    
                    cursor.execute(insert_query, params)
                    conn.commit()
                    logger.info(f"Topic inserted successfully with ID: {topic.id}")
                    return True
                    
        except Exception as e:
            logger.error(f"Error inserting topic: {e}")
            return False
    
    def check_exists_by_label(self, user_id: str, topic_label: str) -> Optional[Topic]:
        """
        Check if a topic already exists for the user with the given label.
        
        Args:
            user_id (str): The user ID
            topic_label (str): The topic label to check
            
        Returns:
            Optional[Topic]: The topic object if found, None otherwise
        """
        select_query = "SELECT * FROM topics WHERE user_id = %s AND topic_label = %s"
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (user_id, topic_label))
                    result = cursor.fetchone()
                    if result:
                        return self._dict_to_topic(dict(result))
                    return None
                    
        except Exception as e:
            logger.error(f"Error checking topic existence: {e}")
            return None
    
    def similarity_search_topic(self, user_id: str, embedding: List[float], threshold: Optional[float] = 0.85, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search for similar topics using vector similarity.
        
        Args:
            user_id (str): The user ID
            embedding (List[float]): The embedding vector to search with
            threshold (Optional[float]): Minimum similarity threshold (0-1). If None, all topics are returned.
            limit (int): Maximum number of results to return
            
        Returns:
            List[Dict[str, Any]]: List of similar topics with similarity scores
        """
        # Convert embedding to PostgreSQL array format
        embedding_str = '[' + ','.join(map(str, embedding)) + ']'
        
        # Base query
        query_parts = [
            "SELECT id, user_id, topic_label, created_at, updated_at, 1 - (topic_vector <=> %s::vector) as similarity",
            "FROM topics",
            "WHERE user_id = %s AND topic_vector IS NOT NULL"
        ]
        params = [embedding_str, user_id]

        # Add threshold condition if provided
        if threshold is not None:
            query_parts.append("AND 1 - (topic_vector <=> %s::vector) > %s")
            params.extend([embedding_str, threshold])

        # Add ordering and limit
        query_parts.append("ORDER BY similarity DESC")
        if limit:
            query_parts.append("LIMIT %s")
            params.append(limit)

        similarity_query = " ".join(query_parts)
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    logger.debug(f"Executing topic similarity search query: {cursor.mogrify(similarity_query, tuple(params)).decode('utf-8')}")
                    cursor.execute(similarity_query, tuple(params))
                    results = cursor.fetchall()
                    logger.debug(f"Topic similarity search returned {len(results)} rows from database.")
                    
                    similar_topics = []
                    for row in results:
                        similar_topics.append({
                            "id": str(row['id']),
                            "user_id": str(row['user_id']),
                            "topic_label": row['topic_label'],
                            "similarity": float(row['similarity']),
                            "created_at": row['created_at'],
                            "updated_at": row['updated_at']
                        })
                    
                    logger.info(f"Found {len(similar_topics)} similar topics for user {user_id} with threshold {threshold}")
                    return similar_topics
                    
        except Exception as e:
            logger.error(f"Error in similarity search for topics: {e}")
            return []
    
    def batch_insert_topics(self, topics: List[Topic]) -> List[str]:
        """
        Insert multiple topics in a batch operation.
        
        Args:
            topics (List[Topic]): List of topic objects to insert
            
        Returns:
            List[str]: List of successfully inserted topic IDs
        """
        if not topics:
            return []
        
        insert_query = '''
        INSERT INTO topics (id, user_id, topic_label, topic_vector, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        '''
        
        successful_ids = []
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    for topic in topics:
                        try:
                            params = (
                                topic.id,
                                topic.user_id,
                                topic.topic_label,
                                topic.topic_vector,
                                topic.created_at or current_time,
                                current_time
                            )
                            cursor.execute(insert_query, params)
                            successful_ids.append(topic.id)
                        except Exception as e:
                            logger.error(f"Error inserting topic {topic.id}: {e}")
                            continue
                    
                    conn.commit()
                    logger.info(f"Batch inserted {len(successful_ids)} topics successfully")
                    return successful_ids
                    
        except Exception as e:
            logger.error(f"Error in batch insert topics: {e}")
            return successful_ids
    
    def _dict_to_topic(self, row_dict: Dict[str, Any]) -> Topic:
        """
        Convert a dictionary row to a Topic object.
        
        Args:
            row_dict (Dict[str, Any]): Dictionary representation of a database row
            
        Returns:
            Topic: Topic object
        """
        if row_dict.get('n_points') is None:
            row_dict['n_points'] = 0
        if row_dict.get('centroids') is None:
            row_dict['centroids'] = []
        return Topic(
            id=str(row_dict.get('id', '')),
            user_id=str(row_dict.get('user_id', '')),
            topic_label=row_dict.get('topic_label', ''),
            topic_vector=row_dict.get('topic_vector'),
            n_points=row_dict.get('n_points'),
            centroids=row_dict.get('centroids'),
            created_at=row_dict.get('created_at'),
            updated_at=row_dict.get('updated_at')
        )

    def get_topic_by_label(self, user_id: str, topic_label: str) -> Optional[Topic]:
        """
        Get a topic by its label for a specific user.
        
        Args:
            user_id (str): The user ID
            topic_label (str): The topic label to find
            
        Returns:
            Optional[Topic]: The topic object if found, None otherwise
        """
        select_query = "SELECT * FROM topics WHERE user_id = %s AND topic_label = %s"
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (user_id, topic_label))
                    result = cursor.fetchone()
                    if result:
                        return self._dict_to_topic(dict(result))
                    return None
                    
        except Exception as e:
            logger.error(f"Error getting topic by label: {e}")
            return None

    def update_analytics(self, topic_id: str, n_points: int, centroids: List[float]) -> bool:
        """
        Update the analytics fields (n_points and centroids) for a topic.
        
        ⚠️  LEGACY MIGRATION REFERENCE - CAN BE REMOVED IN DEPLOYMENT ⚠️
        This method updates the legacy 'centroids' column in the topics table.
        The new K-means centroids system uses the dedicated 'centroids' table instead.
        In deployment environments where migration is not needed, this method can be removed
        or modified to not update the legacy centroids column.
        ⚠️  END LEGACY WARNING ⚠️
        
        Args:
            topic_id (str): The topic ID to update
            n_points (int): Number of points/vectors associated with this topic
            centroids (List[float]): Centroid vector for this topic
            
        Returns:
            bool: True if update was successful, False otherwise
        """
        # ⚠️  LEGACY: This query updates the legacy centroids column for migration reference
        update_query = """
        UPDATE topics 
        SET n_points = %s, centroids = %s, updated_at = %s
        WHERE id = %s
        """
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    params = (
                        n_points,
                        centroids,  # ⚠️  LEGACY: Writing to legacy centroids column
                        current_time,
                        topic_id
                    )
                    
                    cursor.execute(update_query, params)
                    conn.commit()
                    
                    # Check if any rows were affected
                    if cursor.rowcount > 0:
                        logger.info(f"Topic analytics updated successfully for ID: {topic_id}")
                        return True
                    else:
                        logger.warning(f"No topic found with ID: {topic_id}")
                        return False
                        
        except Exception as e:
            logger.error(f"Error updating topic analytics: {e}")
            return False
    
    # ============================================================================
    # REMOVED: similarity_search_centroids() method
    # ============================================================================
    # This method was removed to eliminate confusion with the new K-means centroids system.
    # The old method searched using 'topics.centroids' column (single centroid per topic).
    # The new system uses CentroidsModel.similarity_search_centroids() which searches 
    # the dedicated 'centroids' table (multiple centroids per topic via K-means clustering).
    # 
    # All centroids gate functionality now uses:
    # SearchEngine.centroids_gate() → KMeansSearchEngine → CentroidsModel.similarity_search_centroids()
    # ============================================================================

class SubnodeModel:
    """
    Model class for interacting with the subnodes table in vector_db.
    Manages its own database connection to postgres-vector.
    """
    
    def __init__(self):
        """
        Initialize the SubnodeModel with its own database connection.
        """
        self.host = os.getenv("POSTGRES_VECTOR_HOST", "postgres-vector")
        self.port = 5432
        self.database = "vector_db"
        self.user = "postgres"
        self.table_name = "subnodes"
        logger.info(f"SubnodeModel initialized for {self.host}:{self.port}/{self.database}")
    
    def _get_connection(self):
        """
        Get a database connection to the vector database.
        
        Returns:
            psycopg2.connection: Database connection
        """
        return psycopg2.connect(
            host=self.host,
            port=self.port,
            database=self.database,
            user=self.user,
            connect_timeout=5
        )
    
    def insert_subnode(self, subnode: Subnode) -> bool:
        """
        Insert a new subnode into the database.
        
        Args:
            subnode (Subnode): The subnode object to insert
            
        Returns:
            bool: True if insertion was successful, False otherwise
        """
        insert_query = '''
        INSERT INTO subnodes (id, user_id, subnode_label, subnode_vector, subnode_type, 
                             parent, topic_uuid, schema_uuid, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s::uuid[], %s::uuid[], %s::uuid[], %s, %s)
        '''
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    params = (
                        subnode.id,
                        subnode.user_id,
                        subnode.subnode_label,
                        subnode.subnode_vector,
                        subnode.subnode_type,
                        subnode.parent,
                        subnode.topic_uuid,
                        subnode.schema_uuid,
                        subnode.created_at or current_time,
                        current_time
                    )
                    
                    cursor.execute(insert_query, params)
                    conn.commit()
                    logger.info(f"Subnode inserted successfully with ID: {subnode.id}")
                    return True
                    
        except Exception as e:
            logger.error(f"Error inserting subnode: {e}")
            return False
    
    def batch_insert_subnodes(self, subnodes: List[Subnode]) -> List[str]:
        """
        Insert multiple subnodes in a batch operation.
        
        Args:
            subnodes (List[Subnode]): List of subnode objects to insert
            
        Returns:
            List[str]: List of successfully inserted subnode IDs
        """
        if not subnodes:
            return []
        
        insert_query = '''
        INSERT INTO subnodes (id, user_id, subnode_label, subnode_vector, subnode_type, 
                             parent, topic_uuid, schema_uuid, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s::uuid[], %s::uuid[], %s::uuid[], %s, %s)
        '''
        
        successful_ids = []
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    for subnode in subnodes:
                        try:
                            params = (
                                subnode.id,
                                subnode.user_id,
                                subnode.subnode_label,
                                subnode.subnode_vector,
                                subnode.subnode_type,
                                subnode.parent,
                                subnode.topic_uuid,  # This should be cast to uuid[] in SQL
                                subnode.schema_uuid,  # This should be cast to uuid[] in SQL
                                subnode.created_at or current_time,
                                current_time
                            )
                            cursor.execute(insert_query, params)
                            successful_ids.append(subnode.id)
                        except Exception as e:
                            logger.error(f"Error inserting subnode {subnode.id}: {e}")
                            continue
                    
                    conn.commit()
                    logger.info(f"Batch inserted {len(successful_ids)} subnodes successfully")
                    return successful_ids
                    
        except Exception as e:
            logger.error(f"Error in batch insert subnodes: {e}")
            return successful_ids

    def get_subnode_by_id(self, subnode_id: str) -> Optional[Subnode]:
        """
        Retrieve a subnode by its ID.
        
        Args:
            subnode_id (str): The ID of the subnode to retrieve
            
        Returns:
            Optional[Subnode]: The subnode object if found, None otherwise
        """
        select_query = "SELECT * FROM subnodes WHERE id = %s"
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (subnode_id,))
                    result = cursor.fetchone()
                    if result:
                        return self._dict_to_subnode(dict(result))
                    return None
                    
        except Exception as e:
            logger.error(f"Error retrieving subnode by ID {subnode_id}: {e}")
            return None
    
    def get_subnodes_by_user(self, user_id: str, limit: int = 100) -> List[Subnode]:
        """
        Retrieve all subnodes for a specific user.
        
        Args:
            user_id (str): The user ID to filter by
            limit (int): Maximum number of results to return
            
        Returns:
            List[Subnode]: List of subnode objects for the user
        """
        select_query = "SELECT * FROM subnodes WHERE user_id = %s ORDER BY created_at DESC LIMIT %s"
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (user_id, limit))
                    results = cursor.fetchall()
                    return [self._dict_to_subnode(dict(row)) for row in results]
                    
        except Exception as e:
            logger.error(f"Error retrieving subnodes for user {user_id}: {e}")
            return []
    
    def get_subnodes_by_type(self, user_id: str, subnode_type: str, limit: int = 100) -> List[Subnode]:
        """
        Retrieve subnodes by type for a specific user.
        
        Args:
            user_id (str): The user ID to filter by
            subnode_type (str): The subnode type to filter by
            limit (int): Maximum number of results to return
            
        Returns:
            List[Subnode]: List of subnode objects matching the criteria
        """
        select_query = "SELECT * FROM subnodes WHERE user_id = %s AND subnode_type = %s ORDER BY created_at DESC LIMIT %s"
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (user_id, subnode_type, limit))
                    results = cursor.fetchall()
                    return [self._dict_to_subnode(dict(row)) for row in results]
                    
        except Exception as e:
            logger.error(f"Error retrieving subnodes by type {subnode_type} for user {user_id}: {e}")
            return []
    
    def similarity_search_entity(self, user_id: str, embedding: List[float], subnode_type: str, threshold: Optional[float] = 0.85, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search for similar entities using vector similarity, filtered by subnode type.
        
        Args:
            user_id (str): The user ID
            embedding (List[float]): The embedding vector to search with
            subnode_type (str): The entity type to filter by (person, emotion, concept, tool)
            threshold (Optional[float]): Minimum similarity threshold (0-1). If None, all entities are returned.
            limit (int): Maximum number of results to return
            
        Returns:
            List[Dict[str, Any]]: List of similar entities with similarity scores
        """
        # Convert embedding to PostgreSQL array format
        embedding_str = '[' + ','.join(map(str, embedding)) + ']'
        
        # Base query
        query_parts = [
            "SELECT id, user_id, subnode_label, subnode_type, parent, topic_uuid, schema_uuid, created_at, updated_at, 1 - (subnode_vector <=> %s::vector) as similarity",
            "FROM subnodes",
            "WHERE user_id = %s AND subnode_type = %s AND subnode_vector IS NOT NULL"
        ]
        params = [embedding_str, user_id, subnode_type]
        
        # Add threshold condition if provided
        if threshold is not None:
            query_parts.append("AND 1 - (subnode_vector <=> %s::vector) > %s")
            params.extend([embedding_str, threshold])
            
        # Add ordering and limit
        query_parts.append("ORDER BY similarity DESC")
        if limit:
            query_parts.append("LIMIT %s")
            params.append(limit)
            
        similarity_query = " ".join(query_parts)
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    logger.debug(f"Executing entity similarity search query: {cursor.mogrify(similarity_query, tuple(params)).decode('utf-8')}")
                    cursor.execute(similarity_query, tuple(params))
                    results = cursor.fetchall()
                    logger.debug(f"Entity similarity search for type '{subnode_type}' returned {len(results)} rows from database.")
                    
                    similar_entities = []
                    for row in results:
                        similar_entities.append({
                            "id": str(row['id']),
                            "user_id": str(row['user_id']),
                            "subnode_label": row['subnode_label'],
                            "subnode_type": row['subnode_type'],
                            "similarity": float(row['similarity']),
                            "parent": row['parent'],
                            "topic_uuid": row['topic_uuid'],
                            "schema_uuid": row['schema_uuid'],
                            "created_at": row['created_at'],
                            "updated_at": row['updated_at']
                        })
                    
                    logger.info(f"Found {len(similar_entities)} similar entities of type {subnode_type} for user {user_id} with threshold {threshold}")
                    return similar_entities
                    
        except Exception as e:
            logger.error(f"Error in similarity search for entities: {e}")
            return []
    
    def _dict_to_subnode(self, row_dict: Dict[str, Any]) -> Subnode:
        """
        Convert a dictionary row to a Subnode object.
        
        Args:
            row_dict (Dict[str, Any]): Dictionary representation of a database row
            
        Returns:
            Subnode: Subnode object
        """
        return Subnode(
            id=str(row_dict.get('id', '')),
            user_id=str(row_dict.get('user_id', '')),
            subnode_label=row_dict.get('subnode_label', ''),
            subnode_vector=row_dict.get('subnode_vector'),
            subnode_type=row_dict.get('subnode_type', ''),
            parent=row_dict.get('parent'),  # This is now a list
            topic_uuid=row_dict.get('topic_uuid'),  # This is now a list
            schema_uuid=row_dict.get('schema_uuid'),  # This is now a list
            created_at=row_dict.get('created_at'),
            updated_at=row_dict.get('updated_at')
        )

class ConversationModel:
    """
    Model class for interacting with the conversations table in conversation_db.
    Manages its own database connection to postgres-conversation.
    """
    
    def __init__(self):
        """
        Initialize the ConversationModel with its own database connection.
        """
        self.host = os.getenv("POSTGRES_CONVERSATION_HOST", "postgres-conversation")
        self.port = 5432
        self.database = "conversation_db"
        self.user = "postgres"
        self.table_name = "conversations"
        logger.info(f"ConversationModel initialized for {self.host}:{self.port}/{self.database}")
    
    def _get_connection(self):
        """
        Get a database connection to the conversation database.
        
        Returns:
            psycopg2.connection: Database connection
        """
        return psycopg2.connect(
            host=self.host,
            port=self.port,
            database=self.database,
            user=self.user,
            connect_timeout=5
        )
    
    def insert_conversation(self, conversation: Conversation) -> bool:
        """
        Insert a new conversation into the database.
        
        Args:
            conversation (Conversation): The conversation object to insert
            
        Returns:
            bool: True if insertion was successful, False otherwise
        """
        insert_query = '''
        INSERT INTO conversations (id, user_id, user_input, response, timestamp, processed, 
                                  user_input_audio, response_audio, audio_metadata)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        '''
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    
                    # Convert audio_metadata dict to JSON if present
                    audio_metadata_json = None
                    if conversation.audio_metadata:
                        audio_metadata_json = json.dumps(conversation.audio_metadata)
                    
                    # Handle audio data - can be string or list of fragments
                    response_audio_data = conversation.response_audio
                    if isinstance(response_audio_data, list):
                        # Convert list of audio fragments to JSON string
                        response_audio_data = json.dumps(response_audio_data)
                    
                    user_input_audio_data = conversation.user_input_audio
                    if isinstance(user_input_audio_data, list):
                        # Convert list of audio fragments to JSON string
                        user_input_audio_data = json.dumps(user_input_audio_data)
                    
                    params = (
                        conversation.id,
                        conversation.user_id,
                        conversation.user_input,
                        conversation.response,
                        conversation.timestamp or current_time,
                        conversation.processed,
                        user_input_audio_data,
                        response_audio_data,
                        audio_metadata_json
                    )
                    
                    cursor.execute(insert_query, params)
                    conn.commit()
                    
                    # Log if audio was included
                    if conversation.response_audio:
                        logger.info(f"Conversation with audio inserted successfully with ID: {conversation.id}")
                    else:
                        logger.info(f"Conversation inserted successfully with ID: {conversation.id}")
                    return True
                    
        except Exception as e:
            logger.error(f"Error inserting conversation: {e}")
            return False
    
    def get_conversation_by_id(self, conversation_id: str) -> Optional[Conversation]:
        """
        Retrieve a conversation by its ID.
        
        Args:
            conversation_id (str): The ID of the conversation to retrieve
            
        Returns:
            Optional[Conversation]: The conversation object if found, None otherwise
        """
        select_query = "SELECT * FROM conversations WHERE id = %s"
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (conversation_id,))
                    result = cursor.fetchone()
                    if result:
                        return self._dict_to_conversation(dict(result))
                    return None
                    
        except Exception as e:
            logger.error(f"Error retrieving conversation by ID {conversation_id}: {e}")
            return None
    
    def get_conversations_by_user(self, user_id: str, limit: int = 100) -> List[Conversation]:
        """
        Retrieve all conversations for a specific user.
        
        Args:
            user_id (str): The user ID to filter by
            limit (int): Maximum number of results to return
            
        Returns:
            List[Conversation]: List of conversation objects for the user
        """
        select_query = "SELECT * FROM conversations WHERE user_id = %s ORDER BY timestamp DESC LIMIT %s"
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (user_id, limit))
                    results = cursor.fetchall()
                    return [self._dict_to_conversation(dict(row)) for row in results]
                    
        except Exception as e:
            logger.error(f"Error retrieving conversations for user {user_id}: {e}")
            return []
    
    def get_recent_conversations(self, user_id: str, hours: int = 24, limit: int = 100) -> List[Conversation]:
        """
        Retrieve recent conversations for a specific user.
        
        Args:
            user_id (str): The user ID to filter by
            hours (int): Number of hours to look back
            limit (int): Maximum number of results to return
            
        Returns:
            List[Conversation]: List of recent conversation objects for the user
        """
        select_query = '''
        SELECT * FROM conversations 
        WHERE user_id = %s 
        AND timestamp >= NOW() - INTERVAL '%s hours' 
        ORDER BY timestamp DESC 
        LIMIT %s
        '''
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (user_id, hours, limit))
                    results = cursor.fetchall()
                    return [self._dict_to_conversation(dict(row)) for row in results]
                    
        except Exception as e:
            logger.error(f"Error retrieving recent conversations for user {user_id}: {e}")
            return []
    
    def _dict_to_conversation(self, row_dict: Dict[str, Any]) -> Conversation:
        """
        Convert a dictionary row to a Conversation object.
        
        Args:
            row_dict (Dict[str, Any]): Dictionary representation of a database row
            
        Returns:
            Conversation: Conversation object
        """
        # Parse audio_metadata from JSON if present
        audio_metadata = None
        if row_dict.get('audio_metadata'):
            try:
                audio_metadata = json.loads(row_dict['audio_metadata']) if isinstance(row_dict['audio_metadata'], str) else row_dict['audio_metadata']
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse audio_metadata for conversation {row_dict.get('id')}")
        
        # Parse response_audio - can be JSON array of fragments or single base64 string
        response_audio = row_dict.get('response_audio')
        if response_audio and isinstance(response_audio, str):
            # Check if it's a JSON array
            if response_audio.startswith('['):
                try:
                    response_audio = json.loads(response_audio)
                except json.JSONDecodeError:
                    # Keep as string if not valid JSON
                    pass
        
        # Parse user_input_audio - can be JSON array of fragments or single base64 string
        user_input_audio = row_dict.get('user_input_audio')
        if user_input_audio and isinstance(user_input_audio, str):
            # Check if it's a JSON array
            if user_input_audio.startswith('['):
                try:
                    user_input_audio = json.loads(user_input_audio)
                except json.JSONDecodeError:
                    # Keep as string if not valid JSON
                    pass
        
        return Conversation(
            id=str(row_dict.get('id', '')),
            user_id=str(row_dict.get('user_id', '')),
            user_input=row_dict.get('user_input', ''),
            response=row_dict.get('response', ''),
            timestamp=row_dict.get('timestamp'),
            processed=row_dict.get('processed', False),
            user_input_audio=user_input_audio,
            response_audio=response_audio,
            audio_metadata=audio_metadata
        )

    def get_unprocessed_conversations(self, user_id: str, limit: int = 20) -> List[Conversation]:
        """
        Retrieve oldest unprocessed conversations for a specific user.
        
        Args:
            user_id (str): The user ID to filter by
            limit (int): Maximum number of results to return
            
        Returns:
            List[Conversation]: List of unprocessed conversation objects for the user
        """
        select_query = '''
        SELECT * FROM conversations 
        WHERE user_id = %s AND processed = FALSE 
        ORDER BY timestamp ASC 
        LIMIT %s
        '''
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (user_id, limit))
                    results = cursor.fetchall()
                    return [self._dict_to_conversation(dict(row)) for row in results]
                    
        except Exception as e:
            logger.error(f"Error retrieving unprocessed conversations for user {user_id}: {e}")
            return []

    def mark_conversations_processed(self, conversation_ids: List[str]) -> bool:
        """
        Mark specific conversations as processed.
        
        Args:
            conversation_ids (List[str]): List of conversation IDs to mark as processed
            
        Returns:
            bool: True if marking was successful, False otherwise
        """
        if not conversation_ids:
            return True
            
        # Convert string IDs to UUIDs for PostgreSQL compatibility
        update_query = '''
        UPDATE conversations 
        SET processed = TRUE 
        WHERE id = ANY(%s::uuid[])
        '''
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(update_query, (conversation_ids,))
                    conn.commit()
                    logger.info(f"Marked {len(conversation_ids)} conversations as processed")
                    return True
                    
        except Exception as e:
            logger.error(f"Error marking conversations as processed: {e}")
            return False

    def get_user_conversation_statistics(self) -> Dict[str, Any]:
        """
        Get comprehensive conversation statistics per user.
        
        Returns:
            Dict[str, Any]: Dictionary containing user statistics with the following structure:
                {
                    'total_users': int,
                    'total_conversations': int,
                    'user_stats': [
                        {
                            'user_id': str,
                            'conversation_count': int,
                            'unprocessed_conversations': int,
                            'processed_conversations': int,
                            'first_conversation': datetime,
                            'last_conversation': datetime,
                            'avg_conversation_length': float
                        }
                    ],
                    'last_updated': datetime
                }
        """
        statistics_query = '''
        SELECT 
            user_id,
            COUNT(*) as conversation_count,
            COUNT(CASE WHEN processed = FALSE THEN 1 END) as unprocessed_conversations,
            COUNT(CASE WHEN processed = TRUE THEN 1 END) as processed_conversations,
            MIN(timestamp) as first_conversation,
            MAX(timestamp) as last_conversation,
            AVG(LENGTH(user_input) + LENGTH(response)) as avg_conversation_length
        FROM conversations
        GROUP BY user_id
        ORDER BY conversation_count DESC
        '''
        
        total_count_query = '''
        SELECT 
            COUNT(*) as total_conversations,
            COUNT(DISTINCT user_id) as total_users
        FROM conversations
        '''
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    # Get total counts
                    cursor.execute(total_count_query)
                    total_result = cursor.fetchone()
                    total_conversations = total_result['total_conversations'] if total_result else 0
                    total_users = total_result['total_users'] if total_result else 0
                    
                    # Get user statistics
                    cursor.execute(statistics_query)
                    results = cursor.fetchall()
                    
                    user_stats = []
                    for row in results:
                        user_stats.append({
                            'user_id': str(row['user_id']),
                            'conversation_count': int(row['conversation_count']),
                            'unprocessed_conversations': int(row['unprocessed_conversations']),
                            'processed_conversations': int(row['processed_conversations']),
                            'first_conversation': row['first_conversation'],
                            'last_conversation': row['last_conversation'],
                            'avg_conversation_length': float(row['avg_conversation_length']) if row['avg_conversation_length'] else 0.0
                        })
                    
                    statistics = {
                        'total_users': total_users,
                        'total_conversations': total_conversations,
                        'user_stats': user_stats,
                        'last_updated': datetime.now()
                    }
                    
                    logger.info(f"User conversation statistics retrieved: {total_users} users, {total_conversations} conversations")
                    return statistics
                    
        except Exception as e:
            logger.error(f"Error retrieving user conversation statistics: {e}")
            return {
                'total_users': 0,
                'total_conversations': 0,
                'user_stats': [],
                'last_updated': datetime.now(),
                'error': str(e)
            }