"""
WebSocket 请求和响应消息模型。

包含握手、音频帧、错误和心跳消息的数据模型。
根据 WebSocket API 合约 (specs/001-websocket-asr/contracts/websocket-api.md) 定义。
"""

from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field, validator

from . import MessageType


# ==================== 请求数据模型 ====================

class RequestHeader(BaseModel):
    """
    请求头信息模型。

    对应 API 合约中的 header 字段。

    属性:
        traceId: 日志跟踪id（必需）
        appId: 应用系统Id（可选）
        bizId: 业务Id（必需）
        status: 识别状态标识：0开始识别，1识别中，2识别结束（必需，默认0）
        resIdList: 多用户资源ID列表（可选）
    """

    traceId: str = Field(
        ...,
        description="日志跟踪id（必需）"
    )
    appId: Optional[str] = Field(
        None,
        description="应用系统Id（可选）"
    )
    bizId: str = Field(
        ...,
        description="业务Id（必需）"
    )
    status: int = Field(
        0,
        description="识别状态标识：0开始识别，1识别中，2识别结束（必需，默认0）"
    )
    resIdList: Optional[List[str]] = Field(
        None,
        description="多用户资源ID列表（可选）"
    )

    @validator('status')
    def validate_status(cls, v):
        """验证状态字段：0开始识别，1识别中，2识别结束"""
        if v not in [0, 1, 2]:
            raise ValueError('status 必须是 0, 1 或 2')
        return v


class RequestParameter(BaseModel):
    """
    请求参数模型。

    对应 API 合约中的 parameter 字段。

    属性:
        engine: 引擎透传参数（可选）
    """

    engine: Optional[Dict[str, str]] = Field(
        None,
        description="引擎透传参数（可选）"
    )


class AudioPayload(BaseModel):
    """
    音频数据负载模型。

    对应 API 合约中的 payload.audio 字段。

    属性:
        audio: base64编码的音频数据（必需）
    """

    audio: str = Field(
        ...,
        description="base64编码的音频数据（必需）"
    )


class TextPayload(BaseModel):
    """
    文本热词负载模型。

    对应 API 合约中的 payload.text 字段。

    属性:
        text: 用于上传文本类型热词（可选）
    """

    text: Optional[str] = Field(
        None,
        description="用于上传文本类型热词（可选）"
    )


class SwkPayload(BaseModel):
    """
    声纹库负载模型。

    对应 API 合约中的 payload.swk 字段。

    属性:
        swk: 声纹库，key为声纹id，value为base64编码的声纹内容（可选）
    """

    swk: Optional[Dict[str, str]] = Field(
        None,
        description="声纹库，key为声纹id，value为base64编码的声纹内容（可选）"
    )


class RequestPayload(BaseModel):
    """
    请求负载数据模型。

    对应 API 合约中的 payload 字段。

    属性:
        audio: 音频数据（必需）
        text: 文本热词（可选）
        swk: 声纹库数据（可选）
    """

    audio: AudioPayload = Field(
        ...,
        description="音频数据（必需）"
    )
    text: Optional[TextPayload] = Field(
        None,
        description="文本热词（可选）"
    )
    swk: Optional[SwkPayload] = Field(
        None,
        description="声纹库数据（可选）"
    )


class WebSocketRequest(BaseModel):
    """
    完整的 WebSocket 请求消息模型。

    对应 API 合约中的完整请求格式。

    属性:
        header: 请求头信息（必需）
        parameter: 请求参数（必需）
        payload: 请求负载数据（必需）
    """

    header: RequestHeader = Field(
        ...,
        description="请求头信息（必需）"
    )
    parameter: RequestParameter = Field(
        ...,
        description="请求参数（必需）"
    )
    payload: RequestPayload = Field(
        ...,
        description="请求负载数据（必需）"
    )


class SimplifiedAudioRequest(BaseModel):
    """
    简化的音频请求消息模型。

    对应 API 合约中的简化格式，用于后续音频帧。

    属性:
        audio: base64编码的音频数据（必需）
    """

    audio: str = Field(
        ...,
        description="base64编码的音频数据（必需）"
    )


# ==================== 响应数据模型 ====================

class ResponseHeader(BaseModel):
    """
    响应头信息模型。

    对应 API 合约中的响应 header 字段。

    属性:
        code: 错误码，0标识成功（必需）
        message: 描述信息（必需）
        sid: 每次会话的唯一标识（必需）
        traceId: 日志跟踪id（必需）
        status: 识别结果是否结束标识：0开始识别，1识别中，2识别结束（必需）
    """

    code: int = Field(
        ...,
        description="错误码，0标识成功（必需）"
    )
    message: str = Field(
        ...,
        description="描述信息（必需）"
    )
    sid: str = Field(
        ...,
        description="每次会话的唯一标识（必需）"
    )
    traceId: str = Field(
        ...,
        description="日志跟踪id（必需）"
    )
    status: int = Field(
        ...,
        description="识别结果是否结束标识：0开始识别，1识别中，2识别结束（必需）"
    )


class WebSocketResponse(BaseModel):
    """
    完整的 WebSocket 响应消息模型。

    对应 API 合约中的响应格式。

    属性:
        header: 响应头信息（必需）
        payload: 响应负载数据（必需）
    """

    header: ResponseHeader = Field(
        ...,
        description="响应头信息（必需）"
    )
    payload: Dict[str, Any] = Field(
        ...,
        description="响应负载数据（必需）"
    )


# ==================== 向后兼容的旧模型 ====================

class HandshakeRequest(BaseModel):
    """
    握手请求消息模型（向后兼容）。

    客户端在连接建立后必须发送的第一条消息。
    根据 WebSocket API 合约定义。

    属性:
        type: 消息类型，必须为 "handshake"
        traceId: 请求追踪标识符（必需）
        appId: 应用标识符（必需）
        bizId: 业务标识符（必需）
        resIdList: 资源标识符列表（可选）
        diarizationMode: 说话人分离模式，默认为 "off"（可选）
        voiceprintLibrary: 声纹库，用于说话人识别（可选）
    """

    type: MessageType = Field(
        MessageType.HANDSHAKE,
        description="消息类型，必须为 'handshake'"
    )
    traceId: str = Field(
        ...,
        description="请求追踪标识符（必需）"
    )
    appId: str = Field(
        ...,
        description="应用标识符（必需）"
    )
    bizId: str = Field(
        ...,
        description="业务标识符（必需）"
    )
    resIdList: Optional[List[str]] = Field(
        None,
        description="资源标识符列表（可选）"
    )
    diarizationMode: str = Field(
        "off",
        description="说话人分离模式，默认为 'off'（可选）"
    )
    voiceprintLibrary: Optional[List[Dict[str, Any]]] = Field(
        None,
        description="声纹库，用于说话人识别（可选）"
    )


class AudioMessage(BaseModel):
    """
    音频帧消息模型（向后兼容）。

    客户端在握手成功后连续发送的音频数据消息。

    属性:
        type: 消息类型，必须为 "audio"
        data: Base64 编码的音频数据
        timestamp: 客户端时间戳，毫秒（可选）
        sequence: 用于排序的帧序列号（可选）
    """

    type: MessageType = Field(
        MessageType.AUDIO,
        description="消息类型，必须为 'audio'"
    )
    data: str = Field(
        ...,
        description="Base64 编码的 PCM 音频，16kHz，单声道，16位有符号。解码后大小≤16KB"
    )
    timestamp: Optional[int] = Field(
        None,
        description="客户端时间戳，毫秒（可选）"
    )
    sequence: Optional[int] = Field(
        None,
        description="每个连接单调递增的序列号（可选）"
    )


class ErrorMessage(BaseModel):
    """
    错误消息模型。

    服务器在遇到错误时发送的消息。

    属性:
        type: 消息类型，必须为 "error"
        code: 错误代码
        message: 错误描述
        traceId: 请求追踪标识符
    """

    type: MessageType = Field(
        MessageType.ERROR,
        description="消息类型，必须为 'error'"
    )
    code: str = Field(
        ...,
        description="错误代码"
    )
    message: str = Field(
        ...,
        description="错误描述"
    )
    traceId: str = Field(
        ...,
        description="请求追踪标识符"
    )


class HeartbeatMessage(BaseModel):
    """
    心跳消息模型。

    服务器发送的定期心跳以保持连接活跃。

    属性:
        type: 消息类型，必须为 "heartbeat"
        timestamp: 服务器时间戳，毫秒
    """

    type: MessageType = Field(
        MessageType.HEARTBEAT,
        description="消息类型，必须为 'heartbeat'"
    )
    timestamp: int = Field(
        ...,
        description="服务器时间戳，毫秒"
    )


class ReadyMessage(BaseModel):
    """
    就绪消息模型。

    服务器在成功握手后发送的确认消息。

    属性:
        type: 消息类型，必须为 "ready"
        traceId: 请求追踪标识符
    """

    type: MessageType = Field(
        MessageType.READY,
        description="消息类型，必须为 'ready'"
    )
    traceId: str = Field(
        ...,
        description="请求追踪标识符"
    )


# 导出类
__all__ = [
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