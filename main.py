"""
ASR Streaming Server 主入口。

启动基于 WebSocket 的实时语音识别服务。
支持全局 VAD 进程池管理。
"""

import uvicorn
import signal
import sys

from src.api import app
from src.config import settings, constants
from src.utils.logging import get_logger

logger = get_logger(__name__)


def signal_handler(signum, frame):
    """信号处理函数"""
    logger.info(f"收到信号 {signum}，正在关闭服务器...")
    sys.exit(0)


def main():
    """
    启动 ASR Streaming Server。
    """
    # 注册信号处理器
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # 显示启动信息
    logger.info(f"启动 {constants.APP_NAME} v{constants.APP_VERSION}")
    logger.info(f"WebSocket 服务器: {settings.ws_host}:{settings.ws_port}")
    logger.info(f"最大连接数: {settings.max_connections}")
    logger.info(f"VAD 进程池工作进程数: {settings.vad_process_pool_workers}")
    logger.info(f"日志级别: {settings.log_level}")
    logger.info(f"文档: http://{settings.ws_host}:{settings.ws_port}/docs")

    # 启动 Uvicorn 服务器
    uvicorn.run(
        app,
        host=settings.ws_host,
        port=settings.ws_port,
        log_level=settings.log_level.lower(),
        access_log=True
    )


if __name__ == "__main__":
    main()