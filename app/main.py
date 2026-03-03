# -*- coding: utf-8 -*-
"""
QQ Bot WebAPI 主入口

FastAPI 应用程序入口
"""
import sys
from contextlib import asynccontextmanager
from pathlib import Path

# 将项目根目录添加到 Python 路径，确保模块导入正常
PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.responses import ORJSONResponse

from app.api.routes import router, webhook_router
from app.config import settings
from app.core.exceptions import AppException
from app.handlers.event_handler import event_handler
from app.services.qqbot_service import QQBotService
from app.utils.logger import get_logger, init_logger

# 初始化日志
init_logger()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理

    处理应用启动和关闭时的资源初始化与清理
    """
    # ========== 启动时执行 ==========
    logger.info("=" * 50)
    logger.info("QQ Bot WebAPI 启动中...")
    logger.info(f"服务地址: http://{settings.server_host}:{settings.server_port}")
    logger.info(f"回调地址: {settings.callback_path}")
    logger.info(f"调试模式: {settings.debug}")
    logger.info("=" * 50)

    # 初始化 QQ Bot 服务
    qqbot_service = QQBotService()
    event_handler.set_qqbot_service(qqbot_service)

    # 启动服务（包括 token 定时刷新任务）
    await qqbot_service.start()

    # 存储到 app state
    app.state.qqbot_service = qqbot_service

    yield

    # ========== 关闭时执行 ==========
    logger.info("QQ Bot WebAPI 关闭中...")

    # 关闭 HTTP 客户端和清理资源
    await qqbot_service.close()

    logger.info("QQ Bot WebAPI 已关闭")


def create_app() -> FastAPI:
    """
    创建 FastAPI 应用实例

    Returns:
        配置好的 FastAPI 应用
    """
    app = FastAPI(
        title="QQ Bot WebAPI",
        description="基于 FastAPI 的 QQ 机器人 Webhook 服务",
        version="1.0.0",
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        openapi_url="/openapi.json" if settings.debug else None,
        default_response_class=ORJSONResponse,
        lifespan=lifespan,
    )

    # ========== 注册中间件 ==========

    # CORS 中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ========== 注册异常处理器 ==========

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        """应用异常处理"""
        logger.warning(f"应用异常: {exc}", extra={"path": request.url.path})
        return JSONResponse(
            status_code=exc.code if exc.code < 500 else 500,
            content=exc.to_dict(),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """请求验证异常处理"""
        logger.warning(f"请求验证失败: {exc.errors()}")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "code": 422,
                "message": "请求参数验证失败",
                "details": exc.errors(),
            },
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        """全局异常处理"""
        logger.exception(f"未处理的异常: {exc}", extra={"path": request.url.path})
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "code": 500,
                "message": "服务器内部错误",
            },
        )

    # ========== 注册路由 ==========

    # 注册主路由（带 /api 前缀）
    app.include_router(router, prefix="/api")

    # 注册 Webhook 路由（不带前缀，直接在根路径）
    app.include_router(webhook_router)

    logger.info("路由注册完成")

    return app


# 创建应用实例
app = create_app()


def run() -> None:
    """
    运行服务

    使用 uvicorn 启动 FastAPI 应用
    """
    uvicorn.run(
        "app.main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
        access_log=settings.debug,
    )


if __name__ == "__main__":
    run()
