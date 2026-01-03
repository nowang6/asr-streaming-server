"""
API 模块。

包含 WebSocket 网关和 HTTP 端点。
"""

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from src.api.health import router as health_router
from src.api.websocket import WebSocketConnectionHandler
from src.api.websocket.connection import ConnectionManager
from src.api.websocket.handshake import HandshakeValidator
from src.api.websocket.audio import AudioFrameProcessor
from src.config import settings
from src.utils.logging import get_logger
from src.services.vad.process_pool import (
    initialize_global_vad_pool,
    shutdown_global_vad_pool
)

logger = get_logger(__name__)

# 全局连接管理器
connection_manager = ConnectionManager(
    max_connections=settings.max_connections,
    idle_timeout=settings.connection_idle_timeout
)

# 全局服务实例
handshake_validator = HandshakeValidator()
audio_processor = AudioFrameProcessor()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """
    应用生命周期管理。

    管理应用的启动和关闭。
    """
    # 启动时
    logger.info(f"启动 {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info(f"WebSocket 服务器: {settings.ws_host}:{settings.ws_port}")
    logger.info(f"最大连接数: {settings.max_connections}")

    # 初始化全局 VAD 进程池
    logger.info("初始化全局 VAD 进程池")
    try:
        initialize_global_vad_pool(
            num_workers=settings.vad_process_pool_workers,
            queue_size=settings.vad_process_pool_queue_size,
            model_path=settings.vad_model_path,
            threshold=settings.vad_threshold,
            min_speech_duration_ms=settings.vad_min_speech_duration_ms,
            min_silence_duration_ms=settings.vad_min_silence_duration_ms,
            speech_pad_ms=settings.vad_speech_pad_ms,
            sample_rate=settings.vad_sample_rate
        )
        logger.info(f"全局 VAD 进程池初始化完成，工作进程数: {settings.vad_process_pool_workers}")
    except Exception as e:
        logger.error(f"全局 VAD 进程池初始化失败: {str(e)}")
        raise

    # 启动连接管理器
    await connection_manager.start()
    logger.info("连接管理器已启动")

    yield

    # 关闭时
    logger.info("正在关闭应用...")

    # 关闭所有连接
    await connection_manager.close_all_connections()
    logger.info("所有连接已标记为关闭")

    # 停止连接管理器
    await connection_manager.stop()
    logger.info("连接管理器已停止")

    # 关闭全局 VAD 进程池
    logger.info("关闭全局 VAD 进程池")
    try:
        shutdown_global_vad_pool(timeout=30)
        logger.info("全局 VAD 进程池已关闭")
    except Exception as e:
        logger.error(f"全局 VAD 进程池关闭失败: {str(e)}")

    logger.info("应用关闭完成")


# 创建 FastAPI 应用
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="基于 WebSocket 的实时语音识别服务",
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
    lifespan=lifespan,
)

# 添加 CORS 中间件
if settings.enable_cors:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods,
        allow_headers=settings.cors_allow_headers,
    )

# 包含健康检查路由
app.include_router(health_router, prefix="/api/v1", tags=["health"])


@app.websocket("/tuling/ast/v3")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket 端点。

    处理实时音频流式传输和语音识别。
    路径: /tuling/ast/v3
    协议: WebSocket

    流程:
    1. 客户端连接
    2. 发送握手消息（必须在 5 秒内）
    3. 服务器响应 ready 消息
    4. 客户端发送音频帧
    5. 服务器返回识别结果
    6. 客户端或服务器关闭连接
    """
    try:
        # 创建连接处理器
        handler = WebSocketConnectionHandler(
            websocket=websocket,
            connection_manager=connection_manager,
            handshake_validator=handshake_validator,
            audio_processor=audio_processor,
            asr_pipeline=None  # 将在握手后创建
        )

        # 处理连接
        await handler.handle_connection()

    except WebSocketDisconnect:
        logger.info("客户端断开 WebSocket 连接")
    except Exception as e:
        logger.error(f"WebSocket 端点异常: {str(e)}", exc_info=True)
        # 尝试发送错误消息
        try:
            error_msg = {
                "type": "error",
                "code": "internal_error",
                "message": "服务器内部错误",
                "trace_id": "unknown"
            }
            await websocket.send_json(error_msg)
            await websocket.close(code=1011, reason="Internal Server Error")
        except:
            pass


@app.get("/")
async def root():
    """根端点，返回服务信息"""
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "endpoints": {
            "websocket": "/tuling/ast/v3",
            "health": "/api/v1/health",
            "ready": "/api/v1/ready",
            "info": "/api/v1/info",
            "docs": "/docs" if settings.enable_docs else None,
        }
    }


@app.get("/api/v1/connections")
async def get_connections():
    """获取当前连接信息（管理端点）"""
    try:
        connections = await connection_manager.get_all_connections()
        stats = await connection_manager.get_stats()

        return {
            "connections": [conn.to_dict() for conn in connections],
            "stats": stats,
            "total": len(connections),
        }
    except Exception as e:
        logger.error(f"获取连接信息失败: {str(e)}")
        return {"error": str(e)}


@app.post("/api/v1/connections/cleanup")
async def cleanup_connections():
    """清理空闲连接（管理端点）"""
    try:
        cleaned = await connection_manager.cleanup_idle_connections()
        return {
            "cleaned": cleaned,
            "count": len(cleaned),
        }
    except Exception as e:
        logger.error(f"清理连接失败: {str(e)}")
        return {"error": str(e)}


# 后台任务：定期清理空闲连接
async def cleanup_idle_connections_task():
    """定期清理空闲连接的后台任务"""
    while True:
        try:
            await asyncio.sleep(30)  # 每 30 秒检查一次
            cleaned = await connection_manager.cleanup_idle_connections()
            if cleaned:
                logger.info(f"定期清理空闲连接: {len(cleaned)} 个连接")
        except Exception as e:
            logger.error(f"定期清理连接失败: {str(e)}")


# 启动后台任务
@app.on_event("startup")
async def startup_event():
    """应用启动事件"""
    # 启动定期清理任务
    asyncio.create_task(cleanup_idle_connections_task())
    logger.info("后台清理任务已启动")


# 导出应用
__all__ = ["app"]