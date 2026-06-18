"""
Profile Models Module
用户画像数据模型定义
"""

from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime


class ProfileRequest(BaseModel):
    """用户画像请求模型"""
    user_id: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "550e8400-e29b-41d4-a716-446655440000"
            }
        }


class ProfileData(BaseModel):
    """用户画像数据模型"""
    identity: str
    education: str
    work_and_skill: str
    location: str
    relationship: str
    interest: str
    lifestyle: str
    health: str
    finance: str
    digital_behavior: str
    values_beliefs: str
    aspirations: str
    generated_at: str


class ProfileResponse(BaseModel):
    """用户画像响应模型"""
    success: bool
    user_id: str
    profile: Optional[ProfileData] = None
    message: str
    task_id: Optional[str] = None
    container_id: Optional[str] = None
    container_url: Optional[str] = None
    generated_at: Optional[str] = None
    retrieved_at: Optional[str] = None
    timestamp: datetime = datetime.now()
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "user_id": "550e8400-e29b-41d4-a716-446655440000",
                "profile": {
                    "identity": "Software engineer with 5 years of experience",
                    "education": "Bachelor's in Computer Science",
                    "work_and_skill": "Full-stack development, Python, React",
                    "location": "San Francisco, CA",
                    "relationship": "Single",
                    "interest": "Machine learning, hiking",
                    "generated_at": "2024-01-20T10:30:00Z"
                },
                "message": "Profile retrieved successfully",
                "container_id": "container-1",
                "retrieved_at": "2024-01-20T15:45:00Z",
                "timestamp": "2024-01-20T15:45:00Z"
            }
        }