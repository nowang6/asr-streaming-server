"""
VAD 进程池管理器。

支持多实例并发处理 VAD 任务，每个工作进程独立加载 VAD 模型，
实现进程间无共享状态，提高并发处理能力。
"""

import os
import numpy as np
from typing import Any, Dict, List, Optional, Tuple
import torch

from src.services import ProcessPoolManager, ProcessPoolError
from src.utils.logging import get_logger

logger = get_logger(__name__)


class VADProcessPoolError(ProcessPoolError):
    """VAD 进程池错误"""
    pass


class VADProcessPoolManager(ProcessPoolManager):
    """
    VAD 进程池管理器。

    管理多个 VAD 工作进程，每个进程独立加载 Silero-VAD 模型，
    处理音频数据并返回语音检测结果。
    """

    def __init__(
        self,
        num_workers: int = 4,
        queue_size: int = 100,
        worker_timeout: int = 30,
        model_path: str = "weights/silero-vad/",
        threshold: float = 0.5,
        min_speech_duration_ms: int = 250,
        min_silence_duration_ms: int = 100,
        speech_pad_ms: int = 30,
        sample_rate: int = 16000
    ):
        """
        初始化 VAD 进程池管理器。

        Args:
            num_workers: 工作进程数量（根据 CPU 核心数调整）
            queue_size: 任务队列大小
            worker_timeout: 工作进程启动超时（秒）
            model_path: VAD 模型路径
            threshold: 语音检测阈值
            min_speech_duration_ms: 最小语音持续时间（毫秒）
            min_silence_duration_ms: 最小静音持续时间（毫秒）
            speech_pad_ms: 语音填充（毫秒）
            sample_rate: 采样率（Hz）
        """
        self.model_path = model_path
        self.threshold = threshold
        self.min_speech_duration_ms = min_speech_duration_ms
        self.min_silence_duration_ms = min_silence_duration_ms
        self.speech_pad_ms = speech_pad_ms
        self.sample_rate = sample_rate

        # 工作进程配置
        worker_config = {
            "model_path": model_path,
            "threshold": threshold,
            "min_speech_duration_ms": min_speech_duration_ms,
            "min_silence_duration_ms": min_silence_duration_ms,
            "speech_pad_ms": speech_pad_ms,
            "sample_rate": sample_rate
        }

        # 初始化父类，传入工作函数和配置
        super().__init__(
            worker_func=self._create_worker_function(worker_config),
            num_workers=num_workers,
            queue_size=queue_size,
            worker_timeout=worker_timeout,
            name="VADProcessPool"
        )

        logger.info(
            f"VAD 进程池初始化，工作进程数: {num_workers}, "
            f"队列大小: {queue_size}, 阈值: {threshold}"
        )

    def _create_worker_function(self, config: Dict[str, Any]):
        """
        创建工作进程函数。

        返回一个闭包函数，该函数会在每个工作进程中初始化 VAD 模型，
        并处理传入的音频数据。

        Args:
            config: VAD 配置字典

        Returns:
            工作进程函数
        """
        def worker_function(task_data: Dict[str, Any]) -> List[Tuple[int, int, bool]]:
            """
            工作进程函数。

            在每个工作进程中独立运行，处理 VAD 任务。

            Args:
                task_data: 任务数据，包含音频数据和元数据

            Returns:
                语音片段列表，每个元素为 (start_ms, end_ms, is_eou)
            """
            # 在工作进程中导入 VAD 模型（避免主进程导入冲突）
            from silero_vad import load_silero_vad

            # 获取任务数据
            audio_data = task_data.get("audio_data")
            sample_rate = task_data.get("sample_rate", config["sample_rate"])

            if audio_data is None:
                raise ValueError("音频数据不能为空")

            # 确保音频数据格式正确
            if not isinstance(audio_data, np.ndarray):
                audio_data = np.array(audio_data, dtype=np.float32)

            if len(audio_data.shape) != 1:
                raise ValueError(f"音频数据必须为一维数组，当前形状: {audio_data.shape}")

            if sample_rate != config["sample_rate"]:
                raise ValueError(
                    f"采样率必须为 {config['sample_rate']} Hz，当前为 {sample_rate} Hz"
                )

            # 在工作进程中初始化 VAD 模型
            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

            try:
                model = load_silero_vad()
                model = model.to(device)
                model.eval()
            except Exception as e:
                raise RuntimeError(f"VAD 模型加载失败: {str(e)}")

            try:
                # 转换为 torch tensor
                audio_tensor = torch.from_numpy(audio_data).float()

                # Silero-VAD 要求固定长度的输入（512 个样本 for 16000 Hz）
                # 将音频分块处理
                vad_chunk_size = 512
                all_speech_probs = []

                for i in range(0, len(audio_tensor), vad_chunk_size):
                    chunk = audio_tensor[i:i + vad_chunk_size]

                    # 如果最后一块不足 512 个样本，用零填充
                    if len(chunk) < vad_chunk_size:
                        padding = torch.zeros(vad_chunk_size - len(chunk))
                        chunk = torch.cat([chunk, padding])

                    # 移动到设备并添加 batch 维度
                    chunk = chunk.unsqueeze(0).to(device)

                    # 使用 VAD 模型检测
                    with torch.no_grad():
                        speech_prob = model(chunk, sample_rate).cpu().numpy()
                        all_speech_probs.append(speech_prob)

                # 合并所有块的检测结果
                if all_speech_probs:
                    speech_probs = np.concatenate(all_speech_probs, axis=1)
                    # 模型输出长度可能不等于输入长度（可能经过下采样）
                    # 截取或填充到实际音频长度
                    actual_output_length = speech_probs.shape[1]
                    if actual_output_length < len(audio_data):
                        # 输出长度小于音频长度，用最后一个值填充
                        last_value = speech_probs[0, -1] if actual_output_length > 0 else 0.0
                        padding = np.full((1, len(audio_data) - actual_output_length), last_value)
                        speech_probs = np.concatenate([speech_probs, padding], axis=1)
                    elif actual_output_length > len(audio_data):
                        # 输出长度大于音频长度，截取
                        speech_probs = speech_probs[:, :len(audio_data)]
                else:
                    speech_probs = np.zeros((1, len(audio_data)), dtype=np.float32)

                # 应用阈值检测语音片段
                speech_mask = speech_probs > config["threshold"]
                segments = self._mask_to_segments(speech_mask, sample_rate, config)

                # 合并相邻片段并应用持续时间约束
                merged_segments = self._merge_segments(segments, sample_rate, config)

                # 转换为毫秒并添加 is_eou 标记
                result = []
                for start_sample, end_sample in merged_segments:
                    start_ms = int(start_sample * 1000 / sample_rate)
                    end_ms = int(end_sample * 1000 / sample_rate)
                    # TODO: 实现 EOU（话语端点）检测逻辑
                    is_eou = False
                    result.append((start_ms, end_ms, is_eou))

                return result

            except Exception as e:
                raise RuntimeError(f"VAD 检测失败: {str(e)}")

        # 为工作函数添加辅助方法
        worker_function._mask_to_segments = self._mask_to_segments
        worker_function._merge_segments = self._merge_segments

        return worker_function

    @staticmethod
    def _mask_to_segments(
        speech_mask: np.ndarray,
        sample_rate: int,
        config: Dict[str, Any]
    ) -> List[Tuple[int, int]]:
        """
        将语音掩码转换为片段列表。

        Args:
            speech_mask: 语音概率掩码，形状为 (1, samples)
            sample_rate: 采样率
            config: VAD 配置

        Returns:
            片段列表，每个元素为 (start_sample, end_sample)
        """
        segments = []
        mask = speech_mask[0]  # 移除 batch 维度

        in_speech = False
        start_sample = 0

        for i, is_speech in enumerate(mask):
            if is_speech and not in_speech:
                # 进入语音区域
                start_sample = i
                in_speech = True
            elif not is_speech and in_speech:
                # 离开语音区域
                end_sample = i
                segments.append((start_sample, end_sample))
                in_speech = False

        # 处理最后一个片段
        if in_speech:
            segments.append((start_sample, len(mask)))

        return segments

    @staticmethod
    def _merge_segments(
        segments: List[Tuple[int, int]],
        sample_rate: int,
        config: Dict[str, Any]
    ) -> List[Tuple[int, int]]:
        """
        合并相邻的语音片段并应用持续时间约束。

        Args:
            segments: 原始片段列表
            sample_rate: 采样率
            config: VAD 配置

        Returns:
            合并后的片段列表
        """
        if not segments:
            return []

        # 计算最小样本数
        min_speech_samples = int(
            config["min_speech_duration_ms"] * sample_rate / 1000
        )
        min_silence_samples = int(
            config["min_silence_duration_ms"] * sample_rate / 1000
        )
        speech_pad_samples = int(
            config["speech_pad_ms"] * sample_rate / 1000
        )

        # 合并相邻片段（如果间隔小于最小静音持续时间）
        merged = []
        current_start, current_end = segments[0]

        for next_start, next_end in segments[1:]:
            gap = next_start - current_end
            if gap < min_silence_samples:
                # 合并片段
                current_end = next_end
            else:
                # 保存当前片段
                merged.append((current_start, current_end))
                current_start, current_end = next_start, next_end

        # 添加最后一个片段
        merged.append((current_start, current_end))

        # 应用最小语音持续时间约束
        filtered = []
        for start, end in merged:
            duration = end - start
            if duration >= min_speech_samples:
                # 添加填充
                start = max(0, start - speech_pad_samples)
                end = min(end + speech_pad_samples, end)  # 注意：这里应该是音频总长度，但我们现在不知道
                filtered.append((start, end))

        return filtered

    def submit_vad_task(
        self,
        audio_data: np.ndarray,
        sample_rate: int = 16000,
        priority: int = 0
    ) -> str:
        """
        提交 VAD 任务。

        Args:
            audio_data: 音频数据，形状为 (samples,)， dtype=np.float32，范围 [-1.0, 1.0]
            sample_rate: 音频采样率，必须为 16000 Hz
            priority: 任务优先级（数字越小优先级越高）

        Returns:
            任务ID
        """
        # 验证音频数据
        if not isinstance(audio_data, np.ndarray):
            raise ValueError("音频数据必须是 numpy 数组")

        if len(audio_data.shape) != 1:
            raise ValueError(f"音频数据必须为一维数组，当前形状: {audio_data.shape}")

        if sample_rate != self.sample_rate:
            raise ValueError(f"采样率必须为 {self.sample_rate} Hz，当前为 {sample_rate} Hz")

        # 准备任务数据
        task_data = {
            "audio_data": audio_data.tolist(),  # 转换为列表以便序列化
            "sample_rate": sample_rate
        }

        # 提交任务
        task_id = self.submit(task_data, priority)

        logger.debug(f"提交 VAD 任务: {task_id}", extra={"task_id": task_id})
        return task_id

    def get_vad_result(
        self,
        task_id: str,
        timeout: Optional[float] = None
    ) -> Optional[List[Tuple[int, int, bool]]]:
        """
        获取 VAD 任务结果。

        Args:
            task_id: 任务ID
            timeout: 超时时间（秒）

        Returns:
            语音片段列表，每个元素为 (start_ms, end_ms, is_eou)
            如果超时返回 None
        """
        result = self.get_result(task_id, timeout)

        if result is None:
            return None

        if result.error:
            raise VADProcessPoolError(f"VAD 任务失败: {result.error}")

        return result.data

    def submit_and_wait(
        self,
        audio_data: np.ndarray,
        sample_rate: int = 16000,
        timeout: Optional[float] = 5.0
    ) -> List[Tuple[int, int, bool]]:
        """
        提交 VAD 任务并等待结果（便捷方法）。

        Args:
            audio_data: 音频数据
            sample_rate: 音频采样率
            timeout: 超时时间（秒）

        Returns:
            语音片段列表

        Raises:
            VADProcessPoolError: 如果任务失败或超时
        """
        task_id = self.submit_vad_task(audio_data, sample_rate)
        result = self.get_vad_result(task_id, timeout)

        if result is None:
            raise VADProcessPoolError(f"VAD 任务超时: {task_id}")

        return result


# 全局 VAD 进程池实例
_global_vad_pool: Optional[VADProcessPoolManager] = None


def get_global_vad_pool() -> VADProcessPoolManager:
    """
    获取全局 VAD 进程池实例。

    Returns:
        全局 VAD 进程池实例
    """
    global _global_vad_pool

    if _global_vad_pool is None:
        raise VADProcessPoolError("全局 VAD 进程池未初始化")

    return _global_vad_pool


def initialize_global_vad_pool(
    num_workers: int = 4,
    queue_size: int = 100,
    **kwargs
) -> VADProcessPoolManager:
    """
    初始化全局 VAD 进程池。

    Args:
        num_workers: 工作进程数量
        queue_size: 任务队列大小
        **kwargs: 其他 VAD 配置参数

    Returns:
        初始化的全局 VAD 进程池实例
    """
    global _global_vad_pool

    if _global_vad_pool is not None:
        logger.warning("全局 VAD 进程池已经初始化")
        return _global_vad_pool

    _global_vad_pool = VADProcessPoolManager(
        num_workers=num_workers,
        queue_size=queue_size,
        **kwargs
    )

    # 启动进程池
    _global_vad_pool.start()

    logger.info(f"全局 VAD 进程池初始化完成，工作进程数: {num_workers}")
    return _global_vad_pool


def shutdown_global_vad_pool(timeout: int = 30) -> None:
    """
    关闭全局 VAD 进程池。

    Args:
        timeout: 停止超时时间（秒）
    """
    global _global_vad_pool

    if _global_vad_pool is not None:
        _global_vad_pool.stop(timeout)
        _global_vad_pool = None
        logger.info("全局 VAD 进程池已关闭")


# 导出类
__all__ = [
    "VADProcessPoolManager",
    "VADProcessPoolError",
    "get_global_vad_pool",
    "initialize_global_vad_pool",
    "shutdown_global_vad_pool"
]