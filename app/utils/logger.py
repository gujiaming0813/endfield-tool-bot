# -*- coding: utf-8 -*-
"""
日志工具模块

基于 loguru 实现的日志配置
"""
import sys
from pathlib import Path
from typing import Optional

from loguru import logger

from app.config import settings


def init_logger() -> None:
    """
    初始化日志配置

    配置控制台输出和文件输出
    """
    # 移除默认处理器
    logger.remove()

    # 日志格式
    log_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )

    # 简化的控制台格式
    console_format = (
        "<green>{time:HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<level>{message}</level>"
    )

    # 添加控制台处理器
    logger.add(
        sys.stdout,
        format=console_format if not settings.debug else log_format,
        level=settings.log_level,
        colorize=True,
        enqueue=True,
    )

    # 创建日志目录
    log_dir = Path(settings.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    # 添加文件处理器 - 普通日志
    logger.add(
        log_dir / "app_{time:YYYY-MM-DD}.log",
        format=log_format,
        level=settings.log_level,
        rotation="00:00",  # 每天轮转
        retention="30 days",  # 保留 30 天
        compression="zip",  # 压缩旧日志
        encoding="utf-8",
        enqueue=True,
    )

    # 添加文件处理器 - 错误日志
    logger.add(
        log_dir / "error_{time:YYYY-MM-DD}.log",
        format=log_format,
        level="ERROR",
        rotation="00:00",
        retention="90 days",  # 错误日志保留更久
        compression="zip",
        encoding="utf-8",
        enqueue=True,
        filter=lambda record: record["level"].name == "ERROR",
    )

    logger.info("日志系统初始化完成")


def get_logger(name: Optional[str] = None):
    """
    获取 logger 实例

    Args:
        name: 模块名称，可选

    Returns:
        logger 实例
    """
    if name:
        return logger.bind(name=name)
    return logger
