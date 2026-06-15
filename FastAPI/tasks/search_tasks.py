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

# Setup logging
logger = logging.getLogger(__name__)

# =============================================================================
# Placeholder Search Tasks (PGVector Functionality Removed)
# =============================================================================

@app.task(bind=True, name='search_tasks.centroids_gate_task')
def centroids_gate_task(self, query: str, search_type: str, user_id: str, 
                       threshold: Optional[float] = None, aggregation_strategy: Optional[str] = None,
                       auto_search: bool = True, node_search_limit: int = 10, 
                       node_search_threshold: float = 0.5, node_search_start_n: int = 50,
                       node_search_lambda: float = 0.5) -> Dict[str, Any]:
    """
    PLACEHOLDER: Centroids gate task - pgvector functionality removed
    
    This task is preserved for API compatibility but returns a not-implemented response.
    Implement with alternative vector solution.
    """
    try:
        logger.warning(f"Centroids gate task called but pgvector functionality has been removed: query='{query}', type={search_type}")
        
        return {
            "task_id": self.request.id,
            "status": "not_implemented",
            "query": query,
            "search_type": search_type,
            "message": "Centroids gate functionality removed with pgvector. Implement with alternative vector solution.",
            "results": {},
            "total_results": 0,
            "filtered_results": 0,
            "threshold": threshold or 0.5,
            "success": False,
            "execution_time": "< 0.1s",
            "auto_search_enabled": auto_search,
            "node_search_results": [],
            "node_search_count": 0,
            "error": "NotImplementedError: pgvector functionality removed"
        }
    except Exception as e:
        logger.error(f"Error in placeholder centroids gate task: {str(e)}")
        return {
            "task_id": self.request.id,
            "status": "error",
            "query": query,
            "search_type": search_type,
            "message": f"Task error: {str(e)}",
            "success": False,
            "error": str(e)
        }


@app.task(bind=True, name='search_tasks.search_nodes_task')
def search_nodes_task(self, query: str, user_id: str, limit: int = 10, threshold: float = 0.5,
                     search_mode: str = "direct", input_type: str = "string",
                     start_n: int = 50, lambda_param: float = 0.5) -> Dict[str, Any]:
    """
    PLACEHOLDER: Node search task - pgvector functionality removed
    """
    try:
        logger.warning(f"Node search task called but pgvector functionality has been removed: query='{query}'")
        
        return {
            "task_id": self.request.id,
            "status": "not_implemented",
            "query": query,
            "user_id": user_id,
            "message": "Node search functionality removed with pgvector. Implement with alternative vector solution.",
            "results": [],
            "total_results": 0,
            "search_config": {
                "limit": limit,
                "threshold": threshold,
                "search_mode": search_mode,
                "input_type": input_type,
                "start_n": start_n,
                "lambda_param": lambda_param
            },
            "success": False,
            "execution_time": "< 0.1s",
            "error": "NotImplementedError: pgvector functionality removed"
        }
    except Exception as e:
        logger.error(f"Error in placeholder node search task: {str(e)}")
        return {
            "task_id": self.request.id,
            "status": "error",
            "message": f"Task error: {str(e)}",
            "success": False,
            "error": str(e)
        }


@app.task(bind=True, name='search_tasks.search_entities_task')
def search_entities_task(self, keywords: List[str], user_id: str, min_nodes: int = 5,
                        max_nodes: int = 20, entity_similarity_threshold: float = 0.6) -> Dict[str, Any]:
    """
    Entity search task - 搜索实体并通过扩散算法收集记忆节点
    
    Args:
        keywords: 搜索关键词列表（最多2个）
        user_id: 用户ID
        min_nodes: 最少返回节点数
        max_nodes: 最多返回节点数
        entity_similarity_threshold: 实体匹配相似度阈值
        
    Returns:
        Dict containing matched entities and collected node labels
    """
    import time
    from datetime import datetime
    
    try:
        start_time = time.time()
        logger.info(f"Starting entity search task: keywords={keywords}, user={user_id}")
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 1, 'total': 4, 'status': 'Initializing search engine'}
        )
        
        # 导入必要的模块
        init_start = time.time()
        from core.entity_search_engine import EntitySearchEngine
        
        # 初始化搜索引擎
        search_engine = EntitySearchEngine(user_id=user_id)
        init_time = time.time() - init_start
        logger.info(f"⏱️ Search engine initialization: {init_time:.2f}s")
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 2, 'total': 4, 'status': 'Searching for entities'}
        )
        
        # 执行实体搜索和节点收集
        search_start = time.time()
        result = search_engine.search_and_collect(
            keywords=keywords,
            min_nodes=min_nodes,
            max_nodes=max_nodes,
            entity_threshold=entity_similarity_threshold
        )
        search_time = time.time() - search_start
        logger.info(f"⏱️ Entity search and collection: {search_time:.2f}s")
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 3, 'total': 4, 'status': 'Parsing node labels'}
        )
        
        # 解析节点，只保留labels
        parse_start = time.time()
        node_labels = [node.get('label', '') for node in result.get('nodes', [])]
        node_labels = [label for label in node_labels if label]  # 过滤空标签
        parse_time = time.time() - parse_start
        logger.info(f"⏱️ Node label parsing: {parse_time:.2f}s, extracted {len(node_labels)} labels")
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 4, 'total': 4, 'status': 'Completed'}
        )
        
        # 计算执行时间
        execution_time = time.time() - start_time
        logger.info(f"\n{'='*60}")
        logger.info(f"✅ TASK COMPLETED SUCCESSFULLY")
        logger.info(f"⏱️ TOTAL TASK TIME: {execution_time:.2f}s")
        logger.info(f"  - Init: {init_time:.2f}s")
        logger.info(f"  - Search & Collection: {search_time:.2f}s") 
        logger.info(f"  - Parsing: {parse_time:.2f}s")
        logger.info(f"  - Found {len(node_labels)} nodes for keywords: {keywords}")
        logger.info(f"{'='*60}\n")
        
        # 准备返回结果
        return {
            "task_id": self.request.id,
            "status": "SUCCESS",
            "keywords": keywords,
            "user_id": user_id,
            "matched_entities": result.get('matched_entities', []),
            "nodes": node_labels,
            "total_nodes": len(node_labels),
            "message": f"Found {len(node_labels)} nodes through entity spread",
            "success": True,
            "execution_time": f"{execution_time:.2f}s",
            "completed_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error in entity search task: {str(e)}")
        return {
            "task_id": self.request.id,
            "status": "ERROR",
            "keywords": keywords,
            "user_id": user_id,
            "message": f"Task error: {str(e)}",
            "success": False,
            "error": str(e),
            "nodes": [],
            "total_nodes": 0
        }


@app.task(bind=True, name='search_tasks.search_topics_task')
def search_topics_task(self, query: str, user_id: str, include_children: bool = True,
                      limit: int = 10, threshold: float = 0.85) -> Dict[str, Any]:
    """
    PLACEHOLDER: Topic search task - pgvector functionality removed
    """
    try:
        logger.warning(f"Topic search task called but pgvector functionality has been removed: query='{query}'")
        
        return {
            "task_id": self.request.id,
            "status": "not_implemented",
            "query": query,
            "user_id": user_id,
            "message": "Topic search functionality removed with pgvector. Implement with alternative vector solution.",
            "results": [],
            "total_results": 0,
            "include_children": include_children,
            "success": False,
            "execution_time": "< 0.1s",
            "error": "NotImplementedError: pgvector functionality removed"
        }
    except Exception as e:
        logger.error(f"Error in placeholder topic search task: {str(e)}")
        return {
            "task_id": self.request.id,
            "status": "error",
            "message": f"Task error: {str(e)}",
            "success": False,
            "error": str(e)
        }


@app.task(bind=True, name='search_tasks.search_schemas_task')
def search_schemas_task(self, query: str, user_id: str, include_children: bool = True,
                       limit: int = 10, threshold: float = 0.85) -> Dict[str, Any]:
    """
    PLACEHOLDER: Schema search task - pgvector functionality removed
    """
    try:
        logger.warning(f"Schema search task called but pgvector functionality has been removed: query='{query}'")
        
        return {
            "task_id": self.request.id,
            "status": "not_implemented",
            "query": query,
            "user_id": user_id,
            "message": "Schema search functionality removed with pgvector. Implement with alternative vector solution.",
            "results": [],
            "total_results": 0,
            "include_children": include_children,
            "success": False,
            "execution_time": "< 0.1s",
            "error": "NotImplementedError: pgvector functionality removed"
        }
    except Exception as e:
        logger.error(f"Error in placeholder schema search task: {str(e)}")
        return {
            "task_id": self.request.id,
            "status": "error",
            "message": f"Task error: {str(e)}",
            "success": False,
            "error": str(e)
        }


# =============================================================================
# Migration Notice
# =============================================================================
logger.warning("""
=============================================================================
SEARCH TASKS PLACEHOLDER NOTICE
=============================================================================
All search tasks have been replaced with placeholder implementations due to 
pgvector removal. The following tasks return not-implemented responses:

- centroids_gate_task: K-means centroid search
- search_nodes_task: Direct Qdrant node search  
- search_entities_task: Entity-based search
- search_topics_task: Topic similarity search
- search_schemas_task: Schema similarity search

API endpoints are preserved for compatibility. Implement with alternative 
vector solutions (e.g., Qdrant-only, external vector service).
=============================================================================
""")