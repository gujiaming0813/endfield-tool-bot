# -*- coding: utf-8 -*-
"""
签名验证模块

实现 QQ Bot Webhook 回调的签名验证
参考：https://bot.q.qq.com/wiki/develop/api/openapi/event_signature.html
"""
import hashlib
import hmac
from typing import Optional

from app.config import settings
from app.core.exceptions import SignatureVerificationError
from app.utils.logger import get_logger

logger = get_logger(__name__)


def verify_signature(
    body: bytes,
    signature: Optional[str],
    timestamp: Optional[str],
) -> bool:
    """
    验证 QQ Bot 回调签名

    签名算法：
    1. 使用 timestamp + body 作为待签名字符串
    2. 使用 AppSecret 作为签名密钥
    3. 使用 HMAC-SHA256 算法计算签名

    Args:
        body: 请求体原始字节
        signature: 请求头中的签名 (X-Signature)
        timestamp: 请求头中的时间戳 (X-Timestamp)

    Returns:
        签名验证是否通过

    Raises:
        SignatureVerificationError: 签名验证失败
    """
    if not signature:
        logger.warning("缺少签名头 X-Signature")
        raise SignatureVerificationError("缺少签名信息")

    if not timestamp:
        logger.warning("缺少时间戳头 X-Timestamp")
        raise SignatureVerificationError("缺少时间戳信息")

    # 构造待签名字符串：timestamp + body
    message = timestamp.encode("utf-8") + body

    # 使用 AppSecret 计算签名
    secret = settings.bot_secret.encode("utf-8")
    computed_signature = hmac.new(secret, message, hashlib.sha256).hexdigest()

    # 使用常量时间比较防止时序攻击
    if not hmac.compare_digest(computed_signature, signature):
        logger.warning(
            "签名验证失败",
            extra={
                "expected": computed_signature[:8] + "...",
                "received": signature[:8] + "...",
            },
        )
        raise SignatureVerificationError("签名验证失败")

    logger.debug("签名验证通过")
    return True


def verify_signature_v2(
    body: bytes,
    signature: Optional[str],
) -> bool:
    """
    验证 QQ Bot 回调签名（简化版本）

    部分场景下的签名验证方式

    Args:
        body: 请求体原始字节
        signature: 请求头中的签名

    Returns:
        签名验证是否通过
    """
    if not signature:
        raise SignatureVerificationError("缺少签名信息")

    # 使用 AppSecret 计算签名
    secret = settings.bot_secret.encode("utf-8")
    computed_signature = hmac.new(secret, body, hashlib.sha256).hexdigest()

    if not hmac.compare_digest(computed_signature, signature):
        raise SignatureVerificationError("签名验证失败")

    return True
