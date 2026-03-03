# -*- coding: utf-8 -*-
"""
依赖注入模块
"""
from typing import Optional

from app.services.qqbot_service import QQBotService
from app.services.token_manager import TokenManager

# 全局服务实例
_qqbot_service: Optional[QQBotService] = None


def get_qqbot_service() -> QQBotService:
    """
    获取 QQ Bot 服务实例（单例）

    Returns:
        QQBotService 实例
    """
    global _qqbot_service
    if _qqbot_service is None:
        _qqbot_service = QQBotService()
    return _qqbot_service


def get_token_manager() -> TokenManager:
    """
    获取 Token 管理器实例

    Returns:
        TokenManager 实例
    """
    return get_qqbot_service().token_manager
