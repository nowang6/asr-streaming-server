"""
WebSocket 握手验证逻辑。

验证握手消息的格式和内容。
根据 WebSocket API 合约 (specs/001-websocket-asr/contracts/websocket-api.md) 定义。
"""

import json
from typing import Dict, Any, Optional, Tuple, Union
from uuid import uuid4

from src.models import (
    WebSocketRequest,
    SimplifiedAudioRequest,
    RequestHeader,
    RequestParameter,
    RequestPayload,
    AudioPayload,
    TextPayload,
    SwkPayload,
    ReadyMessage,
    ErrorMessage,
    HandshakeRequest,  # 向后兼容
)
from src.utils.logging import get_logger

logger = get_logger(__name__)


class HandshakeValidator:
    """
    握手验证器。

    验证握手消息的格式、必需字段和业务规则。
    支持两种格式：
    1. 完整格式：包含 header、parameter、payload 的完整 JSON
    2. 简化格式：仅包含 audio 字段的 JSON
    """

    # 必需字段列表（用于向后兼容）
    REQUIRED_FIELDS = ["trace_id", "app_id", "biz_id"]

    # 允许的说话人分离模式（用于向后兼容）
    ALLOWED_DIARIZATION_MODES = ["off", "on"]

    def __init__(self, max_voiceprint_library_size: int = 10):
        """
        初始化握手验证器。

        Args:
            max_voiceprint_library_size: 最大声纹库大小
        """
        self.max_voiceprint_library_size = max_voiceprint_library_size
        logger.info(f"握手验证器初始化，最大声纹库大小: {max_voiceprint_library_size}")

    def validate_handshake(
        self,
        message_data: Dict[str, Any]
    ) -> Tuple[bool, Optional[Union[WebSocketRequest, HandshakeRequest]], Optional[ErrorMessage]]:
        """
        验证握手消息。

        Args:
            message_data: 握手消息数据（字典）

        Returns:
            (是否有效, 解析后的握手请求, 错误消息)
        """
        try:
            # 1. 检测消息格式类型
            message_format = self._detect_message_format(message_data)

            if message_format == "full":
                return self._validate_full_format(message_data)
            elif message_format == "simplified":
                return self._validate_simplified_format(message_data)
            elif message_format == "legacy":
                return self._validate_legacy_format(message_data)
            else:
                error = ErrorMessage(
                    code="invalid_message_format",
                    message="无法识别的消息格式",
                    trace_id=message_data.get("trace_id", str(uuid4()))
                )
                return False, None, error

        except Exception as e:
            logger.error(f"握手验证异常: {str(e)}", exc_info=True)

            error = ErrorMessage(
                code="internal_error",
                message="握手验证过程中发生内部错误",
                trace_id=message_data.get("trace_id", str(uuid4()))
            )
            return False, None, error

    def _detect_message_format(self, message_data: Dict[str, Any]) -> str:
        """
        检测消息格式类型。

        Args:
            message_data: 消息数据

        Returns:
            "full": 完整格式（包含 header、parameter、payload）
            "simplified": 简化格式（仅包含 audio）
            "legacy": 向后兼容格式（包含 type 字段）
            "unknown": 未知格式
        """
        # 检查是否是完整格式
        if "header" in message_data and "parameter" in message_data and "payload" in message_data:
            return "full"

        # 检查是否是简化格式
        if "audio" in message_data and len(message_data) == 1:
            return "simplified"

        # 检查是否是向后兼容格式
        if "type" in message_data:
            return "legacy"

        return "unknown"

    def _validate_full_format(self, message_data: Dict[str, Any]) -> Tuple[bool, Optional[WebSocketRequest], Optional[ErrorMessage]]:
        """
        验证完整格式的握手消息。

        Args:
            message_data: 消息数据

        Returns:
            (是否有效, 解析后的握手请求, 错误消息)
        """
        try:
            # 1. 解析完整请求
            try:
                request = WebSocketRequest(**message_data)
            except Exception as e:
                error = ErrorMessage(
                    code="validation_error",
                    message=f"完整格式数据验证失败: {str(e)}",
                    trace_id=message_data.get("header", {}).get("trace_id", str(uuid4()))
                )
                return False, None, error

            # 2. 验证必需字段
            trace_id = request.header.traceId
            biz_id = request.header.bizId
            status = request.header.status
            audio_data = request.payload.audio.audio

            if not trace_id or not trace_id.strip():
                error = ErrorMessage(
                    code="missing_required_field",
                    message="header.traceId 是必需字段且不能为空",
                    trace_id=str(uuid4())
                )
                return False, None, error

            if not biz_id or not biz_id.strip():
                error = ErrorMessage(
                    code="missing_required_field",
                    message="header.bizId 是必需字段且不能为空",
                    trace_id=trace_id
                )
                return False, None, error

            # 验证 status 字段
            if status not in [0, 1, 2]:
                error = ErrorMessage(
                    code="invalid_status",
                    message=f"header.status 必须是 0, 1 或 2，收到: {status}",
                    trace_id=trace_id
                )
                return False, None, error

            # 验证音频数据：status=2 时允许空音频数据（最后一帧通知）
            if not audio_data or not audio_data.strip():
                if status != 2:
                    error = ErrorMessage(
                        code="missing_required_field",
                        message="payload.audio.audio 是必需字段且不能为空",
                        trace_id=trace_id
                    )
                    return False, None, error
                # status=2 时，空音频数据是允许的，跳过音频大小验证
                logger.info(f"status=2 且音频数据为空，跳过音频验证，trace_id: {trace_id}")
                # 返回成功，跳过后续的音频大小验证
                return True, request, None

            # 3. 验证音频数据大小（base64 解码后不超过 16KB）
            try:
                import base64
                audio_bytes = base64.b64decode(audio_data)
                if len(audio_bytes) > 16 * 1024:  # 16KB
                    error = ErrorMessage(
                        code="audio_too_large",
                        message=f"音频数据解码后大小超过限制: {len(audio_bytes)} > 16384 字节",
                        trace_id=trace_id
                    )
                    return False, None, error
            except Exception as e:
                error = ErrorMessage(
                    code="invalid_audio_data",
                    message=f"音频数据格式错误: {str(e)}",
                    trace_id=trace_id
                )
                return False, None, error

            # 4. 验证声纹库（如果存在）
            if request.payload.swk and request.payload.swk.swk:
                swk_data = request.payload.swk.swk
                if not isinstance(swk_data, dict):
                    error = ErrorMessage(
                        code="invalid_swk_format",
                        message="payload.swk.swk 必须是字典",
                        trace_id=trace_id
                    )
                    return False, None, error

                for speaker_id, voiceprint in swk_data.items():
                    if not isinstance(speaker_id, str) or not speaker_id.strip():
                        error = ErrorMessage(
                            code="invalid_speaker_id",
                            message=f"声纹库中的说话人 ID 必须是非空字符串: {speaker_id}",
                            trace_id=trace_id
                        )
                        return False, None, error

                    if not isinstance(voiceprint, str) or not voiceprint.strip():
                        error = ErrorMessage(
                            code="invalid_voiceprint",
                            message=f"说话人 {speaker_id} 的声纹数据必须是非空字符串",
                            trace_id=trace_id
                        )
                        return False, None, error

            logger.info(
                f"完整格式握手验证成功，trace_id: {trace_id}，"
                f"biz_id: {biz_id}，音频大小: {len(audio_data)} 字符"
            )

            return True, request, None

        except Exception as e:
            logger.error(f"完整格式验证异常: {str(e)}", exc_info=True)
            raise

    def _validate_simplified_format(self, message_data: Dict[str, Any]) -> Tuple[bool, Optional[SimplifiedAudioRequest], Optional[ErrorMessage]]:
        """
        验证简化格式的音频消息。

        Args:
            message_data: 消息数据

        Returns:
            (是否有效, 解析后的音频请求, 错误消息)
        """
        try:
            # 1. 解析简化请求
            try:
                request = SimplifiedAudioRequest(**message_data)
            except Exception as e:
                error = ErrorMessage(
                    code="validation_error",
                    message=f"简化格式数据验证失败: {str(e)}",
                    trace_id=str(uuid4())
                )
                return False, None, error

            # 2. 验证音频数据
            audio_data = request.audio
            if not audio_data or not audio_data.strip():
                error = ErrorMessage(
                    code="missing_required_field",
                    message="audio 是必需字段且不能为空",
                    trace_id=str(uuid4())
                )
                return False, None, error

            # 3. 验证音频数据大小
            try:
                import base64
                audio_bytes = base64.b64decode(audio_data)
                if len(audio_bytes) > 16 * 1024:  # 16KB
                    error = ErrorMessage(
                        code="audio_too_large",
                        message=f"音频数据解码后大小超过限制: {len(audio_bytes)} > 16384 字节",
                        trace_id=str(uuid4())
                    )
                    return False, None, error
            except Exception as e:
                error = ErrorMessage(
                    code="invalid_audio_data",
                    message=f"音频数据格式错误: {str(e)}",
                    trace_id=str(uuid4())
                )
                return False, None, error

            logger.info(
                f"简化格式音频消息验证成功，音频大小: {len(audio_data)} 字符"
            )

            return True, request, None

        except Exception as e:
            logger.error(f"简化格式验证异常: {str(e)}", exc_info=True)
            raise

    def _validate_legacy_format(self, message_data: Dict[str, Any]) -> Tuple[bool, Optional[HandshakeRequest], Optional[ErrorMessage]]:
        """
        验证向后兼容格式的握手消息。

        Args:
            message_data: 消息数据

        Returns:
            (是否有效, 解析后的握手请求, 错误消息)
        """
        try:
            # 1. 验证消息类型
            message_type = message_data.get("type")
            if message_type != "handshake":
                error = ErrorMessage(
                    code="invalid_message_type",
                    message=f"期望消息类型 'handshake'，收到 '{message_type}'",
                    trace_id=message_data.get("trace_id", str(uuid4()))
                )
                return False, None, error

            # 2. 验证必需字段
            missing_fields = []
            for field in self.REQUIRED_FIELDS:
                if field not in message_data or not message_data[field]:
                    missing_fields.append(field)

            if missing_fields:
                error = ErrorMessage(
                    code="missing_required_fields",
                    message=f"缺少必需字段: {', '.join(missing_fields)}",
                    trace_id=message_data.get("trace_id", str(uuid4()))
                )
                return False, None, error

            # 3. 验证字段类型
            trace_id = message_data["trace_id"]
            if not isinstance(trace_id, str) or not trace_id.strip():
                error = ErrorMessage(
                    code="invalid_field_type",
                    message="字段 'trace_id' 必须是非空字符串",
                    trace_id=trace_id
                )
                return False, None, error

            app_id = message_data["app_id"]
            if not isinstance(app_id, str) or not app_id.strip():
                error = ErrorMessage(
                    code="invalid_field_type",
                    message="字段 'app_id' 必须是非空字符串",
                    trace_id=trace_id
                )
                return False, None, error

            biz_id = message_data["biz_id"]
            if not isinstance(biz_id, str) or not biz_id.strip():
                error = ErrorMessage(
                    code="invalid_field_type",
                    message="字段 'biz_id' 必须是非空字符串",
                    trace_id=trace_id
                )
                return False, None, error

            # 4. 验证说话人分离模式
            diarization_mode = message_data.get("diarization_mode", "off")
            if diarization_mode not in self.ALLOWED_DIARIZATION_MODES:
                error = ErrorMessage(
                    code="invalid_diarization_mode",
                    message=f"说话人分离模式必须是 {self.ALLOWED_DIARIZATION_MODES} 之一",
                    trace_id=trace_id
                )
                return False, None, error

            # 5. 验证声纹库
            voiceprint_library = message_data.get("voiceprint_library")
            if voiceprint_library:
                if not isinstance(voiceprint_library, list):
                    error = ErrorMessage(
                        code="invalid_voiceprint_library",
                        message="字段 'voiceprint_library' 必须是列表",
                        trace_id=trace_id
                    )
                    return False, None, error

                if len(voiceprint_library) > self.max_voiceprint_library_size:
                    error = ErrorMessage(
                        code="voiceprint_library_too_large",
                        message=f"声纹库大小超过限制: {len(voiceprint_library)} > {self.max_voiceprint_library_size}",
                        trace_id=trace_id
                    )
                    return False, None, error

                # 验证每个声纹条目
                for i, entry in enumerate(voiceprint_library):
                    if not isinstance(entry, dict):
                        error = ErrorMessage(
                            code="invalid_voiceprint_entry",
                            message=f"声纹条目 {i} 必须是字典",
                            trace_id=trace_id
                        )
                        return False, None, error

                    if "speaker_id" not in entry:
                        error = ErrorMessage(
                            code="missing_speaker_id",
                            message=f"声纹条目 {i} 缺少 'speaker_id' 字段",
                            trace_id=trace_id
                        )
                        return False, None, error

                    if "voiceprint" not in entry:
                        error = ErrorMessage(
                            code="missing_voiceprint",
                            message=f"声纹条目 {i} 缺少 'voiceprint' 字段",
                            trace_id=trace_id
                        )
                        return False, None, error

            # 6. 验证资源 ID 列表
            res_id_list = message_data.get("res_id_list")
            if res_id_list:
                if not isinstance(res_id_list, list):
                    error = ErrorMessage(
                        code="invalid_res_id_list",
                        message="字段 'res_id_list' 必须是列表",
                        trace_id=trace_id
                    )
                    return False, None, error

                for i, res_id in enumerate(res_id_list):
                    if not isinstance(res_id, str) or not res_id.strip():
                        error = ErrorMessage(
                            code="invalid_res_id",
                            message=f"资源 ID {i} 必须是非空字符串",
                            trace_id=trace_id
                        )
                        return False, None, error

            # 7. 创建握手请求对象
            try:
                handshake_request = HandshakeRequest(**message_data)
            except Exception as e:
                error = ErrorMessage(
                    code="validation_error",
                    message=f"数据验证失败: {str(e)}",
                    trace_id=trace_id
                )
                return False, None, error

            logger.info(
                f"向后兼容格式握手验证成功，trace_id: {trace_id}，"
                f"app_id: {app_id}，biz_id: {biz_id}"
            )

            return True, handshake_request, None

        except Exception as e:
            logger.error(f"向后兼容格式验证异常: {str(e)}", exc_info=True)
            raise

    def create_ready_message(self, trace_id: str) -> ReadyMessage:
        """
        创建就绪消息。

        Args:
            trace_id: 追踪 ID

        Returns:
            就绪消息对象
        """
        return ReadyMessage(traceId=trace_id)

    def create_error_message(
        self,
        code: str,
        message: str,
        trace_id: Optional[str] = None
    ) -> ErrorMessage:
        """
        创建错误消息。

        Args:
            code: 错误代码
            message: 错误描述
            trace_id: 追踪 ID，如果为 None 则生成新的

        Returns:
            错误消息对象
        """
        if trace_id is None:
            trace_id = str(uuid4())

        return ErrorMessage(
            code=code,
            message=message,
            trace_id=trace_id
        )

    def extract_trace_id(self, request: Union[WebSocketRequest, HandshakeRequest, SimplifiedAudioRequest]) -> str:
        """
        从请求中提取 trace_id。

        Args:
            request: 请求对象

        Returns:
            trace_id 字符串
        """
        if isinstance(request, WebSocketRequest):
            return request.header.traceId
        elif isinstance(request, HandshakeRequest):
            return request.traceId
        elif isinstance(request, SimplifiedAudioRequest):
            # 简化格式没有 trace_id，生成一个
            return str(uuid4())
        else:
            return str(uuid4())

    def extract_audio_data(self, request: Union[WebSocketRequest, SimplifiedAudioRequest, HandshakeRequest]) -> Optional[str]:
        """
        从请求中提取音频数据。

        Args:
            request: 请求对象

        Returns:
            base64 编码的音频数据，如果请求中没有音频数据则返回 None
        """
        if isinstance(request, WebSocketRequest):
            return request.payload.audio.audio
        elif isinstance(request, SimplifiedAudioRequest):
            return request.audio
        elif isinstance(request, HandshakeRequest):
            # 向后兼容格式没有音频数据
            return None
        else:
            return None


# 导出类
__all__ = [
    "HandshakeValidator",
]