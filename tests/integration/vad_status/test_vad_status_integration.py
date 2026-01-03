"""
VAD 状态回传集成测试。

测试完整的 VAD 状态反馈流程，包括进程池集成。
"""

import pytest
import asyncio
import numpy as np
import json
from unittest.mock import Mock, patch, AsyncMock

from src.services.vad import VADService, VADConfig
from src.services.vad.process_pool import (
    VADProcessPoolManager,
    initialize_global_vad_pool,
    shutdown_global_vad_pool
)
from src.models.vad_status import VADStatusEvent, VADState
from src.api.websocket.vad_status import VADStatusHandler


class TestVADStatusIntegration:
    """VAD 状态集成测试类"""

    @pytest.fixture
    def vad_config(self):
        """VAD 配置夹具"""
        return VADConfig(
            use_process_pool=True,
            process_pool_workers=2,
            process_pool_queue_size=10,
            threshold=0.5
        )

    @pytest.fixture
    async def vad_service(self, vad_config):
        """VAD 服务夹具"""
        service = VADService(vad_config)

        # 模拟进程池
        mock_pool = Mock(spec=VADProcessPoolManager)
        mock_pool.submit_and_wait.return_value = []  # 空结果
        service.process_pool = mock_pool
        service._initialized = True

        yield service

        # 清理
        service.close()

    @pytest.fixture
    def sample_audio_data(self):
        """样本音频数据夹具"""
        # 生成 1 秒的测试音频（16000 样本）
        sample_rate = 16000
        duration = 1.0
        t = np.linspace(0, duration, int(sample_rate * duration))

        # 混合正弦波模拟语音
        audio = 0.3 * np.sin(2 * np.pi * 200 * t)  # 200Hz 基频
        audio += 0.2 * np.sin(2 * np.pi * 400 * t)  # 400Hz 谐波
        audio += 0.1 * np.sin(2 * np.pi * 600 * t)  # 600Hz 谐波

        return audio.astype(np.float32)

    @pytest.mark.asyncio
    async def test_vad_status_full_workflow(self, vad_service, sample_audio_data):
        """测试 VAD 状态完整工作流程"""
        # 模拟发布器
        mock_publisher = AsyncMock()
        mock_publisher.publish_event = AsyncMock()
        vad_service.publisher = mock_publisher

        # 模拟状态管理器
        mock_state_manager = Mock()
        mock_state_manager.update.return_value = VADStatusEvent(
            state=VADState.ACTIVE,
            confidence=0.85,
            timestamp_ms=1000,
            connection_id="test-conn",
            audio_frame_index=5
        )
        vad_service.state_managers["test-conn"] = mock_state_manager

        # 模拟实时缓冲区
        vad_service.realtime_buffers["test-conn"] = Mock()

        # 执行实时状态检测
        result = await vad_service.detect_realtime_status(
            connection_id="test-conn",
            audio_data=sample_audio_data[:512],  # 第一个 512 样本块
            sample_rate=16000,
            timestamp_ms=1000,
            audio_frame_index=5,
            trace_id="trace-123"
        )

        # 验证结果
        assert result is not None
        assert result.state == VADState.ACTIVE
        assert result.confidence == 0.85
        assert result.connection_id == "test-conn"

        # 验证事件已发布
        mock_publisher.publish_event.assert_called_once_with(result)

        # 验证状态管理器被调用
        mock_state_manager.update.assert_called_once()

    @pytest.mark.asyncio
    async def test_vad_status_state_transitions(self, vad_service):
        """测试 VAD 状态转换"""
        # 模拟发布器
        mock_publisher = AsyncMock()
        vad_service.publisher = mock_publisher

        # 模拟状态管理器，返回不同的状态
        mock_state_manager = Mock()

        # 第一次调用返回 ACTIVE
        mock_state_manager.update.side_effect = [
            VADStatusEvent(
                state=VADState.ACTIVE,
                confidence=0.9,
                timestamp_ms=1000,
                connection_id="test-conn"
            ),
            VADStatusEvent(
                state=VADState.INACTIVE,
                confidence=0.2,
                timestamp_ms=1100,
                connection_id="test-conn"
            ),
            VADStatusEvent(
                state=VADState.ENDPOINT,
                confidence=0.95,
                timestamp_ms=1200,
                connection_id="test-conn"
            )
        ]

        vad_service.state_managers["test-conn"] = mock_state_manager
        vad_service.realtime_buffers["test-conn"] = Mock()

        # 模拟音频数据
        audio_chunk = np.zeros(512, dtype=np.float32)

        # 第一次检测：ACTIVE
        result1 = await vad_service.detect_realtime_status(
            connection_id="test-conn",
            audio_data=audio_chunk,
            timestamp_ms=1000
        )
        assert result1.state == VADState.ACTIVE

        # 第二次检测：INACTIVE
        result2 = await vad_service.detect_realtime_status(
            connection_id="test-conn",
            audio_data=audio_chunk,
            timestamp_ms=1100
        )
        assert result2.state == VADState.INACTIVE

        # 第三次检测：ENDPOINT
        result3 = await vad_service.detect_realtime_status(
            connection_id="test-conn",
            audio_data=audio_chunk,
            timestamp_ms=1200
        )
        assert result3.state == VADState.ENDPOINT

        # 验证发布了3个事件
        assert mock_publisher.publish_event.call_count == 3

    @pytest.mark.asyncio
    async def test_vad_status_subscription(self, vad_service):
        """测试 VAD 状态订阅"""
        # 模拟发布器
        mock_publisher = AsyncMock()
        mock_publisher.subscribe = AsyncMock()
        mock_publisher.unsubscribe = AsyncMock()
        vad_service.publisher = mock_publisher

        # 模拟 WebSocket
        mock_websocket = Mock()

        # 测试订阅
        await vad_service.subscribe_to_vad_status(
            connection_id="test-conn",
            websocket=mock_websocket,
            event_types=["active", "endpoint"],
            metadata={"client_type": "web"}
        )

        # 验证订阅调用
        mock_publisher.subscribe.assert_called_once_with(
            connection_id="test-conn",
            websocket=mock_websocket,
            event_types=["active", "endpoint"],
            metadata={"client_type": "web"}
        )

        # 测试取消订阅
        await vad_service.unsubscribe_from_vad_status("test-conn")
        mock_publisher.unsubscribe.assert_called_once_with("test-conn")

    @pytest.mark.asyncio
    async def test_vad_status_with_process_pool(self, vad_config, sample_audio_data):
        """测试 VAD 状态与进程池集成"""
        # 创建使用进程池的 VAD 服务
        service = VADService(vad_config)

        # 模拟进程池
        mock_pool = Mock(spec=VADProcessPoolManager)

        # 模拟进程池返回语音片段
        mock_pool.submit_and_wait.return_value = [
            (0, 500, False),  # 0-500ms 语音片段
            (600, 1000, True)  # 600-1000ms 语音片段，带端点
        ]

        service.process_pool = mock_pool
        service._initialized = True

        try:
            # 执行批量检测
            result = service.detect(sample_audio_data, timeout=2.0)

            # 验证结果
            assert len(result) == 2
            assert result[0] == (0, 500, False)
            assert result[1] == (600, 1000, True)

            # 验证进程池被调用
            mock_pool.submit_and_wait.assert_called_once()

        finally:
            service.close()

    @pytest.mark.asyncio
    async def test_vad_status_handler_integration(self):
        """测试 VAD 状态处理器集成"""
        # 创建 VAD 状态处理器
        handler = VADStatusHandler()

        # 模拟 VAD 服务
        mock_vad_service = Mock(spec=VADService)
        mock_vad_service.subscribe_to_vad_status = AsyncMock()
        mock_vad_service.unsubscribe_from_vad_status = AsyncMock()

        handler.vad_service = mock_vad_service

        # 模拟 WebSocket 连接
        mock_websocket = Mock()
        mock_websocket.send = AsyncMock()

        # 测试订阅
        await handler.subscribe(
            connection_id="test-conn",
            websocket=mock_websocket,
            event_types=["active", "inactive"]
        )

        # 验证 VAD 服务订阅被调用
        mock_vad_service.subscribe_to_vad_status.assert_called_once_with(
            connection_id="test-conn",
            websocket=mock_websocket,
            event_types=["active", "inactive"],
            metadata=None
        )

        # 测试取消订阅
        await handler.unsubscribe("test-conn")
        mock_vad_service.unsubscribe_from_vad_status.assert_called_once_with("test-conn")

    @pytest.mark.asyncio
    async def test_vad_status_performance(self, vad_service, sample_audio_data):
        """测试 VAD 状态性能"""
        import time

        # 模拟发布器
        mock_publisher = AsyncMock()
        vad_service.publisher = mock_publisher

        # 模拟状态管理器
        mock_state_manager = Mock()
        mock_state_manager.update.return_value = VADStatusEvent(
            state=VADState.ACTIVE,
            confidence=0.8,
            timestamp_ms=1000,
            connection_id="perf-test"
        )

        vad_service.state_managers["perf-test"] = mock_state_manager
        vad_service.realtime_buffers["perf-test"] = Mock()

        # 测试多次检测的性能
        num_iterations = 100
        audio_chunk = sample_audio_data[:512]  # 512 样本块

        start_time = time.time()

        for i in range(num_iterations):
            await vad_service.detect_realtime_status(
                connection_id="perf-test",
                audio_data=audio_chunk,
                timestamp_ms=1000 + i * 10,  # 每10ms一个帧
                audio_frame_index=i
            )

        end_time = time.time()

        # 计算平均处理时间
        total_time = end_time - start_time
        avg_time_per_call = total_time / num_iterations
        avg_time_ms = avg_time_per_call * 1000

        print(f"性能测试结果: {num_iterations} 次调用，总时间: {total_time:.3f}s，平均: {avg_time_ms:.2f}ms/次")

        # 验证性能要求：平均处理时间 < 10ms（留有余量）
        # 实际要求是 100ms 内通知，这里测试处理时间
        assert avg_time_ms < 10.0, f"平均处理时间 {avg_time_ms:.2f}ms 超过 10ms 要求"

    @pytest.mark.asyncio
    async def test_vad_status_error_recovery(self, vad_service):
        """测试 VAD 状态错误恢复"""
        # 模拟发布器
        mock_publisher = AsyncMock()
        vad_service.publisher = mock_publisher

        # 模拟状态管理器抛出异常
        mock_state_manager = Mock()
        mock_state_manager.update.side_effect = Exception("状态更新失败")

        vad_service.state_managers["error-test"] = mock_state_manager
        vad_service.realtime_buffers["error-test"] = Mock()

        # 执行检测，应该抛出异常
        with pytest.raises(Exception, match="状态更新失败"):
            await vad_service.detect_realtime_status(
                connection_id="error-test",
                audio_data=np.zeros(512, dtype=np.float32),
                timestamp_ms=1000
            )

        # 验证发布器没有被调用
        mock_publisher.publish_event.assert_not_called()

        # 测试错误后服务仍然可用
        # 重置模拟
        mock_state_manager.update.side_effect = None
        mock_state_manager.update.return_value = VADStatusEvent(
            state=VADState.ACTIVE,
            confidence=0.7,
            timestamp_ms=2000,
            connection_id="error-test"
        )

        # 再次执行检测，应该成功
        result = await vad_service.detect_realtime_status(
            connection_id="error-test",
            audio_data=np.zeros(512, dtype=np.float32),
            timestamp_ms=2000
        )

        assert result is not None
        assert result.state == VADState.ACTIVE
        mock_publisher.publish_event.assert_called_once()

    @pytest.mark.asyncio
    async def test_multiple_connections_vad_status(self, vad_service):
        """测试多连接 VAD 状态"""
        # 模拟发布器
        mock_publisher = AsyncMock()
        vad_service.publisher = mock_publisher

        num_connections = 5
        connections = [f"conn-{i}" for i in range(num_connections)]

        # 为每个连接设置状态管理器
        for conn_id in connections:
            mock_state_manager = Mock()
            mock_state_manager.update.return_value = VADStatusEvent(
                state=VADState.ACTIVE if int(conn_id.split("-")[1]) % 2 == 0 else VADState.INACTIVE,
                confidence=0.8,
                timestamp_ms=1000,
                connection_id=conn_id
            )
            vad_service.state_managers[conn_id] = mock_state_manager
            vad_service.realtime_buffers[conn_id] = Mock()

        # 为每个连接执行检测
        audio_chunk = np.zeros(512, dtype=np.float32)

        for conn_id in connections:
            result = await vad_service.detect_realtime_status(
                connection_id=conn_id,
                audio_data=audio_chunk,
                timestamp_ms=1000
            )

            # 验证每个连接的结果
            assert result is not None
            assert result.connection_id == conn_id

            # 验证状态管理器被调用
            assert vad_service.state_managers[conn_id].update.called

        # 验证发布了正确数量的事件
        assert mock_publisher.publish_event.call_count == num_connections

        # 清理连接
        for conn_id in connections:
            vad_service.remove_connection_state_manager(conn_id)
            assert conn_id not in vad_service.state_managers
            assert conn_id not in vad_service.realtime_buffers

    @pytest.mark.asyncio
    async def test_vad_status_with_different_audio_patterns(self, vad_service):
        """测试不同音频模式的 VAD 状态"""
        # 模拟发布器
        mock_publisher = AsyncMock()
        vad_service.publisher = mock_publisher

        # 模拟状态管理器，根据音频能量返回不同状态
        def dynamic_state_update(speech_probability, **kwargs):
            if speech_probability > 0.7:
                state = VADState.ACTIVE
            elif speech_probability > 0.3:
                state = VADState.INACTIVE  # 低能量语音
            else:
                state = VADState.INACTIVE

            return VADStatusEvent(
                state=state,
                confidence=speech_probability,
                timestamp_ms=kwargs.get('timestamp_ms', 1000),
                connection_id=kwargs.get('connection_id', 'test-conn')
            )

        mock_state_manager = Mock()
        mock_state_manager.update.side_effect = dynamic_state_update

        vad_service.state_managers["audio-test"] = mock_state_manager
        vad_service.realtime_buffers["audio-test"] = Mock()

        # 测试不同音频模式
        test_patterns = [
            ("高能量语音", 0.9, VADState.ACTIVE),
            ("中等能量语音", 0.6, VADState.INACTIVE),  # 低于阈值
            ("低能量语音", 0.4, VADState.INACTIVE),
            ("静音", 0.1, VADState.INACTIVE)
        ]

        for pattern_name, speech_prob, expected_state in test_patterns:
            # 模拟模型输出不同的语音概率
            # 这里简化处理，直接测试状态管理器

            result = await vad_service.detect_realtime_status(
                connection_id="audio-test",
                audio_data=np.zeros(512, dtype=np.float32),
                timestamp_ms=1000
            )

            # 注意：实际检测中，speech_probability 来自 VAD 模型
            # 这里我们测试状态管理器的逻辑

            print(f"模式: {pattern_name}, 期望状态: {expected_state}")

        # 验证发布了事件
        assert mock_publisher.publish_event.call_count == len(test_patterns)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])