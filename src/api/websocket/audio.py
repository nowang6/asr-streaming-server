"""
音频帧处理逻辑。

处理 WebSocket 音频帧消息的解码、验证和处理。
"""

import json
from typing import Dict, Any, List, Optional, Tuple
from uuid import uuid4

import numpy as np

from src.models import AudioMessage, ErrorMessage
from src.services.processor import AudioProcessor, AudioProcessorConfig
from src.utils.logging import get_logger

logger = get_logger(__name__)


class AudioFrameProcessor:
    """
    音频帧处理器。

    处理音频帧消息的解码、验证和预处理。
    """

    # 最大音频帧大小（解码后字节数）
    MAX_FRAME_SIZE_BYTES = 16 * 1024  # 16KB

    # 支持的采样率
    SUPPORTED_SAMPLE_RATE = 16000  # Hz

    # 支持的样本宽度（字节）
    SUPPORTED_SAMPLE_WIDTH = 2  # 16-bit = 2 字节

    def __init__(self):
        """初始化音频帧处理器"""
        self.audio_processor = AudioProcessor(AudioProcessorConfig())
        logger.info("音频帧处理器初始化")

    def validate_audio_message(
        self,
        message_data: Dict[str, Any]
    ) -> Tuple[bool, Optional[AudioMessage], Optional[ErrorMessage]]:
        """
        验证音频帧消息。

        Args:
            message_data: 音频帧消息数据（字典）

        Returns:
            (是否有效, 解析后的音频消息, 错误消息)
        """
        try:
            # 1. 验证消息类型
            message_type = message_data.get("type")
            if message_type != "audio":
                error = ErrorMessage(
                    code="invalid_message_type",
                    message=f"期望消息类型 'audio'，收到 '{message_type}'",
                    trace_id=message_data.get("trace_id", str(uuid4()))
                )
                return False, None, error

            # 2. 验证必需字段
            if "data" not in message_data:
                error = ErrorMessage(
                    code="missing_required_field",
                    message="缺少必需字段: data",
                    trace_id=message_data.get("trace_id", str(uuid4()))
                )
                return False, None, error

            # 3. 验证数据字段
            data = message_data["data"]
            if not isinstance(data, str) or not data.strip():
                error = ErrorMessage(
                    code="invalid_data_field",
                    message="字段 'data' 必须是非空字符串",
                    trace_id=message_data.get("trace_id", str(uuid4()))
                )
                return False, None, error

            # 4. 验证时间戳（如果存在）
            timestamp = message_data.get("timestamp")
            if timestamp is not None:
                if not isinstance(timestamp, (int, float)):
                    error = ErrorMessage(
                        code="invalid_timestamp",
                        message="字段 'timestamp' 必须是数字",
                        trace_id=message_data.get("trace_id", str(uuid4()))
                    )
                    return False, None, error

                if timestamp < 0:
                    error = ErrorMessage(
                        code="invalid_timestamp",
                        message="字段 'timestamp' 不能为负数",
                        trace_id=message_data.get("trace_id", str(uuid4()))
                    )
                    return False, None, error

            # 5. 验证序列号（如果存在）
            sequence = message_data.get("sequence")
            if sequence is not None:
                if not isinstance(sequence, int):
                    error = ErrorMessage(
                        code="invalid_sequence",
                        message="字段 'sequence' 必须是整数",
                        trace_id=message_data.get("trace_id", str(uuid4()))
                    )
                    return False, None, error

                if sequence < 0:
                    error = ErrorMessage(
                        code="invalid_sequence",
                        message="字段 'sequence' 不能为负数",
                        trace_id=message_data.get("trace_id", str(uuid4()))
                    )
                    return False, None, error

            # 6. 创建音频消息对象
            try:
                audio_message = AudioMessage(**message_data)
            except Exception as e:
                error = ErrorMessage(
                    code="validation_error",
                    message=f"数据验证失败: {str(e)}",
                    trace_id=message_data.get("trace_id", str(uuid4()))
                )
                return False, None, error

            logger.debug(f"音频消息验证成功，数据大小: {len(data)} 字符")
            return True, audio_message, None

        except Exception as e:
            logger.error(f"音频消息验证异常: {str(e)}", exc_info=True)

            error = ErrorMessage(
                code="internal_error",
                message="音频消息验证过程中发生内部错误",
                trace_id=message_data.get("trace_id", str(uuid4()))
            )
            return False, None, error

    def decode_audio_frame(
        self,
        audio_message: AudioMessage
    ) -> Tuple[bool, Optional[bytes], Optional[ErrorMessage]]:
        """
        解码音频帧。

        Args:
            audio_message: 音频消息对象

        Returns:
            (是否成功, 解码后的音频字节数据, 错误消息)
        """
        try:
            # 解码 Base64
            audio_bytes = self.audio_processor.decode_base64_audio(
                audio_message.data,
                validate_size=True
            )

            # 验证数据大小
            if len(audio_bytes) > self.MAX_FRAME_SIZE_BYTES:
                error = ErrorMessage(
                    code="audio_frame_too_large",
                    message=(
                        f"音频帧大小超出限制: {len(audio_bytes)} > "
                        f"{self.MAX_FRAME_SIZE_BYTES} 字节"
                    ),
                    trace_id=str(uuid4())
                )
                return False, None, error

            logger.debug(
                f"音频帧解码成功，字节数: {len(audio_bytes)}，"
                f"Base64 长度: {len(audio_message.data)}"
            )

            return True, audio_bytes, None

        except ValueError as e:
            logger.warning(f"音频帧解码失败: {str(e)}")

            error = ErrorMessage(
                code="invalid_audio_data",
                message=f"音频数据格式错误: {str(e)}",
                trace_id=str(uuid4())
            )
            return False, None, error

        except Exception as e:
            logger.error(f"音频帧解码异常: {str(e)}", exc_info=True)

            error = ErrorMessage(
                code="internal_error",
                message="音频帧解码过程中发生内部错误",
                trace_id=str(uuid4())
            )
            return False, None, error

    def process_audio_frame(
        self,
        audio_bytes: bytes,
        sample_width: int = 2,
        byte_order: str = "little",
        normalize: bool = True
    ) -> Tuple[bool, Optional[np.ndarray], Optional[ErrorMessage]]:
        """
        处理音频帧。

        Args:
            audio_bytes: 音频字节数据
            sample_width: 样本宽度（字节数）
            byte_order: 字节序
            normalize: 是否归一化

        Returns:
            (是否成功, 处理后的音频数组, 错误消息)
        """
        try:
            # 转换为 PCM 数组
            pcm_array = self.audio_processor.bytes_to_pcm_array(
                audio_bytes,
                sample_width=sample_width,
                byte_order=byte_order
            )

            # 转换为浮点数组
            float_array = self.audio_processor.pcm_to_float(
                pcm_array,
                normalize=normalize
            )

            # 验证采样率（通过样本数估算时长）
            # 注意：这里假设音频是 16kHz
            duration_ms = len(float_array) * 1000 // self.SUPPORTED_SAMPLE_RATE
            if duration_ms > 1000:  # 超过 1 秒可能有问题
                logger.warning(f"音频帧时长较长: {duration_ms}ms")

            logger.debug(
                f"音频帧处理成功，样本数: {len(float_array)}，"
                f"时长: {duration_ms}ms"
            )

            return True, float_array, None

        except ValueError as e:
            logger.warning(f"音频帧处理失败: {str(e)}")

            error = ErrorMessage(
                code="audio_processing_error",
                message=f"音频处理错误: {str(e)}",
                trace_id=str(uuid4())
            )
            return False, None, error

        except Exception as e:
            logger.error(f"音频帧处理异常: {str(e)}", exc_info=True)

            error = ErrorMessage(
                code="internal_error",
                message="音频帧处理过程中发生内部错误",
                trace_id=str(uuid4())
            )
            return False, None, error

    def validate_audio_format(
        self,
        audio_array: np.ndarray,
        expected_sample_rate: int = 16000
    ) -> Tuple[bool, Optional[ErrorMessage]]:
        """
        验证音频格式。

        Args:
            audio_array: 音频数组
            expected_sample_rate: 期望的采样率

        Returns:
            (是否有效, 错误消息)
        """
        try:
            # 检查数组维度
            if len(audio_array.shape) != 1:
                error = ErrorMessage(
                    code="invalid_audio_format",
                    message=f"音频数组必须为一维，当前形状: {audio_array.shape}",
                    trace_id=str(uuid4())
                )
                return False, error

            # 检查数据类型
            if audio_array.dtype != np.float32:
                error = ErrorMessage(
                    code="invalid_audio_format",
                    message=f"音频数组必须为 float32，当前类型: {audio_array.dtype}",
                    trace_id=str(uuid4())
                )
                return False, error

            # 检查样本数（验证采样率）
            # 这里假设音频时长合理（不超过 5 秒）
            max_samples = expected_sample_rate * 5  # 5 秒
            if len(audio_array) > max_samples:
                error = ErrorMessage(
                    code="audio_too_long",
                    message=(
                        f"音频过长: {len(audio_array)} 样本 > "
                        f"{max_samples} ({len(audio_array)/expected_sample_rate:.1f}s > 5s)"
                    ),
                    trace_id=str(uuid4())
                )
                return False, error

            # 检查幅值范围（如果归一化）
            if np.max(np.abs(audio_array)) > 1.1:  # 允许 10% 的溢出
                logger.warning(
                    f"音频幅值超出范围: max={np.max(np.abs(audio_array)):.3f}"
                )

            return True, None

        except Exception as e:
            logger.error(f"音频格式验证异常: {str(e)}", exc_info=True)

            error = ErrorMessage(
                code="internal_error",
                message="音频格式验证过程中发生内部错误",
                trace_id=str(uuid4())
            )
            return False, error

    def full_process(
        self,
        message_data: Dict[str, Any]
    ) -> Tuple[bool, Optional[np.ndarray], Optional[Dict[str, Any]], Optional[ErrorMessage]]:
        """
        完整处理音频帧消息。

        Args:
            message_data: 音频帧消息数据

        Returns:
            (是否成功, 音频数组, 音频元数据, 错误消息)
        """
        try:
            # 1. 验证消息
            valid, audio_message, error = self.validate_audio_message(message_data)
            if not valid:
                return False, None, None, error

            # 2. 解码音频
            success, audio_bytes, error = self.decode_audio_frame(audio_message)
            if not success:
                return False, None, None, error

            # 3. 处理音频
            success, audio_array, error = self.process_audio_frame(audio_bytes)
            if not success:
                return False, None, None, error

            # 4. 验证格式
            success, error = self.validate_audio_format(audio_array)
            if not success:
                return False, None, None, error

            # 5. 准备元数据
            metadata = {
                "timestamp": audio_message.timestamp,
                "sequence": audio_message.sequence,
                "sample_rate": self.SUPPORTED_SAMPLE_RATE,
                "num_samples": len(audio_array),
                "duration_ms": len(audio_array) * 1000 // self.SUPPORTED_SAMPLE_RATE,
            }

            logger.info(
                f"音频帧完整处理成功，样本数: {len(audio_array)}，"
                f"时长: {metadata['duration_ms']}ms"
            )

            return True, audio_array, metadata, None

        except Exception as e:
            logger.error(f"音频帧完整处理异常: {str(e)}", exc_info=True)

            error = ErrorMessage(
                code="internal_error",
                message="音频帧处理过程中发生内部错误",
                trace_id=message_data.get("trace_id", str(uuid4()))
            )
            return False, None, None, error


# 导出类
__all__ = [
    "AudioFrameProcessor",
]

# 导入 numpy（在模块级别）
import numpy as np