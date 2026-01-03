"""
音频处理器。

处理音频数据的编解码、格式转换和预处理。
"""

import base64
import numpy as np
from typing import Optional, Tuple
from dataclasses import dataclass

from src.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class AudioProcessorConfig:
    """音频处理器配置"""
    sample_rate: int = 16000  # 目标采样率（Hz）
    num_channels: int = 1  # 目标通道数（单声道）
    dtype: np.dtype = np.float32  # 目标数据类型
    normalize: bool = True  # 是否归一化到 [-1.0, 1.0]
    max_frame_size_bytes: int = 16 * 1024  # 最大帧大小（解码后）


class AudioProcessor:
    """
    音频处理器类。

    处理音频数据的编解码、格式转换和预处理。
    """

    def __init__(self, config: Optional[AudioProcessorConfig] = None):
        """
        初始化音频处理器。

        Args:
            config: 处理器配置，如果为 None 则使用默认配置
        """
        self.config = config or AudioProcessorConfig()
        logger.info("音频处理器初始化")

    def decode_base64_audio(
        self,
        base64_data: str,
        validate_size: bool = True
    ) -> bytes:
        """
        解码 Base64 编码的音频数据。

        Args:
            base64_data: Base64 编码的音频数据字符串
            validate_size: 是否验证数据大小

        Returns:
            解码后的音频字节数据
        """
        try:
            # 解码 Base64
            audio_bytes = base64.b64decode(base64_data)

            # 验证数据大小
            if validate_size and len(audio_bytes) > self.config.max_frame_size_bytes:
                raise ValueError(
                    f"音频数据大小超出限制: {len(audio_bytes)} > "
                    f"{self.config.max_frame_size_bytes} 字节"
                )

            logger.debug(f"Base64 解码完成，数据大小: {len(audio_bytes)} 字节")
            return audio_bytes

        except base64.binascii.Error as e:
            raise ValueError(f"Base64 解码失败: {str(e)}")
        except Exception as e:
            raise ValueError(f"音频数据解码失败: {str(e)}")

    def bytes_to_pcm_array(
        self,
        audio_bytes: bytes,
        sample_width: int = 2,  # 16-bit = 2 字节
        byte_order: str = "little"  # 字节序
    ) -> np.ndarray:
        """
        将音频字节数据转换为 PCM 样本数组。

        Args:
            audio_bytes: 音频字节数据
            sample_width: 样本宽度（字节数），16-bit 音频为 2
            byte_order: 字节序，"little" 或 "big"

        Returns:
            PCM 样本数组，dtype=np.int16
        """
        try:
            # 将字节数据转换为 int16 数组
            dtype = np.int16
            audio_array = np.frombuffer(audio_bytes, dtype=dtype)

            # 处理字节序
            if byte_order == "big" and np.dtype(dtype).newbyteorder != ">":
                audio_array = audio_array.byteswap()

            logger.debug(f"字节转 PCM 数组完成，样本数: {len(audio_array)}")
            return audio_array

        except Exception as e:
            raise ValueError(f"字节转 PCM 数组失败: {str(e)}")

    def pcm_to_float(
        self,
        pcm_array: np.ndarray,
        normalize: Optional[bool] = None
    ) -> np.ndarray:
        """
        将 PCM 样本数组转换为浮点数组。

        Args:
            pcm_array: PCM 样本数组，dtype=np.int16
            normalize: 是否归一化到 [-1.0, 1.0]，如果为 None 则使用配置值

        Returns:
            浮点数组，dtype=np.float32
        """
        try:
            if normalize is None:
                normalize = self.config.normalize

            # 转换为 float32
            float_array = pcm_array.astype(np.float32)

            if normalize:
                # 归一化到 [-1.0, 1.0]
                max_val = np.iinfo(pcm_array.dtype).max
                float_array = float_array / max_val

            logger.debug(f"PCM 转浮点完成，归一化: {normalize}")
            return float_array

        except Exception as e:
            raise ValueError(f"PCM 转浮点失败: {str(e)}")

    def process_audio_frame(
        self,
        base64_data: str,
        sample_width: int = 2,
        byte_order: str = "little",
        normalize: Optional[bool] = None
    ) -> np.ndarray:
        """
        完整处理音频帧：Base64 解码 -> PCM 转换 -> 浮点转换。

        Args:
            base64_data: Base64 编码的音频数据
            sample_width: 样本宽度（字节数）
            byte_order: 字节序
            normalize: 是否归一化

        Returns:
            处理后的音频数组，dtype=np.float32，形状为 (samples,)
        """
        try:
            # 1. Base64 解码
            audio_bytes = self.decode_base64_audio(base64_data)

            # 2. 转换为 PCM 数组
            pcm_array = self.bytes_to_pcm_array(audio_bytes, sample_width, byte_order)

            # 3. 转换为浮点数组
            float_array = self.pcm_to_float(pcm_array, normalize)

            logger.debug(
                f"音频帧处理完成，样本数: {len(float_array)}，"
                f"时长: {len(float_array)/self.config.sample_rate:.3f}s"
            )

            return float_array

        except Exception as e:
            logger.error(f"音频帧处理失败: {str(e)}")
            raise

    def validate_audio_format(
        self,
        audio_array: np.ndarray,
        expected_sample_rate: Optional[int] = None,
        expected_channels: Optional[int] = None
    ) -> bool:
        """
        验证音频格式是否符合要求。

        Args:
            audio_array: 音频数组
            expected_sample_rate: 期望的采样率，如果为 None 则使用配置值
            expected_channels: 期望的通道数，如果为 None 则使用配置值

        Returns:
            是否验证通过
        """
        if expected_sample_rate is None:
            expected_sample_rate = self.config.sample_rate
        if expected_channels is None:
            expected_channels = self.config.num_channels

        # 检查数组维度
        if len(audio_array.shape) == 1:
            # 一维数组，假定为单声道
            actual_channels = 1
        elif len(audio_array.shape) == 2:
            # 二维数组，形状应为 (channels, samples) 或 (samples, channels)
            # 这里假定为 (samples, channels)
            actual_channels = audio_array.shape[1]
        else:
            logger.warning(f"音频数组维度无效: {audio_array.shape}")
            return False

        # 检查数据类型
        if audio_array.dtype != self.config.dtype:
            logger.warning(
                f"音频数据类型不匹配: {audio_array.dtype} != {self.config.dtype}"
            )
            # 不返回 False，因为可以自动转换

        # 检查通道数
        if actual_channels != expected_channels:
            logger.warning(
                f"音频通道数不匹配: {actual_channels} != {expected_channels}"
            )
            # 可以自动转换，所以不返回 False

        return True

    def resample_if_needed(
        self,
        audio_array: np.ndarray,
        original_sample_rate: int,
        target_sample_rate: Optional[int] = None
    ) -> np.ndarray:
        """
        如果需要，对音频进行重采样。

        Args:
            audio_array: 音频数组
            original_sample_rate: 原始采样率
            target_sample_rate: 目标采样率，如果为 None 则使用配置值

        Returns:
            重采样后的音频数组
        """
        if target_sample_rate is None:
            target_sample_rate = self.config.sample_rate

        if original_sample_rate == target_sample_rate:
            return audio_array

        try:
            # 计算重采样比例
            ratio = target_sample_rate / original_sample_rate
            original_length = len(audio_array)
            target_length = int(original_length * ratio)

            # 简单的线性插值重采样（对于生产环境，应使用 librosa 或 scipy.signal.resample）
            # 这里使用 numpy 的简单插值作为示例
            x_original = np.linspace(0, 1, original_length)
            x_target = np.linspace(0, 1, target_length)
            resampled = np.interp(x_target, x_original, audio_array)

            logger.debug(
                f"音频重采样完成: {original_sample_rate}Hz -> {target_sample_rate}Hz, "
                f"{original_length} -> {target_length} 样本"
            )

            return resampled

        except Exception as e:
            logger.error(f"音频重采样失败: {str(e)}")
            raise

    def stereo_to_mono(self, audio_array: np.ndarray) -> np.ndarray:
        """
        将立体声音频转换为单声道。

        Args:
            audio_array: 音频数组，形状为 (samples, 2) 或 (2, samples)

        Returns:
            单声道音频数组，形状为 (samples,)
        """
        try:
            if len(audio_array.shape) == 1:
                # 已经是一维数组，假定为单声道
                return audio_array

            # 取平均值转换为单声道
            if audio_array.shape[0] == 2:
                # 形状为 (2, samples)
                mono = np.mean(audio_array, axis=0)
            elif audio_array.shape[1] == 2:
                # 形状为 (samples, 2)
                mono = np.mean(audio_array, axis=1)
            else:
                raise ValueError(f"无法处理音频形状: {audio_array.shape}")

            logger.debug(f"立体声转单声道完成，原始形状: {audio_array.shape}")
            return mono

        except Exception as e:
            raise ValueError(f"立体声转单声道失败: {str(e)}")


# 导出类
__all__ = [
    "AudioProcessor",
    "AudioProcessorConfig",
]