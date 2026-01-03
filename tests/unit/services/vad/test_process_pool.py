"""
VAD 进程池管理器单元测试。
"""

import pytest
import numpy as np
import time
from unittest.mock import Mock, patch, MagicMock

from src.services.vad.process_pool import (
    VADProcessPoolManager,
    VADProcessPoolError,
    get_global_vad_pool,
    initialize_global_vad_pool,
    shutdown_global_vad_pool
)


class TestVADProcessPoolManager:
    """VAD 进程池管理器测试类"""

    def test_initialization(self):
        """测试进程池初始化"""
        pool = VADProcessPoolManager(
            num_workers=2,
            queue_size=10,
            model_path="test/path",
            threshold=0.5,
            min_speech_duration_ms=250,
            min_silence_duration_ms=100,
            speech_pad_ms=30,
            sample_rate=16000
        )

        assert pool.num_workers == 2
        assert pool.queue_size == 10
        assert pool.name == "VADProcessPool"
        assert not pool.running

    def test_start_and_stop(self):
        """测试进程池启动和停止"""
        pool = VADProcessPoolManager(num_workers=1, queue_size=5)

        # 启动进程池
        pool.start()
        assert pool.running
        assert len(pool.workers) == 1

        # 停止进程池
        pool.stop()
        assert not pool.running
        assert len(pool.workers) == 0

    def test_submit_vad_task_invalid_audio(self):
        """测试提交无效音频数据"""
        pool = VADProcessPoolManager(num_workers=1, queue_size=5)
        pool.start()

        # 测试无效音频形状
        invalid_audio = np.zeros((10, 10))  # 二维数组
        with pytest.raises(ValueError, match="音频数据必须为一维数组"):
            pool.submit_vad_task(invalid_audio)

        # 测试无效采样率
        valid_audio = np.zeros(1000, dtype=np.float32)
        with pytest.raises(ValueError, match="采样率必须为 16000 Hz"):
            pool.submit_vad_task(valid_audio, sample_rate=8000)

        pool.stop()

    @patch('src.services.vad.process_pool.torch')
    @patch('src.services.vad.process_pool.load_silero_vad')
    def test_worker_function_success(self, mock_load_model, mock_torch):
        """测试工作进程函数成功处理"""
        # 模拟模型
        mock_model = Mock()
        mock_model.eval.return_value = None
        mock_model.to.return_value = mock_model
        mock_load_model.return_value = mock_model

        # 模拟 torch 设备
        mock_torch.device.return_value = "cpu"
        mock_torch.cuda.is_available.return_value = False
        mock_torch.from_numpy.return_value = Mock()
        mock_torch.zeros.return_value = Mock()
        mock_torch.cat.return_value = Mock()

        # 创建配置
        config = {
            "model_path": "test/path",
            "threshold": 0.5,
            "min_speech_duration_ms": 250,
            "min_silence_duration_ms": 100,
            "speech_pad_ms": 30,
            "sample_rate": 16000
        }

        # 创建进程池管理器实例以获取工作函数
        pool = VADProcessPoolManager(num_workers=1, queue_size=5, **config)
        worker_func = pool._create_worker_function(config)

        # 准备测试数据
        audio_data = np.zeros(1024, dtype=np.float32)  # 正好2个块
        task_data = {
            "audio_data": audio_data.tolist(),
            "sample_rate": 16000
        }

        # 模拟模型输出
        mock_model.return_value = Mock()
        mock_model.return_value.cpu.return_value = Mock()
        mock_model.return_value.cpu.return_value.numpy.return_value = np.zeros((1, 512))

        # 执行工作函数
        result = worker_func(task_data)

        # 验证结果
        assert isinstance(result, list)
        # 由于是静音音频，应该没有检测到语音片段
        assert len(result) == 0

    @patch('src.services.vad.process_pool.torch')
    @patch('src.services.vad.process_pool.load_silero_vad')
    def test_worker_function_model_load_failure(self, mock_load_model, mock_torch):
        """测试工作进程函数模型加载失败"""
        # 模拟模型加载失败
        mock_load_model.side_effect = Exception("Model load failed")

        # 创建配置
        config = {
            "model_path": "test/path",
            "threshold": 0.5,
            "min_speech_duration_ms": 250,
            "min_silence_duration_ms": 100,
            "speech_pad_ms": 30,
            "sample_rate": 16000
        }

        # 创建进程池管理器实例以获取工作函数
        pool = VADProcessPoolManager(num_workers=1, queue_size=5, **config)
        worker_func = pool._create_worker_function(config)

        # 准备测试数据
        audio_data = np.zeros(512, dtype=np.float32)
        task_data = {
            "audio_data": audio_data.tolist(),
            "sample_rate": 16000
        }

        # 执行工作函数，应该抛出异常
        with pytest.raises(RuntimeError, match="VAD 模型加载失败"):
            worker_func(task_data)

    def test_submit_and_wait_timeout(self):
        """测试提交任务并等待超时"""
        pool = VADProcessPoolManager(num_workers=1, queue_size=5)
        pool.start()

        # 提交任务但不处理，应该超时
        audio_data = np.zeros(512, dtype=np.float32)

        with pytest.raises(VADProcessPoolError, match="VAD 任务超时"):
            pool.submit_and_wait(audio_data, timeout=0.1)  # 很短的超时时间

        pool.stop()

    def test_get_stats(self):
        """测试获取统计信息"""
        pool = VADProcessPoolManager(num_workers=2, queue_size=10)
        pool.start()

        stats = pool.get_stats()

        assert "running" in stats
        assert "num_workers" in stats
        assert stats["num_workers"] == 2
        assert stats["running"] is True
        assert "pending_tasks" in stats
        assert "completed_results" in stats

        pool.stop()


class TestGlobalVADProcessPool:
    """全局 VAD 进程池测试类"""

    def test_global_pool_not_initialized(self):
        """测试全局进程池未初始化"""
        # 确保全局进程池未初始化
        with pytest.raises(VADProcessPoolError, match="全局 VAD 进程池未初始化"):
            get_global_vad_pool()

    def test_initialize_and_shutdown_global_pool(self):
        """测试初始化和关闭全局进程池"""
        # 初始化全局进程池
        pool = initialize_global_vad_pool(
            num_workers=1,
            queue_size=5,
            model_path="test/path",
            threshold=0.5
        )

        assert pool is not None
        assert pool.running

        # 获取全局进程池
        global_pool = get_global_vad_pool()
        assert global_pool is pool

        # 关闭全局进程池
        shutdown_global_vad_pool()

        # 验证全局进程池已关闭
        with pytest.raises(VADProcessPoolError, match="全局 VAD 进程池未初始化"):
            get_global_vad_pool()

    def test_double_initialization(self):
        """测试重复初始化全局进程池"""
        # 第一次初始化
        pool1 = initialize_global_vad_pool(num_workers=1, queue_size=5)

        # 第二次初始化应该返回同一个实例
        pool2 = initialize_global_vad_pool(num_workers=2, queue_size=10)

        assert pool1 is pool2
        assert pool1.num_workers == 1  # 应该保持第一次的配置

        # 清理
        shutdown_global_vad_pool()


class TestVADProcessPoolIntegration:
    """VAD 进程池集成测试"""

    @pytest.mark.skip(reason="需要实际的 VAD 模型，仅在有模型时运行")
    def test_real_vad_processing(self):
        """测试真实的 VAD 处理（需要 VAD 模型）"""
        # 这个测试需要实际的 VAD 模型权重
        # 在 CI/CD 环境中可以跳过，在开发环境中运行

        pool = VADProcessPoolManager(
            num_workers=2,
            queue_size=10,
            model_path="weights/silero-vad/",
            threshold=0.3  # 较低的阈值以便检测
        )

        pool.start()

        try:
            # 生成测试音频（正弦波模拟语音）
            sample_rate = 16000
            duration = 0.5  # 0.5秒
            t = np.linspace(0, duration, int(sample_rate * duration))
            audio_data = 0.5 * np.sin(2 * np.pi * 440 * t)  # 440Hz 正弦波

            # 提交任务
            task_id = pool.submit_vad_task(audio_data, sample_rate)

            # 获取结果（带超时）
            result = pool.get_vad_result(task_id, timeout=5.0)

            # 验证结果
            assert result is not None
            assert isinstance(result, list)

            # 正弦波应该被检测为语音
            # 注意：实际检测结果取决于 VAD 模型

        finally:
            pool.stop()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])