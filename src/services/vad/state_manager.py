"""
VAD 状态管理器。

管理 VAD 状态转换、阈值检测和状态事件触发。
"""

import time
from typing import Optional, Dict, Any, List, Tuple
from enum import Enum
from dataclasses import dataclass
from collections import deque

import numpy as np
from src.models.vad_status import VADState, VADStatusEvent
from src.utils.logging import get_logger

logger = get_logger(__name__)


class VADStateTransition(str, Enum):
    """VAD 状态转换类型"""
    ACTIVE_TO_INACTIVE = "active_to_inactive"
    INACTIVE_TO_ACTIVE = "inactive_to_active"
    ACTIVE_TO_ENDPOINT = "active_to_endpoint"
    ENDPOINT_TO_INACTIVE = "endpoint_to_inactive"


@dataclass
class VADStateConfig:
    """VAD 状态配置"""
    # 阈值配置
    active_threshold: float = 0.5  # 激活阈值（概率）
    endpoint_threshold: float = 0.7  # 端点检测阈值（概率）
    confidence_threshold: float = 0.3  # 置信度阈值

    # 持续时间配置（毫秒）
    min_active_duration_ms: int = 250  # 最小激活持续时间
    min_inactive_duration_ms: int = 100  # 最小静音持续时间
    endpoint_hold_duration_ms: int = 300  # 端点保持时间

    # 状态转换配置
    max_silence_for_endpoint_ms: int = 800  # 触发端点的最大静音时间
    min_speech_for_endpoint_ms: int = 500  # 触发端点所需的最小语音时间

    # 历史记录配置
    history_window_ms: int = 2000  # 历史窗口大小
    confidence_window_size: int = 10  # 置信度窗口大小


class VADStateManager:
    """
    VAD 状态管理器。

    跟踪 VAD 状态转换，管理阈值，触发状态事件。
    """

    def __init__(
        self,
        connection_id: str,
        config: Optional[VADStateConfig] = None,
        trace_id: Optional[str] = None
    ):
        """
        初始化 VAD 状态管理器。

        Args:
            connection_id: WebSocket 连接 ID
            config: VAD 状态配置
            trace_id: 追踪 ID
        """
        self.connection_id = connection_id
        self.trace_id = trace_id
        self.config = config or VADStateConfig()

        # 当前状态
        self.current_state: VADState = VADState.INACTIVE
        self.current_confidence: float = 0.0

        # 时间跟踪
        self.state_start_time_ms: int = int(time.time() * 1000)
        self.last_state_change_time_ms: int = self.state_start_time_ms

        # 历史记录
        self.speech_probabilities: deque = deque(maxlen=self.config.confidence_window_size)
        self.state_history: List[VADStatusEvent] = []

        # 计数器
        self.speech_duration_ms: int = 0
        self.silence_duration_ms: int = 0
        self.audio_frame_index: int = 0

        # 端点检测状态
        self.endpoint_detected: bool = False
        self.endpoint_time_ms: Optional[int] = None

        logger.debug(
            f"VAD 状态管理器初始化，连接: {connection_id}, "
            f"初始状态: {self.current_state.value}"
        )

    def update(
        self,
        speech_probability: float,
        timestamp_ms: Optional[int] = None,
        audio_frame_index: Optional[int] = None
    ) -> Optional[VADStatusEvent]:
        """
        更新 VAD 状态。

        Args:
            speech_probability: 语音概率 (0.0-1.0)
            timestamp_ms: 时间戳（毫秒），如果为 None 则使用当前时间
            audio_frame_index: 音频帧索引

        Returns:
            如果状态发生变化，返回 VADStatusEvent；否则返回 None
        """
        if timestamp_ms is None:
            timestamp_ms = int(time.time() * 1000)

        if audio_frame_index is not None:
            self.audio_frame_index = audio_frame_index

        # 更新历史记录
        self.speech_probabilities.append(speech_probability)
        self.current_confidence = speech_probability

        # 计算平滑概率（使用移动平均）
        smoothed_prob = self._calculate_smoothed_probability()

        # 确定目标状态
        target_state = self._determine_target_state(smoothed_prob, timestamp_ms)

        # 检查状态转换
        if target_state != self.current_state:
            return self._handle_state_transition(target_state, smoothed_prob, timestamp_ms)

        # 更新持续时间计数器
        self._update_duration_counters(timestamp_ms)

        # 即使状态未变化，也可能需要发送端点事件
        if (self.current_state == VADState.ENDPOINT and
            not self.endpoint_detected):
            return self._create_endpoint_event(smoothed_prob, timestamp_ms)

        return None

    def _calculate_smoothed_probability(self) -> float:
        """计算平滑后的语音概率"""
        if not self.speech_probabilities:
            return 0.0

        # 使用移动平均
        return float(np.mean(self.speech_probabilities))

    def _determine_target_state(
        self,
        speech_probability: float,
        timestamp_ms: int
    ) -> VADState:
        """
        确定目标状态。

        基于语音概率、持续时间和当前状态确定目标状态。
        """
        current_state_duration = timestamp_ms - self.last_state_change_time_ms

        # 状态特定逻辑
        if self.current_state == VADState.ACTIVE:
            # 检查是否应该转换为 INACTIVE 或 ENDPOINT
            if speech_probability < self.config.active_threshold:
                # 检查是否满足端点条件
                if (self.speech_duration_ms >= self.config.min_speech_for_endpoint_ms and
                    current_state_duration >= self.config.max_silence_for_endpoint_ms):
                    return VADState.ENDPOINT
                else:
                    return VADState.INACTIVE

        elif self.current_state == VADState.INACTIVE:
            # 检查是否应该转换为 ACTIVE
            if (speech_probability >= self.config.active_threshold and
                current_state_duration >= self.config.min_inactive_duration_ms):
                return VADState.ACTIVE

        elif self.current_state == VADState.ENDPOINT:
            # 端点状态保持一段时间后转换回 INACTIVE
            if current_state_duration >= self.config.endpoint_hold_duration_ms:
                return VADState.INACTIVE

        # 保持当前状态
        return self.current_state

    def _handle_state_transition(
        self,
        target_state: VADState,
        confidence: float,
        timestamp_ms: int
    ) -> Optional[VADStatusEvent]:
        """
        处理状态转换。

        Args:
            target_state: 目标状态
            confidence: 置信度
            timestamp_ms: 时间戳

        Returns:
            状态事件
        """
        old_state = self.current_state

        # 更新状态
        self.current_state = target_state
        self.last_state_change_time_ms = timestamp_ms

        # 重置持续时间计数器
        if target_state == VADState.ACTIVE:
            self.silence_duration_ms = 0
        elif target_state == VADState.INACTIVE:
            self.speech_duration_ms = 0
            self.endpoint_detected = False
            self.endpoint_time_ms = None
        elif target_state == VADState.ENDPOINT:
            self.endpoint_detected = True
            self.endpoint_time_ms = timestamp_ms

        # 创建事件
        event = VADStatusEvent.create(
            connection_id=self.connection_id,
            state=target_state,
            confidence=confidence,
            trace_id=self.trace_id,
            audio_frame_index=self.audio_frame_index,
            speech_duration_ms=self.speech_duration_ms,
            silence_duration_ms=self.silence_duration_ms,
            metadata={
                "previous_state": old_state.value,
                "state_duration_ms": timestamp_ms - self.state_start_time_ms,
                "transition": f"{old_state.value}_to_{target_state.value}"
            }
        )

        # 保存到历史记录
        self.state_history.append(event)

        logger.debug(
            f"VAD 状态转换: {old_state.value} -> {target_state.value}, "
            f"连接: {self.connection_id}, 置信度: {confidence:.3f}"
        )

        return event

    def _create_endpoint_event(
        self,
        confidence: float,
        timestamp_ms: int
    ) -> VADStatusEvent:
        """创建端点事件"""
        event = VADStatusEvent.create(
            connection_id=self.connection_id,
            state=VADState.ENDPOINT,
            confidence=confidence,
            trace_id=self.trace_id,
            audio_frame_index=self.audio_frame_index,
            speech_duration_ms=self.speech_duration_ms,
            silence_duration_ms=self.silence_duration_ms,
            metadata={
                "endpoint_time_ms": timestamp_ms,
                "is_endpoint": True
            }
        )

        self.endpoint_detected = True
        self.state_history.append(event)

        logger.debug(f"端点事件创建，连接: {self.connection_id}")

        return event

    def _update_duration_counters(self, timestamp_ms: int) -> None:
        """更新持续时间计数器"""
        state_duration = timestamp_ms - self.last_state_change_time_ms

        if self.current_state == VADState.ACTIVE:
            self.speech_duration_ms += state_duration
        elif self.current_state in [VADState.INACTIVE, VADState.ENDPOINT]:
            self.silence_duration_ms += state_duration

    def get_current_status(self) -> Dict[str, Any]:
        """获取当前状态信息"""
        return {
            "state": self.current_state.value,
            "confidence": self.current_confidence,
            "speech_duration_ms": self.speech_duration_ms,
            "silence_duration_ms": self.silence_duration_ms,
            "audio_frame_index": self.audio_frame_index,
            "endpoint_detected": self.endpoint_detected,
            "state_duration_ms": int(time.time() * 1000) - self.last_state_change_time_ms
        }

    def get_recent_events(self, count: int = 10) -> List[VADStatusEvent]:
        """获取最近的状态事件"""
        return self.state_history[-count:] if self.state_history else []

    def reset(self) -> None:
        """重置状态管理器"""
        self.current_state = VADState.INACTIVE
        self.current_confidence = 0.0
        self.state_start_time_ms = int(time.time() * 1000)
        self.last_state_change_time_ms = self.state_start_time_ms
        self.speech_probabilities.clear()
        self.state_history.clear()
        self.speech_duration_ms = 0
        self.silence_duration_ms = 0
        self.audio_frame_index = 0
        self.endpoint_detected = False
        self.endpoint_time_ms = None

        logger.debug(f"VAD 状态管理器重置，连接: {self.connection_id}")


# 导出类
__all__ = [
    "VADStateManager",
    "VADStateConfig",
    "VADStateTransition"
]