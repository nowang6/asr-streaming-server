"""
WebSocket 完整管道集成测试。

测试从 WebSocket 连接到 ASR 处理的完整流程。
"""

import pytest
import asyncio
import json
import base64
from unittest.mock import Mock, AsyncMock, patch
from src.api.websocket import WebSocketConnectionHandler
from src.api.websocket.connection import ConnectionManager
from src.api.websocket.handshake import HandshakeValidator
from src.services import ASRProcessingPipeline


class TestWebSocketPipeline:
    """测试 WebSocket 完整管道"""

    @pytest.fixture
    def mock_websocket(self):
        """创建模拟的 WebSocket 对象"""
        websocket = AsyncMock()
        websocket.client = Mock()
        websocket.client.host = "127.0.0.1"
        websocket.client.port = 12345
        websocket.headers = {"user-agent": "test-client"}
        return websocket

    @pytest.fixture
    def mock_connection_manager(self):
        """创建模拟的连接管理器"""
        manager = AsyncMock(spec=ConnectionManager)
        manager.create_connection.return_value = "conn_123"
        manager.idle_timeout = 60
        return manager

    @pytest.fixture
    def mock_asr_pipeline(self):
        """创建模拟的 ASR 处理管道"""
        pipeline = Mock(spec=ASRProcessingPipeline)
        pipeline.initialize = Mock()
        pipeline.process_audio_frame = Mock(return_value=[
            {"text": "你好", "confidence": 0.95}
        ])
        pipeline.close = Mock()
        return pipeline

    @pytest.mark.asyncio
    async def test_full_format_handshake_and_audio_processing(
        self, mock_websocket, mock_connection_manager, mock_asr_pipeline
    ):
        """测试完整格式的握手和音频处理"""
        # 模拟握手消息
        handshake_message = {
            "header": {
                "trace_id": "trace_123",
                "biz_id": "biz_456",
                "status": 0,
                "app_id": "app_789"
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

        # 模拟音频消息
        audio_message = {
            "header": {
                "trace_id": "trace_123",
                "biz_id": "biz_456",
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": "UklGRnoAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQo="
                }
            }
        }

        # 设置 WebSocket 接收消息
        mock_websocket.receive_json.side_effect = [
            handshake_message,  # 握手消息
            audio_message,      # 第一个音频消息
            asyncio.TimeoutError()  # 模拟超时结束
        ]

        # 设置连接管理器方法
        mock_connection_manager.update_connection = AsyncMock()
        mock_connection_manager.record_audio_frame = AsyncMock()
        mock_connection_manager.record_audio_processed = AsyncMock()
        mock_connection_manager.record_result_sent = AsyncMock()
        mock_connection_manager.get_idle_connections = AsyncMock(return_value=[])
        mock_connection_manager.remove_connection = AsyncMock()

        # 创建处理器
        handler = WebSocketConnectionHandler(
            websocket=mock_websocket,
            connection_manager=mock_connection_manager,
            asr_pipeline=mock_asr_pipeline
        )

        # 运行处理
        await handler.handle_connection()

        # 验证连接被接受
        mock_websocket.accept.assert_called_once()

        # 验证连接被创建
        mock_connection_manager.create_connection.assert_called_once_with(
            client_ip="127.0.0.1",
            client_port=12345,
            user_agent="test-client"
        )

        # 验证连接信息被更新
        assert mock_connection_manager.update_connection.call_count >= 2

        # 验证 ASR 管道被初始化
        mock_asr_pipeline.initialize.assert_called_once()

        # 验证音频被处理
        assert mock_asr_pipeline.process_audio_frame.call_count >= 1

        # 验证结果被发送
        assert mock_websocket.send_json.call_count >= 2  # 就绪消息 + 结果

        # 验证连接被清理
        mock_asr_pipeline.close.assert_called_once()
        mock_connection_manager.remove_connection.assert_called_once_with("conn_123")

    @pytest.mark.asyncio
    async def test_simplified_format_audio_processing(
        self, mock_websocket, mock_connection_manager, mock_asr_pipeline
    ):
        """测试简化格式的音频处理"""
        # 模拟完整格式的握手消息
        handshake_message = {
            "header": {
                "trace_id": "trace_123",
                "biz_id": "biz_456",
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": "UklGRnoAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQo="
                }
            }
        }

        # 模拟简化格式的音频消息
        simplified_audio_message = {
            "audio": "UklGRnoAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQo="
        }

        # 设置 WebSocket 接收消息
        mock_websocket.receive_json.side_effect = [
            handshake_message,          # 握手消息
            simplified_audio_message,   # 简化格式音频消息
            asyncio.TimeoutError()      # 模拟超时结束
        ]

        # 设置连接管理器方法
        mock_connection_manager.update_connection = AsyncMock()
        mock_connection_manager.record_audio_frame = AsyncMock()
        mock_connection_manager.record_audio_processed = AsyncMock()
        mock_connection_manager.record_result_sent = AsyncMock()
        mock_connection_manager.get_idle_connections = AsyncMock(return_value=[])
        mock_connection_manager.remove_connection = AsyncMock()

        # 创建处理器
        handler = WebSocketConnectionHandler(
            websocket=mock_websocket,
            connection_manager=mock_connection_manager,
            asr_pipeline=mock_asr_pipeline
        )

        # 运行处理
        await handler.handle_connection()

        # 验证音频被处理（简化格式）
        assert mock_asr_pipeline.process_audio_frame.call_count >= 1

        # 验证可以处理简化格式
        # 注意：简化格式的消息会被验证器识别为简化格式
        # 然后由 _process_simplified_format_message 处理

    @pytest.mark.asyncio
    async def test_handshake_timeout(self, mock_websocket, mock_connection_manager):
        """测试握手超时"""
        # 设置 WebSocket 接收超时
        mock_websocket.receive_json.side_effect = asyncio.TimeoutError()

        # 创建处理器（不需要 ASR 管道，因为握手会失败）
        handler = WebSocketConnectionHandler(
            websocket=mock_websocket,
            connection_manager=mock_connection_manager
        )

        # 运行处理
        await handler.handle_connection()

        # 验证连接被接受
        mock_websocket.accept.assert_called_once()

        # 验证发送了超时错误
        mock_websocket.send_json.assert_called_once()
        send_args = mock_websocket.send_json.call_args[0][0]
        assert send_args["code"] == "handshake_timeout"

        # 验证连接被清理
        mock_connection_manager.remove_connection.assert_called_once()

    @pytest.mark.asyncio
    async def test_invalid_handshake_message(self, mock_websocket, mock_connection_manager):
        """测试无效的握手消息"""
        # 模拟无效的握手消息（缺少必需字段）
        invalid_handshake_message = {
            "header": {
                # 缺少 trace_id 和 biz_id
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": "base64_audio"
                }
            }
        }

        # 设置 WebSocket 接收消息
        mock_websocket.receive_json.return_value = invalid_handshake_message

        # 创建处理器
        handler = WebSocketConnectionHandler(
            websocket=mock_websocket,
            connection_manager=mock_connection_manager
        )

        # 运行处理
        await handler.handle_connection()

        # 验证连接被接受
        mock_websocket.accept.assert_called_once()

        # 验证发送了错误消息
        mock_websocket.send_json.assert_called_once()
        send_args = mock_websocket.send_json.call_args[0][0]
        assert "error" in send_args.get("type", "") or "code" in send_args

        # 验证连接被清理
        mock_connection_manager.remove_connection.assert_called_once()

    @pytest.mark.asyncio
    async def test_audio_processing_error(self, mock_websocket, mock_connection_manager, mock_asr_pipeline):
        """测试音频处理错误"""
        # 模拟握手消息
        handshake_message = {
            "header": {
                "trace_id": "trace_123",
                "biz_id": "biz_456",
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": "UklGRnoAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQo="
                }
            }
        }

        # 模拟音频消息
        audio_message = {
            "header": {
                "trace_id": "trace_123",
                "biz_id": "biz_456",
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": "invalid_base64"  # 无效的 base64
                }
            }
        }

        # 设置 WebSocket 接收消息
        mock_websocket.receive_json.side_effect = [
            handshake_message,
            audio_message,
            asyncio.TimeoutError()
        ]

        # 设置连接管理器方法
        mock_connection_manager.update_connection = AsyncMock()
        mock_connection_manager.record_error = AsyncMock()
        mock_connection_manager.get_idle_connections = AsyncMock(return_value=[])
        mock_connection_manager.remove_connection = AsyncMock()

        # 创建处理器
        handler = WebSocketConnectionHandler(
            websocket=mock_websocket,
            connection_manager=mock_connection_manager,
            asr_pipeline=mock_asr_pipeline
        )

        # 运行处理
        await handler.handle_connection()

        # 验证错误被记录
        mock_connection_manager.record_error.assert_called()

        # 验证连接被清理
        mock_asr_pipeline.close.assert_called_once()
        mock_connection_manager.remove_connection.assert_called_once()

    @pytest.mark.asyncio
    async def test_idle_timeout(self, mock_websocket, mock_connection_manager, mock_asr_pipeline):
        """测试空闲超时"""
        # 模拟握手消息
        handshake_message = {
            "header": {
                "trace_id": "trace_123",
                "biz_id": "biz_456",
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": "UklGRnoAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQo="
                }
            }
        }

        # 设置 WebSocket 接收超时（模拟空闲）
        mock_websocket.receive_json.side_effect = [
            handshake_message,  # 握手消息
            asyncio.TimeoutError(),  # 第一次接收超时
            asyncio.TimeoutError(),  # 第二次接收超时（触发空闲检查）
            asyncio.TimeoutError()   # 第三次接收超时
        ]

        # 设置连接管理器返回空闲连接
        mock_connection_manager.get_idle_connections = AsyncMock(
            side_effect=[
                [],           # 第一次检查：不空闲
                ["conn_123"], # 第二次检查：空闲
                ["conn_123"]  # 第三次检查：空闲
            ]
        )

        # 设置其他连接管理器方法
        mock_connection_manager.update_connection = AsyncMock()
        mock_connection_manager.remove_connection = AsyncMock()

        # 创建处理器
        handler = WebSocketConnectionHandler(
            websocket=mock_websocket,
            connection_manager=mock_connection_manager,
            asr_pipeline=mock_asr_pipeline
        )

        # 运行处理
        await handler.handle_connection()

        # 验证发送了空闲超时错误
        # 注意：send_json 会被调用多次（就绪消息 + 错误消息）
        send_calls = mock_websocket.send_json.call_args_list
        error_sent = False
        for call in send_calls:
            args = call[0][0]
            if isinstance(args, dict) and args.get("code") == "idle_timeout":
                error_sent = True
                break
        assert error_sent, "应该发送空闲超时错误"

        # 验证连接被清理
        mock_asr_pipeline.close.assert_called_once()
        mock_connection_manager.remove_connection.assert_called_once()

    @pytest.mark.asyncio
    async def test_client_disconnect(self, mock_websocket, mock_connection_manager, mock_asr_pipeline):
        """测试客户端主动断开连接"""
        # 模拟握手消息
        handshake_message = {
            "header": {
                "trace_id": "trace_123",
                "biz_id": "biz_456",
                "status": 0
            },
            "parameter": {},
            "payload": {
                "audio": {
                    "audio": "UklGRnoAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQo="
                }
            }
        }

        # 设置 WebSocket 接收时断开
        from fastapi import WebSocketDisconnect
        mock_websocket.receive_json.side_effect = [
            handshake_message,  # 握手消息
            WebSocketDisconnect()  # 客户端断开
        ]

        # 设置连接管理器方法
        mock_connection_manager.update_connection = AsyncMock()
        mock_connection_manager.remove_connection = AsyncMock()

        # 创建处理器
        handler = WebSocketConnectionHandler(
            websocket=mock_websocket,
            connection_manager=mock_connection_manager,
            asr_pipeline=mock_asr_pipeline
        )

        # 运行处理
        await handler.handle_connection()

        # 验证连接被清理
        mock_asr_pipeline.close.assert_called_once()
        mock_connection_manager.remove_connection.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])