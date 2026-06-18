"""
Conversation Models Module
对话数据模型模块 - 定义用于代理对话数据的Pydantic模型
"""

from datetime import datetime
from pydantic import BaseModel, Field, validator
from typing import List, Optional, Union, Dict, Any
import uuid


class ConversationEntry(BaseModel):
    """单个对话条目模型"""
    conversation_id: Optional[str] = Field(None, description="预生成的对话ID (UUID格式)")  # 新增字段
    user_id: str = Field(..., description="用户ID (UUID格式)")
    user_input: str = Field(..., min_length=1, description="用户输入文本")
    response: str = Field(..., min_length=1, description="回复文本")
    timestamp: datetime = Field(..., description="时间戳 (ISO格式)")
    
    # Audio fields (optional)
    user_input_audio: Optional[Union[str, List[Dict[str, Any]]]] = Field(None, description="用户输入音频 (Base64编码或片段列表)")
    response_audio: Optional[Union[str, List[Dict[str, Any]]]] = Field(None, description="响应音频 (Base64编码或片段列表)")
    audio_metadata: Optional[Dict[str, Any]] = Field(None, description="音频元数据 (JSONB)")
    
    @validator('user_id')
    def validate_user_id(cls, v):
        """验证用户ID是否为有效的UUID格式"""
        try:
            uuid.UUID(v)
            return v
        except ValueError:
            raise ValueError('user_id must be a valid UUID format')
    
    @validator('timestamp')
    def validate_timestamp(cls, v):
        """验证时间戳格式"""
        if isinstance(v, str):
            try:
                return datetime.fromisoformat(v.replace('Z', '+00:00'))
            except ValueError:
                raise ValueError('timestamp must be a valid ISO format datetime')
        return v


class ConversationDataRequest(BaseModel):
    """对话数据请求模型"""
    data: List[ConversationEntry] = Field(..., min_items=1, description="对话条目列表")
    
    @validator('data')
    def validate_data_not_empty(cls, v):
        """验证数据列表不为空"""
        if not v:
            raise ValueError('data list cannot be empty')
        return v


class ConversationRoutingResponse(BaseModel):
    """对话路由响应模型"""
    status: str = Field(..., description="处理状态")
    message: str = Field(..., description="响应消息")
    user_id: str = Field(..., description="用户ID")
    container_id: str = Field(..., description="分配的容器ID")
    container_url: str = Field(..., description="容器URL")
    is_new_assignment: bool = Field(..., description="是否为新分配")
    timestamp: datetime = Field(..., description="处理时间戳")
    proxy_result: dict = Field(..., description="代理请求结果")


class TaskResponseUpdateRequest(BaseModel):
    """任务响应更新请求模型"""
    conversation_id: str = Field(..., description="对话ID (UUID格式)")
    user_id: str = Field(..., description="用户ID (UUID格式)")
    task_response: str = Field(..., description="任务完成响应文本")
    tag: Optional[Dict[str, Any]] = Field(None, description="结构化标签数据")

    @validator('conversation_id')
    def validate_conversation_id(cls, v):
        """验证对话ID是否为有效的UUID格式"""
        try:
            uuid.UUID(v)
            return v
        except ValueError:
            raise ValueError('conversation_id must be a valid UUID format')

    @validator('user_id')
    def validate_user_id(cls, v):
        """验证用户ID是否为有效的UUID格式"""
        try:
            uuid.UUID(v)
            return v
        except ValueError:
            raise ValueError('user_id must be a valid UUID format')


class TaskResponseUpdateResponse(BaseModel):
    """任务响应更新响应模型"""
    status: str = Field(..., description="处理状态")
    message: str = Field(..., description="响应消息")
    conversation_id: str = Field(..., description="对话ID")
    timestamp: datetime = Field(..., description="处理时间戳")
