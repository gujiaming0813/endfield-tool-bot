# -*- coding: utf-8 -*-
"""
应用配置管理模块

使用 pydantic-settings 进行配置管理，支持环境变量和 .env 文件

配置文件加载顺序：
1. .env.{ENV_NAME} - 环境特定配置（如 .env.develop, .env.production）
2. .env - 默认配置

通过设置环境变量 ENV_NAME 来切换环境
"""
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent.parent


def get_env_file() -> Optional[Path]:
    """
    获取要加载的环境配置文件

    优先级：
    1. .env.{ENV_NAME} - 由 ENV_NAME 环境变量指定
    2. .env - 默认配置文件

    Returns:
        配置文件路径，如果都不存在则返回 None
    """
    # 获取环境名称（默认为 develop）
    env_name = os.getenv("ENV_NAME", "develop")

    # 优先查找环境特定配置文件
    env_specific = PROJECT_ROOT / f".env.{env_name}"
    if env_specific.exists():
        return env_specific

    # 回退到默认配置文件
    env_default = PROJECT_ROOT / ".env"
    if env_default.exists():
        return env_default

    return None


class Settings(BaseSettings):
    """应用配置类"""

    model_config = SettingsConfigDict(
        # 动态设置 env_file，None 时不加载文件
        env_file=str(get_env_file()) if get_env_file() else None,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ==================== 环境配置 ====================
    env_name: str = Field(
        default="develop",
        description="当前环境名称（develop/production）",
    )

    # ==================== QQ Bot 配置 ====================
    qqbot_app_id: str = Field(..., description="QQ 机器人 AppID")
    qqbot_app_secret: str = Field(..., description="QQ 机器人 AppSecret")
    qqbot_token: str = Field("", description="QQ 机器人 Token（可选）")

    # ==================== 服务配置 ====================
    server_host: str = Field(default="0.0.0.0", description="服务监听地址")
    server_port: int = Field(default=8002, ge=1, le=65535, description="服务监听端口")
    debug: bool = Field(default=False, description="调试模式")

    # ==================== 日志配置 ====================
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO", description="日志级别"
    )
    log_dir: str = Field(default="./logs", description="日志目录")

    # ==================== 回调配置 ====================
    callback_path: str = Field(
        default="/qqbot/webhook/callback", description="回调接口路径"
    )

    # ==================== 内容安全配置 ====================
    content_filter_enabled: bool = Field(
        default=True, description="是否启用内容过滤"
    )
    sensitive_words_file: str = Field(
        default="./data/sensitive_words.txt", description="敏感词库文件路径"
    )

    # ==================== 群聊消息配置 ====================
    group_message_enabled: bool = Field(
        default=True, description="是否启用群聊消息处理"
    )
    group_message_auto_reply: bool = Field(
        default=True, description="是否自动回复群聊消息"
    )
    group_message_default_reply: str = Field(
        default="收到您的消息！", description="群聊消息默认回复内容"
    )

    @field_validator("qqbot_app_id", "qqbot_app_secret")
    @classmethod
    def validate_required_fields(cls, v: str, info) -> str:
        """验证必填字段"""
        if not v or v == f"your_{info.field_name}_here":
            raise ValueError(f"请配置有效的 {info.field_name}")
        return v

    @property
    def bot_app_id(self) -> str:
        """获取机器人 AppID"""
        return self.qqbot_app_id

    @property
    def bot_secret(self) -> str:
        """获取机器人 Secret"""
        return self.qqbot_app_secret

    @property
    def bot_token(self) -> str:
        """获取机器人 Token"""
        return self.qqbot_token or f"{self.qqbot_app_id}.{self.qqbot_app_secret}"

    @property
    def is_development(self) -> bool:
        """是否为开发环境"""
        return self.env_name.lower() in ("develop", "dev", "development")

    @property
    def is_production(self) -> bool:
        """是否为生产环境"""
        return self.env_name.lower() in ("prod", "production")


@lru_cache
def get_settings() -> Settings:
    """
    获取配置实例（单例模式）

    使用 lru_cache 确保配置只加载一次
    """
    env_file = get_env_file()
    env_name = os.getenv("ENV_NAME", "develop")

    print(f"[Config] 加载配置文件: {env_file or '无（使用环境变量）'}")
    print(f"[Config] 当前环境: {env_name}")

    return Settings()


# 导出配置实例，方便直接使用
settings = get_settings()
