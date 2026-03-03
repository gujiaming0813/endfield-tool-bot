# -*- coding: utf-8 -*-
"""
QQ Bot 服务模块

封装 QQ Bot API 调用（纯 HTTP 实现，不依赖官方 SDK）
"""
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.config import settings
from app.core.exceptions import APIError
from app.services.content_filter import ContentFilterService
from app.services.token_manager import TokenManager
from app.utils.logger import get_logger

logger = get_logger(__name__)


class ContentBlockedError(APIError):
    """内容被阻断异常"""

    def __init__(
        self,
        message: str,
        blocked_words: List[str],
        content_type: str = "unknown",
    ) -> None:
        super().__init__(
            message=message,
            code=400,
            details={
                "blocked_words": blocked_words,
                "content_type": content_type,
            },
        )
        self.blocked_words = blocked_words
        self.content_type = content_type


class QQBotService:
    """
    QQ Bot 服务类

    封装 QQ Bot API 的调用逻辑
    """

    def __init__(
        self,
        app_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        content_filter: Optional[ContentFilterService] = None,
    ) -> None:
        """
        初始化 QQ Bot 服务

        Args:
            app_id: 机器人 AppID，不传则使用配置
            client_secret: 机器人 ClientSecret，不传则使用配置
            content_filter: 内容过滤器，不传则自动创建
        """
        self._app_id = app_id or settings.bot_app_id
        self._client_secret = client_secret or settings.bot_secret

        # Token 管理器（内存缓存、定时刷新、失效重试）
        self._token_manager = TokenManager(
            app_id=self._app_id,
            client_secret=self._client_secret,
        )

        # 内容过滤器
        self._content_filter = content_filter or ContentFilterService()

        # API 基础 URL
        self._api_base_url = "https://api.sgroup.qq.com"
        self._sandbox_api_base_url = "https://sandbox.api.sgroup.qq.com"

    @property
    def api_base_url(self) -> str:
        """获取 API 基础 URL"""
        return self._api_base_url

    @property
    def token_manager(self) -> TokenManager:
        """获取 Token 管理器"""
        return self._token_manager

    @property
    def content_filter(self) -> ContentFilterService:
        """获取内容过滤器"""
        return self._content_filter

    async def start(self) -> None:
        """
        启动服务

        启动 token 定时刷新任务，加载敏感词库
        """
        # 启动 token 定时刷新
        await self._token_manager.start_periodic_refresh()

        # 加载敏感词库
        if settings.content_filter_enabled:
            words_file = Path(settings.sensitive_words_file)
            if words_file.exists():
                count = self._content_filter.load_from_file(words_file)
                logger.info(f"敏感词库加载完成，共 {count} 个敏感词")
            else:
                logger.warning(f"敏感词库文件不存在: {words_file}")

        logger.info("QQBotService 已启动")

    async def _get_headers(self) -> Dict[str, str]:
        """获取请求头（包含有效的 Access Token）"""
        token = await self._token_manager.get_token()
        return {
            "Authorization": f"QQBot {token}",
            "Content-Type": "application/json",
        }

    async def close(self) -> None:
        """清理资源"""
        await self._token_manager.close()
        logger.info("QQBotService 资源已清理")

    # ==================== 内容检测方法 ====================

    def check_user_input(self, text: str) -> Tuple[bool, str, List[str]]:
        """
        检测用户输入内容

        Args:
            text: 用户输入文本

        Returns:
            (是否通过, 回复消息, 检测到的敏感词列表)
        """
        if not settings.content_filter_enabled:
            return True, "", []

        return self._content_filter.check_user_input(text)

    def check_bot_output(self, text: str) -> Tuple[bool, str, List[str]]:
        """
        检测机器人输出内容

        Args:
            text: 机器人输出文本

        Returns:
            (是否通过, 错误消息, 检测到的敏感词列表)
        """
        if not settings.content_filter_enabled:
            return True, "", []

        return self._content_filter.check_bot_output(text)

    def _check_content_before_send(self, content: str) -> str:
        """
        发送前检测内容，返回安全的内容

        如果内容包含敏感词，返回抱歉消息而不是抛出异常

        Args:
            content: 要发送的内容

        Returns:
            安全的发送内容（原内容或抱歉消息）
        """
        if not settings.content_filter_enabled:
            return content

        passed, reply_msg, blocked_words = self.check_bot_output(content)
        if not passed:
            logger.warning(
                f"机器人输出包含敏感词，已替换为抱歉消息: {blocked_words}",
                extra={"original_content": content[:50]},
            )
            return reply_msg

        return content

    async def _request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict] = None,
        params: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """
        发送 API 请求（带 token 失效重试机制）

        Args:
            method: HTTP 方法
            endpoint: API 端点
            data: 请求体数据
            params: URL 参数

        Returns:
            API 响应数据

        Raises:
            APIError: API 调用失败
        """
        # 使用 TokenManager 的重试机制执行请求
        return await self._token_manager.execute_with_retry(
            self._do_request, method, endpoint, data, params
        )

    async def _do_request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict] = None,
        params: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """
        实际执行 API 请求

        Args:
            method: HTTP 方法
            endpoint: API 端点
            data: 请求体数据
            params: URL 参数

        Returns:
            API 响应数据

        Raises:
            APIError: API 调用失败
        """
        import aiohttp
        import orjson

        # 获取最新的请求头（包含有效的 Access Token）
        headers = await self._get_headers()
        url = f"{self.api_base_url}{endpoint}"

        try:
            async with aiohttp.ClientSession(
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as session:
                async with session.request(
                    method=method,
                    url=url,
                    json=data,
                    params=params,
                ) as response:
                    response_text = await response.text()

                    if response.status >= 400:
                        logger.error(
                            f"API 请求失败: {method} {endpoint}",
                            extra={
                                "status": response.status,
                                "response": response_text[:500],
                            },
                        )
                        raise APIError(
                            message=f"API 请求失败: {response.status}",
                            api_name=endpoint,
                            status_code=response.status,
                            details={"response": response_text[:500]},
                        )

                    # 处理空响应
                    if not response_text:
                        return {}

                    return orjson.loads(response_text)

        except aiohttp.ClientError as e:
            logger.exception(f"HTTP 请求异常: {e}")
            raise APIError(
                message=f"HTTP 请求异常: {str(e)}",
                api_name=endpoint,
            )

    # ==================== 频道消息接口 ====================

    async def send_guild_message(
        self,
        channel_id: str,
        content: str,
        msg_id: Optional[str] = None,
        embed: Optional[Dict] = None,
        ark: Optional[Dict] = None,
        markdown: Optional[Dict] = None,
        image: Optional[str] = None,
        message_reference: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """
        发送频道消息

        文档: https://bot.q.qq.com/wiki/develop/api/openapi/message/post_messages.html

        Args:
            channel_id: 子频道 ID
            content: 消息内容
            msg_id: 引用消息 ID（被动回复时使用）
            embed: Embed 消息
            ark: Ark 消息
            markdown: Markdown 消息
            image: 图片 URL
            message_reference: 引用消息

        Returns:
            发送的消息信息
        """
        # 内容安全检测，获取安全内容
        safe_content = self._check_content_before_send(content)

        data = {"content": safe_content}

        if msg_id:
            data["msg_id"] = msg_id
        if embed:
            data["embed"] = embed
        if ark:
            data["ark"] = ark
        if markdown:
            data["markdown"] = markdown
        if image:
            data["image"] = image
        if message_reference:
            data["message_reference"] = message_reference

        return await self._request(
            method="POST",
            endpoint=f"/channels/{channel_id}/messages",
            data=data,
        )

    async def reply_message(
        self,
        channel_id: str,
        message_id: str,
        content: str,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        回复频道消息

        Args:
            channel_id: 子频道 ID
            message_id: 要回复的消息 ID
            content: 回复内容
            **kwargs: 其他参数

        Returns:
            发送的消息信息
        """
        return await self.send_guild_message(
            channel_id=channel_id,
            content=content,
            msg_id=message_id,
            **kwargs,
        )

    async def get_guild_message(
        self,
        channel_id: str,
        message_id: str,
    ) -> Dict[str, Any]:
        """
        获取频道消息

        Args:
            channel_id: 子频道 ID
            message_id: 消息 ID

        Returns:
            消息信息
        """
        return await self._request(
            method="GET",
            endpoint=f"/channels/{channel_id}/messages/{message_id}",
        )

    # ==================== 群聊消息接口 ====================

    async def send_group_message(
        self,
        group_openid: str,
        content: str,
        msg_type: int = 0,
        msg_id: Optional[str] = None,
        markdown: Optional[Dict] = None,
        keyboard: Optional[Dict] = None,
        media: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """
        发送群聊消息

        文档: https://bot.q.qq.com/wiki/develop/api/openapi/message/post_group_messages.html

        Args:
            group_openid: 群 OpenID
            content: 消息内容
            msg_type: 消息类型 (0: 文本, 1: 图文混排, 2: Markdown, 3: Ark, 4: Embed)
            msg_id: 引用消息 ID
            markdown: Markdown 内容
            keyboard: 键盘消息
            media: 媒体信息

        Returns:
            发送结果
        """
        # 内容安全检测，获取安全内容
        safe_content = self._check_content_before_send(content)

        data = {
            "content": safe_content,
            "msg_type": msg_type,
        }

        if msg_id:
            data["msg_id"] = msg_id
        if markdown:
            data["markdown"] = markdown
        if keyboard:
            data["keyboard"] = keyboard
        if media:
            data["media"] = media

        return await self._request(
            method="POST",
            endpoint=f"/v2/groups/{group_openid}/messages",
            data=data,
        )

    async def reply_group_message(
        self,
        group_openid: str,
        message_id: str,
        content: str,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        回复群聊消息

        Args:
            group_openid: 群 OpenID
            message_id: 要回复的消息 ID
            content: 回复内容
            **kwargs: 其他参数

        Returns:
            发送结果
        """
        return await self.send_group_message(
            group_openid=group_openid,
            content=content,
            msg_id=message_id,
            **kwargs,
        )

    # ==================== C2C 消息接口 ====================

    async def send_c2c_message(
        self,
        openid: str,
        content: str,
        msg_type: int = 0,
        msg_id: Optional[str] = None,
        markdown: Optional[Dict] = None,
        keyboard: Optional[Dict] = None,
        media: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """
        发送单聊消息

        文档: https://bot.q.qq.com/wiki/develop/api/openapi/message/post_c2c_messages.html

        Args:
            openid: 用户 OpenID
            content: 消息内容
            msg_type: 消息类型
            msg_id: 引用消息 ID
            markdown: Markdown 内容
            keyboard: 键盘消息
            media: 媒体信息

        Returns:
            发送结果
        """
        # 内容安全检测，获取安全内容
        safe_content = self._check_content_before_send(content)

        data = {
            "content": safe_content,
            "msg_type": msg_type,
        }

        if msg_id:
            data["msg_id"] = msg_id
        if markdown:
            data["markdown"] = markdown
        if keyboard:
            data["keyboard"] = keyboard
        if media:
            data["media"] = media

        return await self._request(
            method="POST",
            endpoint=f"/v2/users/{openid}/messages",
            data=data,
        )

    async def reply_c2c_message(
        self,
        openid: str,
        message_id: str,
        content: str,
        **kwargs,
    ) -> Dict[str, Any]:
        """
        回复单聊消息

        Args:
            openid: 用户 OpenID
            message_id: 要回复的消息 ID
            content: 回复内容
            **kwargs: 其他参数

        Returns:
            发送结果
        """
        return await self.send_c2c_message(
            openid=openid,
            content=content,
            msg_id=message_id,
            **kwargs,
        )

    # ==================== 频道信息接口 ====================

    async def get_guild(self, guild_id: str) -> Dict[str, Any]:
        """
        获取频道信息

        Args:
            guild_id: 频道 ID

        Returns:
            频道信息
        """
        return await self._request(
            method="GET",
            endpoint=f"/guilds/{guild_id}",
        )

    async def get_channels(self, guild_id: str) -> List[Dict[str, Any]]:
        """
        获取频道下的子频道列表

        Args:
            guild_id: 频道 ID

        Returns:
            子频道列表
        """
        return await self._request(
            method="GET",
            endpoint=f"/guilds/{guild_id}/channels",
        )

    async def get_channel(self, channel_id: str) -> Dict[str, Any]:
        """
        获取子频道信息

        Args:
            channel_id: 子频道 ID

        Returns:
            子频道信息
        """
        return await self._request(
            method="GET",
            endpoint=f"/channels/{channel_id}",
        )

    # ==================== 用户信息接口 ====================

    async def get_guild_member(
        self,
        guild_id: str,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        获取频道成员信息

        Args:
            guild_id: 频道 ID
            user_id: 用户 ID

        Returns:
            成员信息
        """
        return await self._request(
            method="GET",
            endpoint=f"/guilds/{guild_id}/members/{user_id}",
        )

    async def get_me(self) -> Dict[str, Any]:
        """
        获取当前机器人信息

        Returns:
            机器人信息
        """
        return await self._request(
            method="GET",
            endpoint="/users/@me",
        )

    async def get_me_guilds(self) -> List[Dict[str, Any]]:
        """
        获取机器人加入的频道列表

        Returns:
            频道列表
        """
        return await self._request(
            method="GET",
            endpoint="/users/@me/guilds",
        )
