"""
VAD（语音活动检测）状态数据模型。

定义VAD状态枚举、状态事件和状态消息模型。
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
import time

from . import MessageType


class VADState(str, Enum):
    """VAD状态枚举"""
    ACTIVE = "active"  # 检测到有效语音
    INACTIVE = "inactive"  # 持续静音
    ENDPOINT = "endpoint"  # 端点即将到达


class VADStatusEvent(BaseModel):
    """VAD状态事件"""
    model_config = ConfigDict(frozen=True)

    # 事件标识
    event_id: str = Field(..., description="事件唯一标识")
    connection_id: str = Field(..., description="WebSocket连接ID")
    trace_id: Optional[str] = Field(None, description="追踪ID")

    # 状态信息
    state: VADState = Field(..., description="VAD状态")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度分数")
    timestamp_ms: int = Field(..., description="事件时间戳（毫秒）")

    # 上下文信息
    audio_frame_index: Optional[int] = Field(None, description="音频帧索引")
    speech_duration_ms: Optional[int] = Field(None, description="当前语音持续时间（毫秒）")
    silence_duration_ms: Optional[int] = Field(None, description="当前静音持续时间（毫秒）")

    # 元数据
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")

    @classmethod
    def create(
        cls,
        connection_id: str,
        state: VADState,
        confidence: float,
        trace_id: Optional[str] = None,
        audio_frame_index: Optional[int] = None,
        speech_duration_ms: Optional[int] = None,
        silence_duration_ms: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> "VADStatusEvent":
        """创建VAD状态事件"""
        return cls(
            event_id=f"vad_event_{int(time.time() * 1000)}_{id(cls)}",
            connection_id=connection_id,
            trace_id=trace_id,
            state=state,
            confidence=confidence,
            timestamp_ms=int(time.time() * 1000),
            audio_frame_index=audio_frame_index,
            speech_duration_ms=speech_duration_ms,
            silence_duration_ms=silence_duration_ms,
            metadata=metadata or {}
        )


class VADStatusMessage(BaseModel):
    """VAD状态消息（用于WebSocket响应）"""
    model_config = ConfigDict(extra="forbid")

    # 消息头（与现有消息模型保持一致）
    type: MessageType = Field(MessageType.VAD_STATUS, description="消息类型，必须为 'vad_status'")
    timestamp_ms: int = Field(..., description="消息时间戳（毫秒）")

    # 状态信息
    state: VADState = Field(..., description="VAD状态")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度分数")

    # 上下文信息
    speech_duration_ms: Optional[int] = Field(None, description="当前语音持续时间（毫秒）")
    silence_duration_ms: Optional[int] = Field(None, description="当前静音持续时间（毫秒）")
    is_eou: bool = Field(default=False, description="是否端点即将到达")

    # 元数据
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")

    @classmethod
    def from_event(cls, event: VADStatusEvent) -> "VADStatusMessage":
        """从VAD状态事件创建消息"""
        return cls(
            timestamp_ms=event.timestamp_ms,
            state=event.state,
            confidence=event.confidence,
            speech_duration_ms=event.speech_duration_ms,
            silence_duration_ms=event.silence_duration_ms,
            is_eou=(event.state == VADState.ENDPOINT),
            metadata=event.metadata
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "type": self.type.value,
            "timestamp": self.timestamp_ms,
            "state": self.state.value,
            "confidence": self.confidence,
            "speech_duration_ms": self.speech_duration_ms,
            "silence_duration_ms": self.silence_duration_ms,
            "is_eou": self.is_eou,
            "metadata": self.metadata
        }


class VADStatusHistory(BaseModel):
    """VAD状态历史记录"""
    connection_id: str = Field(..., description="连接ID")
    max_history_size: int = Field(default=100, ge=1, le=1000, description="最大历史记录大小")

    events: List[VADStatusEvent] = Field(default_factory=list, description="事件列表")

    def add_event(self, event: VADStatusEvent) -> None:
        """添加事件到历史记录"""
        self.events.append(event)
        # 保持历史记录大小不超过最大值
        if len(self.events) > self.max_history_size:
            self.events = self.events[-self.max_history_size:]

    def get_recent_events(self, count: int = 10) -> List[VADStatusEvent]:
        """获取最近的事件"""
        return self.events[-count:] if self.events else []

    def get_state_transitions(self) -> List[Dict[str, Any]]:
        """获取状态转换历史"""
        transitions = []
        for i in range(1, len(self.events)):
            prev_event = self.events[i-1]
            curr_event = self.events[i]
            if prev_event.state != curr_event.state:
                transitions.append({
                    "from_state": prev_event.state.value,
                    "to_state": curr_event.state.value,
                    "timestamp_ms": curr_event.timestamp_ms,
                    "transition_duration_ms": curr_event.timestamp_ms - prev_event.timestamp_ms
                })
        return transitions


# 导出
__all__ = [
    "VADState",
    "VADStatusEvent",
    "VADStatusMessage",
    "VADStatusHistory"
]