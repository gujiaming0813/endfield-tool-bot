# -*- coding: utf-8 -*-
"""
消息处理器模块

处理各类消息的具体业务逻辑
"""
import re
from typing import Optional, Tuple

from app.models.events import GuildMessageEvent, GroupMessageEvent, C2CMessageEvent
from app.services.qqbot_service import QQBotService, ContentBlockedError
from app.utils.logger import get_logger

logger = get_logger(__name__)


class MessageHandler:
    """消息处理器"""

    def __init__(self, qqbot_service: Optional[QQBotService] = None) -> None:
        """初始化消息处理器"""
        self._qqbot_service = qqbot_service or QQBotService()

    @property
    def qqbot_service(self) -> QQBotService:
        """获取 QQ Bot 服务"""
        return self._qqbot_service

    def _clean_content(self, content: str) -> str:
        """
        清理消息内容，移除 @ 标记等

        Args:
            content: 原始消息内容

        Returns:
            清理后的内容
        """
        # 移除 @ 机器人标记 <@!机器人ID>
        clean = re.sub(r'<@!\d+>', '', content).strip()
        return clean

    def _check_input(self, content: str) -> Tuple[bool, str]:
        """
        检测用户输入是否包含敏感词

        Args:
            content: 用户输入内容

        Returns:
            (是否通过, 回复消息)
        """
        passed, reply_msg, _ = self._qqbot_service.check_user_input(content)
        return passed, reply_msg

    async def handle_guild_message(self, event: GuildMessageEvent) -> Optional[str]:
        """
        处理频道消息

        Args:
            event: 频道消息事件

        Returns:
            回复内容，如果不需要回复则返回 None
        """
        content = event.content.strip()
        clean_content = self._clean_content(content)

        # 内容安全检测
        passed, reply_msg = self._check_input(clean_content)
        if not passed:
            return reply_msg

        # 处理命令
        if clean_content.startswith("/hello") or clean_content.lower() == "hello":
            return "你好！我是机器人，很高兴为你服务！"

        if clean_content.startswith("/help") or clean_content.lower() == "help":
            return "可用命令:\n/hello - 打招呼\n/help - 显示帮助\nping - 测试连接"

        if clean_content.lower() == "ping":
            return "pong"

        # 默认不回复
        return None

    async def handle_group_message(self, event: GroupMessageEvent) -> Optional[str]:
        """
        处理群聊消息

        Args:
            event: 群聊消息事件

        Returns:
            回复内容
        """
        content = event.content.strip()
        clean_content = self._clean_content(content)

        # 内容安全检测
        passed, reply_msg = self._check_input(clean_content)
        if not passed:
            return reply_msg

        # 空消息不处理
        if not clean_content:
            return None

        # 处理命令
        if clean_content.startswith("/hello") or clean_content.lower() == "hello":
            return "你好！我是机器人，很高兴为你服务！"

        if clean_content.startswith("/help") or clean_content.lower() == "help":
            return "可用命令:\n/hello - 打招呼\n/help - 显示帮助\nping - 测试连接"

        if clean_content.lower() == "ping":
            return "pong"

        # 默认回复（可根据业务需求修改）
        return f"收到：{clean_content}"

    async def handle_c2c_message(self, event: C2CMessageEvent) -> Optional[str]:
        """
        处理单聊消息

        Args:
            event: 单聊消息事件

        Returns:
            回复内容
        """
        content = event.content.strip()
        clean_content = self._clean_content(content)

        # 内容安全检测
        passed, reply_msg = self._check_input(clean_content)
        if not passed:
            return reply_msg

        # 空消息不处理
        if not clean_content:
            return None

        # 处理命令
        if clean_content.startswith("/hello") or clean_content.lower() == "hello":
            return "你好！我是机器人，很高兴为你服务！"

        if clean_content.startswith("/help") or clean_content.lower() == "help":
            return "可用命令:\n/hello - 打招呼\n/help - 显示帮助\nping - 测试连接"

        if clean_content.lower() == "ping":
            return "pong"

        # 示例：复读机
        return f"你说的是: {clean_content}"
