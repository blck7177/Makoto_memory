"""
Token Usage Pydantic Models
Token使用跟踪的数据模型定义
"""

from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
from datetime import datetime


class TokenUsageReport(BaseModel):
    """
    Token使用报告模型 - 服务报告token使用时使用
    """
    task_id: str = Field(..., description="任务ID")
    worker_id: str = Field(..., description="工作节点ID")
    provider: str = Field(..., description="LLM提供商 (如: openai, anthropic)")
    model: str = Field(..., description="模型名称 (如: gpt-4, claude-3)")
    input_tokens: int = Field(..., ge=0, description="输入token数量")
    output_tokens: int = Field(..., ge=0, description="输出token数量")
    success: bool = Field(True, description="请求是否成功")
    key_used: Optional[str] = Field(None, description="使用的API key标识")
    user_id: Optional[str] = Field(None, description="用户ID")
    request_type: Optional[str] = Field(None, description="请求类型")
    response_time_ms: Optional[float] = Field(None, description="响应时间(毫秒)")
    error_message: Optional[str] = Field(None, description="错误信息")
    metadata: Optional[Dict[str, Any]] = Field(None, description="额外元数据")


class TokenUsageResponse(BaseModel):
    """
    Token使用响应模型 - API返回时使用
    """
    id: int = Field(..., description="记录ID")
    task_id: str = Field(..., description="任务ID")
    worker_id: str = Field(..., description="工作节点ID")
    timestamp: str = Field(..., description="时间戳")
    provider: str = Field(..., description="LLM提供商")
    model: str = Field(..., description="模型名称")
    input_tokens: int = Field(..., description="输入token数量")
    output_tokens: int = Field(..., description="输出token数量")
    total_tokens: int = Field(..., description="总token数量")
    success: bool = Field(..., description="请求是否成功")
    key_used: Optional[str] = Field(None, description="使用的API key标识")
    user_id: Optional[str] = Field(None, description="用户ID")
    request_type: Optional[str] = Field(None, description="请求类型")
    response_time_ms: Optional[float] = Field(None, description="响应时间(毫秒)")
    error_message: Optional[str] = Field(None, description="错误信息")
    metadata: Optional[Dict[str, Any]] = Field(None, description="额外元数据")


class TokenUsageSummary(BaseModel):
    """
    Token使用汇总统计模型
    """
    summary: Dict[str, Any] = Field(..., description="汇总统计信息")
    by_provider: List[Dict[str, Any]] = Field(..., description="按提供商分组的统计")


class ProviderStatistics(BaseModel):
    """
    提供商统计模型
    """
    provider: str = Field(..., description="提供商名称")
    model: str = Field(..., description="模型名称")
    request_count: int = Field(..., description="请求次数")
    total_tokens: int = Field(..., description="总token数量")
    avg_tokens_per_request: float = Field(..., description="每请求平均token数")
    success_rate: float = Field(..., description="成功率")
    avg_response_time_ms: Optional[float] = Field(None, description="平均响应时间")


class CleanupResponse(BaseModel):
    """
    清理操作响应模型
    """
    deleted_count: int = Field(..., description="删除的记录数")
    cutoff_date: str = Field(..., description="截止日期")
    message: str = Field(..., description="操作消息")