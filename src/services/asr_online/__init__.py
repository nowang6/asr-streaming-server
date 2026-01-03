"""
在线 ASR 服务。

使用 Paraformer-online 模型进行流式语音识别。
"""

import os
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from uuid import uuid4

from funasr import AutoModel
from src.config import settings
from src.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ASROnlineConfig:
    """在线 ASR 配置"""
    model_path: str = "weights/Paraformer-online"
    model_revision: str = "v2.0.4"
    chunk_size: List[int] = None  # [0, 8, 0] 表示 480ms
    encoder_chunk_look_back: int = 4  # 编码器自注意力回看块数
    decoder_chunk_look_back: int = 1  # 解码器交叉注意力回看块数
    chunk_stride_samples: int = 7680  # 块步长（8 * 960 = 7680 样本，480ms @ 16kHz）
    sample_rate: int = 16000  # 采样率（Hz）
    device: str = "cuda"  # 设备：cuda 或 cpu


class ASROnlineService:
    """
    在线 ASR 服务类。

    使用 Paraformer-online 模型进行流式语音识别。
    支持多个并发连接，每个连接有独立的状态缓存。
    """

    def __init__(self, config: Optional[ASROnlineConfig] = None):
        """
        初始化在线 ASR 服务。

        Args:
            config: ASR 配置，如果为 None 则使用默认配置
        """
        self.config = config or ASROnlineConfig()
        if self.config.chunk_size is None:
            self.config.chunk_size = [0, 8, 0]  # 480ms

        self.model = None
        self._initialized = False

        # 连接状态缓存：connection_id -> cache dict
        self.connection_caches: Dict[str, Dict[str, Any]] = {}

        logger.info(f"在线 ASR 服务初始化，模型路径: {self.config.model_path}")

    def initialize(self) -> None:
        """初始化 ASR 模型"""
        if self._initialized:
            return

        try:
            logger.info(f"加载在线 ASR 模型，路径: {self.config.model_path}")

            # 加载模型
            self.model = AutoModel(
                model=self.config.model_path,
                model_revision=self.config.model_revision,
                disable_update=True  # 禁用版本检查
            )

            self._initialized = True
            logger.info("在线 ASR 模型加载成功")
        except Exception as e:
            logger.error(f"在线 ASR 模型加载失败: {str(e)}")
            raise

    def create_connection(self, connection_id: Optional[str] = None) -> str:
        """
        为新的 WebSocket 连接创建状态缓存。

        Args:
            connection_id: 连接 ID，如果为 None 则自动生成

        Returns:
            连接 ID
        """
        if connection_id is None:
            connection_id = str(uuid4())

        if connection_id in self.connection_caches:
            logger.warning(f"连接 ID 已存在: {connection_id}")

        # 初始化缓存
        self.connection_caches[connection_id] = {
            "cache": {},
            "segment_id": str(uuid4()),
            "last_result": None,
            "chunk_count": 0
        }

        logger.debug(f"创建 ASR 连接: {connection_id}")
        return connection_id

    def process_chunk(
        self,
        connection_id: str,
        audio_chunk: np.ndarray,
        sample_rate: int = 16000,
        is_final: bool = False
    ) -> List[Dict[str, Any]]:
        """
        处理音频块并返回识别结果。

        Args:
            connection_id: 连接 ID
            audio_chunk: 音频数据块，形状为 (samples,)，dtype=np.float32，范围 [-1.0, 1.0]
            sample_rate: 音频采样率，必须为 16000 Hz
            is_final: 是否为最终块（话语结束）

        Returns:
            识别结果列表，每个元素为字典，包含 text 和可能的其他字段
        """
        if not self._initialized:
            self.initialize()

        if sample_rate != self.config.sample_rate:
            raise ValueError(f"采样率必须为 {self.config.sample_rate} Hz，当前为 {sample_rate} Hz")

        if connection_id not in self.connection_caches:
            raise ValueError(f"连接 ID 不存在: {connection_id}")

        try:
            # 获取连接缓存
            cache_info = self.connection_caches[connection_id]
            cache = cache_info["cache"]
            cache_info["chunk_count"] += 1

            # 调用模型进行识别
            results = self.model.generate(
                input=audio_chunk,
                cache=cache,
                is_final=is_final,
                chunk_size=self.config.chunk_size,
                encoder_chunk_look_back=self.config.encoder_chunk_look_back,
                decoder_chunk_look_back=self.config.decoder_chunk_look_back
            )

            # 更新缓存
            cache_info["cache"] = cache
            cache_info["last_result"] = results

            # 格式化结果
            formatted_results = []
            if results and len(results) > 0:
                for result in results:
                    if isinstance(result, dict):
                        formatted_results.append(result)
                    else:
                        # 处理不同的结果格式
                        formatted_results.append({"text": str(result)})

            logger.debug(
                f"ASR 处理完成，连接: {connection_id}，"
                f"块大小: {len(audio_chunk)}，结果数: {len(formatted_results)}"
            )

            return formatted_results

        except Exception as e:
            logger.error(
                f"ASR 处理失败，连接: {connection_id}，错误: {str(e)}",
                exc_info=True
            )
            raise

    def get_segment_id(self, connection_id: str) -> str:
        """
        获取当前连接的片段 ID。

        Args:
            connection_id: 连接 ID

        Returns:
            片段 ID
        """
        if connection_id not in self.connection_caches:
            raise ValueError(f"连接 ID 不存在: {connection_id}")

        return self.connection_caches[connection_id]["segment_id"]

    def reset_connection(self, connection_id: str) -> None:
        """
        重置连接状态（例如，当检测到新的话语开始时）。

        Args:
            connection_id: 连接 ID
        """
        if connection_id in self.connection_caches:
            # 重置缓存但保留 connection_id
            self.connection_caches[connection_id] = {
                "cache": {},
                "segment_id": str(uuid4()),
                "last_result": None,
                "chunk_count": 0
            }
            logger.debug(f"重置 ASR 连接: {connection_id}")
        else:
            logger.warning(f"尝试重置不存在的连接: {connection_id}")

    def close_connection(self, connection_id: str) -> None:
        """
        关闭连接并清理资源。

        Args:
            connection_id: 连接 ID
        """
        if connection_id in self.connection_caches:
            del self.connection_caches[connection_id]
            logger.debug(f"关闭 ASR 连接: {connection_id}")
        else:
            logger.warning(f"尝试关闭不存在的连接: {connection_id}")

    def close(self) -> None:
        """关闭 ASR 服务，释放资源"""
        # 清理所有连接缓存
        self.connection_caches.clear()

        # 清理模型
        if self.model is not None:
            # FunASR 模型可能没有显式的清理方法
            self.model = None

        self._initialized = False
        logger.info("在线 ASR 服务已关闭")

    def __enter__(self):
        """上下文管理器入口"""
        self.initialize()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()


# 导出类
__all__ = [
    "ASROnlineService",
    "ASROnlineConfig",
]