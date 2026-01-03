"""
音频数据模型。

包含用于 WebSocket 通信的音频帧模型和 VAD 检测结果模型。
"""

from typing import Optional
from pydantic import BaseModel, Field


class AudioFrame(BaseModel):
    """
    通过 WebSocket 发送的音频数据块。

    属性:
        data: Base64 编码的音频数据，最大大小 16KB（解码后）
        timestamp: 客户端时间戳，毫秒（可选）
        sequence: 用于排序的帧序列号（可选）
    """

    data: str = Field(
        ...,
        description="Base64 编码的音频数据，最大大小 16KB（解码后）"
    )
    timestamp: Optional[int] = Field(
        None,
        description="客户端时间戳，毫秒（可选）"
    )
    sequence: Optional[int] = Field(
        None,
        description="用于排序的帧序列号（可选）"
    )


class VADSegment(BaseModel):
    """
    来自语音活动检测的检测到的语音片段。

    属性:
        start: 开始时间戳，毫秒
        end: 结束时间戳，毫秒
        is_eou: 此片段是否标记话语端点
        audio_data: 原始 PCM 音频数据（16kHz，单声道）
    """

    start: int = Field(
        ...,
        description="开始时间戳，毫秒"
    )
    end: int = Field(
        ...,
        description="结束时间戳，毫秒"
    )
    is_eou: bool = Field(
        ...,
        description="此片段是否标记话语端点"
    )
    audio_data: bytes = Field(
        ...,
        description="原始 PCM 音频数据（16kHz，单声道）"
    )