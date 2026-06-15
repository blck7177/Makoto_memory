"""
K-means Centroid Calculator Module
=================================
Advanced centroid calculation using k-means clustering algorithm.
Replaces the simple arithmetic mean approach with intelligent clustering.
"""

import numpy as np
import os
import logging
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
import uuid

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ClusterResult:
    """
    Data class representing a single cluster result.
    """
    cluster_id: int
    centroid: List[float]
    n_points: int
    inertia: float
    node_ids: List[str]  # IDs of nodes in this cluster
    created_at: datetime
    updated_at: datetime


@dataclass
class KMeansResult:
    """
    Data class representing complete k-means clustering results.
    """
    parent_id: str  # Topic or Schema ID
    parent_type: str  # 'topic' or 'schema'
    parent_label: str  # Topic or Schema label
    k: int  # Number of clusters
    clusters: List[ClusterResult]
    total_nodes: int
    total_inertia: float
    silhouette_score: float
    convergence_iterations: int
    processing_time_ms: float
    created_at: datetime
    updated_at: datetime


class KMeansConfig:
    """
    Configuration class for k-means clustering parameters.
    """
    
    def __init__(self):
        # K Selection Parameters
        self.min_k = int(os.getenv('KMEANS_MIN_K', '2'))
        self.max_k = int(os.getenv('KMEANS_MAX_K', '8'))
        self.min_nodes_for_clustering = int(os.getenv('KMEANS_MIN_NODES', '10'))
        
        # Algorithm Parameters
        self.max_iterations = int(os.getenv('KMEANS_MAX_ITERATIONS', '300'))
        self.tolerance = float(os.getenv('KMEANS_TOLERANCE', '1e-4'))
        self.n_init = int(os.getenv('KMEANS_N_INIT', '10'))
        self.random_state = int(os.getenv('KMEANS_RANDOM_STATE', '42'))
        
        # Update Triggers
        self.recalculation_threshold = float(os.getenv('KMEANS_RECALC_THRESHOLD', '0.15'))  # 15% new data
        self.max_days_without_update = int(os.getenv('KMEANS_MAX_DAYS_WITHOUT_UPDATE', '7'))
        
        # Performance Parameters
        self.use_standardization = os.getenv('KMEANS_USE_STANDARDIZATION', 'false').lower() == 'true'
        self.parallel_jobs = int(os.getenv('KMEANS_PARALLEL_JOBS', '-1'))  # -1 for all cores
        
        # Quality Thresholds
        self.min_silhouette_score = float(os.getenv('KMEANS_MIN_SILHOUETTE', '0.2'))
        self.max_cluster_imbalance = float(os.getenv('KMEANS_MAX_IMBALANCE', '0.8'))  # 80% in one cluster is too imbalanced
        
        logger.info(f"K-means configuration initialized: min_k={self.min_k}, max_k={self.max_k}, "
                   f"min_nodes={self.min_nodes_for_clustering}, max_iterations={self.max_iterations}")


class KMeansCentroidCalculator:
    """
    Advanced centroid calculator using k-means clustering.
    
    This class provides intelligent clustering of memory vectors to create
    multiple representative centroids instead of a single arithmetic mean.
    """
    
    def __init__(self, config: Optional[KMeansConfig] = None):
        """
        Initialize the k-means centroid calculator.
        
        Args:
            config: Optional configuration object. If None, creates default config.
        """
        self.config = config or KMeansConfig()
        self.scaler = StandardScaler() if self.config.use_standardization else None
        
        # Cache for storing recent clustering results
        self.cluster_cache: Dict[str, KMeansResult] = {}
        self.convergence_history: Dict[str, List[int]] = {}
        
        logger.info("K-means centroid calculator initialized")
    
    def calculate_optimal_k(self, vectors: List[List[float]], node_ids: List[str]) -> int:
        """
        Calculate the optimal number of clusters using elbow method and silhouette analysis.
        
        Args:
            vectors: List of embedding vectors
            node_ids: List of node IDs corresponding to vectors
            
        Returns:
            int: Optimal number of clusters
        """
        if len(vectors) < self.config.min_nodes_for_clustering:
            logger.info(f"Too few vectors ({len(vectors)}) for clustering, using single centroid")
            return 1
        
        # Convert to numpy array
        X = np.array(vectors)
        
        # Standardize if configured
        if self.scaler:
            X = self.scaler.fit_transform(X)
        
        # Determine k range
        max_k = min(self.config.max_k, len(vectors) // 2)  # Don't exceed half the data points
        k_range = range(self.config.min_k, max_k + 1)
        
        if len(k_range) <= 1:
            logger.info(f"Limited k range, using k={self.config.min_k}")
            return self.config.min_k
        
        # Calculate metrics for different k values
        inertias = []
        silhouette_scores = []
        
        for k in k_range:
            try:
                # Fit k-means
                kmeans = KMeans(
                    n_clusters=k,
                    max_iter=self.config.max_iterations,
                    tol=self.config.tolerance,
                    n_init=self.config.n_init,
                    random_state=self.config.random_state
                )
                
                labels = kmeans.fit_predict(X)
                
                # Calculate metrics
                inertia = kmeans.inertia_
                silhouette_avg = silhouette_score(X, labels)
                
                inertias.append(inertia)
                silhouette_scores.append(silhouette_avg)
                
                logger.debug(f"k={k}: inertia={inertia:.2f}, silhouette={silhouette_avg:.3f}")
                
            except Exception as e:
                logger.warning(f"Failed to calculate metrics for k={k}: {e}")
                inertias.append(float('inf'))
                silhouette_scores.append(-1.0)
        
        # Find optimal k using combined approach
        optimal_k = self._find_optimal_k(k_range, inertias, silhouette_scores)
        
        logger.info(f"Optimal k selected: {optimal_k} (from range {list(k_range)})")
        return optimal_k
    
    def _find_optimal_k(self, k_range: range, inertias: List[float], silhouette_scores: List[float]) -> int:
        """
        Find optimal k using elbow method and silhouette analysis.
        
        Args:
            k_range: Range of k values tested
            inertias: List of inertia values for each k
            silhouette_scores: List of silhouette scores for each k
            
        Returns:
            int: Optimal k value
        """
        k_list = list(k_range)
        
        # Method 1: Elbow method - find the point of maximum curvature
        elbow_k = self._find_elbow_point(k_list, inertias)
        
        # Method 2: Best silhouette score
        best_silhouette_idx = np.argmax(silhouette_scores)
        silhouette_k = k_list[best_silhouette_idx]
        
        # Method 3: Composite score (weighted combination)
        composite_scores = []
        for i, k in enumerate(k_list):
            if inertias[i] == float('inf') or silhouette_scores[i] < 0:
                composite_scores.append(-1.0)
            else:
                # Normalize inertia (lower is better) and silhouette (higher is better)
                normalized_inertia = 1.0 - (inertias[i] / max(inertias)) if max(inertias) > 0 else 0.0
                normalized_silhouette = silhouette_scores[i] if silhouette_scores[i] > 0 else 0.0
                
                # Composite score (70% silhouette, 30% inertia)
                composite_score = 0.7 * normalized_silhouette + 0.3 * normalized_inertia
                composite_scores.append(composite_score)
        
        composite_k = k_list[np.argmax(composite_scores)]
        
        # Decision logic
        logger.debug(f"K selection - Elbow: {elbow_k}, Silhouette: {silhouette_k}, Composite: {composite_k}")
        
        # If silhouette score is too low, prefer fewer clusters
        if silhouette_scores[best_silhouette_idx] < self.config.min_silhouette_score:
            logger.info(f"Low silhouette score ({silhouette_scores[best_silhouette_idx]:.3f}), preferring fewer clusters")
            return min(elbow_k, silhouette_k)
        
        # Use composite score if it's reasonable
        if composite_scores[k_list.index(composite_k)] > 0.3:
            return composite_k
        
        # Fall back to silhouette-based selection
        return silhouette_k
    
    def _find_elbow_point(self, k_list: List[int], inertias: List[float]) -> int:
        """
        Find the elbow point in the inertia curve.
        
        Args:
            k_list: List of k values
            inertias: List of inertia values
            
        Returns:
            int: K value at the elbow point
        """
        if len(inertias) < 3:
            return k_list[0]
        
        # Calculate the rate of change (second derivative approximation)
        deltas = np.diff(inertias)
        second_deltas = np.diff(deltas)
        
        # Find the point where the rate of change stabilizes
        if len(second_deltas) > 0:
            # The elbow is typically where the second derivative is maximum
            elbow_idx = np.argmax(np.abs(second_deltas)) + 1  # +1 because of double diff
            return k_list[min(elbow_idx, len(k_list) - 1)]
        
        return k_list[0]
    
    def kmeans_clustering(self, vectors: List[List[float]], node_ids: List[str], 
                         parent_id: str, parent_type: str, parent_label: str,
                         k: Optional[int] = None) -> KMeansResult:
        """
        Perform k-means clustering on vectors.
        
        Args:
            vectors: List of embedding vectors
            node_ids: List of node IDs corresponding to vectors
            parent_id: Parent topic or schema ID
            parent_type: 'topic' or 'schema'
            parent_label: Parent topic or schema label
            k: Number of clusters (if None, will calculate optimal k)
            
        Returns:
            KMeansResult: Complete clustering results
        """
        start_time = datetime.now()
        
        # Validate inputs
        if len(vectors) != len(node_ids):
            raise ValueError(f"Vectors and node_ids must have same length: {len(vectors)} != {len(node_ids)}")
        
        if len(vectors) == 0:
            raise ValueError("Cannot cluster empty vector list")
        
        # Convert to numpy array
        X = np.array(vectors)
        
        # Handle single vector case
        if len(vectors) == 1:
            logger.info(f"Single vector for {parent_type} '{parent_label}', creating single cluster")
            cluster = ClusterResult(
                cluster_id=0,
                centroid=vectors[0],
                n_points=1,
                inertia=0.0,
                node_ids=node_ids,
                created_at=start_time,
                updated_at=start_time
            )
            
            return KMeansResult(
                parent_id=parent_id,
                parent_type=parent_type,
                parent_label=parent_label,
                k=1,
                clusters=[cluster],
                total_nodes=1,
                total_inertia=0.0,
                silhouette_score=0.0,
                convergence_iterations=0,
                processing_time_ms=0.0,
                created_at=start_time,
                updated_at=start_time
            )
        
        # Determine optimal k if not provided
        if k is None:
            k = self.calculate_optimal_k(vectors, node_ids)
        
        # Ensure k doesn't exceed number of vectors
        k = min(k, len(vectors))
        
        # Standardize if configured
        X_processed = X
        if self.scaler and len(vectors) > 1:
            X_processed = self.scaler.fit_transform(X)
        
        # Perform k-means clustering
        kmeans = KMeans(
            n_clusters=k,
            max_iter=self.config.max_iterations,
            tol=self.config.tolerance,
            n_init=self.config.n_init,
            random_state=self.config.random_state
        )
        
        labels = kmeans.fit_predict(X_processed)
        
        # Calculate silhouette score
        silhouette_avg = silhouette_score(X_processed, labels) if len(set(labels)) > 1 else 0.0
        
        # Create cluster results
        clusters = []
        for cluster_id in range(k):
            cluster_mask = labels == cluster_id
            cluster_vectors = X[cluster_mask]
            cluster_node_ids = [node_ids[i] for i in range(len(node_ids)) if cluster_mask[i]]
            
            if len(cluster_vectors) > 0:
                # Calculate centroid in original space (not standardized)
                centroid = np.mean(cluster_vectors, axis=0).tolist()
                
                # Calculate within-cluster sum of squares
                cluster_inertia = np.sum((cluster_vectors - centroid) ** 2)
                
                cluster = ClusterResult(
                    cluster_id=cluster_id,
                    centroid=centroid,
                    n_points=len(cluster_vectors),
                    inertia=float(cluster_inertia),
                    node_ids=cluster_node_ids,
                    created_at=start_time,
                    updated_at=start_time
                )
                clusters.append(cluster)
        
        # Calculate processing time
        processing_time_ms = (datetime.now() - start_time).total_seconds() * 1000
        
        # Create result
        result = KMeansResult(
            parent_id=parent_id,
            parent_type=parent_type,
            parent_label=parent_label,
            k=k,
            clusters=clusters,
            total_nodes=len(vectors),
            total_inertia=float(kmeans.inertia_),
            silhouette_score=float(silhouette_avg),
            convergence_iterations=kmeans.n_iter_,
            processing_time_ms=processing_time_ms,
            created_at=start_time,
            updated_at=start_time
        )
        
        # Cache the result
        cache_key = f"{parent_type}:{parent_id}"
        self.cluster_cache[cache_key] = result
        
        # Store convergence history
        if cache_key not in self.convergence_history:
            self.convergence_history[cache_key] = []
        self.convergence_history[cache_key].append(kmeans.n_iter_)
        
        logger.info(f"K-means clustering completed for {parent_type} '{parent_label}': "
                   f"k={k}, nodes={len(vectors)}, inertia={kmeans.inertia_:.2f}, "
                   f"silhouette={silhouette_avg:.3f}, time={processing_time_ms:.2f}ms")
        
        return result
    
    def should_recalculate_clusters(self, parent_id: str, parent_type: str, 
                                  new_nodes_count: int, last_update: datetime) -> bool:
        """
        Determine if clusters should be recalculated based on new data.
        
        Args:
            parent_id: Parent topic or schema ID
            parent_type: 'topic' or 'schema'
            new_nodes_count: Number of new nodes since last calculation
            last_update: Timestamp of last cluster calculation
            
        Returns:
            bool: True if recalculation is recommended
        """
        cache_key = f"{parent_type}:{parent_id}"
        
        # Check if we have cached results
        if cache_key not in self.cluster_cache:
            logger.info(f"No cached clusters for {cache_key}, recalculation needed")
            return True
        
        cached_result = self.cluster_cache[cache_key]
        
        # Check time-based trigger
        days_since_update = (datetime.now() - last_update).days
        if days_since_update >= self.config.max_days_without_update:
            logger.info(f"Clusters for {cache_key} are {days_since_update} days old, recalculation needed")
            return True
        
        # Check data volume trigger
        if cached_result.total_nodes == 0:
            data_increase_ratio = float('inf')
        else:
            data_increase_ratio = new_nodes_count / cached_result.total_nodes
        
        if data_increase_ratio >= self.config.recalculation_threshold:
            logger.info(f"Data increase for {cache_key}: {data_increase_ratio:.2%} >= {self.config.recalculation_threshold:.2%}, recalculation needed")
            return True
        
        logger.debug(f"No recalculation needed for {cache_key}: {data_increase_ratio:.2%} increase, {days_since_update} days old")
        return False
    
    def validate_cluster_quality(self, result: KMeansResult) -> Dict[str, Any]:
        """
        Validate the quality of clustering results.
        
        Args:
            result: K-means clustering result
            
        Returns:
            Dict containing quality metrics and validation results
        """
        quality_metrics = {
            "is_valid": True,
            "warnings": [],
            "metrics": {
                "silhouette_score": result.silhouette_score,
                "total_inertia": result.total_inertia,
                "avg_cluster_size": result.total_nodes / result.k if result.k > 0 else 0,
                "cluster_balance": self._calculate_cluster_balance(result),
                "convergence_iterations": result.convergence_iterations
            }
        }
        
        # Check silhouette score
        if result.silhouette_score < self.config.min_silhouette_score:
            quality_metrics["warnings"].append(
                f"Low silhouette score: {result.silhouette_score:.3f} < {self.config.min_silhouette_score}"
            )
        
        # Check cluster balance
        cluster_balance = quality_metrics["metrics"]["cluster_balance"]
        if cluster_balance > self.config.max_cluster_imbalance:
            quality_metrics["warnings"].append(
                f"Imbalanced clusters: {cluster_balance:.2%} > {self.config.max_cluster_imbalance:.2%}"
            )
        
        # Check convergence
        if result.convergence_iterations >= self.config.max_iterations:
            quality_metrics["warnings"].append(
                f"Failed to converge within {self.config.max_iterations} iterations"
            )
            quality_metrics["is_valid"] = False
        
        # Check for empty clusters
        empty_clusters = sum(1 for cluster in result.clusters if cluster.n_points == 0)
        if empty_clusters > 0:
            quality_metrics["warnings"].append(f"Found {empty_clusters} empty clusters")
        
        return quality_metrics
    
    def _calculate_cluster_balance(self, result: KMeansResult) -> float:
        """
        Calculate cluster balance metric (how evenly distributed are the clusters).
        
        Args:
            result: K-means clustering result
            
        Returns:
            float: Balance metric (0 = perfect balance, 1 = maximum imbalance)
        """
        if not result.clusters or result.total_nodes == 0:
            return 0.0
        
        cluster_sizes = [cluster.n_points for cluster in result.clusters]
        max_size = max(cluster_sizes)
        
        # Calculate what percentage of data is in the largest cluster
        largest_cluster_ratio = max_size / result.total_nodes
        
        return largest_cluster_ratio
    
    def get_cluster_statistics(self, parent_type: str, parent_id: str) -> Optional[Dict[str, Any]]:
        """
        Get statistics for cached clusters.
        
        Args:
            parent_type: 'topic' or 'schema'
            parent_id: Parent ID
            
        Returns:
            Dict containing cluster statistics or None if not found
        """
        cache_key = f"{parent_type}:{parent_id}"
        
        if cache_key not in self.cluster_cache:
            return None
        
        result = self.cluster_cache[cache_key]
        quality_metrics = self.validate_cluster_quality(result)
        
        return {
            "parent_id": parent_id,
            "parent_type": parent_type,
            "parent_label": result.parent_label,
            "k": result.k,
            "total_nodes": result.total_nodes,
            "total_inertia": result.total_inertia,
            "silhouette_score": result.silhouette_score,
            "processing_time_ms": result.processing_time_ms,
            "created_at": result.created_at.isoformat(),
            "updated_at": result.updated_at.isoformat(),
            "quality_metrics": quality_metrics,
            "convergence_history": self.convergence_history.get(cache_key, [])
        }
    
    def clear_cache(self, parent_type: Optional[str] = None, parent_id: Optional[str] = None):
        """
        Clear cluster cache.
        
        Args:
            parent_type: Optional filter by parent type
            parent_id: Optional filter by parent ID
        """
        if parent_type and parent_id:
            cache_key = f"{parent_type}:{parent_id}"
            if cache_key in self.cluster_cache:
                del self.cluster_cache[cache_key]
                logger.info(f"Cleared cache for {cache_key}")
        else:
            # Clear all cache
            self.cluster_cache.clear()
            self.convergence_history.clear()
            logger.info("Cleared all cluster cache") 