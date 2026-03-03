# -*- coding: utf-8 -*-
"""
API 路由模块

定义 QQ Bot Webhook 回调接口及其他 API 路由
"""
from datetime import datetime
from typing import Any, Dict

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse

from app.config import settings
from app.core.exceptions import AppException, SignatureVerificationError
from app.core.security import verify_signature
from app.handlers.event_handler import event_handler
from app.models.responses import ErrorResponse, HealthResponse, SuccessResponse
from app.api.deps import get_qqbot_service
from app.services.qqbot_service import QQBotService
from app.utils.logger import get_logger

logger = get_logger(__name__)

# 主路由
router = APIRouter()

# Webhook 路由（不带全局前缀）
webhook_router = APIRouter()


# ==================== 健康检查接口 ====================


@router.get("/health", response_model=HealthResponse, tags=["系统"])
async def health_check() -> HealthResponse:
    """
    健康检查接口

    用于检测服务是否正常运行
    """
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        timestamp=datetime.utcnow().isoformat() + "Z",
    )


@router.get("/", tags=["系统"])
async def root() -> Dict[str, Any]:
    """
    根路径

    返回服务基本信息
    """
    return {
        "name": "QQ Bot WebAPI",
        "version": "1.0.0",
        "status": "running",
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }


# ==================== Webhook 回调接口 ====================


@webhook_router.post(
    settings.callback_path,
    response_model=SuccessResponse,
    responses={
        401: {"model": ErrorResponse, "description": "签名验证失败"},
        400: {"model": ErrorResponse, "description": "请求格式错误"},
        500: {"model": ErrorResponse, "description": "服务器内部错误"},
    },
    tags=["Webhook"],
)
async def webhook_callback(
    request: Request,
    x_signature_ed25519: str = Header(None, alias="X-Signature-Ed25519"),
    x_signature_timestamp: str = Header(None, alias="X-Signature-Timestamp"),
    x_bot_appid: str = Header(None, alias="X-Bot-Appid"),
) -> JSONResponse:
    """
    QQ Bot Webhook 回调接口

    接收 QQ 开放平台推送的事件消息

    Headers:
        X-Signature-Ed25519: Ed25519 签名值
        X-Signature-Timestamp: 时间戳
        X-Bot-Appid: 机器人 AppID

    Body:
        事件数据 JSON
    """
    # 获取请求体
    body = await request.body()

    try:
        # 解析请求体
        import orjson

        event_data = orjson.loads(body)
        op = event_data.get("op")
        d = event_data.get("d", {})

        logger.info(f"收到 Webhook 请求: op={op}, data={d}")

        # 处理握手验证请求 (op=13)
        if op == 13:
            plain_token = d.get("plain_token", "")
            event_ts = d.get("event_ts", "")
            logger.info(f"收到握手验证请求: plain_token={plain_token}, event_ts={event_ts}")

            # 使用 Ed25519 签名（按照官方文档的实现）
            try:
                from nacl.signing import SigningKey
                import hashlib

                # 使用 AppSecret 作为种子
                seed = settings.bot_secret.encode("utf-8")
                # 如果种子不够 32 字节，重复填充
                while len(seed) < 32:
                    seed = seed + seed
                seed = seed[:32]

                # 生成私钥
                signing_key = SigningKey(seed)

                # 构造签名消息：event_ts + plain_token
                msg = (event_ts + plain_token).encode("utf-8")

                # 签名
                signed = signing_key.sign(msg)
                signature = signed.signature.hex()

                response_data = {
                    "plain_token": plain_token,
                    "signature": signature
                }
                logger.info(f"返回验证响应 (Ed25519): {response_data}")

                return JSONResponse(
                    status_code=status.HTTP_200_OK,
                    content=response_data,
                )
            except Exception as e:
                logger.error(f"Ed25519 签名失败: {e}")
                raise

        # 处理普通事件
        event_type = event_data.get("t") or event_data.get("type")

        if event_type:
            logger.info(f"收到事件: {event_type}")
            # 分发事件
            await event_handler.dispatch(event_data)
        else:
            logger.warning(f"未知事件格式: {event_data}")

        # 返回成功响应
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"code": 0, "message": "success"},
        )

    except SignatureVerificationError as e:
        logger.warning(f"签名验证失败: {e}")
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"code": 401, "message": str(e)},
        )

    except Exception as e:
        logger.exception(f"处理回调异常: {e}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"code": 500, "message": "内部服务器错误"},
        )


# ==================== 消息发送接口 ====================


@router.post(
    "/message/guild",
    summary="发送频道消息",
    tags=["消息"],
)
async def send_guild_message(
    channel_id: str,
    content: str,
    qqbot_service: QQBotService = Depends(get_qqbot_service),
) -> Dict[str, Any]:
    """
    发送频道消息

    Args:
        channel_id: 子频道 ID
        content: 消息内容
    """
    try:
        result = await qqbot_service.send_guild_message(
            channel_id=channel_id,
            content=content,
        )
        return {"code": 0, "message": "发送成功", "data": result}
    except Exception as e:
        logger.exception(f"发送频道消息失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/message/group",
    summary="发送群聊消息",
    tags=["消息"],
)
async def send_group_message(
    group_openid: str,
    content: str,
    qqbot_service: QQBotService = Depends(get_qqbot_service),
) -> Dict[str, Any]:
    """
    发送群聊消息

    Args:
        group_openid: 群 OpenID
        content: 消息内容
    """
    try:
        result = await qqbot_service.send_group_message(
            group_openid=group_openid,
            content=content,
        )
        return {"code": 0, "message": "发送成功", "data": result}
    except Exception as e:
        logger.exception(f"发送群聊消息失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/message/c2c",
    summary="发送单聊消息",
    tags=["消息"],
)
async def send_c2c_message(
    openid: str,
    content: str,
    qqbot_service: QQBotService = Depends(get_qqbot_service),
) -> Dict[str, Any]:
    """
    发送单聊消息

    Args:
        openid: 用户 OpenID
        content: 消息内容
    """
    try:
        result = await qqbot_service.send_c2c_message(
            openid=openid,
            content=content,
        )
        return {"code": 0, "message": "发送成功", "data": result}
    except Exception as e:
        logger.exception(f"发送单聊消息失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))
