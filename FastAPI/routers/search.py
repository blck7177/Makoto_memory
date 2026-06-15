# =============================================================================
# Memory Management Container - Search Router
# =============================================================================

import logging
import sys
import os
from datetime import datetime
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel, Field

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from FastAPI.tasks.search_tasks import (
    centroids_gate_task,
    search_nodes_task,
    search_entities_task,
    search_topics_task,
    search_schemas_task
)

# Setup logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(
    prefix="/search",
    tags=["search"],
    responses={404: {"description": "Not found"}},
)

# =============================================================================
# Request/Response Models
# =============================================================================

class CentroidsGateRequest(BaseModel):
    """Request model for centroids gate check"""
    query: str = Field(..., description="Search query string")
    search_type: str = Field("topic", description="Search type: 'topic' or 'schema'")
    user_id: str = Field(..., description="User ID for search context")
    threshold: Optional[float] = Field(0.5, description="Custom similarity threshold (0.0-1.0). If not provided, uses default.")
    aggregation_strategy: Optional[str] = Field('weighted_average', description="K-means aggregation strategy: 'best_cluster', 'weighted_average', 'multi_cluster', 'threshold_based'. Default: 'weighted_average'")
    auto_search: bool = Field(True, description="Automatically perform node search when gate finds relevant content. Default: True")
    
    # Node search parameters (used when auto_search=True)
    node_search_limit: int = Field(10, description="Maximum number of node search results when auto_search=True")
    node_search_threshold: float = Field(0.5, description="Node search similarity threshold when auto_search=True")
    node_search_start_n: int = Field(50, description="Initial number of results for node search MMR when auto_search=True")
    node_search_lambda: float = Field(0.5, description="MMR lambda parameter for node search when auto_search=True")

class CentroidsGateResponse(BaseModel):
    """Response model for centroids gate check"""
    task_id: str = Field(..., description="Task ID for async processing")
    status: str = Field(..., description="Task status")
    query: str = Field(..., description="Original query")
    search_type: str = Field(..., description="Search type")
    message: str = Field(..., description="Status message")
    
    # Centroids gate results
    results: Optional[Dict[str, float]] = Field(None, description="Gate similarity results")
    total_results: Optional[int] = Field(None, description="Total centroids found")
    filtered_results: Optional[int] = Field(None, description="Results passing threshold")
    threshold: Optional[float] = Field(None, description="Threshold used")
    clustering_info: Optional[Dict[str, Any]] = Field(None, description="K-means clustering information")
    
    # Auto search results (when auto_search=True and gate passed)
    auto_search_enabled: Optional[bool] = Field(None, description="Whether auto search was enabled")
    node_search_results: Optional[List[Dict[str, Any]]] = Field(None, description="Node search results when auto_search=True")
    node_search_count: Optional[int] = Field(None, description="Number of node search results")
    node_search_config: Optional[Dict[str, Any]] = Field(None, description="Node search configuration used")
    node_search_timing: Optional[Dict[str, float]] = Field(None, description="Node search timing information")
    
    # Combined results summary
    success: Optional[bool] = Field(None, description="Overall success status")
    session_id: Optional[str] = Field(None, description="Session ID for logging")
    execution_time: Optional[str] = Field(None, description="Total execution time")

class SearchRequest(BaseModel):
    """Base request model for search operations"""
    query: str = Field(..., description="Search query string")
    user_id: str = Field(..., description="User ID for search context")
    limit: int = Field(10, description="Maximum number of results")
    threshold: float = Field(0.85, description="Similarity threshold")

class NodeSearchRequest(SearchRequest):
    """Request model for enhanced node search with MMR"""
    threshold: float = Field(0.5, description="Similarity threshold (optimized for node search)")
    search_mode: str = Field("direct", description="Search mode: 'direct' or 'semantic' (backward compatibility)")
    input_type: str = Field("string", description="Input type: 'string' or 'vector'")
    start_n: Optional[int] = Field(50, description="Initial number of results to fetch from Qdrant", ge=1, le=200)
    lambda_param: Optional[float] = Field(0.5, description="MMR lambda parameter for relevance vs diversity balance (0.0=max diversity, 1.0=max relevance)", ge=0.0, le=1.0)

class EntitySearchRequest(BaseModel):
    """Request model for entity search with spread algorithm"""
    keywords: List[str] = Field(..., description="Search keywords (max 2)", max_items=2, min_items=1)
    user_id: str = Field(..., description="User ID for search context")
    min_nodes: int = Field(5, description="Minimum nodes to return", ge=1, le=50)
    max_nodes: int = Field(20, description="Maximum nodes to return", ge=1, le=100)
    entity_similarity_threshold: float = Field(0.6, description="Entity similarity threshold for initial search")

class TopicSearchRequest(SearchRequest):
    """Request model for topic search"""
    include_children: bool = Field(True, description="Include child nodes in results")

class SchemaSearchRequest(SearchRequest):
    """Request model for schema search"""
    include_children: bool = Field(True, description="Include child topics and nodes")

class SearchTaskResponse(BaseModel):
    """Response model for search task submission"""
    task_id: str = Field(..., description="Task ID for async processing")
    status: str = Field(..., description="Task status")
    query: str = Field(..., description="Original query")
    search_type: str = Field(..., description="Search type")
    message: str = Field(..., description="Status message")
    estimated_time: str = Field("< 5 seconds", description="Estimated completion time")

# =============================================================================
# Search Endpoints
# =============================================================================

@router.post("/centroids-gate")
async def centroids_gate_endpoint(request: CentroidsGateRequest):
    """
    K-means Centroids Gate - 基于聚类的智能预筛选机制 + 自动节点搜索
    
    同步API - 等待任务完成后返回结果 (适合LLM MCP工具)
    
    这是搜索流程的第一步，使用 K-means 聚类系统提供：
    - 多聚类中心的精确相似度匹配
    - 可配置的聚合策略（加权平均、最佳聚类等）
    - 自定义阈值控制
    - 快速过滤无关查询
    - 返回相关度最高的主题/模式
    
    **NEW: 自动节点搜索整合**
    - auto_search=True: 当 gate 通过时自动执行 node search
    - 智能整合：gate 提供方向，node search 提供具体记忆
    - 一次调用获得完整搜索结果
    - 可独立配置 node search 参数（阈值、MMR等）
    
    K-means 参数：
    - threshold: 自定义相似度阈值 (0.0-1.0)
    - aggregation_strategy: 聚合策略
      - 'best_cluster': 使用最佳匹配聚类分数
      - 'weighted_average': 按聚类大小加权平均（推荐）
      - 'multi_cluster': 返回多个聚类结果
      - 'threshold_based': 只返回超过阈值的聚类
    
    自动搜索参数：
    - auto_search: 是否在gate通过时自动执行node search (默认: True)
    - node_search_limit: node search结果数量 (默认: 10)
    - node_search_threshold: node search相似度阈值 (默认: 0.5)
    - node_search_start_n: MMR初始结果数量 (默认: 50)
    - node_search_lambda: MMR多样性参数 (默认: 0.5)
    
    返回结果：
    - Gate 结果：聚类相似度分数、阈值信息、聚类统计
    - Node 结果：具体记忆节点、MMR重排序、性能分析
    - 整合状态：auto_search状态、执行时间、错误处理
    
    适用于：
    - 完整的记忆搜索工作流
    - LLM MCP工具一站式查询
    - 智能搜索优化
    - 开发调试和性能分析
    """
    import time
    from celery.result import AsyncResult
    from FastAPI.celery_app import app
    
    try:
        logger.info(f"K-means centroids gate request: query='{request.query}', type={request.search_type}, user={request.user_id}, "
                   f"threshold={request.threshold or 0.5}, aggregation_strategy='{request.aggregation_strategy or 'weighted_average'}'")
        
        # 提交高优先级任务，包含新的 K-means 参数 (处理可选值)
        task = centroids_gate_task.apply_async(
            args=[
                request.query, 
                request.search_type, 
                request.user_id, 
                request.threshold or 0.5,  # 使用默认值如果为None
                request.aggregation_strategy or 'weighted_average',  # 使用默认值如果为None
                request.auto_search,
                request.node_search_limit,
                request.node_search_threshold,
                request.node_search_start_n,
                request.node_search_lambda
            ],
            queue='search_queue',
            priority=9  # 最高优先级
        )
        
        logger.info(f"Centroids gate task submitted: {task.id}")
        
        # 等待任务完成 (同步行为)
        timeout = 60  # 60秒超时
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            task_result = AsyncResult(task.id, app=app)
            
            if task_result.ready():
                if task_result.successful():
                    logger.info(f"Centroids gate task {task.id} completed successfully")
                    return task_result.result
                else:
                    error_msg = f"Centroids gate task failed: {str(task_result.info)}"
                    logger.error(f"Task {task.id} failed: {error_msg}")
                    raise HTTPException(status_code=500, detail=error_msg)
            
            # 等待0.1秒后再检查
            time.sleep(0.1)
        
        # 超时处理
        logger.error(f"Centroids gate task {task.id} timed out after {timeout} seconds")
        raise HTTPException(status_code=504, detail=f"Centroids gate request timed out after {timeout} seconds")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in centroids gate endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@router.post("/nodes")
async def search_nodes_endpoint(request: NodeSearchRequest):
    """
    Node search - 直接Qdrant搜索，支持MMR重排序的多样性优化
    
    同步API - 等待任务完成后返回结果 (适合LLM MCP工具)
    
    Enhanced功能：
    - 智能输入类型检测（字符串或向量）
    - 可配置的初始搜索数量和最终结果数
    - MMR重排序算法确保结果多样性
    - 保护机制：结果数≤目标数时直接返回
    - 详细的性能时间分解和日志记录
    
    MMR参数：
    - start_n: 初始从Qdrant获取的结果数量
    - limit: 最终返回的结果数量  
    - lambda_param: MMR平衡参数 (0.0=最大多样性, 1.0=最大相关性)
    - threshold: 相似度阈值 (推荐0.5)
    
    适用于：
    - 精确记忆查找
    - 特定事件或情境搜索
    - 直接内容匹配
    - Centroids gate后续搜索
    - LLM MCP工具集成
    """
    import time
    from celery.result import AsyncResult
    from FastAPI.celery_app import app
    
    try:
        logger.info(f"Enhanced node search request: query='{request.query}', user={request.user_id}")
        logger.info(f"Parameters: limit={request.limit}, threshold={request.threshold}, start_n={request.start_n or 50}, lambda={request.lambda_param or 0.5}")
        
        # 提交高优先级任务，包含所有新参数 (处理可选值)
        task = search_nodes_task.apply_async(
            args=[
                request.query, 
                request.user_id, 
                request.limit, 
                request.threshold, 
                request.search_mode,
                request.input_type,
                request.start_n or 50,  # 使用默认值如果为None
                request.lambda_param or 0.5  # 使用默认值如果为None
            ],
            queue='search_queue',
            priority=8  # 高优先级
        )
        
        logger.info(f"Enhanced node search task submitted: {task.id}")
        
        # 等待任务完成 (同步行为)
        timeout = 60  # 60秒超时
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            task_result = AsyncResult(task.id, app=app)
            
            if task_result.ready():
                if task_result.successful():
                    logger.info(f"Task {task.id} completed successfully")
                    return task_result.result
                else:
                    error_msg = f"Task failed: {str(task_result.info)}"
                    logger.error(f"Task {task.id} failed: {error_msg}")
                    raise HTTPException(status_code=500, detail=error_msg)
            
            # 等待0.1秒后再检查
            time.sleep(0.1)
        
        # 超时处理
        logger.error(f"Task {task.id} timed out after {timeout} seconds")
        raise HTTPException(status_code=504, detail=f"Search request timed out after {timeout} seconds")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in enhanced node search endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@router.post("/entities")
async def search_entities_endpoint(request: EntitySearchRequest):
    """
    Entity search - 实体搜索并通过扩散算法收集记忆节点
    
    同步API - 等待任务完成后返回结果 (适合LLM MCP工具)
    
    功能：
    - 支持1-2个关键词同时搜索
    - 使用0.6相似度阈值寻找最匹配的实体
    - 通过扩散算法从实体收集相关记忆节点
    - 返回解析后的节点标签列表
    
    参数：
    - keywords: 搜索关键词列表（最多2个）
    - min_nodes: 最少返回节点数
    - max_nodes: 最多返回节点数
    - entity_similarity_threshold: 实体匹配相似度阈值（默认0.6）
    
    返回：
    - 匹配的实体信息
    - 收集到的节点标签列表
    """
    import time
    from celery.result import AsyncResult
    from FastAPI.celery_app import app
    
    try:
        logger.info(f"Entity search request: keywords={request.keywords}, user={request.user_id}, "
                   f"min_nodes={request.min_nodes}, max_nodes={request.max_nodes}")
        
        # 提交高优先级任务
        task = search_entities_task.apply_async(
            args=[
                request.keywords,
                request.user_id,
                request.min_nodes,
                request.max_nodes,
                request.entity_similarity_threshold
            ],
            queue='search_queue',
            priority=8  # 高优先级
        )
        
        logger.info(f"Entity search task submitted: {task.id}")
        
        # 等待任务完成 (同步行为)
        timeout = 60  # 60秒超时
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            task_result = AsyncResult(task.id, app=app)
            
            if task_result.ready():
                if task_result.successful():
                    logger.info(f"Entity search task {task.id} completed successfully")
                    return task_result.result
                else:
                    error_msg = f"Entity search task failed: {str(task_result.info)}"
                    logger.error(f"Task {task.id} failed: {error_msg}")
                    raise HTTPException(status_code=500, detail=error_msg)
            
            # 等待0.1秒后再检查
            time.sleep(0.1)
        
        # 超时处理
        logger.error(f"Entity search task {task.id} timed out after {timeout} seconds")
        raise HTTPException(status_code=504, detail=f"Entity search request timed out after {timeout} seconds")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in entity search endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@router.post("/topics", response_model=SearchTaskResponse)
async def search_topics_endpoint(request: TopicSearchRequest):
    """
    Topic search - 主题广义搜索
    
    适用于：
    - 主题相关记忆聚合
    - 同类型事件查找
    - 广义内容检索
    """
    try:
        logger.info(f"Topic search request: query='{request.query}', user={request.user_id}")
        
        # 提交高优先级任务
        task = search_topics_task.apply_async(
            args=[request.query, request.user_id, request.include_children, request.limit, request.threshold],
            queue='search_queue',
            priority=7  # 中高优先级
        )
        
        logger.info(f"Topic search task submitted: {task.id}")
        
        return SearchTaskResponse(
            task_id=task.id,
            status="submitted",
            query=request.query,
            search_type="topics",
            message=f"Topic search task submitted for '{request.query}'"
        )
        
    except Exception as e:
        logger.error(f"Error in topic search endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@router.post("/schemas", response_model=SearchTaskResponse)
async def search_schemas_endpoint(request: SchemaSearchRequest):
    """
    Schema search - 模式概览搜索
    
    适用于：
    - 心理模式分析
    - 高层次记忆分类
    - 概念层级搜索
    """
    try:
        logger.info(f"Schema search request: query='{request.query}', user={request.user_id}")
        
        # 提交高优先级任务
        task = search_schemas_task.apply_async(
            args=[request.query, request.user_id, request.include_children, request.limit, request.threshold],
            queue='search_queue',
            priority=7  # 中高优先级
        )
        
        logger.info(f"Schema search task submitted: {task.id}")
        
        return SearchTaskResponse(
            task_id=task.id,
            status="submitted",
            query=request.query,
            search_type="schemas",
            message=f"Schema search task submitted for '{request.query}'"
        )
        
    except Exception as e:
        logger.error(f"Error in schema search endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

# =============================================================================
# Task Status Endpoints
# =============================================================================

@router.get("/task/{task_id}")
async def get_search_task_status(task_id: str):
    """
    获取搜索任务状态和结果
    
    Args:
        task_id: 任务ID
        
    Returns:
        任务状态和结果信息
    """
    try:
        from celery.result import AsyncResult
        from FastAPI.celery_app import app
        
        task = AsyncResult(task_id, app=app)
        
        if task.state == 'PENDING':
            response = {
                'task_id': task_id,
                'status': 'PENDING',
                'message': 'Task is waiting to be processed'
            }
        elif task.state == 'PROGRESS':
            response = {
                'task_id': task_id,
                'status': 'PROGRESS',
                'message': 'Task is being processed',
                'current': task.info.get('current', 0),
                'total': task.info.get('total', 1)
            }
        elif task.state == 'SUCCESS':
            response = {
                'task_id': task_id,
                'status': 'SUCCESS',
                'message': 'Task completed successfully',
                'result': task.result
            }
        else:  # FAILURE
            response = {
                'task_id': task_id,
                'status': 'FAILURE',
                'message': 'Task failed',
                'error': str(task.info)
            }
        
        return response
        
    except Exception as e:
        logger.error(f"Error getting task status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@router.get("/health")
async def search_health():
    """搜索服务健康检查"""
    try:
        from FastAPI.celery_app import app
        
        # 检查 Celery 连接
        i = app.control.inspect()
        stats = i.stats()
        
        if stats:
            return {
                "status": "healthy",
                "message": "Search service is operational",
                "timestamp": datetime.now().isoformat(),
                "celery_workers": len(stats) if stats else 0
            }
        else:
            return {
                "status": "unhealthy",
                "message": "No Celery workers available",
                "timestamp": datetime.now().isoformat(),
                "celery_workers": 0
            }
            
    except Exception as e:
        logger.error(f"Search health check failed: {str(e)}")
        return {
            "status": "unhealthy",
            "message": f"Health check failed: {str(e)}",
            "timestamp": datetime.now().isoformat(),
            "celery_workers": 0
        } 