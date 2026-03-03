# -*- coding: utf-8 -*-
"""
Access Token 管理器

实现 token 的内存缓存、定时刷新和失效重试机制
"""
import asyncio
import time
from typing import Optional

import aiohttp
import orjson

from app.core.exceptions import APIError
from app.utils.logger import get_logger

logger = get_logger(__name__)

# Token 有效期（秒）
TOKEN_EXPIRE_SECONDS = 7200
# 提前刷新时间（秒），避免边界情况
TOKEN_REFRESH_BUFFER = 60
# 重试次数上限
MAX_RETRY_COUNT = 3
# 重试间隔（秒）
RETRY_INTERVAL = 1


class TokenManager:
    """
    Access Token 管理器

    功能：
    - 内存缓存 access token
    - 7200 秒时效，到期自动刷新
    - token 失效时自动重试（最多 3 次，间隔 1 秒）
    """

    def __init__(
        self,
        app_id: str,
        client_secret: str,
        token_url: str = "https://bots.qq.com/app/getAppAccessToken",
    ) -> None:
        """
        初始化 Token 管理器

        Args:
            app_id: 机器人 AppID
            client_secret: 机器人 ClientSecret
            token_url: 获取 token 的 API 地址
        """
        self._app_id = app_id
        self._client_secret = client_secret
        self._token_url = token_url

        # Token 缓存
        self._access_token: Optional[str] = None
        self._token_expire_time: int = 0

        # 后台刷新任务
        self._refresh_task: Optional[asyncio.Task] = None
        self._running = False

        # 线程锁，确保 token 刷新的原子性
        self._lock = asyncio.Lock()

    @property
    def access_token(self) -> Optional[str]:
        """获取当前缓存的 access token"""
        return self._access_token

    def is_token_valid(self) -> bool:
        """检查当前 token 是否有效"""
        return (
            self._access_token is not None
            and time.time() < self._token_expire_time - TOKEN_REFRESH_BUFFER
        )

    async def _fetch_token(self) -> str:
        """
        从 API 获取新的 access token

        Returns:
            新的 access token

        Raises:
            APIError: 获取 token 失败
        """
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self._token_url,
                    json={
                        "appId": self._app_id,
                        "clientSecret": self._client_secret,
                    },
                    headers={"Content-Type": "application/json"},
                ) as response:
                    response_text = await response.text()

                    if response.status != 200:
                        logger.error(
                            f"获取 Access Token 失败: {response.status}",
                            extra={"response": response_text[:500]},
                        )
                        raise APIError(
                            message=f"获取 Access Token 失败: {response.status}",
                            api_name="getAppAccessToken",
                            status_code=response.status,
                            details={"response": response_text[:500]},
                        )

                    data = orjson.loads(response_text)
                    access_token = data.get("access_token")
                    if not access_token:
                        raise APIError(
                            message="Access Token 响应中缺少 access_token 字段",
                            api_name="getAppAccessToken",
                            details={"response": response_text[:500]},
                        )

                    return access_token

        except APIError:
            raise
        except Exception as e:
            logger.exception(f"获取 Access Token 异常: {e}")
            raise APIError(
                message=f"获取 Access Token 异常: {str(e)}",
                api_name="getAppAccessToken",
            )

    async def refresh_token(self) -> str:
        """
        刷新 access token

        使用锁确保同一时间只有一个刷新操作

        Returns:
            新的 access token
        """
        async with self._lock:
            # 双重检查：可能在等待锁的过程中已经被其他协程刷新了
            if self.is_token_valid():
                return self._access_token

            logger.info("正在刷新 Access Token...")
            self._access_token = await self._fetch_token()
            self._token_expire_time = int(time.time()) + TOKEN_EXPIRE_SECONDS

            logger.info(
                f"Access Token 刷新成功，有效期至: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self._token_expire_time))}"
            )
            return self._access_token

    async def get_token(self) -> str:
        """
        获取有效的 access token

        如果缓存的 token 有效则直接返回，否则刷新

        Returns:
            有效的 access token
        """
        if self.is_token_valid():
            return self._access_token

        return await self.refresh_token()

    async def invalidate_and_refresh(self) -> str:
        """
        使当前 token 失效并强制刷新

        当检测到 token 失效时调用

        Returns:
            新的 access token
        """
        logger.warning("Token 失效，强制刷新...")
        self._access_token = None
        self._token_expire_time = 0
        return await self.refresh_token()

    async def _periodic_refresh(self) -> None:
        """
        定时刷新任务

        每 7200 秒自动刷新 token
        """
        while self._running:
            try:
                # 计算下次刷新的等待时间
                wait_time = TOKEN_EXPIRE_SECONDS - TOKEN_REFRESH_BUFFER

                # 如果已有 token，计算剩余有效时间
                if self._token_expire_time > 0:
                    remaining = self._token_expire_time - time.time() - TOKEN_REFRESH_BUFFER
                    wait_time = max(remaining, 0)

                logger.debug(f"下次 token 刷新等待时间: {wait_time:.0f} 秒")
                await asyncio.sleep(wait_time)

                if not self._running:
                    break

                await self.refresh_token()

            except asyncio.CancelledError:
                logger.info("Token 定时刷新任务被取消")
                break
            except Exception as e:
                logger.exception(f"Token 定时刷新失败: {e}")
                # 出错后等待一段时间再重试
                await asyncio.sleep(RETRY_INTERVAL * 10)

    async def start_periodic_refresh(self) -> None:
        """
        启动定时刷新任务
        """
        if self._running:
            logger.warning("Token 定时刷新任务已在运行")
            return

        self._running = True
        # 首次获取 token
        await self.get_token()

        # 启动后台刷新任务
        self._refresh_task = asyncio.create_task(self._periodic_refresh())
        logger.info("Token 定时刷新任务已启动")

    async def stop_periodic_refresh(self) -> None:
        """
        停止定时刷新任务
        """
        self._running = False
        if self._refresh_task:
            self._refresh_task.cancel()
            try:
                await self._refresh_task
            except asyncio.CancelledError:
                pass
            self._refresh_task = None

        logger.info("Token 定时刷新任务已停止")

    async def execute_with_retry(self, request_func, *args, **kwargs):
        """
        带重试机制的请求执行器

        如果请求因 token 失效而失败，会自动刷新 token 并重试

        Args:
            request_func: 异步请求函数
            *args: 请求函数的位置参数
            **kwargs: 请求函数的关键字参数

        Returns:
            请求结果

        Raises:
            APIError: 重试次数耗尽后仍然失败
        """
        last_error = None

        for attempt in range(1, MAX_RETRY_COUNT + 1):
            try:
                return await request_func(*args, **kwargs)
            except APIError as e:
                # 检查是否是 token 失效错误（通常是 401）
                if e.code == 401 or "token" in str(e.message).lower():
                    logger.warning(
                        f"检测到 Token 失效，尝试刷新并重试 (第 {attempt}/{MAX_RETRY_COUNT} 次)"
                    )
                    # 强制刷新 token
                    await self.invalidate_and_refresh()

                    if attempt < MAX_RETRY_COUNT:
                        await asyncio.sleep(RETRY_INTERVAL)
                    last_error = e
                else:
                    # 非 token 相关错误，直接抛出
                    raise
            except Exception as e:
                logger.exception(f"请求执行异常 (第 {attempt}/{MAX_RETRY_COUNT} 次): {e}")
                if attempt < MAX_RETRY_COUNT:
                    await asyncio.sleep(RETRY_INTERVAL)
                last_error = e

        # 重试次数耗尽
        raise APIError(
            message=f"重试次数耗尽 ({MAX_RETRY_COUNT} 次)，请求仍然失败",
            api_name="execute_with_retry",
            details={"last_error": str(last_error)},
        )

    async def close(self) -> None:
        """
        清理资源
        """
        await self.stop_periodic_refresh()
        self._access_token = None
        self._token_expire_time = 0
        logger.info("TokenManager 资源已清理")
