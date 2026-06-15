"""
Search Logger Module
==================
专门的搜索日志系统，用于记录不同搜索方法的详细信息。
"""

import os
import logging
import json
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class SearchResult:
    """搜索结果的数据类"""
    label: str
    similarity: float
    n_points: int
    search_type: str
    item_id: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class SearchLogEntry:
    """搜索日志条目的数据类"""
    timestamp: datetime = field(default_factory=datetime.now)
    search_method: str = ""
    query: str = ""
    search_type: str = ""
    user_id: str = ""
    threshold: float = 0.0
    total_results: int = 0
    filtered_results: int = 0
    execution_time_ms: float = 0.0
    success: bool = True
    error_message: str = ""
    raw_results: List[SearchResult] = field(default_factory=list)
    filtered_results_data: List[SearchResult] = field(default_factory=list)


class SearchLogger:
    """
    基础搜索日志类
    
    提供统一的搜索日志记录接口，包括：
    - 搜索过程的开始和结束
    - 搜索结果的详细记录
    - 性能指标统计
    - 错误信息记录
    - 文件日志记录（与内存处理日志类似的目录结构）
    """
    
    def __init__(self, logger_name: str = "SearchLogger", user_id: Optional[str] = None):
        """
        初始化搜索日志器
        
        Args:
            logger_name (str): 日志器名称
            user_id (Optional[str]): 用户ID，用于创建用户特定的日志文件
        """
        self.logger_name = logger_name
        self.user_id = user_id
        self.session_id = str(uuid.uuid4())
        self.start_time = datetime.now()
        
        # 创建控制台日志器
        self.logger = logging.getLogger(logger_name)
        self.logger.setLevel(logging.INFO)
        
        # 如果还没有处理器，添加一个
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
        
        # 设置文件日志
        self._setup_file_logging()
        
        # 当前搜索会话
        self.current_search: Optional[SearchLogEntry] = None
    
    def _serialize_datetimes(self, data: Any) -> Any:
        """Recursively convert datetime objects to ISO 8601 strings."""
        if isinstance(data, dict):
            return {k: self._serialize_datetimes(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._serialize_datetimes(item) for item in data]
        elif isinstance(data, datetime):
            return data.isoformat()
        else:
            return data

    def _setup_file_logging(self):
        """设置文件日志记录"""
        # 创建搜索日志目录
        log_dir = Path("/app/logs/search_logger")
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建基于搜索方法的子目录
        method_dir = log_dir / self.logger_name.lower().replace("logger", "")
        method_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建日志文件（带时间戳和会话ID）
        timestamp = self.start_time.strftime("%Y%m%d_%H%M%S")
        log_filename = f"search_{timestamp}_{self.session_id[:8]}.jsonl"
        self.log_file_path = method_dir / log_filename
        
        # 如果有用户ID，也创建用户特定的日志文件
        if self.user_id:
            user_log_dir = method_dir / "users" / self.user_id
            user_log_dir.mkdir(parents=True, exist_ok=True)
            self.user_log_file_path = user_log_dir / log_filename
        else:
            self.user_log_file_path = None
    
    def _log_to_file(self, data: Dict[str, Any]):
        """将日志条目写入文件（JSON Lines格式）"""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "session_id": self.session_id,
            "logger_name": self.logger_name,
            "user_id": self.user_id,
            **data
        }
        
        serializable_log_entry = self._serialize_datetimes(log_entry)
        
        # 写入主日志文件
        try:
            with open(self.log_file_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(serializable_log_entry, ensure_ascii=False) + '\n')
        except Exception as e:
            self.logger.error(f"无法写入主日志文件: {e}")
        
        # 写入用户特定日志文件
        if self.user_log_file_path:
            try:
                with open(self.user_log_file_path, 'a', encoding='utf-8') as f:
                    f.write(json.dumps(serializable_log_entry, ensure_ascii=False) + '\n')
            except Exception as e:
                self.logger.error(f"无法写入用户日志文件: {e}")
        
    def start_search(self, search_method: str, query: str, search_type: str, user_id: str, threshold: float = 0.0) -> SearchLogEntry:
        """
        开始一次搜索，创建日志条目
        
        Args:
            search_method (str): 搜索方法名称
            query (str): 搜索查询
            search_type (str): 搜索类型
            user_id (str): 用户ID
            threshold (float): 相似度阈值
            
        Returns:
            SearchLogEntry: 搜索日志条目
        """
        self.current_search = SearchLogEntry(
            search_method=search_method,
            query=query,
            search_type=search_type,
            user_id=user_id,
            threshold=threshold
        )
        
        self.logger.info(f"🔍 [{search_method}] 搜索开始 - 查询: '{query}', 类型: {search_type}, 用户: {user_id}, 阈值: {threshold}")
        
        # 写入文件日志
        self._log_to_file({
            "event": "search_start",
            "search_method": search_method,
            "query": query,
            "search_type": search_type,
            "user_id": user_id,
            "threshold": threshold
        })
        
        return self.current_search
    
    def log_raw_results(self, results: List[Dict[str, Any]]) -> None:
        """
        记录原始搜索结果（从SQL返回的所有结果）
        
        Args:
            results (List[Dict[str, Any]]): 原始搜索结果
        """
        if not self.current_search:
            self.logger.warning("没有活动的搜索会话")
            return
        
        # 转换为SearchResult对象
        search_results = []
        for result in results:
            search_result = SearchResult(
                label=result.get('label', ''),
                similarity=result.get('similarity', 0.0),
                n_points=result.get('n_points', 0),
                search_type=self.current_search.search_type,
                item_id=result.get('id', ''),
                created_at=result.get('created_at'),
                updated_at=result.get('updated_at')
            )
            search_results.append(search_result)
        
        self.current_search.raw_results = search_results
        self.current_search.total_results = len(search_results)
        
        self.logger.info(f"📊 [{self.current_search.search_method}] 从SQL获取 {len(search_results)} 条原始结果")
        
        # 记录前5个结果的详细信息
        for i, result in enumerate(search_results[:5]):
            self.logger.info(f"   {i+1}. {result.label} - 相似度: {result.similarity:.3f} - 点数: {result.n_points}")
        
        if len(search_results) > 5:
            self.logger.info(f"   ... 还有 {len(search_results) - 5} 条结果")
        
        # 写入文件日志
        self._log_to_file({
            "event": "raw_results_logged",
            "total_results": len(search_results),
            "results": [
                {
                    "label": r.label,
                    "similarity": r.similarity,
                    "n_points": r.n_points,
                    "item_id": r.item_id
                } for r in search_results
            ]
        })
    
    def log_filtered_results(self, filtered_results: List[Dict[str, Any]]) -> None:
        """
        记录过滤后的搜索结果（根据阈值过滤后的结果）
        
        Args:
            filtered_results (List[Dict[str, Any]]): 过滤后的搜索结果
        """
        if not self.current_search:
            self.logger.warning("没有活动的搜索会话")
            return
        
        # 转换为SearchResult对象
        filtered_search_results = []
        for result in filtered_results:
            search_result = SearchResult(
                label=result.get('label', ''),
                similarity=result.get('similarity', 0.0),
                n_points=result.get('n_points', 0),
                search_type=self.current_search.search_type,
                item_id=result.get('id', ''),
                created_at=result.get('created_at'),
                updated_at=result.get('updated_at')
            )
            filtered_search_results.append(search_result)
        
        self.current_search.filtered_results_data = filtered_search_results
        self.current_search.filtered_results = len(filtered_search_results)
        
        if filtered_search_results:
            self.logger.info(f"✅ [{self.current_search.search_method}] 阈值过滤后保留 {len(filtered_search_results)} 条结果")
            
            # 记录过滤后的结果
            for i, result in enumerate(filtered_search_results):
                self.logger.info(f"   ✓ {i+1}. {result.label} - 相似度: {result.similarity:.3f} - 点数: {result.n_points}")
        else:
            self.logger.info(f"❌ [{self.current_search.search_method}] 阈值过滤后无结果保留 (阈值: {self.current_search.threshold})")
        
        # 写入文件日志
        self._log_to_file({
            "event": "filtered_results_logged",
            "filtered_results": len(filtered_search_results),
            "threshold": self.current_search.threshold,
            "results": [
                {
                    "label": r.label,
                    "similarity": r.similarity,
                    "n_points": r.n_points,
                    "item_id": r.item_id
                } for r in filtered_search_results
            ]
        })
    
    def end_search(self, success: bool = True, error_message: str = "", execution_time_ms: float = 0.0) -> Optional[SearchLogEntry]:
        """
        结束搜索并记录最终结果
        
        Args:
            success (bool): 搜索是否成功
            error_message (str): 错误信息（如果有）
            execution_time_ms (float): 执行时间（毫秒）
            
        Returns:
            Optional[SearchLogEntry]: 完整的搜索日志条目
        """
        if not self.current_search:
            self.logger.warning("没有活动的搜索会话")
            return None
        
        self.current_search.success = success
        self.current_search.error_message = error_message
        self.current_search.execution_time_ms = execution_time_ms
        
        # 记录最终结果
        if success:
            self.logger.info(f"🎯 [{self.current_search.search_method}] 搜索完成 - "
                           f"原始结果: {self.current_search.total_results}, "
                           f"过滤结果: {self.current_search.filtered_results}, "
                           f"执行时间: {execution_time_ms:.2f}ms")
        else:
            self.logger.error(f"❌ [{self.current_search.search_method}] 搜索失败 - {error_message}")
        
        # 写入文件日志
        self._log_to_file({
            "event": "search_end",
            "success": success,
            "error_message": error_message,
            "execution_time_ms": execution_time_ms,
            "total_results": self.current_search.total_results,
            "filtered_results": self.current_search.filtered_results,
            "search_method": self.current_search.search_method,
            "query": self.current_search.query,
            "search_type": self.current_search.search_type,
            "threshold": self.current_search.threshold
        })
        
        # 返回完整的日志条目
        completed_search = self.current_search
        self.current_search = None
        
        return completed_search
    
    def log_step(self, step_name: str, message: str) -> None:
        """
        记录搜索过程中的步骤
        
        Args:
            step_name (str): 步骤名称
            message (str): 步骤消息
        """
        if self.current_search:
            method_name = self.current_search.search_method
            self.logger.info(f"🔧 [{method_name}] {step_name}: {message}")
        else:
            self.logger.info(f"🔧 [{step_name}] {message}")


class CentroidsGateLogger(SearchLogger):
    """
    Centroids Gate 专用日志记录类
    
    继承自 SearchLogger，提供 centroids gate 特定的日志功能：
    - 记录embedding生成过程
    - 记录阈值判断逻辑
    - 记录预筛选结果
    - 统计不同类型的centroids查询结果
    - K-means系统：记录多cluster结果矩阵
    - K-means系统：记录聚合策略和权重信息
    - K-means系统：记录每个cluster的详细相似度分数
    """
    
    def __init__(self, user_id: Optional[str] = None):
        """
        初始化 Centroids Gate 日志器
        
        Args:
            user_id (Optional[str]): 用户ID，用于创建用户特定的日志文件
        """
        super().__init__("CentroidsGateLogger", user_id)
        self.gate_statistics = {
            "total_queries": 0,
            "topic_queries": 0,
            "schema_queries": 0,
            "successful_gates": 0,
            "failed_gates": 0,
            "threshold_blocks": 0,
            # K-means specific statistics
            "kmeans_queries": 0,
            "single_centroid_queries": 0,
            "total_clusters_searched": 0,
            "avg_clusters_per_query": 0,
            "cluster_hits": 0,
            "aggregation_methods_used": {}
        }
        
        # Override the directory structure for centroids gate
        self._setup_centroidsgate_file_logging()
    
    def _setup_centroidsgate_file_logging(self):
        """设置 centroids gate 专用的文件日志记录"""
        # 创建 centroids gate 专用日志目录
        log_dir = Path("/app/logs/search_logger/centroidsgate")
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建日志文件（带时间戳和会话ID）
        timestamp = self.start_time.strftime("%Y%m%d_%H%M%S")
        log_filename = f"centroids_gate_{timestamp}_{self.session_id[:8]}.jsonl"
        self.log_file_path = log_dir / log_filename
        
        # 如果有用户ID，也创建用户特定的日志文件
        if self.user_id:
            user_log_dir = log_dir / "users" / self.user_id
            user_log_dir.mkdir(parents=True, exist_ok=True)
            self.user_log_file_path = user_log_dir / log_filename
        else:
            self.user_log_file_path = None
    
    def start_centroids_gate(self, query: str, search_type: str, user_id: str, threshold: float) -> SearchLogEntry:
        """
        开始 centroids gate 搜索
        
        Args:
            query (str): 搜索查询
            search_type (str): 搜索类型 ("topic" 或 "schema")
            user_id (str): 用户ID
            threshold (float): 相似度阈值
            
        Returns:
            SearchLogEntry: 搜索日志条目
        """
        self.gate_statistics["total_queries"] += 1
        if search_type == "topic":
            self.gate_statistics["topic_queries"] += 1
        elif search_type == "schema":
            self.gate_statistics["schema_queries"] += 1
        
        return self.start_search("CENTROIDS_GATE", query, search_type, user_id, threshold)
    
    def log_kmeans_search_start(self, query: str, search_type: str, user_id: str, 
                              aggregation_strategy: str, top_k_clusters: int, threshold: float):
        """
        记录K-means搜索开始，包含聚合策略和配置信息
        
        Args:
            query (str): 查询文本
            search_type (str): 搜索类型
            user_id (str): 用户ID
            aggregation_strategy (str): 聚合策略 (weighted_average, max_similarity, etc.)
            top_k_clusters (int): 使用的top-k clusters数量
            threshold (float): 相似度阈值
        """
        self.gate_statistics["kmeans_queries"] += 1
        
        # 统计聚合策略使用情况
        if aggregation_strategy not in self.gate_statistics["aggregation_methods_used"]:
            self.gate_statistics["aggregation_methods_used"][aggregation_strategy] = 0
        self.gate_statistics["aggregation_methods_used"][aggregation_strategy] += 1
        
        self.log_step("KMEANS_SEARCH_START", 
                     f"开始K-means centroids gate搜索 - 聚合策略: {aggregation_strategy}, Top-K: {top_k_clusters}")
        
        # 写入详细配置到文件日志
        self._log_to_file({
            "event": "kmeans_search_start",
            "query": query,
            "search_type": search_type,
            "user_id": user_id,
            "aggregation_strategy": aggregation_strategy,
            "top_k_clusters": top_k_clusters,
            "threshold": threshold,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_embedding_call_start(self, query: str) -> None:
        """
        记录开始调用embedding API
        
        Args:
            query (str): 查询文本
        """
        self.log_step("EMBEDDING_CALL_START", f"开始调用embedding API为查询 '{query}' 生成向量")
        
        # 写入文件日志
        self._log_to_file({
            "event": "embedding_call_start",
            "query": query,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_embedding_call_end(self, query: str, embedding_length: int, duration_ms: float) -> None:
        """
        记录embedding API调用结束
        
        Args:
            query (str): 查询文本
            embedding_length (int): 生成的embedding向量长度
            duration_ms (float): API调用耗时(毫秒)
        """
        self.log_step("EMBEDDING_CALL_END", f"embedding API调用完成，耗时 {duration_ms:.2f}ms，生成 {embedding_length} 维向量")
        
        # 写入文件日志
        self._log_to_file({
            "event": "embedding_call_end",
            "query": query,
            "embedding_length": embedding_length,
            "duration_ms": duration_ms,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_sql_query_start(self, search_type: str, threshold: float) -> None:
        """
        记录开始SQL查询
        
        Args:
            search_type (str): 搜索类型
            threshold (float): 阈值
        """
        self.log_step("SQL_QUERY_START", f"开始SQL查询 centroids ({search_type}, threshold={threshold})")
        
        # 写入文件日志
        self._log_to_file({
            "event": "sql_query_start", 
            "search_type": search_type,
            "threshold": threshold,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_sql_query_end(self, search_type: str, result_count: int, duration_ms: float) -> None:
        """
        记录SQL查询结束
        
        Args:
            search_type (str): 搜索类型
            result_count (int): 返回结果数量
            duration_ms (float): SQL查询耗时(毫秒)
        """
        self.log_step("SQL_QUERY_END", f"SQL查询完成，耗时 {duration_ms:.2f}ms，返回 {result_count} 条结果")
        
        # 写入文件日志
        self._log_to_file({
            "event": "sql_query_end",
            "search_type": search_type,
            "result_count": result_count,
            "duration_ms": duration_ms,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_filtering_start(self, total_results: int, threshold: float) -> None:
        """
        记录开始阈值过滤
        
        Args:
            total_results (int): 待过滤的结果总数
            threshold (float): 过滤阈值
        """
        self.log_step("FILTERING_START", f"开始阈值过滤，{total_results} 条结果，阈值 {threshold}")
        
        # 写入文件日志
        self._log_to_file({
            "event": "filtering_start",
            "total_results": total_results,
            "threshold": threshold,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_filtering_end(self, total_results: int, filtered_results: int, duration_ms: float) -> None:
        """
        记录阈值过滤结束
        
        Args:
            total_results (int): 原始结果总数
            filtered_results (int): 过滤后结果数
            duration_ms (float): 过滤耗时(毫秒)
        """
        self.log_step("FILTERING_END", f"阈值过滤完成，耗时 {duration_ms:.2f}ms，{total_results} → {filtered_results} 条结果")
        
        # 写入文件日志
        self._log_to_file({
            "event": "filtering_end",
            "total_results": total_results,
            "filtered_results": filtered_results,
            "duration_ms": duration_ms,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_cluster_search_matrix(self, search_matrix: Dict[str, Any]):
        """
        记录K-means cluster搜索结果矩阵 - 这是团队测试的关键信息
        
        Args:
            search_matrix (Dict[str, Any]): 包含每个topic/schema的每个cluster的相似度分数矩阵
                {
                    "topic_name_1": {
                        "clusters": [
                            {
                                "cluster_id": 0,
                                "centroid_id": "uuid-1",
                                "similarity": 0.85,
                                "n_points": 150,
                                "cluster_weight": 0.7,
                                "inertia": 12.34,
                                "silhouette_score": 0.65
                            },
                            {
                                "cluster_id": 1,
                                "centroid_id": "uuid-2", 
                                "similarity": 0.72,
                                "n_points": 80,
                                "cluster_weight": 0.3,
                                "inertia": 8.91,
                                "silhouette_score": 0.58
                            }
                        ],
                        "aggregated_score": 0.801,
                        "aggregation_method": "weighted_average",
                        "total_clusters": 2,
                        "clusters_above_threshold": 2
                    },
                    "schema_name_1": {
                        ...
                    }
                }
        """
        if not self.current_search:
            self.logger.warning("没有活动的搜索会话")
            return
        
        # 统计cluster信息
        total_clusters_in_matrix = 0
        clusters_above_threshold = 0
        
        for parent_name, parent_data in search_matrix.items():
            clusters = parent_data.get("clusters", [])
            total_clusters_in_matrix += len(clusters)
            clusters_above_threshold += parent_data.get("clusters_above_threshold", 0)
            
            # 记录每个parent的cluster详情
            self.logger.info(f"📊 [{self.current_search.search_method}] {parent_name} - "
                           f"{len(clusters)} clusters, 聚合分数: {parent_data.get('aggregated_score', 0):.3f}")
            
            for cluster in clusters:
                self.logger.info(f"   🔸 Cluster {cluster.get('cluster_id', 'N/A')}: "
                               f"相似度 {cluster.get('similarity', 0):.3f}, "
                               f"权重 {cluster.get('cluster_weight', 0):.3f}, "
                               f"点数 {cluster.get('n_points', 0)}")
        
        # 更新统计信息
        self.gate_statistics["total_clusters_searched"] += total_clusters_in_matrix
        self.gate_statistics["cluster_hits"] += clusters_above_threshold
        if self.gate_statistics["kmeans_queries"] > 0:
            self.gate_statistics["avg_clusters_per_query"] = (
                self.gate_statistics["total_clusters_searched"] / self.gate_statistics["kmeans_queries"]
            )
        
        self.logger.info(f"🎯 [{self.current_search.search_method}] 搜索矩阵总览: "
                        f"{len(search_matrix)} 个parents, "
                        f"{total_clusters_in_matrix} 个clusters, "
                        f"{clusters_above_threshold} 个超过阈值")
        
        # 写入完整矩阵到文件日志（这是关键信息）
        self._log_to_file({
            "event": "cluster_search_matrix",
            "search_matrix": search_matrix,  # 完整的搜索矩阵
            "matrix_statistics": {
                "total_parents": len(search_matrix),
                "total_clusters": total_clusters_in_matrix,
                "clusters_above_threshold": clusters_above_threshold,
                "threshold": self.current_search.threshold
            },
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_aggregation_process(self, aggregation_details: Dict[str, Any]):
        """
        记录K-means结果聚合过程的详细信息
        
        Args:
            aggregation_details (Dict[str, Any]): 聚合过程的详细信息
                {
                    "aggregation_strategy": "weighted_average",
                    "per_parent_aggregation": [
                        {
                            "parent_name": "topic_1",
                            "parent_type": "topic",
                            "raw_cluster_scores": [0.85, 0.72, 0.68],
                            "cluster_weights": [0.5, 0.3, 0.2],
                            "weighted_scores": [0.425, 0.216, 0.136],
                            "final_aggregated_score": 0.777,
                            "clusters_used": 3,
                            "clusters_above_threshold": 2
                        }
                    ],
                    "global_threshold": 0.5,
                    "parents_above_threshold": 1,
                    "total_parents_processed": 1
                }
        """
        if not self.current_search:
            self.logger.warning("没有活动的搜索会话")
            return
        
        strategy = aggregation_details.get("aggregation_strategy", "unknown")
        per_parent = aggregation_details.get("per_parent_aggregation", [])
        
        self.log_step("AGGREGATION_PROCESS", 
                     f"使用 {strategy} 聚合策略处理 {len(per_parent)} 个parents的cluster结果")
        
        # 记录每个parent的聚合过程
        for parent_agg in per_parent:
            parent_name = parent_agg.get("parent_name", "unknown")
            raw_scores = parent_agg.get("raw_cluster_scores", [])
            weights = parent_agg.get("cluster_weights", [])
            final_score = parent_agg.get("final_aggregated_score", 0)
            
            self.logger.info(f"   🔄 {parent_name}: "
                           f"原始分数 {[f'{s:.3f}' for s in raw_scores]} → "
                           f"聚合分数 {final_score:.3f} "
                           f"(权重: {[f'{w:.2f}' for w in weights]})")
        
        # 写入详细聚合信息到文件
        self._log_to_file({
            "event": "aggregation_process_detailed",
            "aggregation_details": aggregation_details,  # 完整的聚合过程信息
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_cluster_performance_metrics(self, performance_metrics: Dict[str, Any]):
        """
        记录K-means cluster的性能指标，用于系统优化和测试
        
        Args:
            performance_metrics (Dict[str, Any]): 性能指标
                {
                    "query_embedding_time_ms": 45.2,
                    "sql_query_time_ms": 123.5,
                    "cluster_similarity_calculation_time_ms": 67.8,
                    "aggregation_time_ms": 12.3,
                    "total_search_time_ms": 248.8,
                    "clusters_processed": 15,
                    "centroids_table_hits": 8,
                    "cache_hits": 3,
                    "cache_misses": 5
                }
        """
        if not self.current_search:
            self.logger.warning("没有活动的搜索会话")
            return
        
        total_time = performance_metrics.get("total_search_time_ms", 0)
        clusters_processed = performance_metrics.get("clusters_processed", 0)
        
        self.log_step("PERFORMANCE_METRICS", 
                     f"K-means搜索性能: 总耗时 {total_time:.2f}ms, 处理 {clusters_processed} 个clusters")
        
        # 记录性能分解
        embedding_time = performance_metrics.get("query_embedding_time_ms", 0)
        sql_time = performance_metrics.get("sql_query_time_ms", 0)
        similarity_time = performance_metrics.get("cluster_similarity_calculation_time_ms", 0)
        aggregation_time = performance_metrics.get("aggregation_time_ms", 0)
        
        self.logger.info(f"   ⏱️  性能分解: Embedding {embedding_time:.1f}ms, "
                        f"SQL {sql_time:.1f}ms, 相似度计算 {similarity_time:.1f}ms, "
                        f"聚合 {aggregation_time:.1f}ms")
        
        cache_hits = performance_metrics.get("cache_hits", 0)
        cache_misses = performance_metrics.get("cache_misses", 0)
        if cache_hits + cache_misses > 0:
            cache_hit_rate = cache_hits / (cache_hits + cache_misses) * 100
            self.logger.info(f"   💾 缓存命中率: {cache_hit_rate:.1f}% ({cache_hits}/{cache_hits + cache_misses})")
        
        # 写入完整性能指标到文件
        self._log_to_file({
            "event": "cluster_performance_metrics",
            "performance_metrics": performance_metrics,  # 完整的性能数据
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_threshold_filtering_matrix(self, filtering_matrix: Dict[str, Any]):
        """
        记录阈值过滤的详细矩阵信息 - 显示每个cluster是否通过阈值
        
        Args:
            filtering_matrix (Dict[str, Any]): 过滤矩阵
                {
                    "threshold": 0.5,
                    "per_parent_filtering": [
                        {
                            "parent_name": "topic_1",
                            "parent_type": "topic", 
                            "clusters_before_filtering": [
                                {"cluster_id": 0, "similarity": 0.85, "passed": True},
                                {"cluster_id": 1, "similarity": 0.45, "passed": False},
                                {"cluster_id": 2, "similarity": 0.72, "passed": True}
                            ],
                            "clusters_after_filtering": [
                                {"cluster_id": 0, "similarity": 0.85},
                                {"cluster_id": 2, "similarity": 0.72}
                            ],
                            "aggregated_score_before": 0.673,
                            "aggregated_score_after": 0.785,
                            "passed_parent_threshold": True
                        }
                    ],
                    "parents_before_filtering": 3,
                    "parents_after_filtering": 1
                }
        """
        if not self.current_search:
            self.logger.warning("没有活动的搜索会话")
            return
        
        threshold = filtering_matrix.get("threshold", 0)
        per_parent = filtering_matrix.get("per_parent_filtering", [])
        parents_before = filtering_matrix.get("parents_before_filtering", 0)
        parents_after = filtering_matrix.get("parents_after_filtering", 0)
        
        self.log_step("THRESHOLD_FILTERING", 
                     f"阈值 {threshold} 过滤: {parents_before} → {parents_after} 个parents")
        
        # 记录每个parent的过滤详情
        for parent_filter in per_parent:
            parent_name = parent_filter.get("parent_name", "unknown")
            clusters_before = parent_filter.get("clusters_before_filtering", [])
            clusters_after = parent_filter.get("clusters_after_filtering", [])
            passed = parent_filter.get("passed_parent_threshold", False)
            
            self.logger.info(f"   🔍 {parent_name}: {len(clusters_before)} → {len(clusters_after)} clusters, "
                           f"{'✅ 通过' if passed else '❌ 拦截'}")
            
            # 显示每个cluster的过滤结果
            for cluster_info in clusters_before:
                cluster_id = cluster_info.get("cluster_id", "N/A")
                similarity = cluster_info.get("similarity", 0)
                passed_cluster = cluster_info.get("passed", False)
                status = "✅" if passed_cluster else "❌"
                self.logger.info(f"     {status} Cluster {cluster_id}: {similarity:.3f}")
        
        # 写入完整过滤矩阵到文件
        self._log_to_file({
            "event": "threshold_filtering_matrix",
            "filtering_matrix": filtering_matrix,  # 完整的过滤矩阵
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_threshold_decision(self, total_results: int, filtered_results: int, threshold: float) -> None:
        """
        记录阈值判断决策
        
        Args:
            total_results (int): 总结果数
            filtered_results (int): 过滤后结果数
            threshold (float): 使用的阈值
        """
        if filtered_results == 0:
            self.gate_statistics["threshold_blocks"] += 1
            self.log_step("THRESHOLD_DECISION", f"阈值 {threshold} 过滤了所有 {total_results} 条结果，返回空结果")
        else:
            self.log_step("THRESHOLD_DECISION", f"阈值 {threshold} 从 {total_results} 条结果中保留了 {filtered_results} 条")
        
        # 写入文件日志
        self._log_to_file({
            "event": "threshold_decision",
            "total_results": total_results,
            "filtered_results": filtered_results,
            "threshold": threshold,
            "blocked": filtered_results == 0
        })
    
    def log_gate_success(self, results_count: int) -> None:
        """
        记录gate成功通过
        
        Args:
            results_count (int): 返回的结果数量
        """
        self.gate_statistics["successful_gates"] += 1
        self.log_step("GATE_SUCCESS", f"centroids gate 成功通过，返回 {results_count} 条结果")
        
        # 写入文件日志
        self._log_to_file({
            "event": "gate_success",
            "results_count": results_count
        })
    
    def log_gate_failure(self, reason: str) -> None:
        """
        记录gate失败
        
        Args:
            reason (str): 失败原因
        """
        self.gate_statistics["failed_gates"] += 1
        self.log_step("GATE_FAILURE", f"centroids gate 失败: {reason}")
        
        # 写入文件日志
        self._log_to_file({
            "event": "gate_failure",
            "reason": reason
        })
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取gate统计信息，包含K-means相关统计
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        base_stats = {
            **self.gate_statistics,
            "success_rate": (self.gate_statistics["successful_gates"] / 
                           max(self.gate_statistics["total_queries"], 1) * 100)
        }
        
        # 添加K-means特定统计
        if self.gate_statistics["kmeans_queries"] > 0:
            base_stats.update({
                "kmeans_success_rate": (self.gate_statistics["cluster_hits"] / 
                                      max(self.gate_statistics["total_clusters_searched"], 1) * 100),
                "avg_clusters_per_kmeans_query": self.gate_statistics["avg_clusters_per_query"],
                "top_aggregation_methods": sorted(
                    self.gate_statistics["aggregation_methods_used"].items(),
                    key=lambda x: x[1], reverse=True
                )[:3]
            })
        
        return base_stats
    
    def log_kmeans_final_results(self, final_results: Dict[str, Any]):
        """
        记录K-means centroids gate的最终结果 - 包含完整的结果矩阵和聚合信息
        
        Args:
            final_results (Dict[str, Any]): 最终结果
                {
                    "raw_results": [
                        {
                            "parent_label": "topic_1",
                            "parent_type": "topic",
                            "centroid_id": "uuid-1",
                            "cluster_id": 0,
                            "similarity": 0.85,
                            "n_points": 150
                        }
                    ],
                    "filtered_results": [...],
                    "aggregated_scores": {
                        "topic_1": 0.801,
                        "schema_1": 0.734
                    },
                    "clustering_info": {
                        "clusters_found": 5,
                        "aggregation_strategy": "weighted_average",
                        "top_k_clusters": 3
                    },
                    "performance_summary": {
                        "total_time_ms": 248.8,
                        "clusters_processed": 15
                    }
                }
        """
        if not self.current_search:
            self.logger.warning("没有活动的搜索会话")
            return
        
        # 更新统计信息
        raw_results = final_results.get("raw_results", [])
        filtered_results = final_results.get("filtered_results", [])
        aggregated_scores = final_results.get("aggregated_scores", {})
        clustering_info = final_results.get("clustering_info", {})
        
        clusters_found = clustering_info.get("clusters_found", 0)
        self.gate_statistics["total_clusters_searched"] += clusters_found
        self.gate_statistics["cluster_hits"] += len(filtered_results)
        
        # 记录最终结果摘要
        self.logger.info(f"🎯 [{self.current_search.search_method}] K-means最终结果:")
        self.logger.info(f"   📊 原始结果: {len(raw_results)} 个clusters")
        self.logger.info(f"   ✅ 过滤结果: {len(filtered_results)} 个clusters")
        self.logger.info(f"   🔄 聚合结果: {len(aggregated_scores)} 个parents")
        self.logger.info(f"   🎲 聚合策略: {clustering_info.get('aggregation_strategy', 'unknown')}")
        
        # 显示聚合分数排序
        if aggregated_scores:
            sorted_scores = sorted(aggregated_scores.items(), key=lambda x: x[1], reverse=True)
            self.logger.info(f"   🏆 Top聚合分数:")
            for i, (parent_name, score) in enumerate(sorted_scores[:5]):
                self.logger.info(f"     {i+1}. {parent_name}: {score:.3f}")
        
        # 写入完整最终结果到文件
        self._log_to_file({
            "event": "kmeans_final_results",
            "final_results": final_results,  # 完整的最终结果
            "result_summary": {
                "raw_results_count": len(raw_results),
                "filtered_results_count": len(filtered_results),
                "aggregated_parents_count": len(aggregated_scores),
                "clusters_found": clusters_found,
                "aggregation_strategy": clustering_info.get("aggregation_strategy"),
                "performance_ms": final_results.get("performance_summary", {}).get("total_time_ms", 0)
            },
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_system_comparison(self, comparison_data: Dict[str, Any]):
        """
        记录K-means系统与传统单中心点系统的比较数据 - 用于系统改进分析
        
        Args:
            comparison_data (Dict[str, Any]): 比较数据
                {
                    "query": "user anxiety",
                    "search_type": "topic",
                    "single_centroid_results": {
                        "results_count": 3,
                        "top_similarity": 0.72,
                        "execution_time_ms": 45.2
                    },
                    "kmeans_results": {
                        "results_count": 5,
                        "top_similarity": 0.85,
                        "clusters_used": 8,
                        "execution_time_ms": 123.5
                    },
                    "improvement_metrics": {
                        "recall_improvement": 0.67,  # (5-3)/3
                        "precision_improvement": 0.18,  # (0.85-0.72)/0.72
                        "time_overhead": 1.73  # 123.5/45.2
                    }
                }
        """
        query = comparison_data.get("query", "")
        search_type = comparison_data.get("search_type", "")
        
        single_results = comparison_data.get("single_centroid_results", {})
        kmeans_results = comparison_data.get("kmeans_results", {})
        improvements = comparison_data.get("improvement_metrics", {})
        
        self.log_step("SYSTEM_COMPARISON", 
                     f"系统比较分析: '{query}' ({search_type})")
        
        # 记录比较结果
        self.logger.info(f"   🔵 单中心点: {single_results.get('results_count', 0)} 结果, "
                        f"最高分 {single_results.get('top_similarity', 0):.3f}, "
                        f"耗时 {single_results.get('execution_time_ms', 0):.1f}ms")
        
        self.logger.info(f"   🟡 K-means: {kmeans_results.get('results_count', 0)} 结果, "
                        f"最高分 {kmeans_results.get('top_similarity', 0):.3f}, "
                        f"使用 {kmeans_results.get('clusters_used', 0)} clusters, "
                        f"耗时 {kmeans_results.get('execution_time_ms', 0):.1f}ms")
        
        # 记录改进指标
        recall_improvement = improvements.get("recall_improvement", 0)
        precision_improvement = improvements.get("precision_improvement", 0)
        time_overhead = improvements.get("time_overhead", 1)
        
        self.logger.info(f"   📈 改进指标: "
                        f"召回率 {recall_improvement:+.1%}, "
                        f"精度 {precision_improvement:+.1%}, "
                        f"时间开销 {time_overhead:.2f}x")
        
        # 写入详细比较数据到文件
        self._log_to_file({
            "event": "system_comparison",
            "comparison_data": comparison_data,  # 完整的比较数据
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_statistics(self) -> None:
        """记录当前统计信息，包含K-means统计"""
        stats = self.get_statistics()
        
        self.logger.info(f"📈 [CENTROIDS_GATE] 统计信息:")
        self.logger.info(f"   🔍 总查询: {stats['total_queries']} (Topics: {stats['topic_queries']}, Schemas: {stats['schema_queries']})")
        self.logger.info(f"   ✅ 成功率: {stats['success_rate']:.1f}%")
        self.logger.info(f"   🚫 阈值拦截: {stats['threshold_blocks']}")
        
        # K-means特定统计
        if stats.get("kmeans_queries", 0) > 0:
            self.logger.info(f"   🎯 K-means查询: {stats['kmeans_queries']}")
            self.logger.info(f"   🔸 平均clusters/查询: {stats.get('avg_clusters_per_kmeans_query', 0):.1f}")
            self.logger.info(f"   🎲 Cluster成功率: {stats.get('kmeans_success_rate', 0):.1f}%")
            
            top_methods = stats.get("top_aggregation_methods", [])
            if top_methods:
                method_str = ", ".join([f"{method}({count})" for method, count in top_methods])
                self.logger.info(f"   🔄 聚合策略: {method_str}")
        
        # 写入文件日志
        self._log_to_file({
            "event": "statistics_logged",
            "statistics": stats
        })
    
    def log_performance_summary(self, session_data: Optional[Dict[str, Any]] = None) -> None:
        """
        记录当前搜索会话的性能总结
        
        Args:
            session_data (Optional[Dict[str, Any]]): 搜索会话数据
        """
        if not self.current_search and not session_data:
            self.logger.warning("没有可用的搜索会话数据")
            return
        
        search_data = session_data or self.current_search
        if hasattr(search_data, '__dict__'):
            search_dict = search_data.__dict__
        else:
            search_dict = search_data
        
        # 分析性能指标
        performance_summary = {
            "total_execution_time_ms": search_dict.get("execution_time_ms", 0.0),
            "query": search_dict.get("query", ""),
            "search_type": search_dict.get("search_type", ""),
            "threshold": search_dict.get("threshold", 0.0),
            "total_results": search_dict.get("total_results", 0),
            "filtered_results": search_dict.get("filtered_results", 0),
            "success": search_dict.get("success", False)
        }
        
        self.logger.info(f"📈 [CENTROIDS_GATE] 性能总结:")
        self.logger.info(f"   🔍 查询: '{performance_summary['query']}'")
        self.logger.info(f"   📊 类型: {performance_summary['search_type']}")
        self.logger.info(f"   ⏱️  总耗时: {performance_summary['total_execution_time_ms']:.2f}ms")
        self.logger.info(f"   🎯 阈值: {performance_summary['threshold']}")
        self.logger.info(f"   📋 原始结果: {performance_summary['total_results']} 条")
        self.logger.info(f"   ✅ 过滤结果: {performance_summary['filtered_results']} 条")
        self.logger.info(f"   🚪 Gate状态: {'通过' if performance_summary['filtered_results'] > 0 else '拦截'}")
        
        # 写入文件日志
        self._log_to_file({
            "event": "performance_summary",
            "performance": performance_summary,
            "timestamp_ms": self._get_timestamp_ms()
        }) 
    
    def _get_timestamp_ms(self) -> float:
        """获取当前时间戳(毫秒)"""
        import time
        return time.time() * 1000
    
    def log_embedding_generation(self, query: str, embedding_length: int) -> None:
        """
        记录embedding生成过程 (兼容性方法)
        
        Args:
            query (str): 查询文本
            embedding_length (int): 生成的embedding向量长度
        """
        self.log_step("EMBEDDING_GENERATION", f"为查询 '{query}' 生成了 {embedding_length} 维的embedding向量")
        
        # 写入文件日志
        self._log_to_file({
            "event": "embedding_generation",
            "query": query,
            "embedding_length": embedding_length,
            "timestamp_ms": self._get_timestamp_ms()
        }) 


class NodeSearchLogger(SearchLogger):
    """
    Node Search 专用日志记录类
    
    继承自 SearchLogger，提供 node search 特定的日志功能：
    - 记录输入类型和配置参数
    - 记录embedding生成时间
    - 记录Qdrant查询时间
    - 记录MMR重排序时间
    - 记录最终结果的比较矩阵
    """
    
    def __init__(self, user_id: Optional[str] = None):
        """
        初始化 Node Search 日志器
        
        Args:
            user_id (Optional[str]): 用户ID，用于创建用户特定的日志文件
        """
        super().__init__("NodeSearchLogger", user_id)
        self.node_search_statistics = {
            "total_searches": 0,
            "string_input_searches": 0,
            "vector_input_searches": 0,
            "mmr_applied_searches": 0,
            "direct_return_searches": 0,
            "avg_embedding_time_ms": 0.0,
            "avg_qdrant_time_ms": 0.0,
            "avg_mmr_time_ms": 0.0,
            "avg_total_time_ms": 0.0,
            "cumulative_embedding_time_ms": 0.0,
            "cumulative_qdrant_time_ms": 0.0,
            "cumulative_mmr_time_ms": 0.0,
            "cumulative_total_time_ms": 0.0
        }
        
        # Override the directory structure for node search
        self._setup_nodesearch_file_logging()
        
        # Current search session data
        self.current_search_config = {}
        self.current_search_timings = {}
    
    def _setup_nodesearch_file_logging(self):
        """设置 node search 专用的文件日志记录"""
        # 创建 node search 专用日志目录
        log_dir = Path("/app/logs/search_logger/nodesearch")
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建日志文件（带时间戳和会话ID）
        timestamp = self.start_time.strftime("%Y%m%d_%H%M%S")
        log_filename = f"node_search_{timestamp}_{self.session_id[:8]}.jsonl"
        self.log_file_path = log_dir / log_filename
        
        # 如果有用户ID，也创建用户特定的日志文件
        if self.user_id:
            user_log_dir = log_dir / "users" / self.user_id
            user_log_dir.mkdir(parents=True, exist_ok=True)
            self.user_log_file_path = user_log_dir / log_filename
        else:
            self.user_log_file_path = None
    
    def start_node_search(self, query: Any, input_type: str, threshold: float, 
                         start_n: int, target_n: int, lambda_param: float, 
                         user_id: str) -> SearchLogEntry:
        """
        开始 node search 搜索
        
        Args:
            query: 搜索查询 (str 或 List[float])
            input_type: 输入类型 ("string" 或 "vector")
            threshold: 相似度阈值
            start_n: 初始搜索结果数量
            target_n: 目标返回结果数量
            lambda_param: MMR lambda 参数
            user_id: 用户ID
            
        Returns:
            SearchLogEntry: 搜索日志条目
        """
        self.node_search_statistics["total_searches"] += 1
        if input_type == "string":
            self.node_search_statistics["string_input_searches"] += 1
        elif input_type == "vector":
            self.node_search_statistics["vector_input_searches"] += 1
        
        # 存储搜索配置
        self.current_search_config = {
            "input_type": input_type,
            "threshold": threshold,
            "start_n": start_n,
            "target_n": target_n,
            "lambda_param": lambda_param
        }
        
        # 存储查询（如果是字符串则完整记录，如果是向量则记录维度）
        if input_type == "string":
            query_display = str(query)
        else:
            query_display = f"Vector[{len(query)}]" if isinstance(query, list) else "Vector[?]"
        
        self.logger.info(f"🔍 [NODE_SEARCH] 搜索开始")
        self.logger.info(f"   📝 查询: {query_display}")
        self.logger.info(f"   📊 输入类型: {input_type}")
        self.logger.info(f"   ⚙️  配置: 阈值={threshold}, 初始数量={start_n}, 目标数量={target_n}, λ={lambda_param}")
        
        # 写入文件日志
        self._log_to_file({
            "event": "node_search_start",
            "query_display": query_display,
            "input_type": input_type,
            "config": self.current_search_config,
            "user_id": user_id,
            "timestamp_ms": self._get_timestamp_ms()
        })
        
        return self.start_search("NODE_SEARCH", query_display, "node", user_id, threshold)
    
    def log_embedding_timing(self, query: str, embedding_length: int, duration_ms: float) -> None:
        """
        记录embedding生成时间
        
        Args:
            query: 查询文本
            embedding_length: 生成的embedding向量长度
            duration_ms: 生成时间(毫秒)
        """
        self.current_search_timings["embedding_time_ms"] = duration_ms
        self.node_search_statistics["cumulative_embedding_time_ms"] += duration_ms
        
        # 更新平均时间
        total_searches = self.node_search_statistics["total_searches"]
        self.node_search_statistics["avg_embedding_time_ms"] = (
            self.node_search_statistics["cumulative_embedding_time_ms"] / total_searches
        )
        
        self.log_step("EMBEDDING_TIMING", f"生成embedding: {duration_ms:.2f}ms, 维度: {embedding_length}")
        
        # 写入文件日志
        self._log_to_file({
            "event": "embedding_timing",
            "query": query,
            "embedding_length": embedding_length,
            "duration_ms": duration_ms,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_qdrant_search_timing(self, results_count: int, duration_ms: float) -> None:
        """
        记录Qdrant搜索时间
        
        Args:
            results_count: 搜索结果数量
            duration_ms: 搜索时间(毫秒)
        """
        self.current_search_timings["qdrant_time_ms"] = duration_ms
        self.node_search_statistics["cumulative_qdrant_time_ms"] += duration_ms
        
        # 更新平均时间
        total_searches = self.node_search_statistics["total_searches"]
        self.node_search_statistics["avg_qdrant_time_ms"] = (
            self.node_search_statistics["cumulative_qdrant_time_ms"] / total_searches
        )
        
        self.log_step("QDRANT_TIMING", f"Qdrant搜索: {duration_ms:.2f}ms, 结果数量: {results_count}")
        
        # 写入文件日志
        self._log_to_file({
            "event": "qdrant_search_timing",
            "results_count": results_count,
            "duration_ms": duration_ms,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_mmr_reranking_timing(self, initial_count: int, final_count: int, duration_ms: float) -> None:
        """
        记录MMR重排序时间
        
        Args:
            initial_count: 初始结果数量
            final_count: 重排序后结果数量
            duration_ms: 重排序时间(毫秒)
        """
        self.current_search_timings["mmr_time_ms"] = duration_ms
        self.node_search_statistics["cumulative_mmr_time_ms"] += duration_ms
        self.node_search_statistics["mmr_applied_searches"] += 1
        
        # 更新平均时间
        mmr_searches = self.node_search_statistics["mmr_applied_searches"]
        self.node_search_statistics["avg_mmr_time_ms"] = (
            self.node_search_statistics["cumulative_mmr_time_ms"] / mmr_searches
        )
        
        self.log_step("MMR_TIMING", f"MMR重排序: {duration_ms:.2f}ms, {initial_count} → {final_count} 结果")
        
        # 写入文件日志
        self._log_to_file({
            "event": "mmr_reranking_timing",
            "initial_count": initial_count,
            "final_count": final_count,
            "duration_ms": duration_ms,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_direct_return(self, results_count: int, reason: str) -> None:
        """
        记录直接返回结果（跳过MMR）
        
        Args:
            results_count: 结果数量
            reason: 跳过MMR的原因
        """
        self.current_search_timings["mmr_time_ms"] = 0.0
        self.node_search_statistics["direct_return_searches"] += 1
        
        self.log_step("DIRECT_RETURN", f"直接返回 {results_count} 结果: {reason}")
        
        # 写入文件日志
        self._log_to_file({
            "event": "direct_return",
            "results_count": results_count,
            "reason": reason,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def log_comparison_matrix(self, final_results: List[Dict[str, Any]], method_used: str) -> None:
        """
        记录最终结果的比较矩阵
        
        Args:
            final_results: 最终结果列表
            method_used: 使用的方法 ("node_search_mmr" 或 "node_search_direct")
        """
        self.logger.info(f"📊 [NODE_SEARCH] 最终结果矩阵 (方法: {method_used}):")
        
        # 创建比较矩阵
        comparison_matrix = {
            "method_used": method_used,
            "total_results": len(final_results),
            "results": []
        }
        
        # 记录每个结果的详细信息
        for i, result in enumerate(final_results):
            result_info = {
                "rank": i + 1,
                "node_id": result.get("id", "unknown"),
                "similarity": result.get("similarity", 0.0),
                "label": result.get("payload", {}).get("label", "No label"),
                "payload_summary": self._extract_payload_summary(result.get("payload", {}))
            }
            comparison_matrix["results"].append(result_info)
            
            # 记录到控制台（限制label长度）
            label_display = result_info["label"][:50] + "..." if len(result_info["label"]) > 50 else result_info["label"]
            self.logger.info(f"   {i+1:2d}. 相似度: {result_info['similarity']:.3f} | {label_display}")
        
        # 写入完整比较矩阵到文件
        self._log_to_file({
            "event": "comparison_matrix",
            "comparison_matrix": comparison_matrix,
            "timestamp_ms": self._get_timestamp_ms()
        })
    
    def _extract_payload_summary(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        提取payload的摘要信息
        
        Args:
            payload: 完整的payload字典
            
        Returns:
            Dict[str, Any]: 摘要信息
        """
        summary = {}
        
        # 提取关键字段
        key_fields = ["label", "chunk_type", "topic", "schema", "created_at"]
        for field in key_fields:
            if field in payload:
                summary[field] = payload[field]
        
        return summary
    
    def end_node_search(self, success: bool = True, error_message: str = "", 
                       final_results_count: int = 0) -> Optional[SearchLogEntry]:
        """
        结束 node search 并记录最终结果
        
        Args:
            success: 搜索是否成功
            error_message: 错误信息（如果有）
            final_results_count: 最终结果数量
            
        Returns:
            Optional[SearchLogEntry]: 完整的搜索日志条目
        """
        # 计算总时间
        total_time_ms = (
            self.current_search_timings.get("embedding_time_ms", 0.0) +
            self.current_search_timings.get("qdrant_time_ms", 0.0) +
            self.current_search_timings.get("mmr_time_ms", 0.0)
        )
        
        self.current_search_timings["total_time_ms"] = total_time_ms
        self.node_search_statistics["cumulative_total_time_ms"] += total_time_ms
        
        # 更新平均时间
        total_searches = self.node_search_statistics["total_searches"]
        self.node_search_statistics["avg_total_time_ms"] = (
            self.node_search_statistics["cumulative_total_time_ms"] / total_searches
        )
        
        # 记录性能总结
        self.logger.info(f"📈 [NODE_SEARCH] 性能总结:")
        self.logger.info(f"   ⏱️  总耗时: {total_time_ms:.2f}ms")
        self.logger.info(f"   🔸 Embedding: {self.current_search_timings.get('embedding_time_ms', 0):.2f}ms")
        self.logger.info(f"   🔸 Qdrant: {self.current_search_timings.get('qdrant_time_ms', 0):.2f}ms")
        self.logger.info(f"   🔸 MMR: {self.current_search_timings.get('mmr_time_ms', 0):.2f}ms")
        self.logger.info(f"   📊 最终结果: {final_results_count} 条")
        
        # 写入性能总结到文件
        self._log_to_file({
            "event": "node_search_performance_summary",
            "timings": self.current_search_timings,
            "config": self.current_search_config,
            "final_results_count": final_results_count,
            "success": success,
            "error_message": error_message,
            "timestamp_ms": self._get_timestamp_ms()
        })
        
        return self.end_search(success, error_message, total_time_ms)
    
    def get_node_search_statistics(self) -> Dict[str, Any]:
        """
        获取 node search 统计信息
        
        Returns:
            Dict[str, Any]: 统计信息
        """
        return {
            **self.node_search_statistics,
            "mmr_usage_rate": (
                self.node_search_statistics["mmr_applied_searches"] / 
                max(self.node_search_statistics["total_searches"], 1) * 100
            ),
            "direct_return_rate": (
                self.node_search_statistics["direct_return_searches"] / 
                max(self.node_search_statistics["total_searches"], 1) * 100
            ),
            "string_input_rate": (
                self.node_search_statistics["string_input_searches"] / 
                max(self.node_search_statistics["total_searches"], 1) * 100
            ),
            "vector_input_rate": (
                self.node_search_statistics["vector_input_searches"] / 
                max(self.node_search_statistics["total_searches"], 1) * 100
            )
        }
    
    def _get_timestamp_ms(self) -> float:
        """获取当前时间戳(毫秒)"""
        import time
        return time.time() * 1000 