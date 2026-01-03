"""
转录结果模型。

包含带有元数据的转录文本，作为 WebSocket 消息返回。
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class RecognitionType(str, Enum):
    """
    转录结果类型枚举。

    - partial: 中间结果
    - sentence: 来自在线 ASR 的话语端点结果
    - final: 来自离线 ASR 的校正结果
    """

    PARTIAL = "partial"
    SENTENCE = "sentence"
    FINAL = "final"


class RecognitionResult(BaseModel):
    """
    带有元数据的转录文本，作为 WebSocket 消息返回。

    属性:
        text: 转录文本
        type: 结果类型（partial/sentence/final）
        bg: 相对于音频开始的开始时间，毫秒（对词/句子必需）
        ed: 相对于音频开始的结束时间，毫秒（对词/句子必需）
        confidence: 置信度分数，介于 0.0 和 1.0 之间（可选）
        speaker_id: 说话人标识符（如果启用说话人分离）（可选）
        trace_id: 请求追踪 ID 用于关联（必需）
        segment_id: 音频片段的唯一标识符（必需）
    """

    text: str = Field(
        ...,
        description="转录文本"
    )
    type: RecognitionType = Field(
        ...,
        description="结果类型（partial/sentence/final）"
    )
    bg: int = Field(
        ...,
        description="相对于音频开始的开始时间，毫秒（对词/句子必需）"
    )
    ed: int = Field(
        ...,
        description="相对于音频开始的结束时间，毫秒（对词/句子必需）"
    )
    confidence: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="置信度分数，介于 0.0 和 1.0 之间（可选）"
    )
    speaker_id: Optional[str] = Field(
        None,
        description="说话人标识符（如果启用说话人分离）（可选）"
    )
    trace_id: str = Field(
        ...,
        description="请求追踪 ID 用于关联（必需）"
    )
    segment_id: str = Field(
        ...,
        description="音频片段的唯一标识符（必需）"
    )