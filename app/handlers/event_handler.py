# -*- coding: utf-8 -*-
"""
事件处理器模块

处理 QQ Bot Webhook 回调的各类事件
"""
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Optional

from app.models.events import (
    EventType,
    BaseEvent,
    C2CMessageEvent,
    GroupMessageEvent,
    GuildMessageEvent,
    ReadyEvent,
)
from app.services.qqbot_service import QQBotService
from app.utils.logger import get_logger

logger = get_logger(__name__)


class EventHandler:
    """
    事件处理器

    负责接收和分发 QQ Bot 的各类事件
    """

    def __init__(self) -> None:
        """初始化事件处理器"""
        self._handlers: Dict[str, Callable] = {}
        self._qqbot_service: Optional[QQBotService] = None

    def set_qqbot_service(self, service: QQBotService) -> None:
        """设置 QQ Bot 服务实例"""
        self._qqbot_service = service

    @property
    def qqbot_service(self) -> QQBotService:
        """获取 QQ Bot 服务实例"""
        if self._qqbot_service is None:
            self._qqbot_service = QQBotService()
        return self._qqbot_service

    def register(self, event_type: str) -> Callable:
        """
        注册事件处理器装饰器

        用法:
            @event_handler.register("AT_MESSAGE_CREATE")
            async def handle_at_message(event: GuildMessageEvent):
                # 处理 @ 消息
                pass
        """

        def decorator(func: Callable) -> Callable:
            self._handlers[event_type] = func
            logger.debug(f"注册事件处理器: {event_type} -> {func.__name__}")
            return func

        return decorator

    async def dispatch(self, event_data: Dict[str, Any]) -> Optional[Any]:
        """
        分发事件到对应的处理器

        Args:
            event_data: 事件数据字典

        Returns:
            处理器执行结果
        """
        event_type = event_data.get("t") or event_data.get("type")

        if not event_type:
            logger.warning("事件缺少类型字段", extra={"event_data": event_data})
            return None

        logger.info(f"收到事件: {event_type}")

        # 查找注册的处理器
        handler = self._handlers.get(event_type)

        if handler is None:
            logger.debug(f"未找到事件处理器: {event_type}")
            return None

        try:
            # 构造事件对象
            event = self._build_event(event_type, event_data)

            # 执行处理器
            return await handler(event)

        except Exception as e:
            logger.exception(f"事件处理异常: {event_type}", extra={"error": str(e)})
            raise

    def _build_event(self, event_type: str, event_data: Dict[str, Any]) -> BaseEvent:
        """
        根据事件类型构造对应的事件对象

        Args:
            event_type: 事件类型
            event_data: 事件数据

        Returns:
            事件对象
        """
        event_map = {
            EventType.AT_MESSAGE_CREATE.value: GuildMessageEvent,
            EventType.MESSAGE_CREATE.value: GuildMessageEvent,
            EventType.GROUP_AT_MESSAGE_CREATE.value: GroupMessageEvent,
            EventType.C2C_MESSAGE_CREATE.value: C2CMessageEvent,
            EventType.READY.value: ReadyEvent,
        }

        event_class = event_map.get(event_type, BaseEvent)
        return event_class.model_validate(event_data)


# 全局事件处理器实例
event_handler = EventHandler()


# ==================== 默认事件处理器 ====================


@event_handler.register(EventType.READY.value)
async def on_ready(event: ReadyEvent) -> None:
    """
    处理连接就绪事件

    Args:
        event: 就绪事件
    """
    logger.info(
        "QQ Bot 连接就绪",
        extra={
            "session_id": event.session_id,
            "shard": event.shard,
        },
    )


@event_handler.register(EventType.AT_MESSAGE_CREATE.value)
async def on_at_message(event: GuildMessageEvent) -> None:
    """
    处理频道 @ 消息事件

    Args:
        event: 频道消息事件
    """
    logger.info(
        "收到频道 @ 消息",
        extra={
            "guild_id": event.guild_id,
            "channel_id": event.channel_id,
            "author_id": event.author_id,
            "content": event.content[:50] if event.content else "",
        },
    )

    # TODO: 在此添加业务逻辑
    # 示例：回复消息
    # await event_handler.qqbot_service.reply_message(
    #     channel_id=event.channel_id,
    #     message_id=event.message_id,
    #     content="收到您的消息！",
    # )


@event_handler.register(EventType.GROUP_AT_MESSAGE_CREATE.value)
async def on_group_at_message(event: GroupMessageEvent) -> None:
    """
    处理群聊 @ 消息事件

    Args:
        event: 群聊消息事件
    """
    from app.config import settings

    # 检查是否启用群聊消息处理
    if not settings.group_message_enabled:
        logger.debug("群聊消息处理已禁用")
        return

    content = event.content.strip()
    group_openid = event.group_openid
    message_id = event.message_id

    logger.info(
        "收到群聊 @ 消息",
        extra={
            "group_id": event.group_id,
            "group_openid": group_openid,
            "author_id": event.author_id,
            "content": content[:50] if content else "",
        },
    )

    # 内容安全检测 - 检测用户输入
    passed, reply_msg, blocked_words = event_handler.qqbot_service.check_user_input(content)
    if not passed:
        # 用户发送了敏感词，返回提示
        logger.warning(
            f"群聊消息包含敏感词，已拦截: {blocked_words}",
            extra={"group_openid": group_openid, "author_id": event.author_id},
        )
        try:
            await event_handler.qqbot_service.reply_group_message(
                group_openid=group_openid,
                message_id=message_id,
                content=reply_msg,  # "管理员不可以说脏话哦～"
            )
        except Exception as e:
            logger.error(f"回复群聊消息失败: {e}")
        return

    # 检查是否启用自动回复
    if not settings.group_message_auto_reply:
        logger.debug("群聊消息自动回复已禁用")
        return

    # 处理消息并生成回复
    response = await _process_group_message(content, event)

    # 发送回复
    if response and group_openid:
        try:
            await event_handler.qqbot_service.reply_group_message(
                group_openid=group_openid,
                message_id=message_id,
                content=response,
            )
            logger.info(f"已回复群聊消息: {response[:30]}...")
        except Exception as e:
            logger.error(f"回复群聊消息失败: {e}")


async def _process_group_message(content: str, event: GroupMessageEvent) -> Optional[str]:
    """
    处理群聊消息并生成回复

    Args:
        content: 消息内容
        event: 群聊消息事件

    Returns:
        回复内容，如果不需回复则返回 None
    """
    import re
    from app.config import settings

    # 移除 @ 机器人部分
    # 群聊消息格式可能是: <@!机器人ID> 消息内容
    clean_content = re.sub(r'<@!\d+>', '', content).strip()

    if not clean_content:
        return None

    # 处理命令
    if clean_content.startswith("/hello") or clean_content.lower() == "hello":
        return "你好！我是机器人，很高兴为你服务！"

    if clean_content.startswith("/help") or clean_content.lower() == "help":
        return "可用命令:\n/hello - 打招呼\n/help - 显示帮助\nping - 测试连接"

    if clean_content.lower() == "ping":
        return "pong"

    # 默认回复（可根据需要修改为实际业务逻辑）
    # 例如：接入 AI 对话、查询工具等
    return settings.group_message_default_reply or f"收到：{clean_content}"


@event_handler.register(EventType.C2C_MESSAGE_CREATE.value)
async def on_c2c_message(event: C2CMessageEvent) -> None:
    """
    处理单聊消息事件

    Args:
        event: 单聊消息事件
    """
    content = event.content
    author = event.author
    user_openid = event.user_openid

    logger.info(
        "收到单聊消息",
        extra={
            "author_id": event.author_id,
            "user_openid": user_openid,
            "content": content[:50] if content else "",
            "event_data": event.event_data,
        },
    )

    # 复读机：直接返回消息本体
    if content and user_openid:
        try:
            await event_handler.qqbot_service.reply_c2c_message(
                openid=user_openid,
                message_id=event.message_id,
                content=content,
            )
            logger.info(f"已回复私聊消息: {content[:30]}...")
        except Exception as e:
            logger.error(f"回复私聊消息失败: {e}")
