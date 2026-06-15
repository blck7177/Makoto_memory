"""
K-means Integration Manager Module
=================================
Manages the integration and coordination of k-means centroid components.
Provides utilities for transitioning from simple centroids to k-means system.
"""

import logging
import asyncio
from typing import Dict, Any, List, Optional, Set, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
import os

# Import k-means components
from core.kmeans_centroid_calculator import KMeansCentroidCalculator, KMeansConfig, KMeansResult
from core.kmeans_search_engine import KMeansSearchEngine, KMeansSearchConfig
from database.centroids_model import CentroidsModel, Centroid
# Removed SQL model imports - now using label-as-ID principle directly
from database.qdrant_model import QdrantModel
from database.qdrant_client import QdrantLocalClient

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class MigrationResult:
    """Result of centroid migration process."""
    success: bool
    parent_id: str
    parent_type: str
    parent_label: str
    old_centroid_exists: bool
    new_clusters_count: int
    total_nodes_processed: int
    processing_time_ms: float
    quality_score: float
    error_message: Optional[str] = None


@dataclass
class BatchProcessingResult:
    """Result of batch centroid processing."""
    total_processed: int
    successful_migrations: int
    failed_migrations: int
    total_clusters_created: int
    total_nodes_processed: int
    total_processing_time_ms: float
    migrations: List[MigrationResult]
    errors: List[str]


class KMeansIntegrationManager:
    """
    Integration manager for k-means centroid system.
    
    This class coordinates between the k-means calculator, database models,
    and search engine to provide a unified interface for the k-means system.
    """
    
    def __init__(self, user_id: str, api_key: Optional[str] = None):
        """
        Initialize the integration manager.
        
        Args:
            user_id: User ID for database operations
            api_key: OpenAI API key for embedding generation
        """
        self.user_id = user_id
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        
        # Initialize components
        self.kmeans_config = KMeansConfig()
        self.search_config = KMeansSearchConfig()
        self.calculator = KMeansCentroidCalculator(self.kmeans_config)
        
        # Initialize database models
        self.centroids_model = CentroidsModel()
        # Removed TopicModel and SchemaModel - now using label-as-ID directly
        
        # Initialize Qdrant
        try:
            qdrant_client = QdrantLocalClient(host="qdrant", port=6334)
            self.qdrant_model = QdrantModel(client=qdrant_client, user_id=user_id)
        except Exception as e:
            logger.error(f"Failed to initialize Qdrant client: {e}")
            self.qdrant_model = None
        
        # Don't initialize search engine during init - create it when needed
        self.search_engine = None
        
        logger.info(f"K-means integration manager initialized for user {user_id}")
    
    def _get_search_engine(self):
        """Lazy initialization of search engine to avoid creating unnecessary loggers"""
        if self.search_engine is None:
            self.search_engine = KMeansSearchEngine(
                user_id=self.user_id, 
                api_key=self.api_key, 
                config=self.search_config
            )
        return self.search_engine
    
    def setup_database_schema(self) -> bool:
        """
        Set up the required database schema for k-means centroids.
        
        Returns:
            bool: True if setup successful, False otherwise
        """
        try:
            logger.info("Setting up k-means database schema...")
            self.centroids_model.create_table()
            logger.info("K-means database schema setup completed")
            return True
        except Exception as e:
            logger.error(f"Failed to setup database schema: {e}")
            return False
    
    async def migrate_parent_to_kmeans(self, parent_id: str, parent_type: str) -> MigrationResult:
        """
        Migrate a single parent (topic/schema) from simple centroid to k-means.
        
        Args:
            parent_id: Parent topic or schema ID
            parent_type: 'topic' or 'schema'
            
        Returns:
            MigrationResult: Result of the migration process
        """
        start_time = datetime.now()
        
        try:
            logger.info(f"Starting migration for {parent_type} {parent_id}")
            
            # In the new architecture, parent_id IS the label (label-as-ID principle)
            parent_label = parent_id
            
            # Check if old centroid exists by querying centroids table directly
            old_centroid_exists = False
            existing_centroids = self.centroids_model.get_centroids_by_parent(parent_id, parent_type)
            if existing_centroids:
                old_centroid_exists = True
            
            # Get all nodes for this parent from Qdrant
            if not self.qdrant_model:
                raise Exception("Qdrant model not available")
            
            filter_conditions = {parent_type: parent_label}
            nodes = self.qdrant_model.search_by_filter(
                filter_conditions=filter_conditions,
                limit=10000  # Large limit to get all nodes
            )
            
            if not nodes:
                logger.warning(f"No nodes found for {parent_type} '{parent_label}'")
                return MigrationResult(
                    success=False,
                    parent_id=parent_id,
                    parent_type=parent_type,
                    parent_label=parent_label,
                    old_centroid_exists=old_centroid_exists,
                    new_clusters_count=0,
                    total_nodes_processed=0,
                    processing_time_ms=0.0,
                    quality_score=0.0,
                    error_message="No nodes found"
                )
            
            # Extract vectors and node IDs
            vectors = []
            node_ids = []
            for node in nodes:
                if node.vector:
                    vectors.append(node.vector)
                    node_ids.append(node.id)
            
            if not vectors:
                logger.warning(f"No vectors found for {parent_type} '{parent_label}'")
                return MigrationResult(
                    success=False,
                    parent_id=parent_id,
                    parent_type=parent_type,
                    parent_label=parent_label,
                    old_centroid_exists=old_centroid_exists,
                    new_clusters_count=0,
                    total_nodes_processed=0,
                    processing_time_ms=0.0,
                    quality_score=0.0,
                    error_message="No vectors found"
                )
            
            # Perform k-means clustering
            logger.info(f"Performing k-means clustering on {len(vectors)} vectors")
            kmeans_result = self.calculator.kmeans_clustering(
                vectors=vectors,
                node_ids=node_ids,
                parent_id=parent_id,
                parent_type=parent_type,
                parent_label=parent_label
            )
            
            # Convert to Centroid objects
            centroids = []
            for cluster in kmeans_result.clusters:
                centroid = Centroid(
                    parent_id=parent_id,
                    parent_type=parent_type,
                    parent_label=parent_label,
                    cluster_id=cluster.cluster_id,
                    centroid_vector=cluster.centroid,
                    n_points=cluster.n_points,
                    inertia=cluster.inertia,
                    node_ids=cluster.node_ids,
                    created_at=cluster.created_at,
                    updated_at=cluster.updated_at
                )
                centroids.append(centroid)
            
            # Store centroids in database
            successful_ids = self.centroids_model.batch_insert_centroids(centroids)
            
            # Calculate quality score
            quality_metrics = self.calculator.validate_cluster_quality(kmeans_result)
            quality_score = quality_metrics.get("metrics", {}).get("quality_score", 0) / 100.0
            
            # Calculate processing time
            processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            
            migration_result = MigrationResult(
                success=len(successful_ids) == len(centroids),
                parent_id=parent_id,
                parent_type=parent_type,
                parent_label=parent_label,
                old_centroid_exists=old_centroid_exists,
                new_clusters_count=len(centroids),
                total_nodes_processed=len(vectors),
                processing_time_ms=processing_time_ms,
                quality_score=quality_score
            )
            
            if migration_result.success:
                logger.info(f"Successfully migrated {parent_type} '{parent_label}' to k-means: "
                          f"{len(centroids)} clusters, {len(vectors)} nodes, "
                          f"quality={quality_score:.2f}")
            else:
                migration_result.error_message = f"Failed to store all centroids: {len(successful_ids)}/{len(centroids)}"
                logger.error(migration_result.error_message)
            
            return migration_result
            
        except Exception as e:
            processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            error_msg = f"Migration failed for {parent_type} {parent_id}: {str(e)}"
            logger.error(error_msg)
            
            return MigrationResult(
                success=False,
                parent_id=parent_id,
                parent_type=parent_type,
                parent_label=parent_label if 'parent_label' in locals() else f"{parent_type}_{parent_id[:8]}",
                old_centroid_exists=old_centroid_exists if 'old_centroid_exists' in locals() else False,
                new_clusters_count=0,
                total_nodes_processed=0,
                processing_time_ms=processing_time_ms,
                quality_score=0.0,
                error_message=error_msg
            )
    
    async def batch_migrate_to_kmeans(self, 
                                    parent_type: str, 
                                    parent_ids: Optional[List[str]] = None,
                                    max_concurrent: int = 3) -> BatchProcessingResult:
        """
        Migrate multiple parents to k-means clustering in batch.
        
        Args:
            parent_type: 'topic' or 'schema'
            parent_ids: Optional list of specific parent IDs (if None, processes all)
            max_concurrent: Maximum number of concurrent migrations
            
        Returns:
            BatchProcessingResult: Results of the batch migration
        """
        start_time = datetime.now()
        
        try:
            # Get list of parents to process
            if parent_ids is None:
                if parent_type == "topic":
                    all_parents = self.topic_model.get_topics_by_user(self.user_id)
                    parent_ids = [p.id for p in all_parents]
                else:
                    all_parents = self.schema_model.get_schemas_by_user(self.user_id)
                    parent_ids = [p.id for p in all_parents]
            
            if not parent_ids:
                logger.warning(f"No {parent_type}s found for user {self.user_id}")
                return BatchProcessingResult(
                    total_processed=0,
                    successful_migrations=0,
                    failed_migrations=0,
                    total_clusters_created=0,
                    total_nodes_processed=0,
                    total_processing_time_ms=0.0,
                    migrations=[],
                    errors=["No parents found to process"]
                )
            
            logger.info(f"Starting batch migration of {len(parent_ids)} {parent_type}s")
            
            # Process in batches to avoid overwhelming the system
            migrations = []
            errors = []
            semaphore = asyncio.Semaphore(max_concurrent)
            
            async def migrate_single(parent_id: str) -> MigrationResult:
                async with semaphore:
                    return await self.migrate_parent_to_kmeans(parent_id, parent_type)
            
            # Create tasks for all migrations
            tasks = [migrate_single(parent_id) for parent_id in parent_ids]
            
            # Execute with progress tracking
            completed_tasks = 0
            for coro in asyncio.as_completed(tasks):
                result = await coro
                migrations.append(result)
                
                completed_tasks += 1
                if completed_tasks % 10 == 0 or completed_tasks == len(parent_ids):
                    logger.info(f"Migration progress: {completed_tasks}/{len(parent_ids)} completed")
                
                if not result.success:
                    errors.append(result.error_message or f"Failed to migrate {result.parent_id}")
            
            # Calculate summary statistics
            successful_migrations = sum(1 for m in migrations if m.success)
            failed_migrations = len(migrations) - successful_migrations
            total_clusters_created = sum(m.new_clusters_count for m in migrations)
            total_nodes_processed = sum(m.total_nodes_processed for m in migrations)
            total_processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            
            result = BatchProcessingResult(
                total_processed=len(migrations),
                successful_migrations=successful_migrations,
                failed_migrations=failed_migrations,
                total_clusters_created=total_clusters_created,
                total_nodes_processed=total_nodes_processed,
                total_processing_time_ms=total_processing_time_ms,
                migrations=migrations,
                errors=errors
            )
            
            logger.info(f"Batch migration completed: {successful_migrations}/{len(migrations)} successful, "
                       f"{total_clusters_created} clusters created, "
                       f"{total_processing_time_ms:.2f}ms total time")
            
            return result
            
        except Exception as e:
            total_processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            error_msg = f"Batch migration failed: {str(e)}"
            logger.error(error_msg)
            
            return BatchProcessingResult(
                total_processed=0,
                successful_migrations=0,
                failed_migrations=0,
                total_clusters_created=0,
                total_nodes_processed=0,
                total_processing_time_ms=total_processing_time_ms,
                migrations=[],
                errors=[error_msg]
            )
    
    def get_migration_candidates(self, parent_type: str) -> List[Dict[str, Any]]:
        """
        Get list of parents that are candidates for k-means migration.
        
        Args:
            parent_type: 'topic' or 'schema'
            
        Returns:
            List[Dict[str, Any]]: List of migration candidates with metadata
        """
        try:
            candidates = []
            
            if parent_type == "topic":
                all_parents = self.topic_model.get_topics_by_user(self.user_id)
            else:
                all_parents = self.schema_model.get_schemas_by_user(self.user_id)
            
            for parent in all_parents:
                # Check if already has k-means centroids
                existing_centroids = self.centroids_model.get_centroids_by_parent(
                    parent.id, parent_type
                )
                
                # Get node count from Qdrant
                if self.qdrant_model:
                    filter_conditions = {parent_type: parent.topic_label if parent_type == "topic" else parent.schema_label}
                    nodes = self.qdrant_model.search_by_filter(
                        filter_conditions=filter_conditions,
                        limit=1000
                    )
                    node_count = len(nodes)
                else:
                    node_count = 0
                
                # Determine migration priority
                priority = "low"
                if node_count >= self.kmeans_config.min_nodes_for_clustering:
                    if not existing_centroids:
                        priority = "high"
                    else:
                        priority = "medium"  # Re-clustering candidate
                
                candidate = {
                    "parent_id": parent.id,
                    "parent_type": parent_type,
                    "parent_label": parent.topic_label if parent_type == "topic" else parent.schema_label,
                    "node_count": node_count,
                    "has_old_centroid": parent.centroids is not None and len(parent.centroids) > 0,
                    "has_kmeans_centroids": len(existing_centroids) > 0,
                    "existing_clusters": len(existing_centroids),
                    "migration_priority": priority,
                    "created_at": parent.created_at.isoformat() if parent.created_at else None,
                    "updated_at": parent.updated_at.isoformat() if parent.updated_at else None
                }
                candidates.append(candidate)
            
            # Sort by priority and node count
            priority_order = {"high": 3, "medium": 2, "low": 1}
            candidates.sort(
                key=lambda x: (priority_order.get(x["migration_priority"], 0), x["node_count"]), 
                reverse=True
            )
            
            return candidates
            
        except Exception as e:
            logger.error(f"Error getting migration candidates: {e}")
            return []
    
    def get_system_overview(self) -> Dict[str, Any]:
        """
        Get an overview of the k-means centroid system status.
        
        Returns:
            Dict[str, Any]: System overview with statistics
        """
        try:
            # Get centroids statistics
            centroids_stats = self.centroids_model.get_centroids_statistics()
            
            # Get migration candidates
            topic_candidates = self.get_migration_candidates("topic")
            schema_candidates = self.get_migration_candidates("schema")
            
            # Calculate summary statistics
            total_candidates = len(topic_candidates) + len(schema_candidates)
            high_priority = sum(1 for c in topic_candidates + schema_candidates 
                              if c["migration_priority"] == "high")
            already_migrated = sum(1 for c in topic_candidates + schema_candidates 
                                 if c["has_kmeans_centroids"])
            
            # Get search engine statistics
            search_stats = self._get_search_engine().get_search_statistics()
            
            return {
                "user_id": self.user_id,
                "system_status": {
                    "database_schema_ready": True,  # Assuming if we get here, schema is ready
                    "total_centroids": sum(stats.get("total_centroids", 0) for stats in centroids_stats.values()),
                    "total_topics_with_kmeans": centroids_stats.get("topic", {}).get("unique_parents", 0),
                    "total_schemas_with_kmeans": centroids_stats.get("schema", {}).get("unique_parents", 0)
                },
                "migration_status": {
                    "total_candidates": total_candidates,
                    "high_priority_candidates": high_priority,
                    "already_migrated": already_migrated,
                    "migration_ready": high_priority > 0
                },
                "configuration": {
                    "kmeans_config": {
                        "min_k": self.kmeans_config.min_k,
                        "max_k": self.kmeans_config.max_k,
                        "min_nodes_for_clustering": self.kmeans_config.min_nodes_for_clustering
                    },
                    "search_config": {
                        "centroids_gate_threshold": self.search_config.centroids_gate_threshold,
                        "aggregation_strategy": self.search_config.aggregation_strategy.value
                    }
                },
                "statistics": {
                    "centroids_stats": centroids_stats,
                    "search_stats": search_stats
                },
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting system overview: {e}")
            return {"error": str(e), "timestamp": datetime.now().isoformat()}
    
    def validate_integration(self) -> Dict[str, Any]:
        """
        Validate that all k-means components are properly integrated.
        
        Returns:
            Dict[str, Any]: Validation results
        """
        validation_results = {
            "overall_status": "unknown",
            "component_status": {},
            "warnings": [],
            "errors": []
        }
        
        try:
            # Test database connection
            try:
                self.centroids_model.get_centroids_statistics()
                validation_results["component_status"]["database"] = "ok"
            except Exception as e:
                validation_results["component_status"]["database"] = "error"
                validation_results["errors"].append(f"Database connection failed: {e}")
            
            # Test Qdrant connection
            if self.qdrant_model:
                try:
                    # Simple test query
                    test_results = self.qdrant_model.search_by_filter({}, limit=1)
                    validation_results["component_status"]["qdrant"] = "ok"
                except Exception as e:
                    validation_results["component_status"]["qdrant"] = "error"
                    validation_results["errors"].append(f"Qdrant connection failed: {e}")
            else:
                validation_results["component_status"]["qdrant"] = "error"
                validation_results["errors"].append("Qdrant model not initialized")
            
            # Test k-means calculator
            try:
                test_vectors = [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
                test_node_ids = ["test1", "test2"]
                optimal_k = self.calculator.calculate_optimal_k(test_vectors, test_node_ids)
                validation_results["component_status"]["kmeans_calculator"] = "ok"
            except Exception as e:
                validation_results["component_status"]["kmeans_calculator"] = "error"
                validation_results["errors"].append(f"K-means calculator failed: {e}")
            
            # Test search engine
            try:
                stats = self._get_search_engine().get_search_statistics()
                validation_results["component_status"]["search_engine"] = "ok"
            except Exception as e:
                validation_results["component_status"]["search_engine"] = "error"
                validation_results["errors"].append(f"Search engine failed: {e}")
            
            # Test API key
            if not self.api_key:
                validation_results["warnings"].append("No API key provided - embedding generation will fail")
            
            # Determine overall status
            error_count = len(validation_results["errors"])
            if error_count == 0:
                validation_results["overall_status"] = "healthy"
            elif error_count <= 2:
                validation_results["overall_status"] = "degraded"
            else:
                validation_results["overall_status"] = "critical"
            
            return validation_results
            
        except Exception as e:
            validation_results["overall_status"] = "critical"
            validation_results["errors"].append(f"Validation process failed: {e}")
            return validation_results 

    def optimize_clustering_parameters(self, vectors: List[List[float]], 
                                     k_range: Tuple[int, int] = (2, 10)) -> Dict[str, Any]:
        """
        Optimize clustering parameters for a given set of vectors.
        
        Args:
            vectors (List[List[float]]): List of vectors to cluster
            k_range (Tuple[int, int]): Range of k values to test
            
        Returns:
            Dict[str, Any]: Optimization results with best parameters
        """
        try:
            if len(vectors) < 2:
                return {
                    "success": False,
                    "error": "Not enough vectors for clustering",
                    "optimal_k": 1
                }
            
            max_k = min(k_range[1], len(vectors) - 1)
            k_values = list(range(k_range[0], max_k + 1))
            
            if not k_values:
                return {
                    "success": False,
                    "error": "No valid k values in range",
                    "optimal_k": 1
                }
            
            # Use KMeansCentroidCalculator to find optimal k
            config = KMeansConfig()
            calculator = KMeansCentroidCalculator(config)
            
            # Test different k values
            best_k = k_values[0]
            best_score = -1
            results = []
            
            for k in k_values:
                # Create node IDs for the vectors
                node_ids = [f"node_{i}" for i in range(len(vectors))]
                
                # Calculate k-means clustering with specific k
                result = calculator.kmeans_clustering(
                    vectors=vectors,
                    node_ids=node_ids,
                    parent_id="optimization_test",
                    parent_type="optimization",
                    parent_label="test",
                    k=k
                )
                
                if result and result.silhouette_score is not None:
                    results.append({
                        "k": k,
                        "silhouette_score": result.silhouette_score,
                        "inertia": result.total_inertia
                    })
                    
                    if result.silhouette_score > best_score:
                        best_score = result.silhouette_score
                        best_k = k
            
            return {
                "success": True,
                "optimal_k": best_k,
                "best_silhouette_score": best_score,
                "k_values_tested": k_values,
                "detailed_results": results
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "optimal_k": k_range[0]
            }
    
    def calculate_centroids_for_vectors(self, vectors: List[List[float]], 
                                      parent_type: str, parent_label: str, parent_id: str) -> Dict[str, Any]:
        """
        Calculate k-means centroids for a given set of vectors.
        
        Args:
            vectors (List[List[float]]): List of vectors to cluster
            parent_type (str): Type of parent ("topic" or "schema")
            parent_label (str): Label of the parent
            parent_id (str): ID of the parent
            
        Returns:
            Dict[str, Any]: Clustering results with centroids and statistics
        """
        try:
            if not parent_id or not isinstance(parent_id, str):
                raise ValueError("parent_id must be a non-empty string")
            
            if not vectors:
                return {
                    "success": False,
                    "error": "No vectors provided for clustering"
                }
            
            if len(vectors) < 2:
                # For single vector, return simple centroid
                return {
                    "success": True,
                    "kmeans_result": {
                        "centroids": [vectors[0]],
                        "n_points_per_cluster": [1],
                        "inertia": 0.0,
                        "silhouette_score": 0.0,
                        "n_clusters": 1
                    },
                    "method": "single_vector"
                }
            
            # Optimize k value
            optimization_result = self.optimize_clustering_parameters(vectors)
            optimal_k = optimization_result.get("optimal_k", 2)
            
            # Calculate centroids with optimal k
            config = KMeansConfig()
            calculator = KMeansCentroidCalculator(config)
            
            # Create node IDs for the vectors
            node_ids = [f"node_{i}" for i in range(len(vectors))]
            
            # Calculate k-means clustering
            result = calculator.kmeans_clustering(
                vectors=vectors,
                node_ids=node_ids,
                parent_id=parent_id,
                parent_type=parent_type,
                parent_label=parent_label,
                k=optimal_k
            )
            
            if result and result.clusters:
                # Extract centroids from clusters
                centroids = [cluster.centroid for cluster in result.clusters]
                n_points_per_cluster = [cluster.n_points for cluster in result.clusters]
                
                return {
                    "success": True,
                    "kmeans_result": {
                        "centroids": centroids,
                        "n_points_per_cluster": n_points_per_cluster,
                        "inertia": result.total_inertia,
                        "silhouette_score": result.silhouette_score,
                        "n_clusters": result.k
                    },
                    "optimization_result": optimization_result,
                    "method": "kmeans"
                }
            else:
                # Fallback to simple mean
                import numpy as np
                centroid = np.mean(vectors, axis=0)
                return {
                    "success": True,
                    "kmeans_result": {
                        "centroids": [centroid.tolist()],
                        "n_points_per_cluster": [len(vectors)],
                        "inertia": 0.0,
                        "silhouette_score": 0.0,
                        "n_clusters": 1
                    },
                    "method": "arithmetic_mean_fallback",
                    "error": "K-means clustering failed or returned no clusters"
                }
                
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    def update_centroids_for_parent(self, parent_type: str, parent_label: str, 
                                   vectors: List[List[float]], 
                                   force_recalculation: bool = False) -> Dict[str, Any]:
        """
        Update k-means centroids for a parent (topic/schema) using provided vectors.
        
        Args:
            parent_type (str): Type of parent ("topic" or "schema")
            parent_label (str): Label of the parent
            vectors (List[List[float]]): List of vectors to cluster
            force_recalculation (bool): Whether to force recalculation even if centroids exist
            
        Returns:
            Dict[str, Any]: Update results with success status and counts
        """
        try:
            logger.info(f"Updating k-means centroids for {parent_type} '{parent_label}' with {len(vectors)} vectors")
            
            # Use label as parent_id directly (following label-as-ID principle)
            # Generate deterministic ID from label
            import hashlib
            parent_id = hashlib.sha256(f"{parent_type}:{parent_label}".encode()).hexdigest()[:16]
            
            # Check if centroids already exist
            existing_centroids = self.centroids_model.get_centroids_by_parent(parent_id, parent_type)
            if existing_centroids and not force_recalculation:
                logger.info(f"Centroids already exist for {parent_type} '{parent_label}', skipping update")
                return {
                    "success": True,
                    "message": "Centroids already exist, skipping update",
                    "clusters_created": len(existing_centroids),
                    "total_points": sum(c.n_points for c in existing_centroids)
                }
            
            # Remove existing centroids if force recalculation
            if existing_centroids and force_recalculation:
                self.centroids_model.delete_centroids_by_parent(parent_id, parent_type)
                logger.info(f"Removed {len(existing_centroids)} existing centroids for recalculation")
            
            # Calculate new centroids
            clustering_result = self.calculate_centroids_for_vectors(vectors, parent_type, parent_label, parent_id)
            
            if not clustering_result.get("success", False):
                return {
                    "success": False,
                    "error": f"K-means clustering failed: {clustering_result.get('error', 'Unknown error')}",
                    "clusters_created": 0,
                    "total_points": len(vectors)
                }
            
            # Extract clustering results
            kmeans_result = clustering_result.get("kmeans_result", {})
            centroids = kmeans_result.get("centroids", [])
            n_points_per_cluster = kmeans_result.get("n_points_per_cluster", [])
            inertia = kmeans_result.get("inertia", 0.0)
            silhouette_score = kmeans_result.get("silhouette_score", 0.0)
            
            # Create Centroid objects
            centroid_objects = []
            for i, centroid_vector in enumerate(centroids):
                centroid = Centroid(
                    user_id=self.user_id,
                    parent_id=parent_id,
                    parent_type=parent_type,
                    parent_label=parent_label,
                    cluster_id=i,
                    centroid=centroid_vector,
                    n_points=n_points_per_cluster[i] if i < len(n_points_per_cluster) else 0,
                    inertia=inertia / len(centroids) if centroids else 0.0,  # Distribute inertia across clusters
                    silhouette_score=silhouette_score,
                    is_active=True,
                    algorithm_config={
                        "method": clustering_result.get("method", "kmeans"),
                        "optimization_result": clustering_result.get("optimization_result", {}),
                        "total_vectors": len(vectors)
                    }
                )
                centroid_objects.append(centroid)
            
            # Store centroids in database
            successful_ids = self.centroids_model.batch_insert_centroids(centroid_objects)
            
            if len(successful_ids) == len(centroid_objects):
                logger.info(f"Successfully stored {len(successful_ids)} k-means centroids for {parent_type} '{parent_label}'")
                return {
                    "success": True,
                    "clusters_created": len(successful_ids),
                    "total_points": len(vectors),
                    "message": f"Successfully updated k-means centroids for {parent_type} '{parent_label}'"
                }
            else:
                logger.error(f"Failed to store all centroids: {len(successful_ids)}/{len(centroid_objects)} stored")
                return {
                    "success": False,
                    "error": f"Failed to store all centroids: {len(successful_ids)}/{len(centroid_objects)} stored",
                    "clusters_created": len(successful_ids),
                    "total_points": len(vectors)
                }
                
        except Exception as e:
            error_msg = f"Error updating centroids for {parent_type} '{parent_label}': {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg,
                "clusters_created": 0,
                "total_points": len(vectors) if vectors else 0
            } 