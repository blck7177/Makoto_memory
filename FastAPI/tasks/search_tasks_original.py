# =============================================================================
# Memory Management Container - Search Tasks
# =============================================================================

import logging
import sys
import os
from datetime import datetime
from typing import Dict, Any, List, Optional
from celery import current_task

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from FastAPI.celery_app import app
# from core.search_engine import SearchEngine  # Removed with pgvector
# Setup logging
logger = logging.getLogger(__name__)

# =============================================================================
# Search Tasks
# =============================================================================

@app.task(bind=True, name='search_tasks.centroids_gate_task')
def centroids_gate_task(self, query: str, search_type: str, user_id: str, 
                       threshold: Optional[float] = None, aggregation_strategy: Optional[str] = None,
                       auto_search: bool = True, node_search_limit: int = 10, 
                       node_search_threshold: float = 0.5, node_search_start_n: int = 50,
                       node_search_lambda: float = 0.5) -> Dict[str, Any]:
    """
    Centroids gate task - 执行预筛选搜索（支持 K-means 参数和自动 node search）
    
    Args:
        query (str): 搜索查询
        search_type (str): 搜索类型 ('topic' 或 'schema')
        user_id (str): 用户ID
        threshold (Optional[float]): 自定义相似度阈值 (0.0-1.0)
        aggregation_strategy (Optional[str]): K-means 聚合策略
        auto_search (bool): 是否在gate通过时自动进行node search
        node_search_limit (int): node search结果数量限制
        node_search_threshold (float): node search相似度阈值
        node_search_start_n (int): node search MMR初始结果数量
        node_search_lambda (float): node search MMR lambda参数
        
    Returns:
        Dict[str, Any]: 搜索结果（包含gate和可选的node search结果）
    """
    try:
        # 记录详细的搜索参数
        logger.info(f"Starting centroids gate task for query: '{query}', type: {search_type}, user: {user_id}")
        logger.info(f"Gate params: threshold: {threshold}, aggregation_strategy: {aggregation_strategy}")
        logger.info(f"Auto search: {auto_search}, node_search_limit: {node_search_limit}, node_search_threshold: {node_search_threshold}")
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 1, 'total': 4, 'status': 'Initializing search engine'}
        )
        
        # 初始化搜索引擎
        search_engine = SearchEngine(user_id=user_id)
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 2, 'total': 4, 'status': 'Executing K-means centroids gate with custom parameters'}
        )
        
        # 执行 centroids gate（传递新的 K-means 参数）
        similarity_results = search_engine.centroids_gate(
            query=query, 
            search_type=search_type,
            threshold=threshold,
            aggregation_strategy=aggregation_strategy
        )
        
        # 准备基础结果
        base_result = {
            "task_id": self.request.id,
            "status": "SUCCESS",
            "query": query,
            "search_type": search_type,
            "user_id": user_id,
            "auto_search_enabled": auto_search,
            "completed_at": datetime.now().isoformat(),
            "execution_time": "< 1 second"
        }
        
        # 检查 gate 是否成功
        if similarity_results is not None and similarity_results.get("success", False):
            # Gate 成功，添加gate结果
            base_result.update({
                "session_id": similarity_results.get("session_id", ""),
                "results": similarity_results.get("results", {}),
                "result_count": len(similarity_results.get("results", {})),
                "has_results": len(similarity_results.get("results", {})) > 0,
                "total_results": similarity_results.get("total_results", 0),
                "filtered_results": similarity_results.get("filtered_results", 0),
                "threshold": similarity_results.get("threshold", 0.0),
                "success": True,
                "clustering_info": similarity_results.get("clustering_info", {}),
                "kmeans_config": {
                    "threshold_requested": threshold,
                    "threshold_used": similarity_results.get("threshold", 0.0),
                    "aggregation_strategy_requested": aggregation_strategy,
                    "aggregation_strategy_used": similarity_results.get("clustering_info", {}).get("aggregation_strategy", "unknown"),
                    "clusters_found": similarity_results.get("clustering_info", {}).get("clusters_found", 0),
                    "top_k_clusters": similarity_results.get("clustering_info", {}).get("top_k_clusters", 0)
                }
            })
            
            # 如果启用auto_search并且gate有结果，执行node search
            if auto_search and similarity_results.get("filtered_results", 0) > 0:
                # 更新任务状态
                self.update_state(
                    state='PROGRESS',
                    meta={'current': 3, 'total': 4, 'status': 'Executing auto node search'}
                )
                
                logger.info(f"Auto search enabled and gate passed, executing node search with limit={node_search_limit}")
                
                try:
                    # 执行node search
                    node_search_result = search_engine.node_search(
                        query=query,
                        input_type="string",
                        threshold=node_search_threshold,
                        start_n=node_search_start_n,
                        target_n=node_search_limit,
                        lambda_param=node_search_lambda
                    )
                    
                    if node_search_result.get("success", False):
                        # Node search成功，添加到结果中
                        base_result.update({
                            "node_search_results": node_search_result.get("results", []),
                            "node_search_count": len(node_search_result.get("results", [])),
                            "node_search_config": node_search_result.get("config", {}),
                            "node_search_timing": node_search_result.get("timing", {}),
                            "message": f"Gate passed with {similarity_results.get('filtered_results', 0)} results, auto node search found {len(node_search_result.get('results', []))} nodes"
                        })
                        
                        logger.info(f"Auto node search completed successfully - found {len(node_search_result.get('results', []))} nodes")
                    else:
                        # Node search失败，但gate成功
                        base_result.update({
                            "node_search_results": [],
                            "node_search_count": 0,
                            "node_search_config": {},
                            "node_search_timing": {},
                            "message": f"Gate passed with {similarity_results.get('filtered_results', 0)} results, but auto node search failed"
                        })
                        
                        logger.warning(f"Auto node search failed: {node_search_result.get('error', 'Unknown error')}")
                        
                except Exception as e:
                    # Node search异常，但gate成功
                    logger.error(f"Error in auto node search: {str(e)}")
                    base_result.update({
                        "node_search_results": [],
                        "node_search_count": 0,
                        "node_search_config": {},
                        "node_search_timing": {},
                        "message": f"Gate passed with {similarity_results.get('filtered_results', 0)} results, but auto node search encountered error: {str(e)}"
                    })
            else:
                # Gate成功但未启用auto_search或无结果
                reason = "auto_search disabled" if not auto_search else "no results passed gate threshold"
                base_result.update({
                    "node_search_results": None,
                    "node_search_count": 0,
                    "node_search_config": None,
                    "node_search_timing": None,
                    "message": f"Gate passed with {similarity_results.get('filtered_results', 0)} results, node search skipped ({reason})"
                })
                
        else:
            # Gate 失败
            error_msg = similarity_results.get("error", "Unknown error") if similarity_results else "Gate returned None"
            base_result.update({
                "session_id": similarity_results.get("session_id", "") if similarity_results else "",
                "results": {},
                "result_count": 0,
                "has_results": False,
                "total_results": 0,
                "filtered_results": 0,
                "threshold": 0.0,
                "success": False,
                "clustering_info": {},
                "node_search_results": None,
                "node_search_count": 0,
                "node_search_config": None,
                "node_search_timing": None,
                "message": f"Gate failed: {error_msg}"
            })
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 4, 'total': 4, 'status': 'Finalizing results'}
        )
        
        logger.info(f"Centroids gate task completed - gate_success: {base_result.get('success', False)}, auto_search: {auto_search}, node_results: {base_result.get('node_search_count', 0)}")
        
        return base_result
        
    except Exception as e:
        error_msg = f"Error in centroids gate task: {str(e)}"
        logger.error(error_msg)
        
        return {
            "task_id": self.request.id,
            "status": "FAILURE",
            "query": query,
            "search_type": search_type,
            "user_id": user_id,
            "auto_search_enabled": auto_search,
            "error": error_msg,
            "results": {},
            "result_count": 0,
            "has_results": False,
            "success": False,
            "node_search_results": None,
            "node_search_count": 0,
            "completed_at": datetime.now().isoformat()
        }

@app.task(bind=True, name='search_tasks.search_nodes_task')
def search_nodes_task(self, query: str, user_id: str, limit: int = 10, threshold: float = 0.5, 
                     search_mode: str = "direct", input_type: str = "string", 
                     start_n: int = 50, lambda_param: float = 0.5) -> Dict[str, Any]:
    """
    Node search task - 执行节点搜索 (Enhanced with MMR)
    
    Args:
        query (str): 搜索查询
        user_id (str): 用户ID
        limit (int): 最终结果限制 (target_n)
        threshold (float): 相似度阈值 (默认0.5)
        search_mode (str): 搜索模式 (保持向后兼容)
        input_type (str): 输入类型 ("string" 或 "vector")
        start_n (int): 初始搜索结果数量 (默认50)
        lambda_param (float): MMR lambda 参数 (默认0.5)
        
    Returns:
        Dict[str, Any]: 搜索结果
    """
    try:
        logger.info(f"Starting enhanced node search task for query: '{query}', user: {user_id}")
        logger.info(f"Parameters: limit={limit}, threshold={threshold}, start_n={start_n}, lambda={lambda_param}")
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 1, 'total': 4, 'status': 'Initializing search engine'}
        )
        
        # 初始化搜索引擎
        search_engine = SearchEngine(user_id=user_id)
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 2, 'total': 4, 'status': 'Executing node search with MMR'}
        )
        
        # 执行 node search (使用我们实现的方法)
        search_result = search_engine.node_search(
            query=query,
            input_type=input_type,
            threshold=threshold,
            start_n=start_n,
            target_n=limit,
            lambda_param=lambda_param
        )
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 3, 'total': 4, 'status': 'Processing results'}
        )
        
        # 检查搜索是否成功
        if not search_result.get("success", False):
            error_msg = search_result.get("error", "Unknown error in node search")
            logger.error(f"Node search failed: {error_msg}")
            
            return {
                "task_id": self.request.id,
                "status": "FAILURE",
                "query": query,
                "search_type": "nodes",
                "user_id": user_id,
                "error": error_msg,
                "results": [],
                "result_count": 0,
                "completed_at": datetime.now().isoformat()
            }
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 4, 'total': 4, 'status': 'Finalizing results'}
        )
        
        # 从搜索结果中提取信息
        results = search_result.get("results", [])
        timing = search_result.get("timing", {})
        config = search_result.get("config", {})
        
        # 准备返回结果 (与其他搜索任务格式兼容)
        result = {
            "task_id": self.request.id,
            "status": "SUCCESS",
            "query": query,
            "search_type": "nodes",
            "user_id": user_id,
            "search_mode": search_mode,
            "results": results,
            "result_count": len(results),
            "limit": limit,
            "threshold": threshold,
            "completed_at": datetime.now().isoformat(),
            
            # Enhanced information from node_search
            "total_found": search_result.get("total_found", 0),
            "final_count": search_result.get("final_count", 0),
            "method": search_result.get("method", "node_search_direct"),
            "mmr_applied": search_result.get("mmr_applied", False),
            "config": config,
            "timing": timing,
            "session_id": search_result.get("session_id"),
            
            # Performance metrics
            "execution_time": f"{timing.get('total_ms', 0):.2f}ms",
            "embedding_time": f"{timing.get('embedding_ms', 0):.2f}ms",
            "qdrant_time": f"{timing.get('qdrant_ms', 0):.2f}ms",
            "mmr_time": f"{timing.get('mmr_ms', 0):.2f}ms"
        }
        
        logger.info(f"Node search task completed successfully - found {len(results)} results")
        logger.info(f"Performance: Total={timing.get('total_ms', 0):.2f}ms, "
                   f"Embedding={timing.get('embedding_ms', 0):.2f}ms, "
                   f"Qdrant={timing.get('qdrant_ms', 0):.2f}ms, "
                   f"MMR={timing.get('mmr_ms', 0):.2f}ms")
        
        return result
        
    except Exception as e:
        error_msg = f"Error in node search task: {str(e)}"
        logger.error(error_msg)
        
        return {
            "task_id": self.request.id,
            "status": "FAILURE",
            "query": query,
            "search_type": "nodes",
            "user_id": user_id,
            "error": error_msg,
            "results": [],
            "result_count": 0,
            "completed_at": datetime.now().isoformat()
        }

@app.task(bind=True, name='search_tasks.search_entities_task')
def search_entities_task(self, query: str, user_id: str, entity_type: str = "all", spread: int = 1, limit: int = 10, threshold: float = 0.85) -> Dict[str, Any]:
    """
    Entity search task - 执行实体搜索（支持扩散算法）
    
    Args:
        query (str): 搜索查询
        user_id (str): 用户ID
        entity_type (str): 实体类型
        spread (int): 扩散级别
        limit (int): 结果限制
        threshold (float): 相似度阈值
        
    Returns:
        Dict[str, Any]: 搜索结果
    """
    try:
        logger.info(f"Starting entity search task for query: '{query}', type: {entity_type}, spread: {spread}")
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 1, 'total': 5, 'status': 'Initializing search engine'}
        )
        
        # 初始化搜索引擎
        search_engine = SearchEngine(user_id=user_id)
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 2, 'total': 5, 'status': 'Finding initial entities'}
        )
        
        # TODO: 实现实体搜索逻辑
        # 这里暂时返回占位符结果
        results = []
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 3, 'total': 5, 'status': f'Executing spread algorithm (level {spread})'}
        )
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 4, 'total': 5, 'status': 'Consolidating results'}
        )
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 5, 'total': 5, 'status': 'Finalizing results'}
        )
        
        # 准备返回结果
        result = {
            "task_id": self.request.id,
            "status": "SUCCESS",
            "query": query,
            "search_type": "entities",
            "user_id": user_id,
            "entity_type": entity_type,
            "spread": spread,
            "results": results,
            "result_count": len(results),
            "limit": limit,
            "threshold": threshold,
            "completed_at": datetime.now().isoformat(),
            "execution_time": "< 5 seconds"
        }
        
        logger.info(f"Entity search task completed successfully - found {len(results)} results")
        
        return result
        
    except Exception as e:
        error_msg = f"Error in entity search task: {str(e)}"
        logger.error(error_msg)
        
        return {
            "task_id": self.request.id,
            "status": "FAILURE",
            "query": query,
            "search_type": "entities",
            "user_id": user_id,
            "error": error_msg,
            "results": [],
            "result_count": 0,
            "completed_at": datetime.now().isoformat()
        }

@app.task(bind=True, name='search_tasks.search_topics_task')
def search_topics_task(self, query: str, user_id: str, include_children: bool = True, limit: int = 10, threshold: float = 0.85) -> Dict[str, Any]:
    """
    Topic search task - 执行主题搜索
    
    Args:
        query (str): 搜索查询
        user_id (str): 用户ID
        include_children (bool): 是否包含子节点
        limit (int): 结果限制
        threshold (float): 相似度阈值
        
    Returns:
        Dict[str, Any]: 搜索结果
    """
    try:
        logger.info(f"Starting topic search task for query: '{query}', user: {user_id}")
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 1, 'total': 4, 'status': 'Initializing search engine'}
        )
        
        # 初始化搜索引擎
        search_engine = SearchEngine(user_id=user_id)
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 2, 'total': 4, 'status': 'Executing topic search'}
        )
        
        # TODO: 实现主题搜索逻辑
        # 这里暂时返回占位符结果
        results = []
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 3, 'total': 4, 'status': 'Processing children nodes' if include_children else 'Processing results'}
        )
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 4, 'total': 4, 'status': 'Finalizing results'}
        )
        
        # 准备返回结果
        result = {
            "task_id": self.request.id,
            "status": "SUCCESS",
            "query": query,
            "search_type": "topics",
            "user_id": user_id,
            "include_children": include_children,
            "results": results,
            "result_count": len(results),
            "limit": limit,
            "threshold": threshold,
            "completed_at": datetime.now().isoformat(),
            "execution_time": "< 3 seconds"
        }
        
        logger.info(f"Topic search task completed successfully - found {len(results)} results")
        
        return result
        
    except Exception as e:
        error_msg = f"Error in topic search task: {str(e)}"
        logger.error(error_msg)
        
        return {
            "task_id": self.request.id,
            "status": "FAILURE",
            "query": query,
            "search_type": "topics",
            "user_id": user_id,
            "error": error_msg,
            "results": [],
            "result_count": 0,
            "completed_at": datetime.now().isoformat()
        }

@app.task(bind=True, name='search_tasks.search_schemas_task')
def search_schemas_task(self, query: str, user_id: str, include_children: bool = True, limit: int = 10, threshold: float = 0.85) -> Dict[str, Any]:
    """
    Schema search task - 执行模式搜索
    
    Args:
        query (str): 搜索查询
        user_id (str): 用户ID
        include_children (bool): 是否包含子主题和节点
        limit (int): 结果限制
        threshold (float): 相似度阈值
        
    Returns:
        Dict[str, Any]: 搜索结果
    """
    try:
        logger.info(f"Starting schema search task for query: '{query}', user: {user_id}")
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 1, 'total': 4, 'status': 'Initializing search engine'}
        )
        
        # 初始化搜索引擎
        search_engine = SearchEngine(user_id=user_id)
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 2, 'total': 4, 'status': 'Executing schema search'}
        )
        
        # TODO: 实现模式搜索逻辑
        # 这里暂时返回占位符结果
        results = []
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 3, 'total': 4, 'status': 'Processing children' if include_children else 'Processing results'}
        )
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 4, 'total': 4, 'status': 'Finalizing results'}
        )
        
        # 准备返回结果
        result = {
            "task_id": self.request.id,
            "status": "SUCCESS",
            "query": query,
            "search_type": "schemas",
            "user_id": user_id,
            "include_children": include_children,
            "results": results,
            "result_count": len(results),
            "limit": limit,
            "threshold": threshold,
            "completed_at": datetime.now().isoformat(),
            "execution_time": "< 3 seconds"
        }
        
        logger.info(f"Schema search task completed successfully - found {len(results)} results")
        
        return result
        
    except Exception as e:
        error_msg = f"Error in schema search task: {str(e)}"
        logger.error(error_msg)
        
        return {
            "task_id": self.request.id,
            "status": "FAILURE",
            "query": query,
            "search_type": "schemas",
            "user_id": user_id,
            "error": error_msg,
            "results": [],
            "result_count": 0,
            "completed_at": datetime.now().isoformat()
        }

# =============================================================================
# Utility Functions
# =============================================================================

def validate_search_parameters(query: str, user_id: str, limit: int, threshold: float) -> Dict[str, Any]:
    """
    验证搜索参数
    
    Args:
        query (str): 搜索查询
        user_id (str): 用户ID
        limit (int): 结果限制
        threshold (float): 相似度阈值
        
    Returns:
        Dict[str, Any]: 验证结果
    """
    errors = []
    
    if not query or not query.strip():
        errors.append("Query cannot be empty")
    
    if not user_id or not user_id.strip():
        errors.append("User ID cannot be empty")
    
    if limit <= 0 or limit > 100:
        errors.append("Limit must be between 1 and 100")
    
    if threshold < 0.0 or threshold > 1.0:
        errors.append("Threshold must be between 0.0 and 1.0")
    
    return {
        "valid": len(errors) == 0,
        "errors": errors
    } 