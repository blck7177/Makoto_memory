"""
Search Engine Module
===================
Intelligent search functionality with LLM-powered key analysis and response generation.
Uses Qdrant for vector search and OpenAI for natural language processing.
Enhanced with k-means centroid clustering for improved search accuracy.
"""

import sys
import os
import json
import time
import numpy as np
from typing import Dict, Any, List, Optional, Tuple, Union
from datetime import datetime
import openai

# Add src directory to path to import our modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from utils.llm_client import send_llm_request, LLMResponse
from database.qdrant_client import QdrantLocalClient
from database.qdrant_model import QdrantModel
from database.sql_model import TopicModel, SchemaModel, SubnodeModel
from database.centroids_model import CentroidsModel
from utils.search_logger import CentroidsGateLogger
from typing import Union
from utils.search_logger import NodeSearchLogger

# Import k-means components
from core.kmeans_centroid_calculator import KMeansCentroidCalculator, KMeansConfig
from core.kmeans_search_engine import KMeansSearchEngine, KMeansSearchConfig, AggregationStrategy
from core.kmeans_integration_manager import KMeansIntegrationManager


class SearchEngine:
    """
    Intelligent search engine that combines vector search with LLM-powered analysis.
    
    This class provides a complete search pipeline that:
    1. Analyzes user queries to identify relevant data dimensions
    2. Performs targeted searches using Qdrant vector database
    3. Generates summaries and responses using OpenAI LLM
    4. Provides both structured summaries and natural language responses
    """
    
    # Default similarity thresholds for duplication detection
    DEFAULT_NODE_THRESHOLD = float(os.getenv("NODE_SIMILARITY_THRESHOLD", "0.85"))
    DEFAULT_ENTITY_THRESHOLD = float(os.getenv("ENTITY_SIMILARITY_THRESHOLD", "0.85"))
    DEFAULT_TOPIC_THRESHOLD = float(os.getenv("TOPIC_SIMILARITY_THRESHOLD", "0.85"))
    DEFAULT_SCHEMA_THRESHOLD = float(os.getenv("SCHEMA_SIMILARITY_THRESHOLD", "0.85"))
    DEFAULT_CENTROIDS_GATE_THRESHOLD = float(os.getenv("CENTROIDS_GATE_THRESHOLD", "0.5"))
    
    def __init__(self, 
                 api_key: Optional[str] = None,
                 user_id: str = "default_user",
                 session_id: Optional[str] = None):
        """
        Initialize the SearchEngine with required dependencies.
        
        Args:
            api_key: OpenAI API key. If None, will try to get from environment variable.
            user_id: User ID for Qdrant collection operations
            session_id: Optional session ID to link logs.
        """
        self.user_id = user_id
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        
        if not self.api_key:
            raise ValueError("OpenAI API key not provided and not found in environment variables")
        
        # Initialize Qdrant client and model
        try:
            # Use gRPC port for initialization
            self.qdrant_client = QdrantLocalClient(host=os.getenv("QDRANT_HOST", "qdrant"), port=int(os.getenv("QDRANT_GRPC_PORT", "6334")))
            self.qdrant_model = QdrantModel(
                client=self.qdrant_client, 
                user_id=user_id, 
                openai_api_key=self.api_key
            )
        except Exception as e:
            raise ConnectionError(f"Failed to initialize Qdrant client: {str(e)}")
        
        # Initialize K-means components
        self.centroids_model = CentroidsModel()
        self.kmeans_integration_manager = KMeansIntegrationManager(
            user_id=user_id,
            api_key=self.api_key
        )
    
    def _log_step(self, step_name: str, message: str):
        """Internal method for consistent logging with timestamp."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_message = f"[{timestamp}] {step_name}: {message}"
        
        # Print to console
        print(log_message)
    
    def centroids_gate(self, query: str, search_type: str = "topic", 
                      threshold: float = None, aggregation_strategy: str = None) -> Optional[Dict[str, Any]]:
        """
        K-means Centroids Gate - Advanced multi-centroid search with intelligent clustering
        
        This method uses the new K-means clustering system to perform advanced search:
        1. 使用K-means聚类系统进行多中心点搜索
        2. 智能聚合多个聚类中心的相似度分数  
        3. 根据阈值判断是否通过gate
        4. 返回详细的聚类搜索结果
        
        Performance optimizations:
        - Pre-filters results to reduce processing time
        - Early termination when no centroids are found
        - Configurable search limits to prevent resource exhaustion
        - Capped search limits for better performance
        
        Args:
            query (str): 查询字符串
            search_type (str): 搜索类型，"topic" 或 "schema"
            threshold (float): 可选的自定义阈值覆盖默认值 (0.0-1.0)
            aggregation_strategy (str): 可选的聚合策略:
                - "best_cluster": 使用最佳匹配的聚类分数
                - "weighted_average": 按聚类大小加权平均 (推荐)
                - "multi_cluster": 返回多个聚类结果
                - "threshold_based": 只返回超过阈值的聚类
            
        Returns:
            Optional[Dict[str, Any]]: K-means聚类搜索结果字典，包含:
                - results: 相似度结果字典 {label: similarity_score}
                - total_centroids: 搜索到的中心点总数
                - aggregated_parents: 聚合后的父级数量
                - filtered_results: 过滤后的结果数量
                - threshold: 使用的阈值
                - search_type: 搜索类型
                - aggregation_strategy: 使用的聚合策略
                - success: 是否成功
                - execution_time_ms: 执行时间（毫秒）
        """
        import time
        start_time = time.time()
        
        # 确定实际阈值
        actual_threshold = threshold if threshold is not None else self.DEFAULT_CENTROIDS_GATE_THRESHOLD
        
        # 初始化综合日志系统
        centroids_logger = CentroidsGateLogger(user_id=self.user_id)
        
        # 开始centroids gate搜索日志
        search_session = centroids_logger.start_centroids_gate(
            query=query,
            search_type=search_type,
            user_id=self.user_id,
            threshold=actual_threshold
        )
        
        # Input validation
        if not query or not query.strip():
            centroids_logger.log_gate_failure("Query cannot be empty")
            centroids_logger.end_search(
                success=False,
                error_message="Query cannot be empty",
                execution_time_ms=(time.time() - start_time) * 1000
            )
            return {
                "results": {},
                "total_results": 0,
                "filtered_results": 0,
                "threshold": 0.0,
                "search_type": search_type,
                "success": False,
                "error": "Query cannot be empty",
                "session_id": centroids_logger.session_id
            }
        
        if search_type not in ["topic", "schema"]:
            error_msg = f"Invalid search_type: {search_type}. Must be 'topic' or 'schema'"
            centroids_logger.log_gate_failure(error_msg)
            centroids_logger.end_search(
                success=False,
                error_message=error_msg,
                execution_time_ms=(time.time() - start_time) * 1000
            )
            return {
                "results": {},
                "total_results": 0,
                "filtered_results": 0,
                "threshold": 0.0,
                "search_type": search_type,
                "success": False,
                "error": error_msg,
                "session_id": centroids_logger.session_id
            }
        
        try:
            # 1. 记录embedding生成开始
            embedding_start_time = time.time()
            centroids_logger.log_embedding_call_start(query)
            
            # 获取查询的embedding
            query_embedding = self._get_embedding(query)
            
            embedding_end_time = time.time()
            embedding_duration = (embedding_end_time - embedding_start_time) * 1000
            
            if query_embedding is None:
                raise ValueError("Failed to generate embedding - got None result")
            
            # 记录embedding生成结束
            centroids_logger.log_embedding_call_end(
                query=query,
                embedding_length=len(query_embedding),
                duration_ms=embedding_duration
            )
            
            # 2. 初始化K-means搜索配置
            actual_aggregation_strategy = AggregationStrategy.WEIGHTED_AVERAGE
            
            # 解析聚合策略字符串
            if aggregation_strategy:
                try:
                    actual_aggregation_strategy = AggregationStrategy(aggregation_strategy)
                except ValueError:
                    pass  # Use default if invalid strategy provided
            
            kmeans_config = KMeansSearchConfig(
                search_type=search_type,
                threshold=actual_threshold,
                aggregation_strategy=actual_aggregation_strategy,
                top_k_clusters=5
            )
            
            # 记录K-means搜索开始
            centroids_logger.log_kmeans_search_start(
                query=query,
                search_type=search_type,
                user_id=self.user_id,
                aggregation_strategy=actual_aggregation_strategy.value,
                top_k_clusters=kmeans_config.top_k_clusters,
                threshold=actual_threshold
            )
            
            # 3. 初始化K-means搜索引擎并传递logger
            kmeans_search_engine = KMeansSearchEngine(
                user_id=self.user_id,
                api_key=self.api_key,
                config=kmeans_config
            )
            
            # 4. 执行K-means聚类搜索
            kmeans_results = kmeans_search_engine.centroids_gate_kmeans(
                query=query,
                search_type=search_type,
                centroids_logger=centroids_logger  # 传递logger
            )
            
            # 5. 处理K-means搜索结果
            all_results = kmeans_results.get("total_centroids", 0)
            filtered_results = kmeans_results.get("filtered_results", 0)
            aggregated_scores = kmeans_results.get("results", {})
            
            # These values are already integers from the kmeans search engine
            result_count = all_results if isinstance(all_results, int) else len(all_results)
            filtered_count = filtered_results if isinstance(filtered_results, int) else len(filtered_results)
            
            # 6. 记录最终结果
            execution_time = (time.time() - start_time) * 1000  # 转换为毫秒
            
            # 记录K-means最终结果
            # Note: kmeans_results["filtered_results"] is an integer count, not a list
            # We need to reconstruct the filtered results list from raw_results
            raw_results = kmeans_results.get("raw_results", [])
            filtered_results_list = [
                result for result in raw_results 
                if result.get('similarity', 0) > actual_threshold
            ]
            
            centroids_logger.log_kmeans_final_results({
                "raw_results": raw_results,
                "filtered_results": filtered_results_list,
                "aggregated_scores": aggregated_scores,
                "clustering_info": {
                    "clusters_found": result_count,
                    "aggregation_strategy": actual_aggregation_strategy.value,
                    "top_k_clusters": kmeans_config.top_k_clusters
                },
                "performance_summary": {
                    "total_time_ms": execution_time,
                    "clusters_processed": result_count,
                    "embedding_time_ms": embedding_duration
                }
            })
            
            # 7. 构造返回结果
            if filtered_count > 0 and aggregated_scores:
                # 记录gate成功
                centroids_logger.log_gate_success(filtered_count)
                
                # 结束搜索日志
                centroids_logger.end_search(
                    success=True,
                    execution_time_ms=execution_time
                )
                
                return {
                    "results": aggregated_scores,  # 使用聚合后的分数
                    "total_results": result_count,
                    "filtered_results": filtered_count,
                    "threshold": kmeans_config.threshold,
                    "search_type": search_type,
                    "success": True,
                    "execution_time_ms": execution_time,
                    "session_id": centroids_logger.session_id,  # 添加 session_id
                    "clustering_info": {
                        "clusters_found": result_count,
                        "aggregation_strategy": kmeans_config.aggregation_strategy.value,
                        "top_k_clusters": kmeans_config.top_k_clusters
                    }
                }
            else:
                # 记录gate失败
                centroids_logger.log_gate_failure("No results passed threshold filter")
                
                # 结束搜索日志
                centroids_logger.end_search(
                    success=False,
                    error_message="No results passed threshold filter",
                    execution_time_ms=execution_time
                )
                
                return {
                    "results": {},
                    "total_results": result_count,
                    "filtered_results": filtered_count,
                    "threshold": kmeans_config.threshold,
                    "search_type": search_type,
                    "success": False,
                    "execution_time_ms": execution_time,
                    "session_id": centroids_logger.session_id,  # 添加 session_id
                    "clustering_info": {
                        "clusters_found": result_count,
                        "aggregation_strategy": kmeans_config.aggregation_strategy.value,
                        "top_k_clusters": kmeans_config.top_k_clusters
                    }
                }
                
        except Exception as e:
            error_msg = f"Error in K-means centroids gate: {str(e)}"
            execution_time = (time.time() - start_time) * 1000  # 转换为毫秒
            
            # 记录gate失败
            centroids_logger.log_gate_failure(error_msg)
            
            # 结束搜索日志
            centroids_logger.end_search(
                success=False,
                error_message=error_msg,
                execution_time_ms=execution_time
            )
            
            return {
                "results": {},
                "total_results": 0,
                "filtered_results": 0,
                "threshold": 0.0,
                "search_type": search_type,
                "success": False,
                "error": error_msg,
                "execution_time_ms": execution_time,
                "session_id": centroids_logger.session_id, # 添加 session_id
                "clustering_info": {
                    "clusters_found": 0,
                    "aggregation_strategy": "none",
                    "top_k_clusters": 0
                }
            }


        """
        Perform search based on the relevant keys identified by LLM.
        Search one by one for each key-value pair and remove duplicates by ID.
        
        Args:
            relevant_keys_response: LLMResponse containing relevant keys decision
            
        Returns:
            List of unique search results
        """
        self._log_step("SEARCH", "Starting search operation with identified keys using Qdrant")
    
        try:
            # Parse the LLM response to extract relevant keys and suggested values
            response_content = relevant_keys_response.content.strip()
            if "```json" in response_content:
                # Extract JSON from markdown code block
                json_start = response_content.find("```json") + 7
                json_end = response_content.find("```", json_start)
                json_content = response_content[json_start:json_end].strip()
            elif response_content.startswith("{"):
                json_content = response_content
            else:
                # Try to find JSON-like content
                json_start = response_content.find("{")
                json_end = response_content.rfind("}") + 1
                json_content = response_content[json_start:json_end]
            
            try:
                keys_data = json.loads(json_content)
                self._log_step("SEARCH", f"Parsed LLM response successfully")
            except json.JSONDecodeError as e:
                self._log_step("SEARCH", f"Failed to parse JSON from LLM response: {e}")
                self._log_step("SEARCH", f"Raw response: {response_content[:200]}...")
                return []
            
            relevant_keys = keys_data.get("relevant_keys", [])
            suggested_values = keys_data.get("suggested_values", {})
            
            self._log_step("SEARCH", f"Relevant keys identified: {relevant_keys}")
            self._log_step("SEARCH", f"Suggested values: {suggested_values}")
            
            # Collect all search results
            all_results = []
            search_count = 0
            
            # Perform search for each relevant key-value pair
            for key in relevant_keys:
                if key in suggested_values:
                    values_to_search = suggested_values[key]
                else:
                    # If no suggested values, skip this key
                    self._log_step("SEARCH", f"No suggested values for key '{key}', skipping")
                    continue
                
                self._log_step("SEARCH", f"Searching for key '{key}' with values: {values_to_search}")
                
                for value in values_to_search:
                    try:
                        # Use QdrantModel's search_by_payload method
                        search_results = self.qdrant_model.search_by_payload(
                            payload_key=key,
                            payload_value=value,
                            limit=20  # Get more results per search to have options
                        )
                        
                        self._log_step("SEARCH", f"Found {len(search_results)} results for {key}='{value}'")
                        all_results.extend(search_results)
                        search_count += 1
                        
                    except Exception as e:
                        self._log_step("SEARCH", f"Error searching for {key}='{value}': {str(e)}")
                        continue
            
            # Remove duplicates by ID field
            unique_results = {}
            for result in all_results:
                result_id = result.get("id")
                if result_id and result_id not in unique_results:
                    unique_results[result_id] = result
            
            final_results = list(unique_results.values())
            
            self._log_step("SEARCH", f"Total search operations: {search_count}")
            self._log_step("SEARCH", f"Total results before deduplication: {len(all_results)}")
            self._log_step("SEARCH", f"Final unique results: {len(final_results)}")
            
            return final_results
            
        except Exception as e:
            self._log_step("SEARCH", f"Search failed with error: {str(e)}")
            raise

    # ============== Duplication Check Methods ==============

    def _get_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for the given text using OpenAI's API.
        
        Args:
            text (str): The text to generate embedding for
            
        Returns:
            List[float]: The embedding vector
        """
        try:
            # Use unified embedding engine
            from core.embedding_engine import embedding_engine
            dimension = int(os.getenv('EMBEDDING_DIMENSIONS', '768'))
            embedding = embedding_engine(text, dimension=dimension)
            return embedding
        except Exception as e:
            self._log_step("EMBEDDING_ERROR", f"Error generating embedding: {str(e)}")
            raise
    
    def check_node_duplication(self, node_label: str, node_embedding: Optional[List[float]] = None, 
                             threshold: float = 0.85, mp_logger: Optional[Any] = None) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Check if a node already exists in Qdrant with similar content.
        
        Args:
            node_label (str): The label/content of the node
            node_embedding (Optional[List[float]]): Pre-computed embedding vector. If None, will generate.
            threshold (float): Similarity threshold (0-1)
            mp_logger (Optional[Any]): Logger for memory processing
            
        Returns:
            Tuple[bool, List[Dict[str, Any]]]: (is_duplicate, similar_nodes)
        """
        try:
            # Generate embedding if not provided
            if node_embedding is None:
                node_embedding = self._get_embedding(node_label)
            
            self._log_step("NODE_DUP_CHECK", f"Checking node: '{node_label[:50]}...'")
            # Search for all similar nodes to log the full matrix
            all_similar_nodes = self.qdrant_model.similarity_search_node(
                embedding=node_embedding,
                threshold=None,  # Get all results for logging
                limit=1000 # Adjust limit as needed
            )

            # Log the full comparison matrix
            if mp_logger: # mp_logger is used as a proxy for a session that needs detailed logging
                # Check if it's our new GraphDuplicationCheckLogger (has log_single_comparison method)
                if hasattr(mp_logger, 'log_single_comparison'):
                    # Use the new logger interface
                    decision = "merge" if len([n for n in all_similar_nodes if n['similarity'] > threshold]) > 0 else "keep"
                    mp_logger.log_single_comparison("node", node_label, all_similar_nodes, decision=decision)
                else:
                    # Old logger interface removed - no logging
                    pass
            
            # Filter results based on the threshold to determine duplication
            similar_nodes = [node for node in all_similar_nodes if node['similarity'] > threshold]
            
            is_duplicate = len(similar_nodes) > 0
            
            # Log if duplicate found
            if is_duplicate and mp_logger:
                mp_logger.log_duplication_found("node", node_label, similar_nodes)
            
            self._log_step("NODE_DUP_CHECK", f"Node duplication check: {'DUPLICATE' if is_duplicate else 'UNIQUE'} - '{node_label[:50]}...' ({len(similar_nodes)} found over threshold {threshold})")
            return is_duplicate, similar_nodes
        except Exception as e:
            self._log_step("NODE_DUP_ERROR", f"Error checking node duplication: {str(e)}")
            return False, []

    def check_entity_duplication(self, entity_label: str, entity_type: str, 
                               entity_embedding: Optional[List[float]] = None, threshold: float = 0.85,
                               mp_logger: Optional[Any] = None) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Check if an entity already exists in SQL database with similar content.
        
        Args:
            entity_label (str): The label of the entity
            entity_type (str): Type of entity (person, emotion, concept, tool)
            entity_embedding (Optional[List[float]]): Pre-computed embedding vector. If None, will generate.
            threshold (float): Similarity threshold (0-1)
            mp_logger (Optional[Any]): Logger for memory processing
            
        Returns:
            Tuple[bool, List[Dict[str, Any]]]: (is_duplicate, similar_entities)
        """
        try:
            # Generate embedding if not provided
            if entity_embedding is None:
                entity_embedding = self._get_embedding(entity_label)
            
            self._log_step("ENTITY_DUP_CHECK", f"Checking entity: '{entity_label}' of type '{entity_type}'")
            # Initialize SubnodeModel
            subnode_model = SubnodeModel()
    
            # Search for all similar entities to log the full matrix
            all_similar_entities = subnode_model.similarity_search_entity(
                user_id=self.user_id,
                embedding=entity_embedding,
                subnode_type=entity_type.lower(),
                threshold=None,  # Get all results
                limit=1000 # Adjust limit as needed
            )
            
            # Log the full comparison matrix
            # Duplication check logger removed
            pass

            # Filter results based on the threshold
            similar_entities = [entity for entity in all_similar_entities if entity['similarity'] > threshold]
            
            is_duplicate = len(similar_entities) > 0
            
            # Log if duplicate found
            if is_duplicate and mp_logger:
                mp_logger.log_duplication_found("entity", entity_label, similar_entities)
            
            self._log_step("ENTITY_DUP_CHECK", f"Entity duplication check ({entity_type}): {'DUPLICATE' if is_duplicate else 'UNIQUE'} - '{entity_label}' ({len(similar_entities)} found over threshold {threshold})")
            return is_duplicate, similar_entities
        except Exception as e:
            self._log_step("ENTITY_DUP_ERROR", f"Error checking entity duplication: {str(e)}")
            return False, []
    
    def check_topic_duplication(self, topic_label: str, topic_embedding: Optional[List[float]] = None,
                              threshold: float = 0.85, mp_logger: Optional[Any] = None) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Check if a topic already exists in SQL database with similar content.
        
        Args:
            topic_label (str): The label of the topic
            topic_embedding (Optional[List[float]]): Pre-computed embedding vector. If None, will generate.
            threshold (float): Similarity threshold (0-1)
            mp_logger (Optional[Any]): Logger for memory processing
            
        Returns:
            Tuple[bool, List[Dict[str, Any]]]: (is_duplicate, similar_topics)
        """
        try:
            # Generate embedding if not provided
            if topic_embedding is None:
                topic_embedding = self._get_embedding(topic_label)
            
            self._log_step("TOPIC_DUP_CHECK", f"Checking topic: '{topic_label}'")
            # Initialize TopicModel
            topic_model = TopicModel()
            
            # Search for all similar topics for logging
            all_similar_topics = topic_model.similarity_search_topic(
                user_id=self.user_id,
                embedding=topic_embedding,
                threshold=None, # Get all results
                limit=1000
            )
            
            # Log the full comparison matrix
            # Duplication check logger removed
            pass

            # Filter results based on threshold
            similar_topics = [topic for topic in all_similar_topics if topic['similarity'] > threshold]
            
            is_duplicate = len(similar_topics) > 0
            
            # Log if duplicate found
            if is_duplicate and mp_logger:
                mp_logger.log_duplication_found("topic", topic_label, similar_topics)
            
            self._log_step("TOPIC_DUP_CHECK", f"Topic duplication check: {'DUPLICATE' if is_duplicate else 'UNIQUE'} - '{topic_label}' ({len(similar_topics)} found over threshold {threshold})")
            return is_duplicate, similar_topics
        except Exception as e:
            self._log_step("TOPIC_DUP_ERROR", f"Error checking topic duplication: {str(e)}")
            return False, []

    def check_schema_duplication(self, schema_label: str, schema_embedding: Optional[List[float]] = None,
                               threshold: float = 0.85, mp_logger: Optional[Any] = None) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Check if a schema already exists in SQL database with similar content.
        
        Args:
            schema_label (str): The label of the schema
            schema_embedding (Optional[List[float]]): Pre-computed embedding vector. If None, will generate.
            threshold (float): Similarity threshold (0-1)
            mp_logger (Optional[Any]): Logger for memory processing
            
        Returns:
            Tuple[bool, List[Dict[str, Any]]]: (is_duplicate, similar_schemas)
        """
        try:
            # Generate embedding if not provided
            if schema_embedding is None:
                schema_embedding = self._get_embedding(schema_label)
            
            self._log_step("SCHEMA_DUP_CHECK", f"Checking schema: '{schema_label}'")
            # Initialize SchemaModel
            schema_model = SchemaModel()
            
            # Search for all similar schemas for logging
            all_similar_schemas = schema_model.similarity_search_schema(
                user_id=self.user_id,
                embedding=schema_embedding,
                threshold=None, # Get all results
                limit=1000
            )
            
            # Log the full comparison matrix
            # Duplication check logger removed
            pass

            # Filter based on threshold
            similar_schemas = [schema for schema in all_similar_schemas if schema['similarity'] > threshold]
            
            is_duplicate = len(similar_schemas) > 0
            
            # Log if duplicate found
            if is_duplicate and mp_logger:
                mp_logger.log_duplication_found("schema", schema_label, similar_schemas)
            
            self._log_step("SCHEMA_DUP_CHECK", f"Schema duplication check: {'DUPLICATE' if is_duplicate else 'UNIQUE'} - '{schema_label}' ({len(similar_schemas)} found over threshold {threshold})")
            return is_duplicate, similar_schemas
        except Exception as e:
            self._log_step("SCHEMA_DUP_ERROR", f"Error checking schema duplication: {str(e)}")
            return False, []
    
    def check_duplication(self, item_type: str, item_data: Dict[str, Any], 
                        threshold: float = 0.85, mp_logger: Optional[Any] = None) -> Dict[str, Any]:
        """
        Main duplication check method that routes to appropriate specific check.
        
        Args:
            item_type (str): Type of item to check (node, entity, topic, schema)
            item_data (Dict[str, Any]): Data about the item including label and optional embedding
            threshold (float): Similarity threshold (0-1)
            mp_logger (Optional[Any]): Logger for memory processing
            
        Returns:
            Dict[str, Any]: Duplication check results including is_duplicate and similar_items
        """
        try:
            # Log start of duplication check
            if mp_logger:
                mp_logger.log_duplication_check_start(item_type, 1)
            
            # Extract common fields
            label = item_data.get("label", "")
            embedding = item_data.get("embedding")
    
            # Route to appropriate check method
            if item_type == "node":
                is_duplicate, similar_items = self.check_node_duplication(
                    node_label=label,
                    node_embedding=embedding,
                    threshold=threshold,
                    mp_logger=mp_logger
                )
            elif item_type == "entity":
                entity_type = item_data.get("entity_type", "")
                is_duplicate, similar_items = self.check_entity_duplication(
                    entity_label=label,
                    entity_type=entity_type,
                    entity_embedding=embedding,
                    threshold=threshold,
                    mp_logger=mp_logger
                )
            elif item_type == "topic":
                is_duplicate, similar_items = self.check_topic_duplication(
                    topic_label=label,
                    topic_embedding=embedding,
                    threshold=threshold,
                    mp_logger=mp_logger
                )
            elif item_type == "schema":
                is_duplicate, similar_items = self.check_schema_duplication(
                    schema_label=label,
                    schema_embedding=embedding,
                    threshold=threshold,
                    mp_logger=mp_logger
                )
            else:
                raise ValueError(f"Invalid item_type: {item_type}")
            
            # Prepare result
            result = {
                "item_type": item_type,
                "label": label,
                "is_duplicate": is_duplicate,
                "similar_items": similar_items,
                "similar_count": len(similar_items),
                "threshold_used": threshold
            }
            
            # Log completion
            if mp_logger:
                summary = {
                    f"{item_type}_checked": 1,
                    f"{item_type}_duplicates": 1 if is_duplicate else 0
                }
                mp_logger.log_duplication_check_complete(summary)
            
            return result
        except Exception as e:
            self._log_step("DUP_CHECK_ERROR", f"Error in duplication check: {str(e)}")
            return {
                "item_type": item_type,
                "label": item_data.get("label", ""),
                "is_duplicate": False,
                "similar_items": [],
                "error": str(e)
            }
    
    def batch_check_duplications(self, items: List[Dict[str, Any]], 
                               default_threshold: float = 0.85,
                               mp_logger: Optional[Any] = None) -> Dict[str, Any]:
        """
        Check duplications for multiple items in batch.
        
        Args:
            items (List[Dict[str, Any]]): List of items to check, each with 'type', 'label', and optional 'embedding'
            default_threshold (float): Default similarity threshold (0-1)
            mp_logger (Optional[Any]): Logger for memory processing
            
        Returns:
            Dict[str, Any]: Batch results with summary statistics
        """
        try:
            # Log start
            if mp_logger:
                mp_logger.log_duplication_check_start("batch", len(items))
        
            # Process each item
            results = []
            summary = {
                "total_items": len(items),
                "nodes_checked": 0,
                "entities_checked": 0,
                "topics_checked": 0,
                "schemas_checked": 0,
                "duplicates_found": 0
            }
            
            for item in items:
                item_type = item.get("type", "")
                threshold = item.get("threshold", default_threshold)
                
                # Check duplication
                result = self.check_duplication(
                    item_type=item_type,
                    item_data=item,
                    threshold=threshold,
                    mp_logger=None  # Don't log individual items in batch
                )
                
                results.append(result)
                
                # Update summary
                summary[f"{item_type}s_checked"] += 1
                if result.get("is_duplicate", False):
                    summary["duplicates_found"] += 1
            
            # Log completion
            if mp_logger:
                mp_logger.log_duplication_check_complete(summary)
            
            return {
                "results": results,
                "summary": summary
            }
        except Exception as e:
            self._log_step("BATCH_DUP_ERROR", f"Error in batch duplication check: {str(e)}")
            return {
                "results": [],
                "summary": {"error": str(e)},
                "error": str(e)
            }

    # ============== Node Search Methods ==============
    
    def node_search(self, query: Union[str, List[float]], input_type: Optional[str] = None, 
                   threshold: float = 0.5, start_n: int = 50, target_n: int = 10, 
                   lambda_param: float = 0.5) -> Dict[str, Any]:
        """
        Direct Qdrant node search with MMR re-ranking for diversity.
        
        This method provides straightforward node search functionality:
        1. Validates input and determines input type
        2. Generates embedding if needed (with timing)
        3. Performs Qdrant similarity search (with timing)
        4. Applies MMR re-ranking if results > target_n (with timing)
        5. Returns results with comprehensive logging
        
        Args:
            query (Union[str, List[float]]): Search query string or embedding vector
            input_type (Optional[str]): "string" or "vector". If None, auto-detect.
            threshold (float): Similarity threshold for initial search (default: 0.5)
            start_n (int): Initial number of results to fetch from Qdrant (default: 50)
            target_n (int): Final number of results after MMR re-ranking (default: 10)
            lambda_param (float): MMR lambda parameter for relevance vs diversity balance (default: 0.5)
                                 0.0 = max diversity, 1.0 = max relevance
            
        Returns:
            Dict[str, Any]: Search results with metadata
                {
                    "results": [
                        {
                            "id": "node_id",
                            "similarity": 0.85,
                            "payload": {...}  # Full node payload from Qdrant
                        },
                        ...
                    ],
                    "total_found": 50,      # Initial results from Qdrant
                    "final_count": 10,      # Final results returned
                    "method": "node_search_mmr" | "node_search_direct",
                    "mmr_applied": True,    # Whether MMR was applied
                    "config": {
                        "input_type": "string",
                        "threshold": 0.5,
                        "start_n": 50,
                        "target_n": 10,
                        "lambda_param": 0.5
                    },
                    "timing": {
                        "embedding_ms": 45.2,
                        "qdrant_ms": 123.5,
                        "mmr_ms": 67.8,
                        "total_ms": 236.5
                    },
                    "success": True,
                    "session_id": "logger_session_id"
                }
        """
        # Initialize logger
        node_logger = NodeSearchLogger(user_id=self.user_id)
        
        try:
            # 1. Input validation and type detection
            validated_input = self._validate_node_search_input(query, input_type, threshold, 
                                                             start_n, target_n, lambda_param)
            if not validated_input["valid"]:
                return self._create_node_search_error_response(validated_input["error"], node_logger)
            
            # Extract validated parameters
            final_query = validated_input["query"]
            final_input_type = validated_input["input_type"]
            
            # Start logging
            search_entry = node_logger.start_node_search(
                query=final_query,
                input_type=final_input_type,
                threshold=threshold,
                start_n=start_n,
                target_n=target_n,
                lambda_param=lambda_param,
                user_id=self.user_id
            )
            
            # 2. Generate embedding if needed
            if final_input_type == "string":
                embedding_start_time = time.time()
                query_embedding = self._get_embedding(final_query)
                embedding_duration = (time.time() - embedding_start_time) * 1000
                
                node_logger.log_embedding_timing(
                    query=final_query,
                    embedding_length=len(query_embedding),
                    duration_ms=embedding_duration
                )
            else:
                query_embedding = final_query
                node_logger.log_embedding_timing(
                    query="Vector input (no embedding needed)",
                    embedding_length=len(query_embedding),
                    duration_ms=0.0
                )
            
            # 3. Perform initial Qdrant search (with vectors for MMR)
            qdrant_start_time = time.time()
            initial_results = self.qdrant_model.similarity_search_node_with_vectors(
                embedding=query_embedding,
                threshold=threshold,
                limit=start_n
            )
            qdrant_duration = (time.time() - qdrant_start_time) * 1000
            
            node_logger.log_qdrant_search_timing(
                results_count=len(initial_results),
                duration_ms=qdrant_duration
            )
            
            # 4. Apply protection mechanism and MMR re-ranking
            if len(initial_results) <= target_n:
                # Protection: Direct return when results <= target_n
                node_logger.log_direct_return(
                    results_count=len(initial_results),
                    reason=f"Initial results ({len(initial_results)}) <= target_n ({target_n})"
                )
                
                final_results = initial_results
                method_used = "node_search_direct"
                mmr_applied = False
                
            else:
                # Apply MMR re-ranking
                mmr_start_time = time.time()
                final_results = self._mmr_rerank(
                    results=initial_results,
                    query_embedding=query_embedding,
                    lambda_param=lambda_param,
                    target_count=target_n
                )
                mmr_duration = (time.time() - mmr_start_time) * 1000
                
                node_logger.log_mmr_reranking_timing(
                    initial_count=len(initial_results),
                    final_count=len(final_results),
                    duration_ms=mmr_duration
                )
                
                method_used = "node_search_mmr"
                mmr_applied = True
            
            # 5. Log comparison matrix
            node_logger.log_comparison_matrix(
                final_results=final_results,
                method_used=method_used
            )
            
            # 6. End logging and prepare response
            node_logger.end_node_search(
                success=True,
                final_results_count=len(final_results)
            )
            
            # Remove vector fields from results (users don't need to see embeddings)
            cleaned_results = []
            for result in final_results:
                cleaned_result = {k: v for k, v in result.items() if k != "vector"}
                cleaned_results.append(cleaned_result)
            
            return {
                "results": cleaned_results,
                "total_found": len(initial_results),
                "final_count": len(cleaned_results),
                "method": method_used,
                "mmr_applied": mmr_applied,
                "config": {
                    "input_type": final_input_type,
                    "threshold": threshold,
                    "start_n": start_n,
                    "target_n": target_n,
                    "lambda_param": lambda_param
                },
                "timing": node_logger.current_search_timings,
                "success": True,
                "session_id": node_logger.session_id
            }
            
        except Exception as e:
            error_msg = f"Node search failed: {str(e)}"
            self._log_step("NODE_SEARCH_ERROR", error_msg)
            
            node_logger.end_node_search(
                success=False,
                error_message=error_msg,
                final_results_count=0
            )
            
            return self._create_node_search_error_response(error_msg, node_logger)
    
    def _validate_node_search_input(self, query: Union[str, List[float]], input_type: Optional[str],
                                   threshold: float, start_n: int, target_n: int, 
                                   lambda_param: float) -> Dict[str, Any]:
        """
        Validate and normalize node search inputs.
        
        Args:
            query: Input query (string or vector)
            input_type: Optional input type hint
            threshold: Similarity threshold
            start_n: Initial search count
            target_n: Target result count
            lambda_param: MMR lambda parameter
            
        Returns:
            Dict[str, Any]: Validation result with normalized inputs
        """
        try:
            # Validate query and determine input type
            if input_type is None:
                # Auto-detect input type
                if isinstance(query, str):
                    detected_type = "string"
                elif isinstance(query, (list, tuple, np.ndarray)):
                    detected_type = "vector"
                else:
                    return {"valid": False, "error": f"Invalid query type: {type(query)}"}
            else:
                # Validate provided input type
                if input_type not in ["string", "vector"]:
                    return {"valid": False, "error": f"Invalid input_type: {input_type}. Must be 'string' or 'vector'"}
                
                detected_type = input_type
                
                # Validate query matches input type
                if detected_type == "string" and not isinstance(query, str):
                    return {"valid": False, "error": f"input_type='string' but query is {type(query)}"}
                elif detected_type == "vector" and not isinstance(query, (list, tuple, np.ndarray)):
                    return {"valid": False, "error": f"input_type='vector' but query is {type(query)}"}
            
            # Validate string input
            if detected_type == "string":
                if not query or not query.strip():
                    return {"valid": False, "error": "Query string cannot be empty"}
                normalized_query = query.strip()
            
            # Validate vector input
            elif detected_type == "vector":
                if isinstance(query, np.ndarray):
                    normalized_query = query.tolist()
                else:
                    normalized_query = list(query)
                
                if len(normalized_query) == 0:
                    return {"valid": False, "error": "Query vector cannot be empty"}
                
                # Validate vector dimensions (typical embedding sizes)
                if len(normalized_query) not in [384, 512, 768, 1024, 1536, 3072]:
                    self._log_step("NODE_SEARCH_VALIDATION", 
                                 f"Warning: Unusual vector dimension {len(normalized_query)}")
            
            # Validate numerical parameters
            if not 0.0 <= threshold <= 1.0:
                return {"valid": False, "error": f"threshold must be between 0.0 and 1.0, got {threshold}"}
            
            if start_n <= 0:
                return {"valid": False, "error": f"start_n must be positive, got {start_n}"}
            
            if target_n <= 0:
                return {"valid": False, "error": f"target_n must be positive, got {target_n}"}
            
            if target_n > start_n:
                return {"valid": False, "error": f"target_n ({target_n}) cannot be greater than start_n ({start_n})"}
            
            if not 0.0 <= lambda_param <= 1.0:
                return {"valid": False, "error": f"lambda_param must be between 0.0 and 1.0, got {lambda_param}"}
            
            return {
                "valid": True,
                "query": normalized_query,
                "input_type": detected_type
            }
            
        except Exception as e:
            return {"valid": False, "error": f"Validation error: {str(e)}"}
    
    def _mmr_rerank(self, results: List[Dict[str, Any]], query_embedding: List[float],
                   lambda_param: float, target_count: int) -> List[Dict[str, Any]]:
        """
        Apply Maximal Marginal Relevance (MMR) re-ranking for diversity.
        
        MMR Formula: MMR = λ * similarity(query, doc) - (1-λ) * max(similarity(doc, selected_docs))
        
        Args:
            results: Initial search results with similarity scores
            query_embedding: Query embedding vector
            lambda_param: Balance between relevance (λ=1) and diversity (λ=0)
            target_count: Number of results to select
            
        Returns:
            List[Dict[str, Any]]: Re-ranked results
        """
        if len(results) <= target_count:
            return results
        
        # Convert results to format needed for MMR
        candidates = []
        for result in results:
            # Extract embedding from Qdrant result if available
            result_embedding = result.get("vector")
            if result_embedding is None:
                # If no vector in result, we'll skip MMR and use original ranking
                self._log_step("MMR_WARNING", "No vectors available in results, using original ranking")
                return results[:target_count]
            
            candidates.append({
                "result": result,
                "embedding": result_embedding,
                "query_similarity": result.get("similarity", 0.0)
            })
        
        # MMR algorithm implementation
        selected = []
        remaining = candidates.copy()
        
        # Select first item with highest query similarity
        if remaining:
            first_item = max(remaining, key=lambda x: x["query_similarity"])
            selected.append(first_item)
            remaining.remove(first_item)
        
        # Iteratively select remaining items using MMR
        while len(selected) < target_count and remaining:
            best_mmr_score = -float('inf')
            best_candidate = None
            
            for candidate in remaining:
                # Calculate MMR score
                query_sim = candidate["query_similarity"]
                
                # Calculate max similarity to already selected items
                max_selected_sim = 0.0
                if selected:
                    similarities_to_selected = [
                        self._calculate_cosine_similarity(
                            candidate["embedding"], 
                            selected_item["embedding"]
                        )
                        for selected_item in selected
                    ]
                    max_selected_sim = max(similarities_to_selected)
                
                # MMR formula
                mmr_score = lambda_param * query_sim - (1 - lambda_param) * max_selected_sim
                
                if mmr_score > best_mmr_score:
                    best_mmr_score = mmr_score
                    best_candidate = candidate
            
            if best_candidate:
                selected.append(best_candidate)
                remaining.remove(best_candidate)
        
        # Extract original results from selected candidates
        final_results = [item["result"] for item in selected]
        
        return final_results
    
    def _calculate_cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors.
        
        Args:
            vec1: First vector
            vec2: Second vector
            
        Returns:
            float: Cosine similarity score (-1 to 1)
        """
        try:
            # Convert to numpy arrays for efficient computation
            v1 = np.array(vec1)
            v2 = np.array(vec2)
            
            # Calculate cosine similarity
            dot_product = np.dot(v1, v2)
            norm_v1 = np.linalg.norm(v1)
            norm_v2 = np.linalg.norm(v2)
            
            if norm_v1 == 0 or norm_v2 == 0:
                return 0.0
            
            similarity = dot_product / (norm_v1 * norm_v2)
            return float(similarity)
            
        except Exception as e:
            self._log_step("COSINE_SIM_ERROR", f"Error calculating cosine similarity: {str(e)}")
            return 0.0
    
    def _create_node_search_error_response(self, error_message: str, 
                                         node_logger: NodeSearchLogger) -> Dict[str, Any]:
        """
        Create standardized error response for node search.
        
        Args:
            error_message: Error description
            node_logger: Node search logger instance
            
        Returns:
            Dict[str, Any]: Error response
        """
        return {
            "results": [],
            "total_found": 0,
            "final_count": 0,
            "method": "node_search_error",
            "mmr_applied": False,
            "config": {},
            "timing": {},
            "success": False,
            "error": error_message,
            "session_id": node_logger.session_id
        }

    # ============== K-means Utility Methods ==============
    
    def migrate_to_kmeans(self, topic_labels: List[str] = None, schema_labels: List[str] = None) -> Dict[str, Any]:
        """
        Migrate existing single centroids to k-means clustering system.
        
        Args:
            topic_labels (List[str]): Specific topic labels to migrate. If None, migrates all.
            schema_labels (List[str]): Specific schema labels to migrate. If None, migrates all.
            
        Returns:
            Dict[str, Any]: Migration results including success counts and errors
        """
        try:
            migration_result = self.kmeans_integration_manager.migrate_existing_centroids(
                topic_labels=topic_labels,
                schema_labels=schema_labels
            )
            
            self._log_step("KMEANS_MIGRATION", f"Migration completed: {migration_result}")
            return migration_result
            
        except Exception as e:
            error_msg = f"K-means migration failed: {str(e)}"
            self._log_step("KMEANS_MIGRATION_ERROR", error_msg)
            return {
                "success": False,
                "error": error_msg,
                "topics_migrated": 0,
                "schemas_migrated": 0
            }
    
    def update_kmeans_centroids(self, parent_type: str, parent_label: str, force_recalculation: bool = False) -> Dict[str, Any]:
        """
        Update k-means centroids for a specific topic or schema.
        
        Args:
            parent_type (str): Type of parent ("topic" or "schema")
            parent_label (str): Label of the parent to update
            force_recalculation (bool): Whether to force recalculation even if centroids exist
            
        Returns:
            Dict[str, Any]: Update results including cluster information
        """
        try:
            # Get existing vectors for this parent
            if parent_type == "topic":
                vectors = self.qdrant_model.get_vectors_by_topic(parent_label)
            elif parent_type == "schema":
                vectors = self.qdrant_model.get_vectors_by_schema(parent_label)
            else:
                raise ValueError(f"Invalid parent_type: {parent_type}")
            
            if not vectors:
                return {
                    "success": False,
                    "error": f"No vectors found for {parent_type}: {parent_label}",
                    "clusters_created": 0
                }
            
            # Use integration manager to update centroids
            result = self.kmeans_integration_manager.update_centroids_for_parent(
                parent_type=parent_type,
                parent_label=parent_label,
                vectors=vectors,
                force_recalculation=force_recalculation
            )
            
            self._log_step("KMEANS_UPDATE", f"Updated centroids for {parent_type} '{parent_label}': {result}")
            return result
            
        except Exception as e:
            error_msg = f"K-means centroid update failed: {str(e)}"
            self._log_step("KMEANS_UPDATE_ERROR", error_msg)
            return {
                "success": False,
                "error": error_msg,
                "clusters_created": 0
            }
    
    def get_kmeans_info(self, parent_type: str, parent_label: str) -> Dict[str, Any]:
        """
        Get information about k-means clusters for a specific topic or schema.
        
        Args:
            parent_type (str): Type of parent ("topic" or "schema")
            parent_label (str): Label of the parent
            
        Returns:
            Dict[str, Any]: Cluster information including centroids and statistics
        """
        try:
            # Get centroids from database
            centroids = self.centroids_model.get_centroids_by_parent(
                user_id=self.user_id,
                parent_type=parent_type,
                parent_label=parent_label
            )
            
            if not centroids:
                return {
                    "success": False,
                    "message": f"No k-means clusters found for {parent_type}: {parent_label}",
                    "clusters_count": 0
                }
            
            # Calculate statistics
            cluster_info = []
            total_points = 0
            
            for centroid in centroids:
                cluster_info.append({
                    "cluster_id": centroid.cluster_id,
                    "n_points": centroid.n_points,
                    "inertia": centroid.inertia,
                    "silhouette_score": centroid.silhouette_score,
                    "created_at": centroid.created_at,
                    "updated_at": centroid.updated_at
                })
                total_points += centroid.n_points
            
            return {
                "success": True,
                "parent_type": parent_type,
                "parent_label": parent_label,
                "clusters_count": len(centroids),
                "total_points": total_points,
                "cluster_details": cluster_info
            }
            
        except Exception as e:
            error_msg = f"Failed to get k-means info: {str(e)}"
            self._log_step("KMEANS_INFO_ERROR", error_msg)
            return {
                "success": False,
                "error": error_msg,
                "clusters_count": 0
            }
    
    def optimize_kmeans_parameters(self, parent_type: str, parent_label: str, 
                                  k_range: Tuple[int, int] = (2, 10)) -> Dict[str, Any]:
        """
        Optimize k-means parameters for a specific topic or schema.
        
        Args:
            parent_type (str): Type of parent ("topic" or "schema")
            parent_label (str): Label of the parent
            k_range (Tuple[int, int]): Range of k values to test
            
        Returns:
            Dict[str, Any]: Optimization results including best parameters
        """
        try:
            # Get vectors for this parent
            if parent_type == "topic":
                vectors = self.qdrant_model.get_vectors_by_topic(parent_label)
            elif parent_type == "schema":
                vectors = self.qdrant_model.get_vectors_by_schema(parent_label)
            else:
                raise ValueError(f"Invalid parent_type: {parent_type}")
            
            if not vectors:
                return {
                    "success": False,
                    "error": f"No vectors found for {parent_type}: {parent_label}",
                    "optimal_k": None
                }
            
            # Use integration manager to optimize parameters
            optimization_result = self.kmeans_integration_manager.optimize_clustering_parameters(
                vectors=vectors,
                k_range=k_range
            )
            
            self._log_step("KMEANS_OPTIMIZE", f"Optimized parameters for {parent_type} '{parent_label}': {optimization_result}")
            return optimization_result
            
        except Exception as e:
            error_msg = f"K-means parameter optimization failed: {str(e)}"
            self._log_step("KMEANS_OPTIMIZE_ERROR", error_msg)
            return {
                "success": False,
                "error": error_msg,
                "optimal_k": None
            }



