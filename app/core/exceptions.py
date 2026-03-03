# -*- coding: utf-8 -*-
"""
自定义异常模块

定义应用中使用的所有自定义异常
"""
from typing import Any, Dict, Optional


class AppException(Exception):
    """
    应用基础异常类

    所有自定义异常的基类
    """

    def __init__(
        self,
        message: str,
        code: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.message = message
        self.code = code or 500
        self.details = details or {}
        super().__init__(self.message)

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        result = {
            "code": self.code,
            "message": self.message,
        }
        if self.details:
            result["details"] = self.details
        return result


class SignatureVerificationError(AppException):
    """
    签名验证错误

    当 QQ Bot 回调签名验证失败时抛出
    """

    def __init__(
        self,
        message: str = "签名验证失败",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message=message, code=401, details=details)


class InvalidRequestError(AppException):
    """
    无效请求错误

    当请求数据格式不正确或缺少必要字段时抛出
    """

    def __init__(
        self,
        message: str = "无效的请求数据",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message=message, code=400, details=details)


class EventHandlerError(AppException):
    """
    事件处理错误

    当事件处理器执行过程中发生错误时抛出
    """

    def __init__(
        self,
        message: str = "事件处理失败",
        event_type: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        error_details = details or {}
        if event_type:
            error_details["event_type"] = event_type
        super().__init__(message=message, code=500, details=error_details)


class APIError(AppException):
    """
    API 调用错误

    当调用 QQ Bot API 失败时抛出
    """

    def __init__(
        self,
        message: str = "API 调用失败",
        api_name: Optional[str] = None,
        status_code: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        error_details = details or {}
        if api_name:
            error_details["api_name"] = api_name
        if status_code:
            error_details["status_code"] = status_code
        super().__init__(message=message, code=status_code or 500, details=error_details)


class ConfigurationError(AppException):
    """
    配置错误

    当配置缺失或无效时抛出
    """

    def __init__(
        self,
        message: str = "配置错误",
        config_key: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        error_details = details or {}
        if config_key:
            error_details["config_key"] = config_key
        super().__init__(message=message, code=500, details=error_details)
