"""
数据验证工具。

提供音频数据、消息格式、配置等的验证功能。
"""

import base64
import struct
from typing import Any, Dict, Optional, Tuple, Union
from uuid import UUID

from pydantic import BaseModel, ValidationError, validator

from src.config import constants


class ValidationErrorDetail(BaseModel):
    """验证错误详情"""
    field: str
    message: str
    value: Any


class ValidationResult(BaseModel):
    """验证结果"""
    is_valid: bool
    errors: list[ValidationErrorDetail] = []


def validate_audio_data(
    audio_data: bytes,
    max_size_bytes: Optional[int] = None
) -> ValidationResult:
    """
    验证音频数据。

    Args:
        audio_data: 音频数据（PCM格式）
        max_size_bytes: 最大字节数（None表示使用配置默认值）

    Returns:
        验证结果
    """
    errors = []

    if not audio_data:
        errors.append(ValidationErrorDetail(
            field="audio_data",
            message="音频数据不能为空",
            value=None
        ))

    # 检查大小
    if max_size_bytes is None:
        from src.config import settings
        max_size_bytes = settings.audio_frame_max_bytes

    if len(audio_data) > max_size_bytes:
        errors.append(ValidationErrorDetail(
            field="audio_data",
            message=f"音频数据太大：{len(audio_data)}字节，最大{max_size_bytes}字节",
            value=len(audio_data)
        ))

    # 检查格式（PCM 16-bit）
    if audio_data:
        try:
            # 尝试解析为16位有符号整数
            # 每2字节一个样本
            if len(audio_data) % 2 != 0:
                errors.append(ValidationErrorDetail(
                    field="audio_data",
                    message="音频数据长度必须是2的倍数（16-bit PCM）",
                    value=len(audio_data)
                ))
            else:
                # 快速检查前几个样本
                for i in range(0, min(10 * 2, len(audio_data)), 2):
                    struct.unpack('<h', audio_data[i:i+2])
        except struct.error as e:
            errors.append(ValidationErrorDetail(
                field="audio_data",
                message=f"音频数据格式无效：{str(e)}",
                value="[二进制数据]"
            ))

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors
    )


def validate_base64_audio(
    base64_string: str,
    max_size_bytes: Optional[int] = None
) -> ValidationResult:
    """
    验证Base64编码的音频数据。

    Args:
        base64_string: Base64编码的字符串
        max_size_bytes: 最大字节数（解码后）

    Returns:
        验证结果
    """
    errors = []

    if not base64_string:
        errors.append(ValidationErrorDetail(
            field="base64_string",
            message="Base64字符串不能为空",
            value=None
        ))
        return ValidationResult(is_valid=False, errors=errors)

    try:
        # 解码Base64
        audio_data = base64.b64decode(base64_string)
    except Exception as e:
        errors.append(ValidationErrorDetail(
            field="base64_string",
            message=f"Base64解码失败：{str(e)}",
            value=base64_string[:100] + "..." if len(base64_string) > 100 else base64_string
        ))
        return ValidationResult(is_valid=False, errors=errors)

    # 验证解码后的音频数据
    audio_result = validate_audio_data(audio_data, max_size_bytes)
    if not audio_result.is_valid:
        errors.extend(audio_result.errors)

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors
    )


def validate_trace_id(trace_id: str) -> ValidationResult:
    """
    验证Trace ID。

    Args:
        trace_id: 跟踪ID

    Returns:
        验证结果
    """
    errors = []

    if not trace_id:
        errors.append(ValidationErrorDetail(
            field="traceId",
            message="Trace ID不能为空",
            value=trace_id
        ))
        return ValidationResult(is_valid=False, errors=errors)

    # 检查长度
    if len(trace_id) > 128:
        errors.append(ValidationErrorDetail(
            field="traceId",
            message=f"Trace ID太长：{len(trace_id)}字符，最大128字符",
            value=trace_id[:50] + "..."
        ))

    # 检查字符（允许字母、数字、下划线、连字符）
    import re
    if not re.match(r'^[a-zA-Z0-9_\-\.]+$', trace_id):
        errors.append(ValidationErrorDetail(
            field="traceId",
            message="Trace ID只能包含字母、数字、下划线、连字符和点",
            value=trace_id
        ))

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors
    )


def validate_app_id(app_id: str) -> ValidationResult:
    """
    验证应用ID。

    Args:
        app_id: 应用ID

    Returns:
        验证结果
    """
    errors = []

    if not app_id:
        errors.append(ValidationErrorDetail(
            field="appId",
            message="应用ID不能为空",
            value=app_id
        ))
        return ValidationResult(is_valid=False, errors=errors)

    # 检查长度
    if len(app_id) > 64:
        errors.append(ValidationErrorDetail(
            field="appId",
            message=f"应用ID太长：{len(app_id)}字符，最大64字符",
            value=app_id[:50] + "..."
        ))

    # 检查字符
    import re
    if not re.match(r'^[a-zA-Z0-9_\-]+$', app_id):
        errors.append(ValidationErrorDetail(
            field="appId",
            message="应用ID只能包含字母、数字、下划线和连字符",
            value=app_id
        ))

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors
    )


def validate_biz_id(biz_id: str) -> ValidationResult:
    """
    验证业务ID。

    Args:
        biz_id: 业务ID

    Returns:
        验证结果
    """
    errors = []

    if not biz_id:
        errors.append(ValidationErrorDetail(
            field="bizId",
            message="业务ID不能为空",
            value=biz_id
        ))
        return ValidationResult(is_valid=False, errors=errors)

    # 检查长度
    if len(biz_id) > 64:
        errors.append(ValidationErrorDetail(
            field="bizId",
            message=f"业务ID太长：{len(biz_id)}字符，最大64字符",
            value=biz_id[:50] + "..."
        ))

    # 检查字符
    import re
    if not re.match(r'^[a-zA-Z0-9_\-]+$', biz_id):
        errors.append(ValidationErrorDetail(
            field="bizId",
            message="业务ID只能包含字母、数字、下划线和连字符",
            value=biz_id
        ))

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors
    )


def validate_sequence_number(sequence: int) -> ValidationResult:
    """
    验证序列号。

    Args:
        sequence: 序列号

    Returns:
        验证结果
    """
    errors = []

    if sequence is None:
        return ValidationResult(is_valid=True, errors=errors)

    if not isinstance(sequence, int):
        errors.append(ValidationErrorDetail(
            field="sequence",
            message="序列号必须是整数",
            value=sequence
        ))

    if sequence < 0:
        errors.append(ValidationErrorDetail(
            field="sequence",
            message="序列号不能为负数",
            value=sequence
        ))

    if sequence > 2**31 - 1:  # 防止溢出
        errors.append(ValidationErrorDetail(
            field="sequence",
            message=f"序列号太大：{sequence}，最大{2**31 - 1}",
            value=sequence
        ))

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors
    )


def validate_timestamp(timestamp: int) -> ValidationResult:
    """
    验证时间戳。

    Args:
        timestamp: 时间戳（毫秒）

    Returns:
        验证结果
    """
    errors = []

    if timestamp is None:
        return ValidationResult(is_valid=True, errors=errors)

    if not isinstance(timestamp, int):
        errors.append(ValidationErrorDetail(
            field="timestamp",
            message="时间戳必须是整数",
            value=timestamp
        ))

    # 检查是否在合理范围内（2000-01-01 到 2100-01-01）
    min_timestamp = 946684800000  # 2000-01-01
    max_timestamp = 4102444800000  # 2100-01-01

    if timestamp < min_timestamp:
        errors.append(ValidationErrorDetail(
            field="timestamp",
            message=f"时间戳太早：{timestamp}，最小{min_timestamp}",
            value=timestamp
        ))

    if timestamp > max_timestamp:
        errors.append(ValidationErrorDetail(
            field="timestamp",
            message=f"时间戳太晚：{timestamp}，最大{max_timestamp}",
            value=timestamp
        ))

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors
    )


def validate_confidence(confidence: Optional[float]) -> ValidationResult:
    """
    验证置信度。

    Args:
        confidence: 置信度（0.0-1.0）

    Returns:
        验证结果
    """
    errors = []

    if confidence is None:
        return ValidationResult(is_valid=True, errors=errors)

    if not isinstance(confidence, (int, float)):
        errors.append(ValidationErrorDetail(
            field="confidence",
            message="置信度必须是数字",
            value=confidence
        ))
        return ValidationResult(is_valid=False, errors=errors)

    if confidence < 0.0 or confidence > 1.0:
        errors.append(ValidationErrorDetail(
            field="confidence",
            message="置信度必须在0.0和1.0之间",
            value=confidence
        ))

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors
    )


def validate_transcription_text(text: str) -> ValidationResult:
    """
    验证转录文本。

    Args:
        text: 转录文本

    Returns:
        验证结果
    """
    errors = []

    if text is None:
        return ValidationResult(is_valid=True, errors=errors)

    if not isinstance(text, str):
        errors.append(ValidationErrorDetail(
            field="text",
            message="转录文本必须是字符串",
            value=text
        ))
        return ValidationResult(is_valid=False, errors=errors)

    # 检查长度
    if len(text) > constants.MAX_TRANSCRIPTION_LENGTH:
        errors.append(ValidationErrorDetail(
            field="text",
            message=f"转录文本太长：{len(text)}字符，最大{constants.MAX_TRANSCRIPTION_LENGTH}字符",
            value=text[:100] + "..." if len(text) > 100 else text
        ))

    # 检查是否包含控制字符（除了换行和制表符）
    import re
    if re.search(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', text):
        errors.append(ValidationErrorDetail(
            field="text",
            message="转录文本包含无效的控制字符",
            value=text[:100] + "..." if len(text) > 100 else text
        ))

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors
    )


class ValidationContext:
    """
    验证上下文。

    提供批量验证和错误收集功能。
    """

    def __init__(self):
        self.errors: list[ValidationErrorDetail] = []

    def validate(self, validator_func, *args, **kwargs) -> bool:
        """
        执行验证并收集错误。

        Args:
            validator_func: 验证函数
            *args, **kwargs: 验证函数参数

        Returns:
            是否验证通过
        """
        result = validator_func(*args, **kwargs)
        if not result.is_valid:
            self.errors.extend(result.errors)
        return result.is_valid

    def get_result(self) -> ValidationResult:
        """获取验证结果"""
        return ValidationResult(
            is_valid=len(self.errors) == 0,
            errors=self.errors.copy()
        )

    def clear(self) -> None:
        """清除错误"""
        self.errors.clear()


# 便捷验证函数
def validate_handshake_fields(
    trace_id: str,
    app_id: str,
    biz_id: str
) -> ValidationResult:
    """
    验证握手字段。

    Args:
        trace_id: 跟踪ID
        app_id: 应用ID
        biz_id: 业务ID

    Returns:
        验证结果
    """
    context = ValidationContext()

    context.validate(validate_trace_id, trace_id)
    context.validate(validate_app_id, app_id)
    context.validate(validate_biz_id, biz_id)

    return context.get_result()


def validate_audio_frame(
    data: str,
    timestamp: Optional[int] = None,
    sequence: Optional[int] = None
) -> ValidationResult:
    """
    验证音频帧。

    Args:
        data: Base64编码的音频数据
        timestamp: 时间戳（可选）
        sequence: 序列号（可选）

    Returns:
        验证结果
    """
    context = ValidationContext()

    context.validate(validate_base64_audio, data)
    if timestamp is not None:
        context.validate(validate_timestamp, timestamp)
    if sequence is not None:
        context.validate(validate_sequence_number, sequence)

    return context.get_result()