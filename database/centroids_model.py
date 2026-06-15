"""
Centroids Database Model Module
==============================
Database model for storing multiple k-means centroids per topic/schema.
Supports the new k-means centroid system with multiple cluster centers.
"""

import uuid
import logging
import psycopg2
import psycopg2.extras
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import os
import json
import numpy as np

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class Centroid:
    """
    Data class representing a single centroid in the k-means system.
    """
    id: Optional[str] = None
    user_id: str = None  # User ID for filtering
    parent_id: str = None  # References topic or schema ID
    parent_type: str = None  # 'topic' or 'schema'
    parent_label: str = None  # Topic or schema label for convenience
    cluster_id: int = None  # Cluster index (0, 1, 2, ...)
    centroid: Optional[List[float]] = None  # The centroid vector
    n_points: int = 0  # Number of nodes in this cluster
    inertia: float = 0.0  # Within-cluster sum of squares
    silhouette_score: float = 0.0  # Silhouette score for this cluster
    is_active: bool = True  # Whether this centroid is currently active
    algorithm_config: Optional[Dict[str, Any]] = None  # K-means algorithm configuration
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    def __post_init__(self):
        """Generate UUID for id if not provided."""
        if self.id is None:
            self.id = str(uuid.uuid4())


@dataclass
class CentroidCluster:
    """
    Data class representing a complete clustering result for a topic/schema.
    """
    parent_id: str
    parent_type: str
    parent_label: str
    k: int
    centroids: List[Centroid]
    total_nodes: int
    total_inertia: float
    silhouette_score: float
    convergence_iterations: int
    processing_time_ms: float
    created_at: datetime
    updated_at: datetime


class CentroidsModel:
    """
    Database model for managing k-means centroids.
    
    This model handles storage and retrieval of multiple centroids per topic/schema,
    supporting the new k-means clustering system.
    """
    
    def __init__(self):
        """Initialize the CentroidsModel with database connection."""
        # Use conversation database instead of vector database
        self.host = os.getenv("POSTGRES_CONVERSATION_HOST", "postgres-conversation")
        self.port = 5432
        self.database = "conversation_db"
        self.user = "postgres"
        self.password = os.getenv("POSTGRES_CONVERSATION_PASSWORD", "")
        self.table_name = "centroids"
        logger.info(f"CentroidsModel initialized for {self.host}:{self.port}/{self.database}")
    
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
            password=self.password,
            connect_timeout=5
        )
    
    def create_table(self):
        """
        Create the centroids table if it doesn't exist.
        This method is used for initial setup and migrations.
        """
        create_query = """
        CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
        
        CREATE TABLE IF NOT EXISTS centroids (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id UUID NOT NULL,
            parent_id VARCHAR(255) NOT NULL,  -- Changed from UUID to VARCHAR for label-based IDs
            parent_type VARCHAR(20) NOT NULL CHECK (parent_type IN ('topic', 'schema')),
            parent_label TEXT NOT NULL,
            cluster_id INTEGER NOT NULL,
            centroid TEXT NOT NULL,  -- Store as JSON text since conversation DB may not have vector type
            n_points INTEGER DEFAULT 0,
            inertia FLOAT DEFAULT 0.0,
            silhouette_score FLOAT DEFAULT 0.0,
            is_active BOOLEAN DEFAULT TRUE,
            algorithm_config JSONB DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            
            -- Ensure one centroid per cluster per parent
            UNIQUE(parent_id, cluster_id)
        );
        """
        
        # Create indexes for performance
        index_queries = [
            "CREATE INDEX IF NOT EXISTS idx_centroids_user_id ON centroids(user_id);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_parent_id ON centroids(parent_id);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_parent_type ON centroids(parent_type);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_parent_label ON centroids(parent_label);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_cluster_id ON centroids(cluster_id);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_n_points ON centroids(n_points);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_is_active ON centroids(is_active);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_created_at ON centroids(created_at);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_updated_at ON centroids(updated_at);",
            # Removed vector index since we're storing as TEXT
            "CREATE INDEX IF NOT EXISTS idx_centroids_user_parent ON centroids(user_id, parent_id);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_user_type_label ON centroids(user_id, parent_type, parent_label);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_active_user_type ON centroids(user_id, parent_type, is_active);",
            "CREATE INDEX IF NOT EXISTS idx_centroids_parent_cluster ON centroids(parent_id, cluster_id, is_active);"
        ]
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    # Create table
                    cursor.execute(create_query)
                    
                    # Create indexes
                    for index_query in index_queries:
                        cursor.execute(index_query)
                    
                    conn.commit()
                    logger.info("Centroids table and indexes created successfully")
        except Exception as e:
            logger.error(f"Error creating centroids table: {e}")
            raise
    
    def insert_centroid(self, centroid: Centroid) -> bool:
        """
        Insert a single centroid into the database.
        
        Args:
            centroid: The centroid object to insert
            
        Returns:
            bool: True if insertion was successful, False otherwise
        """
        insert_query = """
        INSERT INTO centroids 
        (id, user_id, parent_id, parent_type, parent_label, cluster_id, centroid, 
         n_points, inertia, silhouette_score, is_active, algorithm_config, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    # Convert centroid vector to JSON string
                    centroid_json = json.dumps(centroid.centroid) if isinstance(centroid.centroid, list) else centroid.centroid
                    params = (
                        centroid.id,
                        centroid.user_id,
                        centroid.parent_id,
                        centroid.parent_type,
                        centroid.parent_label,
                        centroid.cluster_id,
                        centroid_json,  # Store as JSON string
                        centroid.n_points,
                        centroid.inertia,
                        centroid.silhouette_score,
                        centroid.is_active,
                        json.dumps(centroid.algorithm_config or {}),
                        centroid.created_at or current_time,
                        current_time
                    )
                    
                    cursor.execute(insert_query, params)
                    conn.commit()
                    logger.info(f"Centroid inserted successfully: {centroid.parent_type}/{centroid.parent_label}/cluster_{centroid.cluster_id}")
                    return True
        except Exception as e:
            logger.error(f"Error inserting centroid: {e}")
            return False
    
    def batch_insert_centroids(self, centroids: List[Centroid]) -> List[str]:
        """
        Insert multiple centroids in a batch operation.
        
        Args:
            centroids: List of centroid objects to insert
            
        Returns:
            List[str]: List of successfully inserted centroid IDs
        """
        if not centroids:
            return []
        
        insert_query = """
        INSERT INTO centroids 
        (id, user_id, parent_id, parent_type, parent_label, cluster_id, centroid, 
         n_points, inertia, silhouette_score, is_active, algorithm_config, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (parent_id, cluster_id) DO UPDATE SET
            parent_label = EXCLUDED.parent_label,
            centroid = EXCLUDED.centroid,
            n_points = EXCLUDED.n_points,
            inertia = EXCLUDED.inertia,
            silhouette_score = EXCLUDED.silhouette_score,
            is_active = EXCLUDED.is_active,
            algorithm_config = EXCLUDED.algorithm_config,
            updated_at = EXCLUDED.updated_at
        """
        
        successful_ids = []
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    current_time = datetime.now()
                    
                    params_list = []
                    for centroid in centroids:
                        # Convert centroid vector to JSON string
                        centroid_json = json.dumps(centroid.centroid) if isinstance(centroid.centroid, list) else centroid.centroid
                        params_list.append((
                            centroid.id,
                            centroid.user_id,
                            centroid.parent_id,
                            centroid.parent_type,
                            centroid.parent_label,
                            centroid.cluster_id,
                            centroid_json,  # Store as JSON string
                            centroid.n_points,
                            centroid.inertia,
                            centroid.silhouette_score,
                            centroid.is_active,
                            json.dumps(centroid.algorithm_config or {}),
                            centroid.created_at or current_time,
                            current_time
                        ))
                    
                    psycopg2.extras.execute_batch(cursor, insert_query, params_list)
                    
                    successful_ids = [c.id for c in centroids]
                    
                    conn.commit()
                    logger.info(f"Batch upserted {len(successful_ids)} centroids successfully")
                    return successful_ids
        except Exception as e:
            logger.error(f"Error in batch insert centroids: {e}")
            return successful_ids
    
    def get_centroids_by_parent(self, parent_id: str, parent_type: str) -> List[Centroid]:
        """
        Get all centroids for a specific parent (topic or schema).
        
        Args:
            parent_id: Parent topic or schema ID
            parent_type: 'topic' or 'schema'
            
        Returns:
            List[Centroid]: List of centroids for the parent
        """
        select_query = """
        SELECT * FROM centroids 
        WHERE parent_id = %s AND parent_type = %s
        ORDER BY cluster_id ASC
        """
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(select_query, (parent_id, parent_type))
                    results = cursor.fetchall()
                    return [self._dict_to_centroid(dict(row)) for row in results]
        except Exception as e:
            logger.error(f"Error getting centroids for {parent_type} {parent_id}: {e}")
            return []
    
    def get_centroid_cluster(self, parent_id: str, parent_type: str) -> Optional[CentroidCluster]:
        """
        Get complete clustering information for a parent.
        
        Args:
            parent_id: Parent topic or schema ID
            parent_type: 'topic' or 'schema'
            
        Returns:
            Optional[CentroidCluster]: Complete clustering result or None if not found
        """
        centroids = self.get_centroids_by_parent(parent_id, parent_type)
        
        if not centroids:
            return None
        
        # Calculate aggregate statistics
        total_nodes = sum(c.n_points for c in centroids)
        total_inertia = sum(c.inertia for c in centroids)
        k = len(centroids)
        
        # Use the first centroid's metadata for parent info
        first_centroid = centroids[0]
        
        # For now, we don't store silhouette score and convergence iterations
        # These could be added to the database schema in the future
        return CentroidCluster(
            parent_id=parent_id,
            parent_type=parent_type,
            parent_label=first_centroid.parent_label,
            k=k,
            centroids=centroids,
            total_nodes=total_nodes,
            total_inertia=total_inertia,
            silhouette_score=0.0,  # Not stored yet
            convergence_iterations=0,  # Not stored yet
            processing_time_ms=0.0,  # Not stored yet
            created_at=min(c.created_at for c in centroids),
            updated_at=max(c.updated_at for c in centroids)
        )
    
    def similarity_search_centroids(self, user_id: str, query_embedding: List[float], 
                                  parent_type: str, threshold: float = 0.5, 
                                  limit: int = 100, centroids_logger=None) -> List[Dict[str, Any]]:
        """
        Search for similar centroids using vector similarity.
        Note: Since centroids are stored as JSON text, we need to compute similarity in Python.
        
        Args:
            user_id: User ID to filter results
            query_embedding: Query embedding vector
            parent_type: 'topic' or 'schema'
            threshold: Minimum similarity threshold
            limit: Maximum number of results
            centroids_logger: Optional CentroidsGateLogger instance for logging
            
        Returns:
            List[Dict[str, Any]]: List of similar centroids with similarity scores
        """
        import time
        
        # 记录数据库查询开始
        db_start_time = time.time()
        
        # Get all centroids for the user and parent type
        query = """
        SELECT 
            c.id,
            c.parent_id,
            c.parent_label,
            c.cluster_id,
            c.centroid,
            c.n_points,
            c.inertia,
            c.silhouette_score,
            c.created_at,
            c.updated_at
        FROM centroids c
        WHERE c.user_id = %s 
        AND c.parent_type = %s
        AND c.is_active = true
        """
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(query, (user_id, parent_type))
                    results = cursor.fetchall()
                    
                    # 记录数据库查询结束
                    db_end_time = time.time()
                    db_query_time = db_end_time - db_start_time
                    
                    if centroids_logger:
                        centroids_logger.log_db_query_time(db_query_time)
                    
                    # Compute similarities in Python
                    similarity_start_time = time.time()
                    
                    # Convert query embedding to numpy array
                    query_vec = np.array(query_embedding)
                    query_norm = np.linalg.norm(query_vec)
                    
                    scored_results = []
                    for row in results:
                        # Parse centroid vector from JSON
                        centroid_json = row['centroid']
                        if isinstance(centroid_json, str):
                            try:
                                centroid_vec = np.array(json.loads(centroid_json))
                            except json.JSONDecodeError:
                                logger.warning(f"Failed to parse centroid JSON for id {row['id']}")
                                continue
                        else:
                            centroid_vec = np.array(centroid_json)
                        
                        # Compute cosine similarity
                        centroid_norm = np.linalg.norm(centroid_vec)
                        if query_norm > 0 and centroid_norm > 0:
                            similarity = np.dot(query_vec, centroid_vec) / (query_norm * centroid_norm)
                            
                            # Filter by threshold
                            if similarity >= threshold:
                                scored_results.append({
                                    'id': str(row['id']),
                                    'parent_id': str(row['parent_id']),
                                    'parent_label': row['parent_label'],
                                    'cluster_id': row['cluster_id'],
                                    'similarity': float(similarity),
                                    'n_points': row['n_points'],
                                    'inertia': row['inertia'],
                                    'silhouette_score': row['silhouette_score'],
                                    'created_at': row['created_at'].isoformat() if row['created_at'] else None,
                                    'updated_at': row['updated_at'].isoformat() if row['updated_at'] else None
                                })
                    
                    # Sort by similarity (descending) and limit results
                    scored_results.sort(key=lambda x: x['similarity'], reverse=True)
                    scored_results = scored_results[:limit]
                    
                    # 记录相似度计算结束
                    similarity_end_time = time.time()
                    similarity_compute_time = similarity_end_time - similarity_start_time
                    
                    if centroids_logger:
                        centroids_logger.log_similarity_compute_time(similarity_compute_time)
                        centroids_logger.log_filtered_count(len(scored_results))
                    
                    return scored_results
                    
        except Exception as e:
            logger.error(f"Error searching centroids: {e}")
            if centroids_logger:
                centroids_logger.log_error(str(e))
            return []
    
    def delete_centroids_by_parent(self, parent_id: str, parent_type: str) -> int:
        """
        Delete all centroids for a specific parent.
        
        Args:
            parent_id: Parent topic or schema ID
            parent_type: 'topic' or 'schema'
            
        Returns:
            int: Number of centroids deleted
        """
        delete_query = """
        DELETE FROM centroids 
        WHERE parent_id = %s AND parent_type = %s
        """
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(delete_query, (parent_id, parent_type))
                    deleted_count = cursor.rowcount
                    conn.commit()
                    logger.info(f"Deleted {deleted_count} centroids for {parent_type} {parent_id}")
                    return deleted_count
        except Exception as e:
            logger.error(f"Error deleting centroids: {e}")
            return 0
    
    def update_centroid_status(self, centroid_id: str, is_active: bool) -> bool:
        """
        Update the active status of a centroid.
        
        Args:
            centroid_id: Centroid ID
            is_active: New active status
            
        Returns:
            bool: True if update was successful, False otherwise
        """
        update_query = """
        UPDATE centroids 
        SET is_active = %s, updated_at = %s
        WHERE id = %s
        """
        
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(update_query, (is_active, datetime.now(), centroid_id))
                    conn.commit()
                    if cursor.rowcount > 0:
                        logger.info(f"Updated centroid {centroid_id} status to {is_active}")
                        return True
                    return False
        except Exception as e:
            logger.error(f"Error updating centroid status: {e}")
            return False
    
    def get_user_statistics(self, user_id: str) -> Dict[str, Any]:
        """
        Get centroid statistics for a user.
        
        Args:
            user_id: User ID
            
        Returns:
            Dict[str, Any]: Statistics including counts and averages
        """
        stats_query = """
        SELECT 
            parent_type,
            COUNT(DISTINCT parent_id) as parent_count,
            COUNT(*) as centroid_count,
            AVG(n_points) as avg_points_per_cluster,
            SUM(n_points) as total_points,
            AVG(inertia) as avg_inertia,
            AVG(silhouette_score) as avg_silhouette_score
        FROM centroids
        WHERE user_id = %s AND is_active = true
        GROUP BY parent_type
        """
        
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                    cursor.execute(stats_query, (user_id,))
                    results = cursor.fetchall()
                    
                    statistics = {
                        'user_id': user_id,
                        'topic_stats': None,
                        'schema_stats': None,
                        'total_centroids': 0,
                        'total_points': 0
                    }
                    
                    for row in results:
                        stats = {
                            'parent_count': row['parent_count'],
                            'centroid_count': row['centroid_count'],
                            'avg_points_per_cluster': float(row['avg_points_per_cluster']) if row['avg_points_per_cluster'] else 0,
                            'total_points': row['total_points'],
                            'avg_inertia': float(row['avg_inertia']) if row['avg_inertia'] else 0,
                            'avg_silhouette_score': float(row['avg_silhouette_score']) if row['avg_silhouette_score'] else 0
                        }
                        
                        if row['parent_type'] == 'topic':
                            statistics['topic_stats'] = stats
                        else:
                            statistics['schema_stats'] = stats
                        
                        statistics['total_centroids'] += row['centroid_count']
                        statistics['total_points'] += row['total_points']
                    
                    return statistics
                    
        except Exception as e:
            logger.error(f"Error getting user statistics: {e}")
            return {}
    
    def _dict_to_centroid(self, row_dict: Dict[str, Any]) -> Centroid:
        """
        Convert a dictionary row to a Centroid object.
        
        Args:
            row_dict: Dictionary representation of a database row
            
        Returns:
            Centroid: Centroid object
        """
        # Parse algorithm_config from JSON if it exists
        algorithm_config = row_dict.get('algorithm_config', {})
        if isinstance(algorithm_config, str):
            try:
                algorithm_config = json.loads(algorithm_config)
            except json.JSONDecodeError:
                algorithm_config = {}
        
        # Parse centroid from JSON if it's stored as text
        centroid_vector = row_dict.get('centroid')
        if isinstance(centroid_vector, str):
            try:
                centroid_vector = json.loads(centroid_vector)
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse centroid JSON for id {row_dict.get('id')}")
                centroid_vector = []
        
        return Centroid(
            id=str(row_dict.get('id', '')),
            user_id=str(row_dict.get('user_id', '')),
            parent_id=str(row_dict.get('parent_id', '')),
            parent_type=row_dict.get('parent_type', ''),
            parent_label=row_dict.get('parent_label', ''),
            cluster_id=row_dict.get('cluster_id', 0),
            centroid=centroid_vector,  # Now properly parsed from JSON
            n_points=row_dict.get('n_points', 0),
            inertia=row_dict.get('inertia', 0.0),
            silhouette_score=row_dict.get('silhouette_score', 0.0),
            is_active=row_dict.get('is_active', True),
            algorithm_config=algorithm_config,
            created_at=row_dict.get('created_at'),
            updated_at=row_dict.get('updated_at')
        )
    
    def cleanup_orphaned_centroids(self) -> int:
        """
        Remove centroids that reference non-existent topics or schemas.
        Note: In the new architecture, we don't have topics/schemas tables,
        so this method is kept for compatibility but doesn't do anything.
        
        Returns:
            int: Always returns 0
        """
        logger.info("Cleanup orphaned centroids skipped - no topics/schemas tables in new architecture")
        return 0