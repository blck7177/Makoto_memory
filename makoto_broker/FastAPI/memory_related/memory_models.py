"""
Memory Check Models
记忆检查模型 - 用于MCP工具的记忆检查请求和响应
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime

class MemoryCheckRequest(BaseModel):
    """记忆检查请求模型 - 映射到container的CentroidsGateRequest"""
    query: str = Field(..., description="Search query string")
    search_type: str = Field("topic", description="Search type: 'topic' or 'schema'")
    user_id: str = Field(..., description="User ID for search context")
    threshold: Optional[float] = Field(0.5, description="Custom similarity threshold (0.0-1.0). Lower for existence check.")
    aggregation_strategy: Optional[str] = Field('weighted_average', description="K-means aggregation strategy")
    auto_search: bool = Field(True, description="Auto search for detailed memory nodes when gate passes (default: True)")
    
    # Node search parameters (included for compatibility)
    node_search_limit: int = Field(10, description="Maximum number of node search results")
    node_search_threshold: float = Field(0.5, description="Node search similarity threshold")
    node_search_start_n: int = Field(50, description="Initial number of results for node search MMR")
    node_search_lambda: float = Field(0.5, description="MMR lambda parameter for node search")

class MemoryCheckResponse(BaseModel):
    """记忆检查响应模型"""
    has_memory: bool = Field(..., description="Whether user has memory entries")
    user_id: str = Field(..., description="User ID that was checked")
    reason: Optional[str] = Field(None, description="Reason if has_memory is False")
    message: Optional[str] = Field(None, description="Human readable message")
    
    # Container routing info
    container_id: Optional[str] = Field(None, description="Container that processed the request")
    container_url: Optional[str] = Field(None, description="Container URL used")
    
    # Centroids gate results (if successful)
    results: Optional[Dict[str, float]] = Field(None, description="Gate similarity results")
    total_results: Optional[int] = Field(None, description="Total centroids found")
    filtered_results: Optional[int] = Field(None, description="Results passing threshold")
    threshold: Optional[float] = Field(None, description="Threshold used")
    clustering_info: Optional[Dict[str, Any]] = Field(None, description="K-means clustering information")
    
    # Node search results (if auto_search=True)
    node_search_results: Optional[List[Dict[str, Any]]] = Field(None, description="Detailed memory node search results")
    node_search_count: Optional[int] = Field(None, description="Number of nodes found in search")
    node_search_config: Optional[Dict[str, Any]] = Field(None, description="Node search configuration used")
    
    # Execution info
    query: Optional[str] = Field(None, description="Original query")
    search_type: Optional[str] = Field(None, description="Search type used")
    timestamp: datetime = Field(default_factory=datetime.now, description="Check timestamp")
    execution_time: Optional[str] = Field(None, description="Total execution time")
    
    # Error info (if has_memory is False)
    error: Optional[str] = Field(None, description="Error details if check failed") 