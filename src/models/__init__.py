"""
数据模型包。

包含所有 WebSocket 消息和数据传输模型。
"""

from enum import Enum


class MessageType(str, Enum):
    """
    WebSocket 消息类型枚举。

    根据 WebSocket API 合约定义所有支持的消息类型。
    """

    # 客户端发送的消息类型
    HANDSHAKE = "handshake"
    AUDIO = "audio"

    # 服务器发送的消息类型
    READY = "ready"
    PARTIAL = "partial"
    SENTENCE = "sentence"
    FINAL = "final"
    ERROR = "error"
    HEARTBEAT = "heartbeat"
    VAD_STATUS = "vad_status"


# 导入所有模型以便从包级别访问
from .audio import AudioFrame, VADSegment
from .transcription import RecognitionResult, RecognitionType
from .request import (
    # 新模型
    RequestHeader,
    RequestParameter,
    AudioPayload,
    TextPayload,
    SwkPayload,
    RequestPayload,
    WebSocketRequest,
    SimplifiedAudioRequest,
    ResponseHeader,
    WebSocketResponse,
    # 向后兼容的旧模型
    HandshakeRequest,
    AudioMessage,
    ErrorMessage,
    HeartbeatMessage,
    ReadyMessage,
)
from .vad_status import VADState, VADStatusEvent, VADStatusMessage, VADStatusHistory

__all__ = [
    "MessageType",
    "AudioFrame",
    "VADSegment",
    "RecognitionResult",
    "RecognitionType",
    # VAD状态模型
    "VADState",
    "VADStatusEvent",
    "VADStatusMessage",
    "VADStatusHistory",
    # 新模型
    "RequestHeader",
    "RequestParameter",
    "AudioPayload",
    "TextPayload",
    "SwkPayload",
    "RequestPayload",
    "WebSocketRequest",
    "SimplifiedAudioRequest",
    "ResponseHeader",
    "WebSocketResponse",
    # 向后兼容的旧模型
    "HandshakeRequest",
    "AudioMessage",
    "ErrorMessage",
    "HeartbeatMessage",
    "ReadyMessage",
]