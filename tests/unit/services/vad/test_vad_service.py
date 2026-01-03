"""
VAD 服务单元测试。
"""

import pytest
import numpy as np
import asyncio
from unittest.mock import Mock, patch, AsyncMock

from src.services.vad import VADService, VADConfig
from src.services.vad.process_pool import VADProcessPoolError
from src.models.vad_status import VADStatusEvent, VADState


class TestVADConfig:
    """VAD 配置测试类"""

    def test_default_config(self):
        """测试默认配置"""
        config = VADConfig()

        assert config.model_path == "weights/silero-vad/"
        assert config.threshold == 0.5
        assert config.min_speech_duration_ms == 250
        assert config.min_silence_duration_ms == 100
        assert config.speech_pad_ms == 30
        assert config.sample_rate == 16000
        assert config.use_process_pool is True
        assert config.process_pool_workers == 4
        assert config.process_pool_queue_size == 100

    def test_custom_config(self):
        """测试自定义配置"""
        config = VADConfig(
            model_path="custom/path",
            threshold=0.3,
            min_speech_duration_ms=200,
            min_silence_duration_ms=150,
            speech_pad_ms=20,
            sample_rate=8000,
            use_process_pool=False,
            process_pool_workers=2,
            process_pool_queue_size=50
        )

        assert config.model_path == "custom/path"
        assert config.threshold == 0.3
        assert config.min_speech_duration_ms == 200
        assert config.min_silence_duration_ms == 150
        assert config.speech_pad_ms == 20
        assert config.sample_rate == 8000
        assert config.use_process_pool is False
        assert config.process_pool_workers == 2
        assert config.process_pool_queue_size == 50


class TestVADServiceInitialization:
    """VAD 服务初始化测试类"""

    def test_default_initialization(self):
        """测试默认初始化"""
        service = VADService()

        assert service.config is not None
        assert service.config.use_process_pool is True
        assert service.use_process_pool is True
        assert service.process_pool is None
        assert service.model is None
        assert not service._initialized

    def test_custom_config_initialization(self):
        """测试自定义配置初始化"""
        config = VADConfig(use_process_pool=False)
        service = VADService(config)

        assert service.config == config
        assert service.use_process_pool is False
        assert service.process_pool is None

    def test_context_manager(self):
        """测试上下文管理器"""
        with patch.object(VADService, 'initialize') as mock_initialize, \
             patch.object(VADService, 'close') as mock_close:

            with VADService() as service:
                mock_initialize.assert_called_once()
                assert service is not None

            mock_close.assert_called_once()


class TestVADServiceProcessPoolMode:
    """VAD 服务进程池模式测试类"""

    @patch('src.services.vad.process_pool.get_global_vad_pool')
    @patch('src.services.vad.process_pool.initialize_global_vad_pool')
    def test_initialize_with_process_pool_exists(self, mock_init_pool, mock_get_pool):
        """测试初始化时进程池已存在"""
        # 模拟全局进程池已存在
        mock_pool = Mock()
        mock_get_pool.return_value = mock_pool
        mock_get_pool.side_effect = None

        service = VADService()
        service.initialize()

        mock_get_pool.assert_called_once()
        mock_init_pool.assert_not_called()
        assert service.process_pool is mock_pool
        assert service._initialized is True

    @patch('src.services.vad.process_pool.get_global_vad_pool')
    @patch('src.services.vad.process_pool.initialize_global_vad_pool')
    def test_initialize_with_process_pool_not_exists(self, mock_init_pool, mock_get_pool):
        """测试初始化时进程池不存在"""
        # 模拟全局进程池不存在
        mock_pool = Mock()
        mock_get_pool.side_effect = VADProcessPoolError("未初始化")
        mock_init_pool.return_value = mock_pool

        service = VADService()
        service.initialize()

        mock_get_pool.assert_called_once()
        mock_init_pool.assert_called_once()
        assert service.process_pool is mock_pool
        assert service._initialized is True

    @patch('src.services.vad.process_pool.get_global_vad_pool')
    @patch('src.services.vad.process_pool.initialize_global_vad_pool')
    def test_detect_with_process_pool(self, mock_init_pool, mock_get_pool):
        """测试使用进程池进行检测"""
        # 模拟进程池
        mock_pool = Mock()
        mock_get_pool.return_value = mock_pool

        # 模拟检测结果
        expected_result = [(0, 100, False), (200, 300, False)]
        mock_pool.submit_and_wait.return_value = expected_result

        service = VADService()
        service.initialize()

        # 测试音频数据
        audio_data = np.zeros(16000, dtype=np.float32)  # 1秒音频

        # 执行检测
        result = service.detect(audio_data)

        # 验证结果
        assert result == expected_result
        mock_pool.submit_and_wait.assert_called_once()

    @patch('src.services.vad.process_pool.get_global_vad_pool')
    def test_detect_with_process_pool_timeout(self, mock_get_pool):
        """测试进程池检测超时"""
        # 模拟进程池
        mock_pool = Mock()
        mock_get_pool.return_value = mock_pool

        # 模拟超时
        mock_pool.submit_and_wait.side_effect = VADProcessPoolError("任务超时")

        service = VADService()
        service.initialize()

        # 测试音频数据
        audio_data = np.zeros(16000, dtype=np.float32)

        # 执行检测，应该抛出异常
        with pytest.raises(VADProcessPoolError, match="任务超时"):
            service.detect(audio_data, timeout=1.0)


class TestVADServiceTraditionalMode:
    """VAD 服务传统模式测试类"""

    @patch('src.services.vad.load_silero_vad')
    def test_initialize_traditional_mode(self, mock_load_vad):
        """测试传统模式初始化"""
        # 模拟 VAD 模型
        mock_model = Mock()
        mock_load_vad.return_value = mock_model

        config = VADConfig(use_process_pool=False)
        service = VADService(config)
        service.initialize()

        mock_load_vad.assert_called_once()
        assert service.model is mock_model
        assert service._initialized is True

    @patch('src.services.vad.load_silero_vad')
    @patch('src.services.vad.torch')
    def test_detect_traditional_mode(self, mock_torch, mock_load_vad):
        """测试传统模式检测"""
        # 模拟 VAD 模型
        mock_model = Mock()
        mock_load_vad.return_value = mock_model

        # 模拟 torch
        mock_tensor = Mock()
        mock_tensor.unsqueeze.return_value = mock_tensor
        mock_tensor.to.return_value = mock_tensor
        mock_torch.from_numpy.return_value = mock_tensor
        mock_torch.zeros.return_value = Mock()
        mock_torch.cat.return_value = mock_tensor
        mock_torch.cuda.is_available.return_value = False
        mock_torch.device.return_value = "cpu"

        # 模拟模型输出
        mock_output = Mock()
        mock_output.cpu.return_value = mock_output
        mock_output.numpy.return_value = np.zeros((1, 512))
        mock_model.return_value = mock_output

        config = VADConfig(use_process_pool=False)
        service = VADService(config)
        service.initialize()

        # 测试音频数据
        audio_data = np.zeros(1024, dtype=np.float32)  # 正好2个块

        # 执行检测
        result = service.detect(audio_data)

        # 验证结果
        assert isinstance(result, list)
        # 静音音频应该没有检测到语音片段
        assert len(result) == 0

    @patch('src.services.vad.load_silero_vad')
    def test_detect_invalid_audio(self, mock_load_vad):
        """测试无效音频数据"""
        # 模拟 VAD 模型
        mock_model = Mock()
        mock_load_vad.return_value = mock_model

        config = VADConfig(use_process_pool=False)
        service = VADService(config)
        service.initialize()

        # 测试无效音频形状
        invalid_audio = np.zeros((10, 10), dtype=np.float32)  # 二维数组

        with pytest.raises(ValueError, match="音频数据必须为一维数组"):
            service.detect(invalid_audio)

        # 测试无效采样率
        valid_audio = np.zeros(1000, dtype=np.float32)

        with pytest.raises(ValueError, match="采样率必须为 16000 Hz"):
            service.detect(valid_audio, sample_rate=8000)


class TestVADServiceRealtimeStatus:
    """VAD 服务实时状态测试类"""

    @pytest.mark.asyncio
    async def test_detect_realtime_status_no_buffer(self):
        """测试实时状态检测（缓冲区不足）"""
        service = VADService(VADConfig(use_process_pool=False))

        # 模拟初始化
        service._initialized = True

        # 测试音频数据（不足512个样本）
        audio_data = np.zeros(256, dtype=np.float32)

        # 执行实时状态检测
        result = await service.detect_realtime_status(
            connection_id="test-conn",
            audio_data=audio_data
        )

        # 缓冲区不足，应该返回 None
        assert result is None

    @pytest.mark.asyncio
    @patch('src.services.vad.load_silero_vad')
    @patch('src.services.vad.torch')
    async def test_detect_realtime_status_with_buffer(self, mock_torch, mock_load_vad):
        """测试实时状态检测（有足够缓冲区）"""
        # 模拟 VAD 模型
        mock_model = Mock()
        mock_load_vad.return_value = mock_model

        # 模拟 torch
        mock_tensor = Mock()
        mock_tensor.unsqueeze.return_value = mock_tensor
        mock_tensor.to.return_value = mock_tensor
        mock_torch.from_numpy.return_value = mock_tensor
        mock_torch.empty.return_value = Mock()
        mock_torch.cat.return_value = mock_tensor
        mock_torch.cuda.is_available.return_value = False
        mock_torch.device.return_value = "cpu"

        # 模拟模型输出
        mock_output = Mock()
        mock_output.cpu.return_value = mock_output
        mock_output.numpy.return_value = np.array([[0.8]])  # 高语音概率
        mock_model.return_value = mock_output

        # 模拟状态管理器
        mock_state_manager = Mock()
        mock_state_manager.update.return_value = VADStatusEvent(
            state=VADState.ACTIVE,
            confidence=0.8,
            timestamp_ms=1000,
            connection_id="test-conn"
        )

        # 模拟发布器
        mock_publisher = AsyncMock()
        mock_publisher.publish_event = AsyncMock()

        config = VADConfig(use_process_pool=False)
        service = VADService(config)
        service._initialized = True
        service.model = mock_model
        service.publisher = mock_publisher
        service.state_managers["test-conn"] = mock_state_manager

        # 测试音频数据（足够512个样本）
        audio_data = np.zeros(512, dtype=np.float32)

        # 执行实时状态检测
        result = await service.detect_realtime_status(
            connection_id="test-conn",
            audio_data=audio_data,
            timestamp_ms=1000
        )

        # 验证结果
        assert result is not None
        assert result.state == VADState.ACTIVE
        assert result.confidence == 0.8
        mock_publisher.publish_event.assert_called_once()

    @pytest.mark.asyncio
    async def test_subscribe_and_unsubscribe(self):
        """测试订阅和取消订阅"""
        # 模拟发布器
        mock_publisher = AsyncMock()
        mock_publisher.subscribe = AsyncMock()
        mock_publisher.unsubscribe = AsyncMock()

        service = VADService()
        service.publisher = mock_publisher

        # 模拟 WebSocket
        mock_websocket = Mock()

        # 测试订阅
        await service.subscribe_to_vad_status(
            connection_id="test-conn",
            websocket=mock_websocket,
            event_types=["active", "inactive"]
        )

        mock_publisher.subscribe.assert_called_once_with(
            connection_id="test-conn",
            websocket=mock_websocket,
            event_types=["active", "inactive"],
            metadata=None
        )

        # 测试取消订阅
        await service.unsubscribe_from_vad_status("test-conn")
        mock_publisher.unsubscribe.assert_called_once_with("test-conn")


class TestVADServiceConnectionManagement:
    """VAD 服务连接管理测试类"""

    def test_get_connection_state_manager(self):
        """测试获取连接状态管理器"""
        service = VADService()

        # 添加测试状态管理器
        mock_state_manager = Mock()
        service.state_managers["test-conn"] = mock_state_manager

        # 获取存在的连接
        result = service.get_connection_state_manager("test-conn")
        assert result is mock_state_manager

        # 获取不存在的连接
        result = service.get_connection_state_manager("nonexistent")
        assert result is None

    def test_remove_connection_state_manager(self):
        """测试移除连接状态管理器"""
        service = VADService()

        # 添加测试状态管理器和缓冲区
        mock_state_manager = Mock()
        service.state_managers["test-conn"] = mock_state_manager
        service.realtime_buffers["test-conn"] = Mock()

        # 移除连接
        service.remove_connection_state_manager("test-conn")

        # 验证已移除
        assert "test-conn" not in service.state_managers
        assert "test-conn" not in service.realtime_buffers

        # 移除不存在的连接（应该不报错）
        service.remove_connection_state_manager("nonexistent")

    def test_close(self):
        """测试关闭服务"""
        # 模拟模型
        mock_model = Mock()
        mock_model.cpu.return_value = mock_model

        service = VADService(VADConfig(use_process_pool=False))
        service.model = mock_model
        service._initialized = True

        # 添加一些测试数据
        service.state_managers["conn1"] = Mock()
        service.realtime_buffers["conn1"] = Mock()

        # 关闭服务
        service.close()

        # 验证资源已清理
        assert service.model is None
        assert len(service.state_managers) == 0
        assert len(service.realtime_buffers) == 0
        assert not service._initialized


if __name__ == "__main__":
    pytest.main([__file__, "-v"])