"""
VAD（语音活动检测）服务。

使用进程池和 Silero-VAD 模型检测音频中的语音片段，支持多实例并发处理。
"""

import os
import numpy as np
from typing import List, Optional, Tuple, Dict, Any
from dataclasses import dataclass

import torch
from src.config import settings
from src.utils.logging import get_logger

from .state_manager import VADStateManager, VADStateConfig
from .publisher import get_global_publisher
from .process_pool import (
    VADProcessPoolManager,
    VADProcessPoolError,
    get_global_vad_pool,
    initialize_global_vad_pool,
    shutdown_global_vad_pool
)
from src.models.vad_status import VADStatusEvent

logger = get_logger(__name__)


@dataclass
class VADConfig:
    """VAD 配置"""
    model_path: str = "weights/silero-vad/"
    threshold: float = 0.5  # 语音检测阈值
    min_speech_duration_ms: int = 250  # 最小语音持续时间（毫秒）
    min_silence_duration_ms: int = 100  # 最小静音持续时间（毫秒）
    speech_pad_ms: int = 30  # 语音填充（毫秒）
    sample_rate: int = 16000  # 采样率（Hz）
    use_process_pool: bool = True  # 是否使用进程池
    process_pool_workers: int = 4  # 进程池工作进程数
    process_pool_queue_size: int = 100  # 进程池队列大小


class VADService:
    """
    VAD 服务类。

    使用进程池和 Silero-VAD 模型检测音频中的语音片段，
    支持多实例并发处理，提高系统吞吐量。
    """

    def __init__(self, config: Optional[VADConfig] = None):
        """
        初始化 VAD 服务。

        Args:
            config: VAD 配置，如果为 None 则使用默认配置
        """
        self.config = config or VADConfig()

        # 进程池相关
        self.use_process_pool = self.config.use_process_pool
        self.process_pool: Optional[VADProcessPoolManager] = None

        # 传统模式（不使用进程池）的成员变量
        self.model = None
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self._initialized = False

        # 状态管理
        self.state_managers: Dict[str, VADStateManager] = {}
        self.publisher = get_global_publisher()

        # 实时检测缓冲区（每个连接一个）
        self.realtime_buffers: Dict[str, torch.Tensor] = {}

        # VAD 模型要求的固定块大小
        self.vad_chunk_size = 512  # 16000 Hz 采样率需要 512 个样本

        logger.info(
            f"VAD 服务初始化，使用进程池: {self.use_process_pool}, "
            f"设备: {self.device}"
        )

    def initialize(self) -> None:
        """初始化 VAD 服务"""
        if self._initialized:
            return

        try:
            if self.use_process_pool:
                # 使用进程池模式
                logger.info("初始化 VAD 进程池")

                # 尝试获取全局进程池，如果不存在则创建
                try:
                    self.process_pool = get_global_vad_pool()
                    logger.info("使用已存在的全局 VAD 进程池")
                except VADProcessPoolError:
                    # 初始化全局进程池
                    self.process_pool = initialize_global_vad_pool(
                        num_workers=self.config.process_pool_workers,
                        queue_size=self.config.process_pool_queue_size,
                        model_path=self.config.model_path,
                        threshold=self.config.threshold,
                        min_speech_duration_ms=self.config.min_speech_duration_ms,
                        min_silence_duration_ms=self.config.min_silence_duration_ms,
                        speech_pad_ms=self.config.speech_pad_ms,
                        sample_rate=self.config.sample_rate
                    )
                    logger.info(f"创建新的全局 VAD 进程池，工作进程数: {self.config.process_pool_workers}")
            else:
                # 传统模式：直接加载模型
                logger.info("加载 VAD 模型（传统模式）")

                # 动态导入 silero_vad 以避免未安装时的导入错误
                from silero_vad import load_silero_vad

                # 加载模型（参考测试文件，使用无参数调用）
                self.model = load_silero_vad()
                self.model = self.model.to(self.device)
                self.model.eval()

            self._initialized = True
            logger.info("VAD 服务初始化成功")
        except Exception as e:
            logger.error(f"VAD 服务初始化失败: {str(e)}")
            raise

    def detect(
        self,
        audio_data: np.ndarray,
        sample_rate: int = 16000,
        timeout: Optional[float] = 5.0
    ) -> List[Tuple[int, int, bool]]:
        """
        检测音频中的语音片段。

        Args:
            audio_data: 音频数据，形状为 (samples,)， dtype=np.float32，范围 [-1.0, 1.0]
            sample_rate: 音频采样率，必须为 16000 Hz
            timeout: 超时时间（秒），仅在使用进程池时有效

        Returns:
            语音片段列表，每个元素为 (start_ms, end_ms, is_eou)
            start_ms: 开始时间（毫秒）
            end_ms: 结束时间（毫秒）
            is_eou: 是否标记为话语端点（暂时都为 False，EOU 检测需要额外逻辑）
        """
        if not self._initialized:
            self.initialize()

        if sample_rate != self.config.sample_rate:
            raise ValueError(f"采样率必须为 {self.config.sample_rate} Hz，当前为 {sample_rate} Hz")

        if len(audio_data.shape) != 1:
            raise ValueError(f"音频数据必须为一维数组，当前形状: {audio_data.shape}")

        try:
            if self.use_process_pool and self.process_pool:
                # 使用进程池模式
                logger.debug(f"使用进程池处理 VAD 任务，音频长度: {len(audio_data)/sample_rate:.2f}s")

                # 提交任务到进程池
                result = self.process_pool.submit_and_wait(
                    audio_data=audio_data,
                    sample_rate=sample_rate,
                    timeout=timeout
                )

                logger.debug(
                    f"VAD 检测完成（进程池模式），音频长度: {len(audio_data)/sample_rate:.2f}s，"
                    f"检测到 {len(result)} 个语音片段"
                )

                return result
            else:
                # 传统模式：直接处理
                logger.debug(f"使用传统模式处理 VAD 任务，音频长度: {len(audio_data)/sample_rate:.2f}s")

                # 转换为 torch tensor
                audio_tensor = torch.from_numpy(audio_data).float()

                # Silero-VAD 要求固定长度的输入（512 个样本 for 16000 Hz）
                # 将音频分块处理
                all_speech_probs = []
                chunk_size = self.vad_chunk_size

                for i in range(0, len(audio_tensor), chunk_size):
                    chunk = audio_tensor[i:i + chunk_size]

                    # 如果最后一块不足 512 个样本，用零填充
                    if len(chunk) < chunk_size:
                        padding = torch.zeros(chunk_size - len(chunk))
                        chunk = torch.cat([chunk, padding])

                    # 移动到设备并添加 batch 维度
                    chunk = chunk.unsqueeze(0).to(self.device)

                    # 使用 VAD 模型检测
                    with torch.no_grad():
                        speech_prob = self.model(chunk, sample_rate).cpu().numpy()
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
                speech_mask = speech_probs > self.config.threshold
                segments = self._mask_to_segments(speech_mask, sample_rate)

                # 合并相邻片段并应用持续时间约束
                merged_segments = self._merge_segments(segments, sample_rate)

                # 转换为毫秒并添加 is_eou 标记
                result = []
                for start_sample, end_sample in merged_segments:
                    start_ms = int(start_sample * 1000 / sample_rate)
                    end_ms = int(end_sample * 1000 / sample_rate)
                    # TODO: 实现 EOU（话语端点）检测逻辑
                    is_eou = False
                    result.append((start_ms, end_ms, is_eou))

                logger.debug(
                    f"VAD 检测完成（传统模式），音频长度: {len(audio_data)/sample_rate:.2f}s，"
                    f"检测到 {len(result)} 个语音片段"
                )

                return result

        except Exception as e:
            logger.error(f"VAD 检测失败: {str(e)}", exc_info=True)
            raise

    def _mask_to_segments(
        self,
        speech_mask: np.ndarray,
        sample_rate: int
    ) -> List[Tuple[int, int]]:
        """
        将语音掩码转换为片段列表。

        Args:
            speech_mask: 语音概率掩码，形状为 (1, samples)
            sample_rate: 采样率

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

    def _merge_segments(
        self,
        segments: List[Tuple[int, int]],
        sample_rate: int
    ) -> List[Tuple[int, int]]:
        """
        合并相邻的语音片段并应用持续时间约束。

        Args:
            segments: 原始片段列表
            sample_rate: 采样率

        Returns:
            合并后的片段列表
        """
        if not segments:
            return []

        # 计算最小样本数
        min_speech_samples = int(
            self.config.min_speech_duration_ms * sample_rate / 1000
        )
        min_silence_samples = int(
            self.config.min_silence_duration_ms * sample_rate / 1000
        )
        speech_pad_samples = int(
            self.config.speech_pad_ms * sample_rate / 1000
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

    async def detect_realtime_status(
        self,
        connection_id: str,
        audio_data: np.ndarray,
        sample_rate: int = 16000,
        timestamp_ms: Optional[int] = None,
        audio_frame_index: Optional[int] = None,
        trace_id: Optional[str] = None
    ) -> Optional[VADStatusEvent]:
        """
        实时检测 VAD 状态。

        Args:
            connection_id: 连接 ID
            audio_data: 音频数据，形状为 (samples,)， dtype=np.float32，范围 [-1.0, 1.0]
            sample_rate: 音频采样率，必须为 16000 Hz
            timestamp_ms: 时间戳（毫秒）
            audio_frame_index: 音频帧索引
            trace_id: 追踪 ID

        Returns:
            VAD 状态事件（如果状态发生变化），否则为 None
        """
        if not self._initialized:
            self.initialize()

        # 实时检测需要直接使用模型，确保模型已加载
        # 即使使用进程池模式，实时检测也需要直接访问模型以获得低延迟
        if self.model is None:
            logger.info("为实时 VAD 检测加载模型（即使使用进程池模式）")
            try:
                # 动态导入 silero_vad 以避免未安装时的导入错误
                from silero_vad import load_silero_vad

                # 加载模型
                self.model = load_silero_vad()
                self.model = self.model.to(self.device)
                self.model.eval()
                logger.info("实时 VAD 模型加载成功")
            except Exception as e:
                logger.error(f"加载实时 VAD 模型失败: {str(e)}", exc_info=True)
                raise

        if sample_rate != self.config.sample_rate:
            raise ValueError(f"采样率必须为 {self.config.sample_rate} Hz，当前为 {sample_rate} Hz")

        if len(audio_data.shape) != 1:
            raise ValueError(f"音频数据必须为一维数组，当前形状: {audio_data.shape}")

        try:
            # 转换为 torch tensor
            audio_tensor = torch.from_numpy(audio_data).float()
            
            # 添加到缓冲区
            if connection_id not in self.realtime_buffers:
                self.realtime_buffers[connection_id] = torch.empty(0)
            
            self.realtime_buffers[connection_id] = torch.cat([
                self.realtime_buffers[connection_id],
                audio_tensor
            ])
            
            # 如果缓冲区不足 512 个样本，返回 None（等待更多数据）
            if len(self.realtime_buffers[connection_id]) < self.vad_chunk_size:
                return None
            
            # 取出一个完整的块进行处理
            vad_chunk = self.realtime_buffers[connection_id][:self.vad_chunk_size]
            self.realtime_buffers[connection_id] = self.realtime_buffers[connection_id][self.vad_chunk_size:]
            
            # 移动到设备并添加 batch 维度
            vad_chunk = vad_chunk.unsqueeze(0).to(self.device)
            
            # 使用 VAD 模型检测语音概率
            with torch.no_grad():
                speech_probability = self.model(vad_chunk, sample_rate).cpu().numpy()

            # 获取平均概率
            avg_probability = float(np.mean(speech_probability))

            # 获取或创建状态管理器
            if connection_id not in self.state_managers:
                state_config = VADStateConfig(
                    active_threshold=self.config.threshold,
                    # 其他配置使用默认值或基于 VADConfig 计算
                )
                self.state_managers[connection_id] = VADStateManager(
                    connection_id=connection_id,
                    config=state_config,
                    trace_id=trace_id
                )

            state_manager = self.state_managers[connection_id]

            # 更新状态
            status_event = state_manager.update(
                speech_probability=avg_probability,
                timestamp_ms=timestamp_ms,
                audio_frame_index=audio_frame_index
            )

            # 如果状态发生变化，发布事件
            if status_event:
                await self.publisher.publish_event(status_event)
                logger.debug(
                    f"VAD 状态变化检测到，连接: {connection_id}, "
                    f"状态: {status_event.state.value}, "
                    f"置信度: {status_event.confidence:.3f}"
                )

            return status_event

        except Exception as e:
            logger.error(f"实时 VAD 状态检测失败: {str(e)}", exc_info=True)
            raise

    def get_connection_state_manager(self, connection_id: str) -> Optional[VADStateManager]:
        """获取连接的状态管理器"""
        return self.state_managers.get(connection_id)

    def remove_connection_state_manager(self, connection_id: str) -> None:
        """移除连接的状态管理器"""
        if connection_id in self.state_managers:
            del self.state_managers[connection_id]
            logger.debug(f"移除连接 {connection_id} 的 VAD 状态管理器")
        
        # 同时清理缓冲区
        if connection_id in self.realtime_buffers:
            del self.realtime_buffers[connection_id]
            logger.debug(f"移除连接 {connection_id} 的 VAD 缓冲区")

    async def subscribe_to_vad_status(
        self,
        connection_id: str,
        websocket: Any,
        event_types: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """订阅 VAD 状态事件"""
        await self.publisher.subscribe(
            connection_id=connection_id,
            websocket=websocket,
            event_types=event_types,
            metadata=metadata
        )

    async def unsubscribe_from_vad_status(self, connection_id: str) -> None:
        """取消订阅 VAD 状态事件"""
        await self.publisher.unsubscribe(connection_id)

    def close(self) -> None:
        """关闭 VAD 服务，释放资源"""
        # 传统模式：释放模型资源
        if self.model is not None:
            # 从 GPU 移动到 CPU 以释放 GPU 内存
            self.model = self.model.cpu()
            torch.cuda.empty_cache() if torch.cuda.is_available() else None

        # 进程池模式：不关闭全局进程池（由其他服务管理）
        # 注意：我们不在这里关闭全局进程池，因为它可能被其他 VADService 实例使用
        # 全局进程池应该在应用程序退出时统一关闭

        # 清空状态管理器和缓冲区
        self.state_managers.clear()
        self.realtime_buffers.clear()

        self._initialized = False
        logger.info("VAD 服务已关闭")

    def __enter__(self):
        """上下文管理器入口"""
        self.initialize()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()


# 导出类
__all__ = [
    "VADService",
    "VADConfig",
    "VADStateManager",
    "VADStateConfig",
    "VADProcessPoolManager",
    "VADProcessPoolError",
    "get_global_vad_pool",
    "initialize_global_vad_pool",
    "shutdown_global_vad_pool"
]