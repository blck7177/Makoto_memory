"""
K-means Search Engine Module
===========================
Enhanced search engine for k-means centroids with multi-centroid search capability.
Provides improved search accuracy through intelligent cluster-based filtering.
"""

import os
import time
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from enum import Enum
import numpy as np

# Import the new components
from core.kmeans_centroid_calculator import KMeansCentroidCalculator, KMeansConfig
from database.centroids_model import CentroidsModel, Centroid
from database.sql_model import TopicModel, SchemaModel


class AggregationStrategy(Enum):
    """Strategies for aggregating results from multiple centroids."""
    BEST_CLUSTER = "best_cluster"  # Use highest similarity cluster per topic
    WEIGHTED_AVERAGE = "weighted_average"  # Weight by cluster size
    MULTI_CLUSTER = "multi_cluster"  # Return multiple results per topic
    THRESHOLD_BASED = "threshold_based"  # Only clusters above threshold


class KMeansSearchConfig:
    """Configuration for k-means search engine."""
    
    def __init__(self, 
                 search_type: str = None,
                 threshold: float = None,
                 aggregation_strategy: AggregationStrategy = None,
                 top_k_clusters: int = None,
                 max_results_per_topic: int = None,
                 max_search_results: int = None,
                 enable_parallel_search: bool = None,
                 search_timeout_seconds: int = None,
                 min_cluster_size: int = None,
                 max_inertia_threshold: float = None):
        """
        Initialize K-means search configuration.
        
        Args:
            search_type: Type of search ('topic' or 'schema')
            threshold: Centroids gate threshold (0-1)
            aggregation_strategy: How to aggregate multiple cluster results
            top_k_clusters: Maximum clusters to consider per search
            max_results_per_topic: Maximum results per topic/schema
            max_search_results: Maximum total results from database query
            enable_parallel_search: Whether to enable parallel search
            search_timeout_seconds: Search timeout in seconds
            min_cluster_size: Minimum cluster size to consider
            max_inertia_threshold: Maximum inertia threshold
        """
        # Search type and thresholds
        self.search_type = search_type or "topic"
        self.threshold = threshold if threshold is not None else float(os.getenv('KMEANS_CENTROIDS_GATE_THRESHOLD', '0.5'))
        self.centroids_gate_threshold = self.threshold  # Alias for backward compatibility
        self.cluster_similarity_threshold = float(os.getenv('KMEANS_CLUSTER_SIMILARITY_THRESHOLD', '0.6'))
        
        # Result aggregation
        if aggregation_strategy is not None:
            self.aggregation_strategy = aggregation_strategy
        else:
            strategy_str = os.getenv('KMEANS_AGGREGATION_STRATEGY', 'weighted_average')
            self.aggregation_strategy = AggregationStrategy(strategy_str)
        
        # Search parameters
        self.top_k_clusters = top_k_clusters if top_k_clusters is not None else int(os.getenv('KMEANS_MAX_CLUSTERS_PER_SEARCH', '5'))
        self.max_clusters_per_search = self.top_k_clusters  # Alias for backward compatibility
        self.max_results_per_topic = max_results_per_topic if max_results_per_topic is not None else int(os.getenv('KMEANS_MAX_RESULTS_PER_TOPIC', '3'))
        self.max_search_results = max_search_results if max_search_results is not None else int(os.getenv('KMEANS_MAX_SEARCH_RESULTS', '1000'))
        
        # Performance settings
        self.enable_parallel_search = enable_parallel_search if enable_parallel_search is not None else os.getenv('KMEANS_ENABLE_PARALLEL_SEARCH', 'true').lower() == 'true'
        self.search_timeout_seconds = search_timeout_seconds if search_timeout_seconds is not None else int(os.getenv('KMEANS_SEARCH_TIMEOUT', '30'))
        
        # Quality filters
        self.min_cluster_size = min_cluster_size if min_cluster_size is not None else int(os.getenv('KMEANS_MIN_CLUSTER_SIZE', '1'))
        self.max_inertia_threshold = max_inertia_threshold if max_inertia_threshold is not None else float(os.getenv('KMEANS_MAX_INERTIA_THRESHOLD', '1000.0'))
        



class KMeansSearchEngine:
    """
    Enhanced search engine for k-means centroids.
    
    This class provides intelligent search capabilities using multiple centroids
    per topic/schema, with configurable aggregation strategies.
    """
    
    def __init__(self, 
                 user_id: str, 
                 api_key: Optional[str] = None,
                 config: Optional[KMeansSearchConfig] = None):
        """
        Initialize the k-means search engine.
        
        Args:
            user_id: User ID for filtering results
            api_key: OpenAI API key for embedding generation
            config: Search configuration (optional)
        """
        self.user_id = user_id
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.config = config or KMeansSearchConfig()
        
        # Initialize database models
        self.centroids_model = CentroidsModel()
        self.topic_model = TopicModel()
        self.schema_model = SchemaModel()
        
        # Initialize embedding client
        if self.api_key:
            import openai
            openai.api_key = self.api_key
    
    def _get_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for the given text using unified embedding engine.
        
        Args:
            text: The text to generate embedding for
            
        Returns:
            List[float]: The embedding vector
        """
        try:
            from core.embedding_engine import embedding_engine
            dimension = int(os.getenv('EMBEDDING_DIMENSIONS', '768'))
            return embedding_engine(text, dimension=dimension)
        except Exception as e:
            raise
    
    def centroids_gate_kmeans(self, query: str, search_type: str = "topic", centroids_logger=None) -> Optional[Dict[str, Any]]:
        """
        Enhanced centroids gate using k-means clustering.
        
        This method searches against multiple centroids per topic/schema and
        uses intelligent aggregation to determine the best matches.
        
        Args:
            query: Search query string
            search_type: 'topic' or 'schema'
            centroids_logger: Optional CentroidsGateLogger instance for comprehensive logging
            
        Returns:
            Optional[Dict[str, Any]]: Search results or None if no matches
        """
        start_time = time.time()
        
        try:
            # 1. Generate query embedding (already logged by SearchEngine)
            query_embedding = self._get_embedding(query)
            
            # 2. 记录SQL查询开始
            sql_start_time = time.time()
            if centroids_logger:
                centroids_logger.log_sql_query_start(search_type, self.config.threshold)
            
            # Search against all centroids
            all_results = self.centroids_model.similarity_search_centroids(
                user_id=self.user_id,
                query_embedding=query_embedding,
                parent_type=search_type,
                threshold=None,  # Get all results first, then filter
                limit=self.config.max_search_results,
                centroids_logger=centroids_logger  # Pass the logger
            )
            
            sql_end_time = time.time()
            sql_duration = (sql_end_time - sql_start_time) * 1000
            
            # 记录SQL查询结束
            if centroids_logger:
                centroids_logger.log_sql_query_end(search_type, len(all_results), sql_duration)
            
            if not all_results:
                return {
                    "results": {},
                    "total_centroids": 0,
                    "filtered_results": 0,
                    "aggregated_parents": 0,
                    "raw_results": [],
                    "clustering_info": {}
                }
            
            # 3. 构建详细的比较矩阵
            comparison_matrix = self._build_comparison_matrix(all_results, search_type)
            
            # 记录比较矩阵
            if centroids_logger:
                centroids_logger.log_cluster_search_matrix(comparison_matrix)
            
            # 4. 记录过滤开始
            filtering_start_time = time.time()
            if centroids_logger:
                centroids_logger.log_filtering_start(len(all_results), self.config.threshold)
            
            # Apply threshold filtering
            filtered_results = [
                result for result in all_results 
                if result.get('similarity', 0) > self.config.threshold
            ]
            
            filtering_end_time = time.time()
            filtering_duration = (filtering_end_time - filtering_start_time) * 1000
            
            # 记录过滤结束
            if centroids_logger:
                centroids_logger.log_filtering_end(len(all_results), len(filtered_results), filtering_duration)
            
            # 5. 构建过滤矩阵
            filtering_matrix = self._build_filtering_matrix(all_results, filtered_results, comparison_matrix)
            
            # 记录过滤矩阵
            if centroids_logger:
                centroids_logger.log_threshold_filtering_matrix(filtering_matrix)
            
            # 6. Aggregate results by parent
            aggregation_start_time = time.time()
            aggregated_results = self._aggregate_by_parent(filtered_results)
            aggregation_end_time = time.time()
            aggregation_duration = (aggregation_end_time - aggregation_start_time) * 1000
            
            # 7. 构建聚合详情
            aggregation_details = self._build_aggregation_details(
                filtered_results, aggregated_results, comparison_matrix
            )
            
            # 记录聚合过程
            if centroids_logger:
                centroids_logger.log_aggregation_process(aggregation_details)
            
            # 8. 记录性能指标
            total_time = (time.time() - start_time) * 1000
            performance_metrics = {
                "query_embedding_time_ms": 0,  # This is logged by SearchEngine
                "sql_query_time_ms": sql_duration,
                "cluster_similarity_calculation_time_ms": 0,  # Already included in SQL time
                "filtering_time_ms": filtering_duration,
                "aggregation_time_ms": aggregation_duration,
                "total_search_time_ms": total_time,
                "clusters_processed": len(all_results),
                "centroids_table_hits": len(filtered_results),
                "cache_hits": 0,  # Not implemented yet
                "cache_misses": 0   # Not implemented yet
            }
            
            if centroids_logger:
                centroids_logger.log_cluster_performance_metrics(performance_metrics)
            
            # 9. Return comprehensive results
            return {
                "results": aggregated_results,
                "total_centroids": len(all_results),
                "filtered_results": len(filtered_results),
                "aggregated_parents": len(aggregated_results),
                "raw_results": all_results,
                "clustering_info": {
                    "clusters_found": len(all_results),
                    "aggregation_strategy": self.config.aggregation_strategy.value,
                    "top_k_clusters": self.config.top_k_clusters
                },
                "performance_summary": performance_metrics,
                "comparison_matrix": comparison_matrix,
                "filtering_matrix": filtering_matrix,
                "aggregation_details": aggregation_details
            }
            
        except Exception as e:
            if centroids_logger:
                centroids_logger.log_step("KMEANS_ERROR", f"K-means search failed: {str(e)}")
            raise
    
    def _build_comparison_matrix(self, results: List[Dict[str, Any]], search_type: str) -> Dict[str, Any]:
        """
        构建详细的比较矩阵，包含所有子集群的相似度值和它们的父级
        
        Args:
            results: 原始搜索结果
            search_type: 搜索类型 ('topic' 或 'schema')
            
        Returns:
            Dict: 详细的比较矩阵
        """
        # 按父级分组
        parent_groups = {}
        for result in results:
            parent_label = result.get('parent_label', 'unknown')
            parent_id = result.get('parent_id', 'unknown')
            
            if parent_label not in parent_groups:
                parent_groups[parent_label] = {
                    "parent_id": parent_id,
                    "parent_type": search_type,
                    "parent_label": parent_label,
                    "clusters": [],
                    "total_clusters": 0,
                    "clusters_above_threshold": 0
                }
            
            # 添加cluster信息
            cluster_info = {
                "cluster_id": result.get('cluster_id', 0),
                "centroid_id": result.get('id', 'unknown'),
                "similarity": result.get('similarity', 0.0),
                "n_points": result.get('n_points', 0),
                "cluster_weight": result.get('n_points', 0),  # 用点数作为权重
                "inertia": result.get('inertia', 0.0),
                "silhouette_score": result.get('silhouette_score', 0.0),
                "created_at": result.get('created_at'),
                "updated_at": result.get('updated_at')
            }
            
            parent_groups[parent_label]["clusters"].append(cluster_info)
            parent_groups[parent_label]["total_clusters"] += 1
            
            # 检查是否超过阈值
            if result.get('similarity', 0) > self.config.threshold:
                parent_groups[parent_label]["clusters_above_threshold"] += 1
        
        # 计算聚合分数和权重
        for parent_label, parent_data in parent_groups.items():
            clusters = parent_data["clusters"]
            
            # 计算权重 (基于点数)
            total_points = sum(cluster["n_points"] for cluster in clusters)
            if total_points > 0:
                for cluster in clusters:
                    cluster["cluster_weight"] = cluster["n_points"] / total_points
            else:
                # 如果没有点数信息，使用等权重
                for cluster in clusters:
                    cluster["cluster_weight"] = 1.0 / len(clusters)
            
            # 计算聚合分数
            if self.config.aggregation_strategy == AggregationStrategy.WEIGHTED_AVERAGE:
                weighted_sum = sum(
                    cluster["similarity"] * cluster["cluster_weight"] 
                    for cluster in clusters
                )
                parent_data["aggregated_score"] = weighted_sum
            elif self.config.aggregation_strategy == AggregationStrategy.MAX_SIMILARITY:
                parent_data["aggregated_score"] = max(
                    cluster["similarity"] for cluster in clusters
                )
            else:
                # 默认使用加权平均
                weighted_sum = sum(
                    cluster["similarity"] * cluster["cluster_weight"] 
                    for cluster in clusters
                )
                parent_data["aggregated_score"] = weighted_sum
            
            parent_data["aggregation_method"] = self.config.aggregation_strategy.value
        
        return parent_groups
    
    def _build_filtering_matrix(self, all_results: List[Dict[str, Any]], 
                               filtered_results: List[Dict[str, Any]], 
                               comparison_matrix: Dict[str, Any]) -> Dict[str, Any]:
        """
        构建过滤矩阵，显示每个cluster是否通过阈值
        
        Args:
            all_results: 所有原始结果
            filtered_results: 过滤后的结果
            comparison_matrix: 比较矩阵
            
        Returns:
            Dict: 过滤矩阵
        """
        # 创建过滤后的结果ID集合
        filtered_ids = {result.get('id', '') for result in filtered_results}
        
        filtering_matrix = {
            "threshold": self.config.threshold,
            "per_parent_filtering": [],
            "parents_before_filtering": 0,
            "parents_after_filtering": 0
        }
        
        for parent_label, parent_data in comparison_matrix.items():
            clusters_before = parent_data["clusters"]
            clusters_after = []
            
            # 标记每个cluster是否通过阈值
            for cluster in clusters_before:
                cluster_copy = cluster.copy()
                cluster_copy["passed"] = cluster["centroid_id"] in filtered_ids
                if cluster_copy["passed"]:
                    clusters_after.append({
                        "cluster_id": cluster["cluster_id"],
                        "centroid_id": cluster["centroid_id"],
                        "similarity": cluster["similarity"],
                        "n_points": cluster["n_points"]
                    })
            
            # 计算聚合分数
            aggregated_score_before = parent_data.get("aggregated_score", 0)
            
            # 重新计算过滤后的聚合分数
            if clusters_after:
                total_points_after = sum(cluster["n_points"] for cluster in clusters_after)
                if total_points_after > 0:
                    weighted_sum = sum(
                        cluster["similarity"] * (cluster["n_points"] / total_points_after)
                        for cluster in clusters_after
                    )
                    aggregated_score_after = weighted_sum
                else:
                    aggregated_score_after = sum(cluster["similarity"] for cluster in clusters_after) / len(clusters_after)
            else:
                aggregated_score_after = 0
            
            # 添加到过滤矩阵
            filtering_matrix["per_parent_filtering"].append({
                "parent_name": parent_label,
                "parent_type": parent_data["parent_type"],
                "clusters_before_filtering": [
                    {
                        "cluster_id": cluster["cluster_id"],
                        "similarity": cluster["similarity"],
                        "passed": cluster["centroid_id"] in filtered_ids
                    }
                    for cluster in clusters_before
                ],
                "clusters_after_filtering": clusters_after,
                "aggregated_score_before": aggregated_score_before,
                "aggregated_score_after": aggregated_score_after,
                "passed_parent_threshold": len(clusters_after) > 0
            })
        
        # 计算总体统计
        filtering_matrix["parents_before_filtering"] = len(comparison_matrix)
        filtering_matrix["parents_after_filtering"] = sum(
            1 for parent_filter in filtering_matrix["per_parent_filtering"]
            if parent_filter["passed_parent_threshold"]
        )
        
        return filtering_matrix
    
    def _build_aggregation_details(self, filtered_results: List[Dict[str, Any]], 
                                  aggregated_results: Dict[str, float],
                                  comparison_matrix: Dict[str, Any]) -> Dict[str, Any]:
        """
        构建聚合过程的详细信息
        
        Args:
            filtered_results: 过滤后的结果
            aggregated_results: 聚合后的结果
            comparison_matrix: 比较矩阵
            
        Returns:
            Dict: 聚合详情
        """
        aggregation_details = {
            "aggregation_strategy": self.config.aggregation_strategy.value,
            "per_parent_aggregation": [],
            "global_threshold": self.config.threshold,
            "parents_above_threshold": 0,
            "total_parents_processed": len(comparison_matrix)
        }
        
        for parent_label, parent_data in comparison_matrix.items():
            if parent_label in aggregated_results:
                clusters = parent_data["clusters"]
                
                # 只考虑通过阈值的clusters
                passed_clusters = [
                    cluster for cluster in clusters
                    if cluster["similarity"] > self.config.threshold
                ]
                
                if passed_clusters:
                    raw_scores = [cluster["similarity"] for cluster in passed_clusters]
                    weights = [cluster["cluster_weight"] for cluster in passed_clusters]
                    
                    # 重新归一化权重
                    total_weight = sum(weights)
                    if total_weight > 0:
                        weights = [w / total_weight for w in weights]
                    
                    weighted_scores = [score * weight for score, weight in zip(raw_scores, weights)]
                    final_score = aggregated_results[parent_label]
                    
                    aggregation_details["per_parent_aggregation"].append({
                        "parent_name": parent_label,
                        "parent_type": parent_data["parent_type"],
                        "raw_cluster_scores": raw_scores,
                        "cluster_weights": weights,
                        "weighted_scores": weighted_scores,
                        "final_aggregated_score": final_score,
                        "clusters_used": len(passed_clusters),
                        "clusters_above_threshold": len(passed_clusters)
                    })
                    
                    aggregation_details["parents_above_threshold"] += 1
        
        return aggregation_details
    
    def _aggregate_by_parent(self, filtered_results: List[Dict[str, Any]]) -> Dict[str, float]:
        """
        Aggregate filtered results by parent (topic/schema) and calculate similarity scores
        
        Args:
            filtered_results: List of filtered centroid results
            
        Returns:
            Dict[str, float]: Dictionary mapping parent labels to aggregated similarity scores
        """
        # Group results by parent
        parent_groups = {}
        for result in filtered_results:
            parent_label = result.get('parent_label', 'unknown')
            if parent_label not in parent_groups:
                parent_groups[parent_label] = []
            parent_groups[parent_label].append(result)
        
        # Calculate aggregated scores
        aggregated_results = {}
        for parent_label, results in parent_groups.items():
            if self.config.aggregation_strategy == AggregationStrategy.WEIGHTED_AVERAGE:
                # Calculate weighted average based on cluster sizes
                total_points = sum(result.get('n_points', 1) for result in results)
                if total_points > 0:
                    weighted_sum = sum(
                        result.get('similarity', 0) * (result.get('n_points', 1) / total_points)
                        for result in results
                    )
                    aggregated_results[parent_label] = weighted_sum
                else:
                    # Fallback to simple average
                    aggregated_results[parent_label] = sum(
                        result.get('similarity', 0) for result in results
                    ) / len(results)
            
            elif self.config.aggregation_strategy == AggregationStrategy.MAX_SIMILARITY:
                # Use maximum similarity
                aggregated_results[parent_label] = max(
                    result.get('similarity', 0) for result in results
                )
            
            else:
                # Default to weighted average
                total_points = sum(result.get('n_points', 1) for result in results)
                if total_points > 0:
                    weighted_sum = sum(
                        result.get('similarity', 0) * (result.get('n_points', 1) / total_points)
                        for result in results
                    )
                    aggregated_results[parent_label] = weighted_sum
                else:
                    aggregated_results[parent_label] = sum(
                        result.get('similarity', 0) for result in results
                    ) / len(results)
        
        return aggregated_results
    
    def _aggregate_centroid_results(self, 
                                  centroid_results: List[Dict[str, Any]], 
                                  strategy: AggregationStrategy) -> List[Dict[str, Any]]:
        """
        Aggregate multiple centroid results per parent using the specified strategy.
        
        Args:
            centroid_results: List of centroid search results
            strategy: Aggregation strategy to use
            
        Returns:
            List[Dict[str, Any]]: Aggregated results by parent
        """
        if not centroid_results:
            return []
        
        # Group by parent_id
        parent_groups = {}
        for result in centroid_results:
            parent_id = result.get('parent_id', '')
            if parent_id not in parent_groups:
                parent_groups[parent_id] = []
            parent_groups[parent_id].append(result)
        
        aggregated_results = []
        
        for parent_id, parent_results in parent_groups.items():
            if strategy == AggregationStrategy.BEST_CLUSTER:
                # Use the cluster with highest similarity
                best_result = max(parent_results, key=lambda x: x.get('similarity', 0.0))
                aggregated_results.append(best_result)
                
            elif strategy == AggregationStrategy.WEIGHTED_AVERAGE:
                # Weight by cluster size (n_points)
                total_points = sum(r.get('n_points', 0) for r in parent_results)
                if total_points > 0:
                    weighted_similarity = sum(
                        r.get('similarity', 0.0) * r.get('n_points', 0) 
                        for r in parent_results
                    ) / total_points
                else:
                    weighted_similarity = np.mean([r.get('similarity', 0.0) for r in parent_results])
                
                # Create aggregated result
                representative_result = parent_results[0].copy()
                representative_result['similarity'] = weighted_similarity
                representative_result['n_points'] = total_points
                representative_result['aggregated_clusters'] = len(parent_results)
                aggregated_results.append(representative_result)
                
            elif strategy == AggregationStrategy.MULTI_CLUSTER:
                # Return multiple results per parent (up to max_results_per_topic)
                sorted_results = sorted(parent_results, key=lambda x: x.get('similarity', 0.0), reverse=True)
                for result in sorted_results[:self.config.max_results_per_topic]:
                    aggregated_results.append(result)
                    
            elif strategy == AggregationStrategy.THRESHOLD_BASED:
                # Only include clusters above cluster similarity threshold
                for result in parent_results:
                    if result.get('similarity', 0.0) >= self.config.cluster_similarity_threshold:
                        aggregated_results.append(result)
        
        # Sort by similarity descending
        aggregated_results.sort(key=lambda x: x.get('similarity', 0.0), reverse=True)
        
        return aggregated_results
    
    def _build_search_matrix(self, centroid_results: List[Dict[str, Any]], threshold: float) -> Dict[str, Any]:
        """
        构建详细的搜索矩阵用于日志记录
        
        Args:
            centroid_results: 中心点搜索结果
            threshold: 阈值
            
        Returns:
            Dict[str, Any]: 搜索矩阵
        """
        search_matrix = {}
        
        # 按 parent 分组
        parent_groups = {}
        for result in centroid_results:
            parent_label = result.get('parent_label', '')
            if parent_label not in parent_groups:
                parent_groups[parent_label] = []
            parent_groups[parent_label].append(result)
        
        # 构建每个 parent 的详细信息
        for parent_label, parent_results in parent_groups.items():
            clusters = []
            total_points = 0
            
            for result in parent_results:
                cluster_info = {
                    "cluster_id": result.get('cluster_id', 0),
                    "centroid_id": result.get('id', ''),
                    "similarity": result.get('similarity', 0.0),
                    "n_points": result.get('n_points', 0),
                    "inertia": result.get('inertia', 0.0),
                    "silhouette_score": result.get('silhouette_score', 0.0),
                    "passes_threshold": result.get('similarity', 0.0) >= threshold
                }
                clusters.append(cluster_info)
                total_points += result.get('n_points', 0)
            
            # 计算聚类权重
            for cluster in clusters:
                cluster["cluster_weight"] = cluster["n_points"] / total_points if total_points > 0 else 0
            
            # 计算聚合分数（简化版加权平均）
            aggregated_score = 0.0
            if clusters:
                if total_points > 0:
                    aggregated_score = sum(c["similarity"] * c["cluster_weight"] for c in clusters)
                else:
                    aggregated_score = sum(c["similarity"] for c in clusters) / len(clusters)
            
            search_matrix[parent_label] = {
                "clusters": clusters,
                "aggregated_score": aggregated_score,
                "aggregation_method": self.config.aggregation_strategy.value,
                "total_clusters": len(clusters),
                "clusters_above_threshold": sum(1 for c in clusters if c["passes_threshold"]),
                "total_points": total_points
            }
        
        return search_matrix
    
    def _aggregate_centroid_results_with_details(self, 
                                               centroid_results: List[Dict[str, Any]], 
                                               strategy: AggregationStrategy) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        聚合中心点结果并返回详细信息
        
        Args:
            centroid_results: 中心点搜索结果
            strategy: 聚合策略
            
        Returns:
            Tuple[List[Dict[str, Any]], Dict[str, Any]]: (聚合结果, 聚合详细信息)
        """
        # 使用现有的方法获取聚合结果
        aggregated_results = self._aggregate_centroid_results(centroid_results, strategy)
        
        # 构建详细的聚合信息
        parent_groups = {}
        for result in centroid_results:
            parent_id = result.get('parent_id', '')
            if parent_id not in parent_groups:
                parent_groups[parent_id] = []
            parent_groups[parent_id].append(result)
        
        per_parent_aggregation = []
        for parent_id, parent_results in parent_groups.items():
            if not parent_results:
                continue
                
            parent_name = parent_results[0].get('parent_label', 'unknown')
            parent_type = parent_results[0].get('parent_type', 'unknown')
            
            raw_scores = [r.get('similarity', 0.0) for r in parent_results]
            cluster_weights = []
            total_points = sum(r.get('n_points', 0) for r in parent_results)
            
            # 计算权重
            for result in parent_results:
                n_points = result.get('n_points', 0)
                weight = n_points / total_points if total_points > 0 else 1.0 / len(parent_results)
                cluster_weights.append(weight)
            
            # 计算加权分数
            weighted_scores = [score * weight for score, weight in zip(raw_scores, cluster_weights)]
            
            # 找到最终聚合分数
            final_score = 0.0
            for agg_result in aggregated_results:
                if agg_result.get('parent_id', '') == parent_id:
                    final_score = agg_result.get('similarity', 0.0)
                    break
            
            per_parent_aggregation.append({
                "parent_name": parent_name,
                "parent_type": parent_type,
                "parent_id": parent_id,
                "raw_cluster_scores": raw_scores,
                "cluster_weights": cluster_weights,
                "weighted_scores": weighted_scores,
                "final_aggregated_score": final_score,
                "clusters_used": len(parent_results),
                "clusters_above_threshold": sum(1 for score in raw_scores if score >= self.config.threshold)
            })
        
        aggregation_details = {
            "aggregation_strategy": strategy.value,
            "per_parent_aggregation": per_parent_aggregation,
            "global_threshold": self.config.threshold,
            "parents_above_threshold": sum(1 for agg in per_parent_aggregation if agg["final_aggregated_score"] >= self.config.threshold),
            "total_parents_processed": len(per_parent_aggregation)
        }
        
        return aggregated_results, aggregation_details
    
    def _apply_threshold_filtering_with_details(self, 
                                              aggregated_results: List[Dict[str, Any]], 
                                              threshold: float) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        应用阈值过滤并返回详细信息
        
        Args:
            aggregated_results: 聚合后的结果
            threshold: 阈值
            
        Returns:
            Tuple[List[Dict[str, Any]], Dict[str, Any]]: (过滤结果, 过滤详细信息)
        """
        filtered_results = []
        per_parent_filtering = []
        
        for result in aggregated_results:
            parent_name = result.get('parent_label', 'unknown')
            parent_type = result.get('parent_type', 'unknown')
            similarity = result.get('similarity', 0.0)
            passed = similarity >= threshold
            
            if passed:
                filtered_results.append(result)
            
            # 为日志记录构建过滤信息
            # 注意：这里简化了，因为我们已经聚合了，所以每个 parent 只有一个分数
            per_parent_filtering.append({
                "parent_name": parent_name,
                "parent_type": parent_type,
                "aggregated_score_before": similarity,
                "aggregated_score_after": similarity if passed else 0.0,
                "passed_parent_threshold": passed,
                "clusters_info": "已聚合"  # 简化信息
            })
        
        filtering_matrix = {
            "threshold": threshold,
            "per_parent_filtering": per_parent_filtering,
            "parents_before_filtering": len(aggregated_results),
            "parents_after_filtering": len(filtered_results)
        }
        
        return filtered_results, filtering_matrix
    
    def get_cluster_insights(self, parent_id: str, parent_type: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed insights about clusters for a specific parent.
        
        Args:
            parent_id: Parent topic or schema ID
            parent_type: 'topic' or 'schema'
            
        Returns:
            Optional[Dict[str, Any]]: Cluster insights or None if not found
        """
        try:
            centroids = self.centroids_model.get_centroids_by_parent(parent_id, parent_type)
            
            if not centroids:
                return None
            
            # Calculate cluster statistics
            total_points = sum(c.n_points for c in centroids)
            total_inertia = sum(c.inertia for c in centroids)
            
            cluster_sizes = [c.n_points for c in centroids]
            cluster_balance = max(cluster_sizes) / total_points if total_points > 0 else 0
            
            # Cluster distribution
            cluster_info = []
            for centroid in centroids:
                cluster_info.append({
                    "cluster_id": centroid.cluster_id,
                    "n_points": centroid.n_points,
                    "percentage": (centroid.n_points / total_points * 100) if total_points > 0 else 0,
                    "inertia": centroid.inertia,
                    "created_at": centroid.created_at.isoformat() if centroid.created_at else None,
                    "updated_at": centroid.updated_at.isoformat() if centroid.updated_at else None
                })
            
            return {
                "parent_id": parent_id,
                "parent_type": parent_type,
                "parent_label": centroids[0].parent_label,
                "k": len(centroids),
                "total_points": total_points,
                "total_inertia": total_inertia,
                "avg_inertia": total_inertia / len(centroids) if centroids else 0,
                "cluster_balance": cluster_balance,
                "cluster_info": cluster_info,
                "quality_assessment": self._assess_cluster_quality(centroids, total_points)
            }
            
        except Exception as e:
            return None
    
    def _assess_cluster_quality(self, centroids: List[Centroid], total_points: int) -> Dict[str, Any]:
        """
        Assess the quality of clusters for a parent.
        
        Args:
            centroids: List of centroids
            total_points: Total number of points across all clusters
            
        Returns:
            Dict[str, Any]: Quality assessment
        """
        if not centroids:
            return {"quality": "no_data", "warnings": ["No centroids found"]}
        
        warnings = []
        quality_score = 0
        
        # Check cluster balance
        cluster_sizes = [c.n_points for c in centroids]
        largest_cluster_ratio = max(cluster_sizes) / total_points if total_points > 0 else 0
        
        if largest_cluster_ratio > 0.8:
            warnings.append(f"Imbalanced clusters: {largest_cluster_ratio:.1%} in largest cluster")
        else:
            quality_score += 25
        
        # Check cluster count
        k = len(centroids)
        if k == 1:
            warnings.append("Only one cluster - consider if k-means is beneficial")
        elif k > 6:
            warnings.append(f"Many clusters ({k}) - may be over-segmented")
        else:
            quality_score += 25
        
        # Check cluster sizes
        min_size = min(cluster_sizes)
        if min_size < self.config.min_cluster_size:
            warnings.append(f"Small cluster found: {min_size} points")
        else:
            quality_score += 25
        
        # Check inertia
        avg_inertia = sum(c.inertia for c in centroids) / len(centroids)
        if avg_inertia > self.config.max_inertia_threshold:
            warnings.append(f"High inertia: {avg_inertia:.2f}")
        else:
            quality_score += 25
        
        # Determine overall quality
        if quality_score >= 75:
            quality = "excellent"
        elif quality_score >= 50:
            quality = "good"
        elif quality_score >= 25:
            quality = "fair"
        else:
            quality = "poor"
        
        return {
            "quality": quality,
            "quality_score": quality_score,
            "warnings": warnings,
            "metrics": {
                "cluster_balance": largest_cluster_ratio,
                "cluster_count": k,
                "min_cluster_size": min_size,
                "avg_inertia": avg_inertia
            }
        }
    
    def search_similar_parents(self, query: str, search_type: str = "topic", 
                             limit: int = 10) -> List[Dict[str, Any]]:
        """
        Search for similar parents (topics/schemas) using k-means centroids.
        
        Args:
            query: Search query string
            search_type: 'topic' or 'schema'
            limit: Maximum number of results to return
            
        Returns:
            List[Dict[str, Any]]: List of similar parents with details
        """
        try:
            # Generate query embedding
            query_embedding = self._get_embedding(query)
            
            # Search centroids
            centroid_results = self.centroids_model.similarity_search_centroids(
                user_id=self.user_id,
                query_embedding=query_embedding,
                parent_type=search_type,
                threshold=0.0,
                limit=limit * 5  # Get more for aggregation
            )
            
            # Aggregate results
            aggregated_results = self._aggregate_centroid_results(
                centroid_results, 
                AggregationStrategy.WEIGHTED_AVERAGE
            )
            
            # Enhance results with cluster insights
            enhanced_results = []
            for result in aggregated_results[:limit]:
                parent_id = result.get('parent_id', '')
                cluster_insights = self.get_cluster_insights(parent_id, search_type)
                
                enhanced_result = {
                    **result,
                    "cluster_insights": cluster_insights
                }
                enhanced_results.append(enhanced_result)
            
            return enhanced_results
            
        except Exception as e:
            return []
    
    def get_search_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about the k-means search system.
        
        Returns:
            Dict[str, Any]: Search system statistics
        """
        try:
            # Get centroids statistics
            centroids_stats = self.centroids_model.get_centroids_statistics()
            
            # Get topic/schema counts
            topic_count = len(self.topic_model.get_topics_by_user(self.user_id))
            schema_count = len(self.schema_model.get_schemas_by_user(self.user_id))
            
            return {
                "user_id": self.user_id,
                "centroids_statistics": centroids_stats,
                "total_topics": topic_count,
                "total_schemas": schema_count,
                "search_config": {
                    "threshold": self.config.threshold,
                    "aggregation_strategy": self.config.aggregation_strategy.value,
                    "top_k_clusters": self.config.top_k_clusters,
                    "max_results_per_topic": self.config.max_results_per_topic
                },
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def update_search_config(self, **kwargs):
        """
        Update search configuration parameters.
        
        Args:
            **kwargs: Configuration parameters to update
        """
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
            else:
                raise ValueError(f"Unknown configuration parameter: {key}")
    
    def cleanup_search_cache(self):
        """Clean up any cached search data."""
        # The search logger might have cached data
        return True