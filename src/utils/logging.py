"""
结构化日志系统。

提供JSON格式的结构化日志记录，支持trace_id跟踪和隐私保护。
"""

import json
import logging
import sys
import time
from datetime import datetime
from typing import Any, Dict, Optional, Union
from uuid import uuid4

from src.config import settings


class PrivacyFilter(logging.Filter):
    """
    隐私保护过滤器。

    过滤掉敏感字段（音频数据、转录文本等）不被记录。
    """

    def __init__(self):
        super().__init__()
        self.sensitive_fields = [
            "data",           # 音频数据
            "text",           # 转录文本
            "voiceprint",     # 声纹数据
            "audio_data",     # 原始音频数据
            "audio_segment",  # 音频片段
            "audio_frame",    # 音频帧
        ]

    def filter(self, record: logging.LogRecord) -> bool:
        """过滤日志记录，移除敏感信息"""
        if hasattr(record, "extra"):
            for field in self.sensitive_fields:
                if field in record.extra:
                    record.extra[field] = "[FILTERED]"
        return True


class JSONFormatter(logging.Formatter):
    """
    JSON 日志格式化器。

    将日志记录转换为结构化 JSON 格式。
    """

    def __init__(self):
        super().__init__()
        self.default_fields = [
            "timestamp",
            "level",
            "logger",
            "message",
            "trace_id",
            "module",
            "function",
            "line",
        ]

    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录为 JSON 字符串"""
        log_entry: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # 添加 trace_id（如果存在）
        if hasattr(record, "trace_id"):
            log_entry["trace_id"] = record.trace_id

        # 添加额外字段
        if hasattr(record, "extra"):
            for key, value in record.extra.items():
                if key not in log_entry:
                    log_entry[key] = value

        # 添加异常信息
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_entry, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    """
    文本日志格式化器。

    用于开发环境的可读文本格式。
    """

    def __init__(self):
        fmt = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        super().__init__(fmt=fmt, datefmt="%Y-%m-%d %H:%M:%S")

    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录为文本字符串"""
        # 添加 trace_id（如果存在）
        if hasattr(record, "trace_id"):
            record.msg = f"[trace_id={record.trace_id}] {record.msg}"
        return super().format(record)


def setup_logging(
    level: Optional[str] = None,
    format: Optional[str] = None,
    log_file: Optional[str] = None
) -> None:
    """
    设置日志系统。

    Args:
        level: 日志级别（DEBUG, INFO, WARNING, ERROR, CRITICAL）
        format: 日志格式（"json" 或 "text"）
        log_file: 日志文件路径（None 表示输出到 stdout）
    """
    # 使用配置默认值
    if level is None:
        level = settings.log_level
    if format is None:
        format = settings.log_format
    if log_file is None:
        log_file = settings.log_file

    # 配置根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper()))

    # 移除现有处理器
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # 创建处理器
    if log_file:
        handler = logging.FileHandler(log_file, encoding="utf-8")
    else:
        handler = logging.StreamHandler(sys.stdout)

    # 设置格式化器
    if format.lower() == "json":
        formatter = JSONFormatter()
    else:
        formatter = TextFormatter()

    handler.setFormatter(formatter)

    # 添加隐私保护过滤器
    privacy_filter = PrivacyFilter()
    handler.addFilter(privacy_filter)

    # 添加处理器
    root_logger.addHandler(handler)

    # 配置第三方日志记录器
    logging.getLogger("uvicorn").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("asyncio").setLevel(logging.WARNING)


class LoggerAdapter(logging.LoggerAdapter):
    """
    日志适配器，支持 trace_id 和额外字段。
    """

    def __init__(self, logger: logging.Logger, trace_id: Optional[str] = None):
        super().__init__(logger, {})
        self.trace_id = trace_id or str(uuid4())

    def process(self, msg: str, kwargs: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
        """处理日志消息，添加 trace_id 和额外字段"""
        extra = kwargs.get("extra", {})
        extra["trace_id"] = self.trace_id
        kwargs["extra"] = extra
        return msg, kwargs

    def bind(self, **kwargs: Any) -> "LoggerAdapter":
        """绑定额外字段到日志适配器"""
        new_adapter = LoggerAdapter(self.logger, self.trace_id)
        new_adapter.extra.update(kwargs)
        return new_adapter


def get_logger(
    name: Optional[str] = None,
    trace_id: Optional[str] = None
) -> LoggerAdapter:
    """
    获取日志记录器适配器。

    Args:
        name: 日志记录器名称
        trace_id: 跟踪ID，用于请求关联

    Returns:
        配置好的日志记录器适配器
    """
    logger_name = name or __name__
    logger = logging.getLogger(logger_name)
    return LoggerAdapter(logger, trace_id)


# 默认日志记录器
logger = get_logger(__name__)


def log_performance(start_time: float, operation: str, trace_id: str, **extra: Any) -> None:
    """
    记录性能指标。

    Args:
        start_time: 开始时间（time.time() 返回值）
        operation: 操作名称
        trace_id: 跟踪ID
        **extra: 额外字段
    """
    duration_ms = (time.time() - start_time) * 1000
    perf_logger = get_logger("performance", trace_id)
    perf_logger.info(
        f"Performance: {operation} took {duration_ms:.2f}ms",
        extra={"operation": operation, "duration_ms": duration_ms, **extra}
    )


# 初始化日志系统
setup_logging()