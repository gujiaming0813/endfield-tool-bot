# -*- coding: utf-8 -*-
"""
响应模型

定义 API 响应的数据结构
"""
from typing import Any, Dict, Generic, List, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ResponseModel(BaseModel, Generic[T]):
    """通用响应模型"""

    code: int = Field(default=0, description="响应状态码，0 表示成功")
    message: str = Field(default="success", description="响应消息")
    data: Optional[T] = Field(default=None, description="响应数据")

    class Config:
        json_schema_extra = {
            "example": {
                "code": 0,
                "message": "success",
                "data": None,
            }
        }


class ErrorResponse(BaseModel):
    """错误响应模型"""

    code: int = Field(..., description="错误码")
    message: str = Field(..., description="错误消息")
    details: Optional[Dict[str, Any]] = Field(default=None, description="错误详情")

    class Config:
        json_schema_extra = {
            "example": {
                "code": 400,
                "message": "请求参数错误",
                "details": {"field": "event_type", "reason": "缺少必填字段"},
            }
        }


class SuccessResponse(BaseModel):
    """成功响应模型"""

    code: int = Field(default=0, description="状态码")
    message: str = Field(default="success", description="响应消息")

    class Config:
        json_schema_extra = {
            "example": {
                "code": 0,
                "message": "success",
            }
        }


class HealthResponse(BaseModel):
    """健康检查响应"""

    status: str = Field(default="healthy", description="服务状态")
    version: str = Field(default="1.0.0", description="服务版本")
    timestamp: str = Field(default="", description="时间戳")

    class Config:
        json_schema_extra = {
            "example": {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": "2024-01-01T00:00:00Z",
            }
        }


class MessageResponse(BaseModel):
    """消息发送响应"""

    id: str = Field(..., description="消息 ID")
    timestamp: str = Field(..., description="发送时间戳")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "xxxxxx",
                "timestamp": "2024-01-01T00:00:00Z",
            }
        }


class PaginatedResponse(BaseModel, Generic[T]):
    """分页响应模型"""

    code: int = Field(default=0, description="状态码")
    message: str = Field(default="success", description="响应消息")
    data: List[T] = Field(default_factory=list, description="数据列表")
    total: int = Field(default=0, description="总数")
    page: int = Field(default=1, description="当前页")
    page_size: int = Field(default=20, description="每页数量")

    class Config:
        json_schema_extra = {
            "example": {
                "code": 0,
                "message": "success",
                "data": [],
                "total": 100,
                "page": 1,
                "page_size": 20,
            }
        }
