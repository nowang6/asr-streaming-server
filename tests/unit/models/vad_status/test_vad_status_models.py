"""
VAD 状态数据模型单元测试。
"""

import pytest
import time
from datetime import datetime

from src.models.vad_status import (
    VADState,
    VADStatusEvent,
    VADStatusMessage,
    VADStatusHistory,
    MessageType
)


class TestVADState:
    """VAD 状态枚举测试"""

    def test_vad_state_values(self):
        """测试 VAD 状态枚举值"""
        assert VADState.ACTIVE == "active"
        assert VADState.INACTIVE == "inactive"
        assert VADState.ENDPOINT == "endpoint"

    def test_vad_state_members(self):
        """测试 VAD 状态枚举成员"""
        assert "active" in VADState.__members__.values()
        assert "inactive" in VADState.__members__.values()
        assert "endpoint" in VADState.__members__.values()


class TestVADStatusEvent:
    """VAD 状态事件测试"""

    def test_create_vad_status_event(self):
        """测试创建 VAD 状态事件"""
        event = VADStatusEvent.create(
            connection_id="test_connection_123",
            state=VADState.ACTIVE,
            confidence=0.85
        )

        assert event.connection_id == "test_connection_123"
        assert event.state == VADState.ACTIVE
        assert event.confidence == 0.85
        assert 0.0 <= event.confidence <= 1.0
        assert event.timestamp_ms > 0
        assert event.event_id.startswith("vad_event_")

    def test_vad_status_event_validation(self):
        """测试 VAD 状态事件验证"""
        # 测试有效置信度
        event = VADStatusEvent.create(
            connection_id="test_connection",
            state=VADState.ACTIVE,
            confidence=0.5
        )
        assert event.confidence == 0.5

        # 测试边界值
        event_low = VADStatusEvent.create(
            connection_id="test_connection",
            state=VADState.INACTIVE,
            confidence=0.0
        )
        assert event_low.confidence == 0.0

        event_high = VADStatusEvent.create(
            connection_id="test_connection",
            state=VADState.ENDPOINT,
            confidence=1.0
        )
        assert event_high.confidence == 1.0

    def test_vad_status_event_optional_fields(self):
        """测试 VAD 状态事件可选字段"""
        event = VADStatusEvent.create(
            connection_id="test_connection",
            state=VADState.ACTIVE,
            confidence=0.75,
            trace_id="test_trace_123",
            audio_frame_index=10,
            speech_duration_ms=1500,
            silence_duration_ms=200,
            metadata={"key": "value"}
        )

        assert event.trace_id == "test_trace_123"
        assert event.audio_frame_index == 10
        assert event.speech_duration_ms == 1500
        assert event.silence_duration_ms == 200
        assert event.metadata == {"key": "value"}

    def test_vad_status_event_frozen(self):
        """测试 VAD 状态事件不可变性"""
        event = VADStatusEvent.create(
            connection_id="test_connection",
            state=VADState.ACTIVE,
            confidence=0.5
        )

        # 尝试修改字段应该失败
        with pytest.raises(Exception):
            event.connection_id = "new_connection"


class TestVADStatusMessage:
    """VAD 状态消息测试"""

    def test_create_vad_status_message(self):
        """测试创建 VAD 状态消息"""
        message = VADStatusMessage(
            timestamp_ms=1234567890,
            state=VADState.ACTIVE,
            confidence=0.8
        )

        assert message.timestamp_ms == 1234567890
        assert message.state == VADState.ACTIVE
        assert message.confidence == 0.8
        assert message.type == MessageType.VAD_STATUS

    def test_from_event(self):
        """测试从事件创建消息"""
        event = VADStatusEvent.create(
            connection_id="test_connection",
            state=VADState.ENDPOINT,
            confidence=0.9,
            speech_duration_ms=2000,
            silence_duration_ms=300,
            metadata={"test": "data"}
        )

        message = VADStatusMessage.from_event(event)

        assert message.timestamp_ms == event.timestamp_ms
        assert message.state == event.state
        assert message.confidence == event.confidence
        assert message.speech_duration_ms == event.speech_duration_ms
        assert message.silence_duration_ms == event.silence_duration_ms
        assert message.is_eou == True  # ENDPOINT 状态应该设置 is_eou=True
        assert message.metadata == event.metadata

    def test_to_dict(self):
        """测试转换为字典"""
        message = VADStatusMessage(
            timestamp_ms=1234567890,
            state=VADState.INACTIVE,
            confidence=0.3,
            speech_duration_ms=0,
            silence_duration_ms=500,
            is_eou=False,
            metadata={"source": "test"}
        )

        result = message.to_dict()

        assert result["type"] == MessageType.VAD_STATUS.value
        assert result["timestamp"] == 1234567890
        assert result["state"] == "inactive"
        assert result["confidence"] == 0.3
        assert result["speech_duration_ms"] == 0
        assert result["silence_duration_ms"] == 500
        assert result["is_eou"] == False
        assert result["metadata"] == {"source": "test"}

    def test_endpoint_detection(self):
        """测试端点检测"""
        # 端点状态应该设置 is_eou=True
        endpoint_message = VADStatusMessage(
            timestamp_ms=1234567890,
            state=VADState.ENDPOINT,
            confidence=0.95
        )
        assert endpoint_message.is_eou == True

        # 非端点状态应该设置 is_eou=False
        active_message = VADStatusMessage(
            timestamp_ms=1234567890,
            state=VADState.ACTIVE,
            confidence=0.8
        )
        assert active_message.is_eou == False


class TestVADStatusHistory:
    """VAD 状态历史记录测试"""

    def test_create_vad_status_history(self):
        """测试创建 VAD 状态历史记录"""
        history = VADStatusHistory(
            connection_id="test_connection",
            max_history_size=50
        )

        assert history.connection_id == "test_connection"
        assert history.max_history_size == 50
        assert len(history.events) == 0

    def test_add_event(self):
        """测试添加事件"""
        history = VADStatusHistory(
            connection_id="test_connection",
            max_history_size=10
        )

        # 添加事件
        for i in range(5):
            event = VADStatusEvent.create(
                connection_id="test_connection",
                state=VADState.ACTIVE if i % 2 == 0 else VADState.INACTIVE,
                confidence=0.5 + i * 0.1
            )
            history.add_event(event)

        assert len(history.events) == 5

    def test_max_history_size(self):
        """测试最大历史记录大小"""
        history = VADStatusHistory(
            connection_id="test_connection",
            max_history_size=3
        )

        # 添加超过限制的事件
        for i in range(5):
            event = VADStatusEvent.create(
                connection_id="test_connection",
                state=VADState.ACTIVE,
                confidence=0.5
            )
            history.add_event(event)

        # 应该只保留最后3个事件
        assert len(history.events) == 3

    def test_get_recent_events(self):
        """测试获取最近事件"""
        history = VADStatusHistory(
            connection_id="test_connection",
            max_history_size=10
        )

        # 添加事件
        events = []
        for i in range(8):
            event = VADStatusEvent.create(
                connection_id="test_connection",
                state=VADState.ACTIVE,
                confidence=0.5
            )
            history.add_event(event)
            events.append(event)

        # 获取最近5个事件
        recent = history.get_recent_events(5)
        assert len(recent) == 5
        assert recent == events[-5:]

        # 获取比实际数量更多的最近事件
        recent_all = history.get_recent_events(20)
        assert len(recent_all) == 8
        assert recent_all == events

    def test_get_state_transitions(self):
        """测试获取状态转换"""
        history = VADStatusHistory(
            connection_id="test_connection",
            max_history_size=10
        )

        # 添加状态转换事件
        states = [VADState.INACTIVE, VADState.ACTIVE, VADState.ENDPOINT, VADState.INACTIVE]
        for state in states:
            event = VADStatusEvent.create(
                connection_id="test_connection",
                state=state,
                confidence=0.5
            )
            history.add_event(event)

        # 获取状态转换
        transitions = history.get_state_transitions()
        assert len(transitions) == 3  # 应该有3次转换

        # 检查转换顺序
        assert transitions[0]["from_state"] == "inactive"
        assert transitions[0]["to_state"] == "active"

        assert transitions[1]["from_state"] == "active"
        assert transitions[1]["to_state"] == "endpoint"

        assert transitions[2]["from_state"] == "endpoint"
        assert transitions[2]["to_state"] == "inactive"

    def test_empty_history(self):
        """测试空历史记录"""
        history = VADStatusHistory(
            connection_id="test_connection",
            max_history_size=10
        )

        # 获取最近事件
        recent = history.get_recent_events(5)
        assert len(recent) == 0

        # 获取状态转换
        transitions = history.get_state_transitions()
        assert len(transitions) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])