"""
健康检查端点模块。

提供 /health 和 /ready 端点。
"""

import time
from typing import Dict, Any

from fastapi import APIRouter, Response, status
from fastapi.responses import JSONResponse

from src.config import constants
from src.utils.logging import get_logger

# 创建路由器
router = APIRouter(tags=["health"])

# 获取日志记录器
logger = get_logger(__name__)

# 全局状态
_service_start_time = time.time()
_model_loaded = False  # 模型加载状态


class HealthStatus:
    """健康状态类"""

    @staticmethod
    def health() -> Dict[str, Any]:
        """
        健康检查。

        检查服务是否运行。
        """
        uptime = time.time() - _service_start_time
        return {
            "status": "healthy",
            "timestamp": time.time(),
            "uptime_seconds": uptime,
            "service": constants.APP_NAME,
            "version": constants.APP_VERSION,
        }

    @staticmethod
    def ready() -> Dict[str, Any]:
        """
        就绪检查。

        检查服务是否准备好处理请求（模型是否加载）。
        """
        uptime = time.time() - _service_start_time
        status = "ready" if _model_loaded else "starting"

        response = {
            "status": status,
            "timestamp": time.time(),
            "uptime_seconds": uptime,
            "service": constants.APP_NAME,
            "version": constants.APP_VERSION,
            "model_loaded": _model_loaded,
        }

        if not _model_loaded:
            response["message"] = "模型正在加载中..."

        return response

    @staticmethod
    def set_model_loaded(loaded: bool = True) -> None:
        """
        设置模型加载状态。

        Args:
            loaded: 模型是否已加载
        """
        global _model_loaded
        _model_loaded = loaded
        logger.info(f"模型加载状态更新: {loaded}")


@router.get("/health", summary="健康检查", response_description="服务健康状态")
async def health_check() -> JSONResponse:
    """
    健康检查端点。

    返回服务健康状态。
    如果服务正在运行，返回200状态码。
    """
    health_data = HealthStatus.health()
    logger.debug("健康检查", extra=health_data)
    return JSONResponse(content=health_data)


@router.get("/ready", summary="就绪检查", response_description="服务就绪状态")
async def ready_check(response: Response) -> JSONResponse:
    """
    就绪检查端点。

    返回服务就绪状态。
    如果服务已准备好处理请求，返回200状态码。
    如果服务未就绪，返回503状态码。
    """
    ready_data = HealthStatus.ready()

    if ready_data["status"] == "ready":
        logger.debug("就绪检查通过", extra=ready_data)
        return JSONResponse(content=ready_data)
    else:
        logger.warning("就绪检查未通过", extra=ready_data)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return JSONResponse(content=ready_data, status_code=status.HTTP_503_SERVICE_UNAVAILABLE)


@router.get("/info", summary="服务信息", response_description="服务详细信息")
async def info() -> JSONResponse:
    """
    服务信息端点。

    返回服务详细信息，包括配置、状态等。
    """
    from src.config import settings

    info_data = {
        "service": constants.APP_NAME,
        "version": constants.APP_VERSION,
        "status": "running",
        "timestamp": time.time(),
        "uptime_seconds": time.time() - _service_start_time,
        "config": {
            "ws_host": settings.ws_host,
            "ws_port": settings.ws_port,
            "vad_workers": settings.vad_workers,
            "online_asr_workers": settings.online_asr_workers,
            "offline_asr_workers": settings.offline_asr_workers,
            "max_connections": settings.max_connections,
            "log_level": settings.log_level,
            "log_format": settings.log_format,
            "enable_metrics": settings.enable_metrics,
        },
        "models": {
            "vad_loaded": _model_loaded,
            "online_asr_loaded": _model_loaded,
            "offline_asr_loaded": _model_loaded,
        }
    }

    logger.debug("服务信息查询", extra={"action": "info"})
    return JSONResponse(content=info_data)


# 导出路由器和状态类
__all__ = ["router", "HealthStatus"]