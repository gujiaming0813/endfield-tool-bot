# -*- coding: utf-8 -*-
"""
数据模型模块
"""
from app.models.events import (
    EventType,
    BaseEvent,
    ReadyEvent,
    MessageEvent,
    GroupMessageEvent,
    C2CMessageEvent,
    GuildMessageEvent,
    AT_MESSAGE_CREATE,
    C2C_MESSAGE_CREATE,
    GROUP_AT_MESSAGE_CREATE,
)
from app.models.responses import (
    ResponseModel,
    ErrorResponse,
    SuccessResponse,
)

__all__ = [
    # 事件类型
    "EventType",
    "BaseEvent",
    "ReadyEvent",
    "MessageEvent",
    "GroupMessageEvent",
    "C2CMessageEvent",
    "GuildMessageEvent",
    # 事件常量
    "AT_MESSAGE_CREATE",
    "C2C_MESSAGE_CREATE",
    "GROUP_AT_MESSAGE_CREATE",
    # 响应模型
    "ResponseModel",
    "ErrorResponse",
    "SuccessResponse",
]
