"""
WebSocket 消息验证单元测试。

测试握手验证器的功能。
"""

import pytest
from src.api.websocket.handshake import HandshakeValidator
from src.models import (
    WebSocketRequest,
    RequestHeader,
    RequestParameter,
    RequestPayload,
    AudioPayload,
    SimplifiedAudioRequest,
    HandshakeRequest,
)


class TestHandshakeValidator:
    """测试握手验证器"""

    def setup_method(self):
        """测试设置"""
        self.validator = HandshakeValidator()

    # ==================== 完整格式测试 ====================

    def test_validate_full_format_valid(self):
        """测试有效的完整格式消息"""
        message = {
            "header": {
                "trace_id": "trace123",
                "biz_id": "biz456",
                "status": 0,
                "app_id": "app789"
            },
            "parameter": {
                "engine": {"language": "zh"}
            },
            "payload": {
                "audio": {
                    "audio": "UklGRnoAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQo="
                }
            }
        }

        valid, request, error = self.validator.validate_handshake(message)
        assert valid is True
        assert error is None
        assert isinstance(request, WebSocketRequest)
        assert request.header.trace_id == "trace123"
        assert request.header.biz_id == "biz456"
        assert request.payload.audio.audio == message["payload"]["audio"]["audio"]

    def test_validate_full_format_missing_trace_id(self):
        """测试缺少 trace_id 的完整格式消息"""
        message = {
            "header": {
                "biz_id": "biz456",  # 缺少 trace_id
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": "base64_audio"
                }
            }
        }

        valid, request, error = self.validator.validate_handshake(message)
        assert valid is False
        assert error is not None
        # Pydantic 验证会返回 validation_error
        assert error.code == "validation_error"

    def test_validate_full_format_missing_biz_id(self):
        """测试缺少 biz_id 的完整格式消息"""
        message = {
            "header": {
                "trace_id": "trace123",  # 缺少 biz_id
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": "base64_audio"
                }
            }
        }

        valid, request, error = self.validator.validate_handshake(message)
        assert valid is False
        assert error is not None
        # Pydantic 验证会返回 validation_error
        assert error.code == "validation_error"

    def test_validate_full_format_missing_audio(self):
        """测试缺少音频数据的完整格式消息"""
        message = {
            "header": {
                "trace_id": "trace123",
                "biz_id": "biz456",
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": ""  # 空音频数据
                }
            }
        }

        valid, request, error = self.validator.validate_handshake(message)
        assert valid is False
        assert error is not None
        assert error.code == "missing_required_field"

    def test_validate_full_format_invalid_status(self):
        """测试无效状态字段的完整格式消息"""
        message = {
            "header": {
                "trace_id": "trace123",
                "biz_id": "biz456",
                "status": 1  # 无效状态，必须为 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": "base64_audio"
                }
            }
        }

        valid, request, error = self.validator.validate_handshake(message)
        assert valid is False
        assert error is not None
        assert "status" in error.message.lower()

    def test_validate_full_format_audio_too_large(self):
        """测试音频数据过大的完整格式消息"""
        # 创建一个超过 16KB 的 base64 字符串
        large_audio = "A" * 25000  # 远超过 16KB 解码后大小

        message = {
            "header": {
                "trace_id": "trace123",
                "biz_id": "biz456",
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": large_audio
                }
            }
        }

        valid, request, error = self.validator.validate_handshake(message)
        # 注意：base64 解码会失败，所以会返回 invalid_audio_data 错误
        assert valid is False
        assert error is not None
        assert error.code in ["invalid_audio_data", "audio_too_large"]

    # ==================== 简化格式测试 ====================

    def test_validate_simplified_format_valid(self):
        """测试有效的简化格式消息"""
        message = {
            "audio": "UklGRnoAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQo="
        }

        valid, request, error = self.validator.validate_handshake(message)
        assert valid is True
        assert error is None
        assert isinstance(request, SimplifiedAudioRequest)
        assert request.audio == message["audio"]

    def test_validate_simplified_format_missing_audio(self):
        """测试缺少音频数据的简化格式消息"""
        message = {
            "audio": ""  # 空音频数据
        }

        valid, request, error = self.validator.validate_handshake(message)
        assert valid is False
        assert error is not None
        assert error.code == "missing_required_field"

    # ==================== 向后兼容格式测试 ====================

    def test_validate_legacy_format_valid(self):
        """测试有效的向后兼容格式消息"""
        message = {
            "type": "handshake",
            "trace_id": "trace123",
            "app_id": "app456",
            "biz_id": "biz789"
        }

        valid, request, error = self.validator.validate_handshake(message)
        assert valid is True
        assert error is None
        assert isinstance(request, HandshakeRequest)
        assert request.trace_id == "trace123"
        assert request.app_id == "app456"
        assert request.biz_id == "biz789"

    def test_validate_legacy_format_missing_trace_id(self):
        """测试缺少 trace_id 的向后兼容格式消息"""
        message = {
            "type": "handshake",
            "app_id": "app456",
            "biz_id": "biz789"
            # 缺少 trace_id
        }

        valid, request, error = self.validator.validate_handshake(message)
        assert valid is False
        assert error is not None
        assert error.code == "missing_required_fields"

    def test_validate_legacy_format_wrong_type(self):
        """测试错误消息类型的向后兼容格式消息"""
        message = {
            "type": "wrong_type",  # 错误的类型
            "trace_id": "trace123",
            "app_id": "app456",
            "biz_id": "biz789"
        }

        valid, request, error = self.validator.validate_handshake(message)
        assert valid is False
        assert error is not None
        assert error.code == "invalid_message_type"

    # ==================== 格式检测测试 ====================

    def test_detect_message_format_full(self):
        """测试检测完整格式"""
        message = {
            "header": {},
            "parameter": {},
            "payload": {}
        }
        format_type = self.validator._detect_message_format(message)
        assert format_type == "full"

    def test_detect_message_format_simplified(self):
        """测试检测简化格式"""
        message = {
            "audio": "base64_data"
        }
        format_type = self.validator._detect_message_format(message)
        assert format_type == "simplified"

    def test_detect_message_format_legacy(self):
        """测试检测向后兼容格式"""
        message = {
            "type": "handshake",
            "trace_id": "trace123"
        }
        format_type = self.validator._detect_message_format(message)
        assert format_type == "legacy"

    def test_detect_message_format_unknown(self):
        """测试检测未知格式"""
        message = {
            "unknown_field": "value"
        }
        format_type = self.validator._detect_message_format(message)
        assert format_type == "unknown"

    # ==================== 工具方法测试 ====================

    def test_extract_trace_id(self):
        """测试提取 trace_id"""
        # 完整格式
        full_request = WebSocketRequest(
            header=RequestHeader(trace_id="trace_full", biz_id="biz1"),
            parameter=RequestParameter(),
            payload=RequestPayload(audio=AudioPayload(audio="audio1"))
        )
        assert self.validator.extract_trace_id(full_request) == "trace_full"

        # 向后兼容格式
        legacy_request = HandshakeRequest(
            trace_id="trace_legacy",
            app_id="app1",
            biz_id="biz1"
        )
        assert self.validator.extract_trace_id(legacy_request) == "trace_legacy"

        # 简化格式（没有 trace_id，应该生成新的）
        simplified_request = SimplifiedAudioRequest(audio="audio1")
        trace_id = self.validator.extract_trace_id(simplified_request)
        assert trace_id is not None
        assert len(trace_id) > 0

    def test_extract_audio_data(self):
        """测试提取音频数据"""
        # 完整格式
        full_request = WebSocketRequest(
            header=RequestHeader(trace_id="trace1", biz_id="biz1"),
            parameter=RequestParameter(),
            payload=RequestPayload(audio=AudioPayload(audio="audio_full"))
        )
        assert self.validator.extract_audio_data(full_request) == "audio_full"

        # 简化格式
        simplified_request = SimplifiedAudioRequest(audio="audio_simplified")
        assert self.validator.extract_audio_data(simplified_request) == "audio_simplified"

        # 向后兼容格式（没有音频数据）
        legacy_request = HandshakeRequest(
            trace_id="trace1",
            app_id="app1",
            biz_id="biz1"
        )
        assert self.validator.extract_audio_data(legacy_request) is None

    # ==================== 错误消息创建测试 ====================

    def test_create_error_message(self):
        """测试创建错误消息"""
        error = self.validator.create_error_message(
            code="test_error",
            message="测试错误",
            trace_id="trace123"
        )
        assert error.code == "test_error"
        assert error.message == "测试错误"
        assert error.trace_id == "trace123"

    def test_create_error_message_no_trace_id(self):
        """测试创建没有 trace_id 的错误消息"""
        error = self.validator.create_error_message(
            code="test_error",
            message="测试错误"
        )
        assert error.code == "test_error"
        assert error.message == "测试错误"
        assert error.trace_id is not None  # 应该自动生成

    def test_create_ready_message(self):
        """测试创建就绪消息"""
        ready = self.validator.create_ready_message("trace123")
        assert ready.traceId == "trace123"
        assert ready.type.value == "ready"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])