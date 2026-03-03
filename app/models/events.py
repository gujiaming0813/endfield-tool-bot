# -*- coding: utf-8 -*-
"""
QQ Bot 事件模型

定义 QQ Bot Webhook 回调的事件数据结构
参考：https://bot.q.qq.com/wiki/develop/api/openapi/event/interface.html
"""
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class EventType(str, Enum):
    """事件类型枚举"""

    # ==================== 频道事件 ====================
    # 消息事件
    AT_MESSAGE_CREATE = "AT_MESSAGE_CREATE"  # 频道 @ 消息
    MESSAGE_CREATE = "MESSAGE_CREATE"  # 频道消息（私域）
    MESSAGE_DELETE = "MESSAGE_DELETE"  # 删除消息

    # 频道成员事件
    GUILD_MEMBER_ADD = "GUILD_MEMBER_ADD"  # 成员加入
    GUILD_MEMBER_UPDATE = "GUILD_MEMBER_UPDATE"  # 成员资料变更
    GUILD_MEMBER_REMOVE = "GUILD_MEMBER_REMOVE"  # 成员退出

    # 频道事件
    GUILD_CREATE = "GUILD_CREATE"  # 加入频道
    GUILD_UPDATE = "GUILD_UPDATE"  # 频道更新
    GUILD_DELETE = "GUILD_DELETE"  # 退出频道

    # 子频道事件
    CHANNEL_CREATE = "CHANNEL_CREATE"  # 子频道创建
    CHANNEL_UPDATE = "CHANNEL_UPDATE"  # 子频道更新
    CHANNEL_DELETE = "CHANNEL_DELETE"  # 子频道删除

    # ==================== 群事件 ====================
    GROUP_AT_MESSAGE_CREATE = "GROUP_AT_MESSAGE_CREATE"  # 群聊 @ 消息

    # ==================== C2C 事件 ====================
    C2C_MESSAGE_CREATE = "C2C_MESSAGE_CREATE"  # 单聊消息

    # ==================== 交互事件 ====================
    INTERACTION_CREATE = "INTERACTION_CREATE"  # 交互事件

    # ==================== 系统事件 ====================
    READY = "READY"  # 连接就绪
    RESUMED = "RESUMED"  # 重连成功


# 事件类型常量，方便使用
AT_MESSAGE_CREATE = EventType.AT_MESSAGE_CREATE
C2C_MESSAGE_CREATE = EventType.C2C_MESSAGE_CREATE
GROUP_AT_MESSAGE_CREATE = EventType.GROUP_AT_MESSAGE_CREATE


class User(BaseModel):
    """用户信息"""

    id: str = Field(..., description="用户 ID")
    username: Optional[str] = Field(None, description="用户名")
    avatar: Optional[str] = Field(None, description="头像 URL")
    bot: bool = Field(default=False, description="是否为机器人")
    public_flags: Optional[int] = Field(None, description="用户标志位")


class Member(BaseModel):
    """频道成员信息"""

    user: Optional[User] = Field(None, description="用户信息")
    nick: Optional[str] = Field(None, description="成员昵称")
    roles: List[str] = Field(default_factory=list, description="角色 ID 列表")
    joined_at: Optional[str] = Field(None, description="加入时间")


class Author(BaseModel):
    """消息作者信息"""

    id: str = Field(..., description="作者 ID")
    user: Optional[User] = Field(None, description="用户信息")
    member: Optional[Member] = Field(None, description="成员信息")
    nick: Optional[str] = Field(None, description="昵称")


class Guild(BaseModel):
    """频道信息"""

    id: str = Field(..., description="频道 ID")
    name: Optional[str] = Field(None, description="频道名称")
    icon: Optional[str] = Field(None, description="频道图标")
    owner_id: Optional[str] = Field(None, description="创建者 ID")
    member_count: Optional[int] = Field(None, description="成员数量")
    max_members: Optional[int] = Field(None, description="最大成员数")
    description: Optional[str] = Field(None, description="频道描述")
    joined_at: Optional[str] = Field(None, description="加入时间")


class Channel(BaseModel):
    """子频道信息"""

    id: str = Field(..., description="子频道 ID")
    guild_id: Optional[str] = Field(None, description="所属频道 ID")
    name: Optional[str] = Field(None, description="子频道名称")
    type: Optional[int] = Field(None, description="子频道类型")
    position: Optional[int] = Field(None, description="排序位置")
    parent_id: Optional[str] = Field(None, description="父分组 ID")


class BaseEvent(BaseModel):
    """事件基础模型"""

    id: Optional[str] = Field(None, description="事件 ID")
    type: Optional[str] = Field(None, description="事件类型")
    d: Optional[Dict[str, Any]] = Field(None, description="事件数据")
    t: Optional[str] = Field(None, description="事件类型（同 type）")
    s: Optional[int] = Field(None, description="事件序号")
    op: Optional[int] = Field(None, description="操作码")
    version: Optional[int] = Field(None, description="版本号")

    @property
    def event_type(self) -> Optional[str]:
        """获取事件类型"""
        return self.t or self.type

    @property
    def event_data(self) -> Dict[str, Any]:
        """获取事件数据"""
        return self.d or {}

    @field_validator("d", mode="before")
    @classmethod
    def validate_d(cls, v):
        """确保 d 是字典"""
        if v is None:
            return {}
        return v


class MessageEvent(BaseEvent):
    """消息事件基类"""

    @property
    def content(self) -> str:
        """获取消息内容"""
        return self.event_data.get("content", "")

    @property
    def author_id(self) -> str:
        """获取作者 ID"""
        author = self.event_data.get("author", {})
        return author.get("id", "")

    @property
    def author(self) -> Author:
        """获取作者信息"""
        author_data = self.event_data.get("author", {})
        return Author.model_validate(author_data)

    @property
    def timestamp(self) -> str:
        """获取消息时间戳"""
        return self.event_data.get("timestamp", "")

    @property
    def message_id(self) -> str:
        """获取消息 ID"""
        return self.event_data.get("id", "")


class GuildMessageEvent(MessageEvent):
    """频道消息事件"""

    @property
    def guild_id(self) -> str:
        """获取频道 ID"""
        return self.event_data.get("guild_id", "")

    @property
    def channel_id(self) -> str:
        """获取子频道 ID"""
        return self.event_data.get("channel_id", "")


class GroupMessageEvent(MessageEvent):
    """群聊消息事件"""

    @property
    def group_id(self) -> str:
        """获取群 ID"""
        return self.event_data.get("group_id", "")

    @property
    def group_openid(self) -> str:
        """获取群 OpenID"""
        return self.event_data.get("group_openid", "")


class C2CMessageEvent(MessageEvent):
    """单聊消息事件"""

    @property
    def user_openid(self) -> str:
        """获取用户 OpenID"""
        return self.event_data.get("author", {}).get("user_openid", "")


class ReadyEvent(BaseEvent):
    """连接就绪事件"""

    @property
    def session_id(self) -> str:
        """获取会话 ID"""
        return self.event_data.get("session_id", "")

    @property
    def shard(self) -> List[int]:
        """获取分片信息 [shard_id, shard_count]"""
        return self.event_data.get("shard", [0, 1])

    @property
    def user(self) -> Optional[User]:
        """获取机器人用户信息"""
        user_data = self.event_data.get("user")
        if user_data:
            return User.model_validate(user_data)
        return None


# ==================== Webhook 回调数据模型 ====================

class WebhookCallbackData(BaseModel):
    """Webhook 回调数据"""

    d: Dict[str, Any] = Field(default_factory=dict, description="事件数据")
    s: Optional[int] = Field(None, description="事件序号")
    t: Optional[str] = Field(None, description="事件类型")
    id: Optional[str] = Field(None, description="事件 ID")

    @property
    def event_type(self) -> Optional[str]:
        """获取事件类型"""
        return self.t

    @property
    def event_data(self) -> Dict[str, Any]:
        """获取事件数据"""
        return self.d
