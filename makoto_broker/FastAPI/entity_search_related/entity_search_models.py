"""
Entity Search Models Module
实体搜索数据模型定义
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class EntitySearchRequest(BaseModel):
    """实体搜索请求模型"""
    keywords: List[str] = Field(..., description="Search keywords (1-2 nouns)", min_items=1, max_items=2)
    user_id: str = Field(..., description="User ID for search context")
    min_nodes: int = Field(5, description="Minimum number of nodes to return")
    max_nodes: int = Field(20, description="Maximum number of nodes to return")
    
    class Config:
        json_schema_extra = {
            "example": {
                "keywords": ["魔兽世界", "RPG"],
                "user_id": "550e8400-e29b-41d4-a716-446655440000",
                "min_nodes": 5,
                "max_nodes": 20
            }
        }


class EntitySearchResponse(BaseModel):
    """实体搜索响应模型"""
    success: bool = Field(..., description="Whether the search was successful")
    user_id: str = Field(..., description="User ID")
    keywords: List[str] = Field(..., description="Keywords used for search")
    nodes: List[str] = Field(default_factory=list, description="Retrieved memory nodes")
    node_count: int = Field(0, description="Number of nodes returned")
    container_id: Optional[str] = Field(None, description="Container that processed the request")
    container_url: Optional[str] = Field(None, description="Container URL")
    search_time_ms: Optional[float] = Field(None, description="Search execution time in milliseconds")
    timestamp: datetime = Field(default_factory=datetime.now, description="Response timestamp")
    message: Optional[str] = Field(None, description="Optional message or error")
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "user_id": "550e8400-e29b-41d4-a716-446655440000",
                "keywords": ["魔兽世界", "RPG"],
                "nodes": ["node1", "node2", "node3"],
                "node_count": 3,
                "container_id": "memory-container-1",
                "container_url": "http://localhost:8081",
                "search_time_ms": 150.5,
                "timestamp": "2024-09-09T12:00:00",
                "message": "Search completed successfully"
            }
        }