"""
Feedback Models Module
用户反馈数据模型模块 - 定义对话反馈相关的Pydantic模型
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any, List
from datetime import datetime
from uuid import UUID
import uuid


class FeedbackSubmit(BaseModel):
    """提交反馈请求模型"""
    conversation_id: UUID = Field(..., description="对话ID")
    rating: int = Field(..., ge=1, le=5, description="评分 (1-5)")
    feedback_type: Optional[str] = Field(None, description="反馈类型 (helpful/not_helpful/wrong/incomplete等)")
    feedback_text: Optional[str] = Field(None, max_length=1000, description="详细反馈文本")
    metadata: Optional[Dict[str, Any]] = Field(None, description="额外元数据")

    @validator('conversation_id')
    def validate_conversation_id(cls, v):
        """验证conversation_id是否为有效的UUID格式"""
        try:
            uuid.UUID(str(v))
            return v
        except ValueError:
            raise ValueError('conversation_id must be a valid UUID format')


class FeedbackUpdate(BaseModel):
    """更新反馈请求模型"""
    rating: Optional[int] = Field(None, ge=1, le=5, description="评分 (1-5)")
    feedback_type: Optional[str] = Field(None, description="反馈类型")
    feedback_text: Optional[str] = Field(None, max_length=1000, description="详细反馈文本")
    metadata: Optional[Dict[str, Any]] = Field(None, description="额外元数据")


class FeedbackResponse(BaseModel):
    """反馈响应模型"""
    id: UUID = Field(..., description="反馈ID")
    conversation_id: UUID = Field(..., description="对话ID")
    user_id: UUID = Field(..., description="用户ID")
    rating: int = Field(..., description="评分")
    feedback_type: Optional[str] = Field(None, description="反馈类型")
    feedback_text: Optional[str] = Field(None, description="详细反馈文本")
    metadata: Optional[Dict[str, Any]] = Field(None, description="额外元数据")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")


class FeedbackListResponse(BaseModel):
    """反馈列表响应模型"""
    feedbacks: List[FeedbackResponse] = Field(..., description="反馈列表")
    total: int = Field(..., description="总数")
    limit: int = Field(..., description="每页数量")
    offset: int = Field(..., description="偏移量")
    has_more: bool = Field(..., description="是否有更多")


class FeedbackStatsResponse(BaseModel):
    """反馈统计响应模型"""
    user_id: UUID = Field(..., description="用户ID")
    total_feedbacks: int = Field(0, description="总反馈数")
    average_rating: Optional[float] = Field(None, description="平均评分")
    rating_distribution: Dict[str, int] = Field(default_factory=dict, description="评分分布")
    feedback_types: Dict[str, int] = Field(default_factory=dict, description="反馈类型分布")
    last_feedback_date: Optional[datetime] = Field(None, description="最后反馈时间")


class FeedbackActionResponse(BaseModel):
    """反馈操作响应模型"""
    status: str = Field(..., description="操作状态")
    message: str = Field(..., description="响应消息")
    feedback_id: Optional[UUID] = Field(None, description="反馈ID")
    timestamp: datetime = Field(..., description="操作时间")