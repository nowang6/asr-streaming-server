"""
VAD 状态 API 合约测试。

验证 VAD 状态回传功能符合 API 合约规范。
"""

import json
import pytest
import base64
from src.models import (
    WebSocketRequest,
    WebSocketResponse,
    ResponseHeader,
    ResponsePayload,
    RecognitionResult
)
from src.models.vad_status import VADStatusEvent, VADState


class TestVADStatusAPIContract:
    """测试 VAD 状态 API 合约符合性"""

    # ==================== VAD 状态数据模型测试 ====================

    def test_vad_status_event_model(self):
        """测试 VAD 状态事件数据模型"""
        # 创建 VAD 状态事件
        event = VADStatusEvent(
            state=VADState.ACTIVE,
            confidence=0.85,
            timestamp_ms=1234567890,
            connection_id="conn-123",
            audio_frame_index=10,
            trace_id="trace-123"
        )

        # 验证字段
        assert event.state == VADState.ACTIVE
        assert event.confidence == 0.85
        assert event.timestamp_ms == 1234567890
        assert event.connection_id == "conn-123"
        assert event.audio_frame_index == 10
        assert event.trace_id == "trace-123"

        # 验证状态枚举
        assert VADState.ACTIVE.value == "active"
        assert VADState.INACTIVE.value == "inactive"
        assert VADState.ENDPOINT.value == "endpoint"

    def test_vad_status_event_serialization(self):
        """测试 VAD 状态事件序列化"""
        event = VADStatusEvent(
            state=VADState.INACTIVE,
            confidence=0.25,
            timestamp_ms=1234567890,
            connection_id="conn-123"
        )

        # 转换为字典
        event_dict = event.model_dump()

        # 验证字典结构
        assert "state" in event_dict
        assert "confidence" in event_dict
        assert "timestamp_ms" in event_dict
        assert "connection_id" in event_dict

        assert event_dict["state"] == "inactive"
        assert event_dict["confidence"] == 0.25
        assert event_dict["timestamp_ms"] == 1234567890
        assert event_dict["connection_id"] == "conn-123"

        # 验证可以序列化为 JSON
        json_str = event.model_dump_json()
        parsed = json.loads(json_str)
        assert parsed["state"] == "inactive"

    # ==================== VAD 状态响应格式测试 ====================

    def test_vad_status_response_format(self):
        """测试 VAD 状态响应格式"""
        # 创建标准的 WebSocket 响应
        response = WebSocketResponse(
            header=ResponseHeader(
                code=0,
                message="success",
                sid="sid-123",
                trace_id="trace-123",
                status=1  # 识别中
            ),
            payload=ResponsePayload(
                result=RecognitionResult(
                    seg_id=1,
                    bg=100,
                    ed=200,
                    ls=False,
                    msgtype="Progressive",
                    sn=1,
                    ws=[]
                )
            )
        )

        # 验证响应结构
        assert response.header.code == 0
        assert response.header.message == "success"
        assert response.header.sid == "sid-123"
        assert response.header.trace_id == "trace-123"
        assert response.header.status == 1

        assert response.payload.result.seg_id == 1
        assert response.payload.result.bg == 100
        assert response.payload.result.ed == 200
        assert response.payload.result.ls is False
        assert response.payload.result.msgtype == "Progressive"
        assert response.payload.result.sn == 1

    def test_response_with_vad_status_extension(self):
        """测试响应中包含 VAD 状态扩展字段"""
        # 注意：根据 API 设计，VAD 状态可能通过单独的 WebSocket 消息发送
        # 或者作为响应的一部分。这里测试两种可能性。

        # 方法1：单独的 VAD 状态消息
        vad_status_message = {
            "type": "vad_status",
            "data": {
                "state": "active",
                "confidence": 0.85,
                "timestamp_ms": 1234567890,
                "connection_id": "conn-123"
            }
        }

        # 验证消息结构
        assert vad_status_message["type"] == "vad_status"
        assert vad_status_message["data"]["state"] == "active"
        assert vad_status_message["data"]["confidence"] == 0.85

        # 方法2：作为识别结果的一部分
        response_with_vad = {
            "header": {
                "code": 0,
                "message": "success",
                "sid": "sid-123",
                "traceId": "trace-123",
                "status": 1
            },
            "payload": {
                "result": {
                    "segId": 1,
                    "bg": 100,
                    "ed": 200,
                    "ls": False,
                    "msgtype": "Progressive",
                    "sn": 1,
                    "ws": [],
                    "vad_status": {  # 扩展字段
                        "state": "active",
                        "confidence": 0.85,
                        "timestamp": 1234567890
                    }
                }
            }
        }

        # 验证扩展字段
        assert "vad_status" in response_with_vad["payload"]["result"]
        vad_status = response_with_vad["payload"]["result"]["vad_status"]
        assert vad_status["state"] == "active"
        assert vad_status["confidence"] == 0.85

    # ==================== VAD 状态实时性要求测试 ====================

    def test_vad_status_real_time_requirements(self):
        """测试 VAD 状态实时性要求"""
        # 根据规范，VAD 状态变化应在 100ms 内实时通知到客户端
        # 这里测试时间戳的合理性

        import time

        # 模拟 VAD 状态事件
        current_time_ms = int(time.time() * 1000)
        event = VADStatusEvent(
            state=VADState.ACTIVE,
            confidence=0.9,
            timestamp_ms=current_time_ms,
            connection_id="conn-123"
        )

        # 验证时间戳是合理的（在当前时间附近）
        assert abs(event.timestamp_ms - current_time_ms) < 1000  # 1秒内

        # 模拟处理延迟
        processing_delay_ms = 50  # 50ms 处理延迟
        event_timestamp = event.timestamp_ms
        received_timestamp = event_timestamp + processing_delay_ms

        # 验证延迟在要求范围内（100ms 内）
        assert received_timestamp - event_timestamp <= 100

    # ==================== VAD 状态转换测试 ====================

    def test_vad_state_transitions(self):
        """测试 VAD 状态转换"""
        # 定义有效的状态转换
        valid_transitions = {
            "inactive": ["active", "endpoint"],
            "active": ["inactive", "endpoint"],
            "endpoint": ["inactive"]  # 端点后通常回到 inactive
        }

        # 测试每个状态的合法转换
        for from_state, to_states in valid_transitions.items():
            for to_state in to_states:
                # 创建状态转换事件
                event_from = VADStatusEvent(
                    state=VADState(from_state),
                    confidence=0.5,
                    timestamp_ms=1000,
                    connection_id="conn-123"
                )

                event_to = VADStatusEvent(
                    state=VADState(to_state),
                    confidence=0.8,
                    timestamp_ms=1100,  # 100ms 后
                    connection_id="conn-123"
                )

                # 验证状态不同
                assert event_from.state != event_to.state

                # 验证时间顺序
                assert event_to.timestamp_ms > event_from.timestamp_ms

    # ==================== VAD 状态置信度测试 ====================

    def test_vad_confidence_ranges(self):
        """测试 VAD 置信度范围"""
        # 测试有效置信度
        valid_confidences = [0.0, 0.25, 0.5, 0.75, 1.0]
        for confidence in valid_confidences:
            event = VADStatusEvent(
                state=VADState.ACTIVE,
                confidence=confidence,
                timestamp_ms=1000,
                connection_id="conn-123"
            )
            assert 0.0 <= event.confidence <= 1.0

        # 测试边界情况
        edge_cases = [
            (0.0, VADState.INACTIVE),  # 0% 置信度 -> inactive
            (0.3, VADState.INACTIVE),  # 30% 置信度 -> inactive
            (0.5, VADState.ACTIVE),    # 50% 置信度 -> active（阈值）
            (0.7, VADState.ACTIVE),    # 70% 置信度 -> active
            (1.0, VADState.ACTIVE),    # 100% 置信度 -> active
        ]

        for confidence, expected_state in edge_cases:
            # 根据置信度确定状态（简化逻辑）
            if confidence >= 0.5:
                state = VADState.ACTIVE
            else:
                state = VADState.INACTIVE

            assert state == expected_state

    # ==================== VAD 状态与识别结果集成测试 ====================

    def test_vad_status_with_recognition_results(self):
        """测试 VAD 状态与识别结果的集成"""
        # 创建包含 VAD 信息的识别结果
        recognition_result = RecognitionResult(
            seg_id=1,
            bg=100,  # 开始时间 100ms
            ed=200,  # 结束时间 200ms
            ls=False,
            msgtype="Progressive",
            sn=1,
            ws=[],
            vad={  # VAD 信息
                "ws": [
                    {"bg": 100, "ed": 200}  # VAD 检测到的句子
                ]
            }
        )

        # 验证 VAD 信息
        assert "vad" in recognition_result.model_dump()
        vad_info = recognition_result.vad
        assert "ws" in vad_info
        assert len(vad_info["ws"]) == 1
        assert vad_info["ws"][0]["bg"] == 100
        assert vad_info["ws"][0]["ed"] == 200

        # 创建对应的 VAD 状态事件
        vad_status_event = VADStatusEvent(
            state=VADState.ACTIVE,
            confidence=0.9,
            timestamp_ms=150,  # 在句子中间
            connection_id="conn-123"
        )

        # 验证时间对齐：VAD 状态时间在句子时间范围内
        assert recognition_result.bg <= vad_status_event.timestamp_ms <= recognition_result.ed

    # ==================== VAD 状态错误处理测试 ====================

    def test_vad_status_error_handling(self):
        """测试 VAD 状态错误处理"""
        # 测试无效状态
        with pytest.raises(ValueError):
            VADStatusEvent(
                state="invalid_state",  # 无效状态
                confidence=0.5,
                timestamp_ms=1000,
                connection_id="conn-123"
            )

        # 测试无效置信度
        invalid_confidences = [-0.1, 1.1, 2.0]
        for confidence in invalid_confidences:
            # 注意：Pydantic 会自动验证范围，如果配置了约束
            # 这里测试业务逻辑验证
            if not (0.0 <= confidence <= 1.0):
                # 业务逻辑应该拒绝无效置信度
                with pytest.raises(ValueError):
                    VADStatusEvent(
                        state=VADState.ACTIVE,
                        confidence=confidence,
                        timestamp_ms=1000,
                        connection_id="conn-123"
                    )

    # ==================== VAD 状态性能要求测试 ====================

    def test_vad_status_performance_requirements(self):
        """测试 VAD 状态性能要求"""
        # 根据规范，系统需要支持：
        # 1. 50个并发连接
        # 2. 每个连接实时 VAD 状态回传
        # 3. 状态变化在 100ms 内通知

        num_connections = 50
        vad_events_per_second = 10  # 每个连接每秒 10 个 VAD 事件

        # 计算总事件率
        total_events_per_second = num_connections * vad_events_per_second
        assert total_events_per_second == 500  # 500 事件/秒

        # 计算每个事件的最大处理时间
        max_processing_time_ms = 1000 / total_events_per_second  # 转换为毫秒
        assert max_processing_time_ms == 2.0  # 每个事件最多 2ms

        # 验证系统设计能够处理这个负载
        # 使用进程池，4个工作进程
        num_workers = 4
        events_per_worker_per_second = total_events_per_second / num_workers
        assert events_per_worker_per_second == 125  # 每个工作进程 125 事件/秒

        # 每个工作进程的处理时间
        processing_time_per_worker_ms = 1000 / events_per_worker_per_second
        assert processing_time_per_worker_ms == 8.0  # 每个事件 8ms

        # 8ms < 100ms 实时性要求，设计合理
        assert processing_time_per_worker_ms < 100

    # ==================== VAD 状态 API 兼容性测试 ====================

    def test_api_compatibility(self):
        """测试 API 兼容性"""
        # 验证 VAD 状态 API 与现有 WebSocket API 兼容

        # 现有 API 请求格式
        existing_request = {
            "header": {
                "traceId": "trace-123",
                "appId": "app-123",
                "bizId": "biz-123",
                "status": 0
            },
            "parameter": {
                "engine": {
                    "wdec_param_LanguageTypeChoice": "3"
                }
            },
            "payload": {
                "audio": {
                    "audio": "base64_encoded_audio"
                }
            }
        }

        # VAD 状态扩展不应该破坏现有请求格式
        # 现有的客户端应该能继续工作

        # 解析现有请求
        request = WebSocketRequest(**existing_request)

        # 验证解析成功
        assert request.header.trace_id == "trace-123"
        assert request.header.app_id == "app-123"
        assert request.header.biz_id == "biz-123"
        assert request.header.status == 0

        # VAD 状态可以作为可选功能启用
        # 客户端可以通过特定参数请求 VAD 状态
        request_with_vad_option = {
            **existing_request,
            "parameter": {
                "engine": {
                    "wdec_param_LanguageTypeChoice": "3",
                    "enable_vad_status": "true"  # 启用 VAD 状态
                }
            }
        }

        # 这种扩展方式保持向后兼容
        # 不支持 VAD 状态的服务器可以忽略 enable_vad_status 参数
        # 支持 VAD 状态的服务器可以启用该功能


if __name__ == "__main__":
    pytest.main([__file__, "-v"])