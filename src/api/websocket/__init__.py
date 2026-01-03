"""
WebSocket 连接处理器。

处理 WebSocket 连接的生命周期：握手、音频流式传输、结果返回。
"""

import asyncio
import json
import time
from typing import Dict, Any, Optional, Union
from uuid import uuid4

from fastapi import WebSocket, WebSocketDisconnect
from src.api.websocket.connection import ConnectionManager, ConnectionStatus
from src.api.websocket.handshake import HandshakeValidator
from src.api.websocket.audio import AudioFrameProcessor
from src.api.websocket.vad_status import get_global_vad_status_handler
from src.services import ASRProcessingPipeline
from src.utils.logging import get_logger
from src.models import (
    WebSocketRequest,
    SimplifiedAudioRequest,
    HandshakeRequest,
    WebSocketResponse,
    ResponseHeader,
    MessageType,
)

logger = get_logger(__name__)


class WebSocketConnectionHandler:
    """
    WebSocket 连接处理器。

    处理单个 WebSocket 连接的生命周期。
    """

    def __init__(
        self,
        websocket: WebSocket,
        connection_manager: ConnectionManager,
        handshake_validator: Optional[HandshakeValidator] = None,
        audio_processor: Optional[AudioFrameProcessor] = None,
        asr_pipeline: Optional[ASRProcessingPipeline] = None,
        vad_status_handler = None
    ):
        """
        初始化 WebSocket 连接处理器。

        Args:
            websocket: WebSocket 连接对象
            connection_manager: 连接管理器
            handshake_validator: 握手验证器
            audio_processor: 音频处理器
            asr_pipeline: ASR 处理管道
            vad_status_handler: VAD 状态处理器
        """
        self.websocket = websocket
        self.connection_manager = connection_manager
        self.handshake_validator = handshake_validator or HandshakeValidator()
        self.audio_processor = audio_processor or AudioFrameProcessor()
        self.asr_pipeline = asr_pipeline
        self.vad_status_handler = vad_status_handler or get_global_vad_status_handler()

        # 连接状态
        self.connection_id: Optional[str] = None
        self.trace_id: Optional[str] = None
        self.handshake_completed = False
        self.running = False
        self.initial_request: Optional[Union[WebSocketRequest, HandshakeRequest, SimplifiedAudioRequest]] = None

        # status 字段状态跟踪
        self.current_status: Optional[int] = None  # 当前状态：0开始识别，1识别中，2识别结束
        self.final_status_received: bool = False  # 是否收到 status=2

        # 统计信息
        self.stats = {
            "messages_received": 0,
            "messages_processed": 0,
            "errors_occurred": 0,
            "start_time": time.time(),
        }

        logger.debug(f"WebSocket 连接处理器初始化")

    async def handle_connection(self) -> None:
        """
        处理 WebSocket 连接。

        这个方法管理连接的整个生命周期：
        1. 接受连接
        2. 处理握手
        3. 处理音频流
        4. 清理资源
        """
        try:
            # 1. 接受 WebSocket 连接
            await self.websocket.accept()
            client_ip, client_port = await self._get_client_address()

            # 2. 创建连接记录
            self.connection_id = await self.connection_manager.create_connection(
                client_ip=client_ip,
                client_port=client_port,
                user_agent=self.websocket.headers.get("user-agent")
            )

            logger.info(
                f"WebSocket 连接已接受，ID: {self.connection_id}，"
                f"客户端: {client_ip}:{client_port}"
            )

            # 3. 设置连接为运行状态
            self.running = True

            # 4. 处理握手
            handshake_success = await self._handle_handshake()
            if not handshake_success:
                logger.warning(f"握手失败，关闭连接: {self.connection_id}")
                await self._close_connection(ConnectionStatus.ERROR)
                return

            # 5. 创建 ASR 处理管道
            await self._create_asr_pipeline()

            # 6. 处理音频流
            await self._handle_audio_stream()

        except WebSocketDisconnect:
            logger.info(f"客户端断开连接: {self.connection_id}")
            await self._close_connection(ConnectionStatus.CLOSED)

        except Exception as e:
            logger.error(
                f"WebSocket 连接处理异常: {self.connection_id}，错误: {str(e)}",
                exc_info=True
            )
            await self._close_connection(ConnectionStatus.ERROR)

        finally:
            self.running = False
            logger.info(
                f"WebSocket 连接处理结束，ID: {self.connection_id}，"
                f"持续时间: {time.time() - self.stats['start_time']:.1f}秒"
            )

    async def _get_client_address(self) -> tuple:
        """获取客户端地址"""
        client = self.websocket.client
        if client:
            return client.host, client.port
        else:
            return "unknown", 0

    async def _handle_handshake(self) -> bool:
        """
        处理握手。

        Returns:
            握手是否成功
        """
        try:
            # 1. 接收握手消息（超时 5 秒）
            try:
                message = await asyncio.wait_for(
                    self.websocket.receive_json(),
                    timeout=5.0
                )
            except asyncio.TimeoutError:
                await self._send_error(
                    code="handshake_timeout",
                    message="握手超时：5 秒内未收到握手消息"
                )
                return False
            except json.JSONDecodeError:
                await self._send_error(
                    code="invalid_json",
                    message="握手消息必须是有效的 JSON"
                )
                return False

            self.stats["messages_received"] += 1

            # 2. 验证握手消息
            valid, request, error = self.handshake_validator.validate_handshake(
                message
            )

            if not valid:
                await self._send_error_message(error)
                return False

            # 3. 提取连接信息
            self.trace_id = self.handshake_validator.extract_trace_id(request)

            # 根据请求类型提取其他信息
            if isinstance(request, WebSocketRequest):
                app_id = request.header.appId
                biz_id = request.header.bizId
                # 保存完整的请求对象供后续使用
                self.initial_request = request
            elif isinstance(request, HandshakeRequest):
                app_id = request.appId
                biz_id = request.bizId
                self.initial_request = request
            else:
                # 简化格式没有 app_id 和 biz_id
                app_id = None
                biz_id = None
                self.initial_request = request

            # 4. 更新连接信息
            await self.connection_manager.update_connection(
                connection_id=self.connection_id,
                trace_id=self.trace_id,
                app_id=app_id,
                biz_id=biz_id,
                status=ConnectionStatus.READY
            )

            # 5. 发送就绪消息
            ready_message = self.handshake_validator.create_ready_message(
                self.trace_id
            )
            await self._send_json(ready_message.dict())

            # 6. 标记握手完成
            self.handshake_completed = True
            self.current_status = 0  # 握手完成，状态为0（开始识别）
            logger.info(f"握手成功，连接: {self.connection_id}，trace_id: {self.trace_id}")

            return True

        except Exception as e:
            logger.error(f"握手处理异常: {str(e)}", exc_info=True)
            await self._send_error(
                code="handshake_error",
                message=f"握手处理失败: {str(e)}"
            )
            return False

    async def _create_asr_pipeline(self) -> None:
        """创建 ASR 处理管道"""
        try:
            if self.asr_pipeline is None:
                self.asr_pipeline = ASRProcessingPipeline(
                    connection_id=self.connection_id
                )
                self.asr_pipeline.initialize()

            logger.debug(f"ASR 处理管道已创建，连接: {self.connection_id}")

            # 初始化 VAD 状态处理器并订阅连接
            await self.vad_status_handler.initialize()
            await self.vad_status_handler.subscribe_connection(
                connection_id=self.connection_id,
                websocket=self.websocket,
                event_types=["active", "inactive", "endpoint"],
                metadata={
                    "trace_id": self.trace_id,
                    "handshake_completed": self.handshake_completed
                }
            )
            logger.debug(f"VAD 状态订阅已创建，连接: {self.connection_id}")

        except Exception as e:
            logger.error(f"创建 ASR 管道失败: {str(e)}", exc_info=True)
            raise

    async def _handle_audio_stream(self) -> None:
        """处理音频流"""
        try:
            await self.connection_manager.update_connection(
                connection_id=self.connection_id,
                status=ConnectionStatus.PROCESSING
            )

            logger.info(f"开始处理音频流，连接: {self.connection_id}")

            # 主消息处理循环
            while self.running:
                try:
                    # 接收消息
                    message = await self.websocket.receive_json()
                    self.stats["messages_received"] += 1

                    # 处理消息
                    success = await self._process_message(message)
                    if not success:
                        self.stats["errors_occurred"] += 1

                    self.stats["messages_processed"] += 1

                    # 检查是否收到 status=2，如果是则断开连接
                    if self.final_status_received:
                        logger.info(f"已处理 status=2 的最后一个音频数据，主动断开连接，连接: {self.connection_id}")
                        await self._close_connection(ConnectionStatus.CLOSED)
                        break

                except asyncio.TimeoutError:
                    # 检查连接是否空闲超时
                    await self._check_idle_timeout()
                    continue

                except WebSocketDisconnect:
                    logger.info(f"客户端主动断开连接: {self.connection_id}")
                    break

                except json.JSONDecodeError:
                    await self._send_error(
                        code="invalid_json",
                        message="消息必须是有效的 JSON"
                    )
                    continue

                except Exception as e:
                    logger.error(
                        f"消息处理异常: {self.connection_id}，错误: {str(e)}",
                        exc_info=True
                    )
                    await self._send_error(
                        code="message_processing_error",
                        message=f"消息处理失败: {str(e)}"
                    )
                    continue

        except Exception as e:
            logger.error(
                f"音频流处理异常: {self.connection_id}，错误: {str(e)}",
                exc_info=True
            )
            raise

    async def _process_message(self, message: Dict[str, Any]) -> bool:
        """
        处理单个消息。

        Args:
            message: 消息字典

        Returns:
            处理是否成功
        """
        try:
            # 检测消息格式类型
            message_format = self._detect_message_format(message)

            if message_format == "full":
                return await self._process_full_format_message(message)
            elif message_format == "simplified":
                return await self._process_simplified_format_message(message)
            elif message_format == "legacy":
                return await self._process_legacy_format_message(message)
            else:
                await self._send_error(
                    code="unsupported_message_format",
                    message="不支持的消息格式"
                )
                return False

        except Exception as e:
            logger.error(
                f"消息处理失败: {self.connection_id}，错误: {str(e)}",
                exc_info=True
            )
            return False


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

    async def _process_full_format_message(self, message: Dict[str, Any]) -> bool:
        """
        处理完整格式的消息。

        Args:
            message: 消息数据

        Returns:
            处理是否成功
        """
        try:
            # 验证消息格式
            valid, request, error = self.handshake_validator.validate_handshake(message)
            if not valid:
                await self._send_error_message(error)
                return False

            if not isinstance(request, WebSocketRequest):
                await self._send_error(
                    code="invalid_message_format",
                    message="期望完整格式消息"
                )
                return False

            # 提取音频数据
            audio_data = self.handshake_validator.extract_audio_data(request)

            # 处理 status 字段
            status = request.header.status
            if status not in [0, 1, 2]:
                await self._send_error(
                    code="invalid_status",
                    message=f"无效的 status 值: {status}，必须是 0, 1 或 2"
                )
                return False

            # 更新状态跟踪
            self.current_status = status
            if status == 2:
                self.final_status_received = True
                logger.info(f"收到 status=2，将在处理完当前音频后断开连接，连接: {self.connection_id}")

            # 检查音频数据
            if not audio_data:
                # status=2 时允许空音频数据（最后一帧通知）
                if status == 2:
                    logger.info(f"status=2 且音频数据为空，直接断开连接，连接: {self.connection_id}")
                    return True  # 返回成功，循环将检测到 final_status_received 并断开连接
                else:
                    await self._send_error(
                        code="missing_audio_data",
                        message="消息中缺少音频数据"
                    )
                    return False

            # 处理音频数据
            return await self._process_audio_data(audio_data, request.header.traceId)

        except Exception as e:
            logger.error(
                f"完整格式消息处理失败: {self.connection_id}，错误: {str(e)}",
                exc_info=True
            )
            return False

    async def _process_simplified_format_message(self, message: Dict[str, Any]) -> bool:
        """
        处理简化格式的消息。

        Args:
            message: 消息数据

        Returns:
            处理是否成功
        """
        try:
            # 验证消息格式
            valid, request, error = self.handshake_validator.validate_handshake(message)
            if not valid:
                await self._send_error_message(error)
                return False

            if not isinstance(request, SimplifiedAudioRequest):
                await self._send_error(
                    code="invalid_message_format",
                    message="期望简化格式消息"
                )
                return False

            # 提取音频数据
            audio_data = request.audio

            # 检查是否已经收到 status=2
            if self.final_status_received:
                await self._send_error(
                    code="connection_closed",
                    message="连接已关闭（已收到 status=2），不再接受新的音频数据"
                )
                return False

            # 检查音频数据
            if not audio_data:
                # 简化格式空音频数据表示结束
                self.final_status_received = True
                logger.info(f"简化格式收到空音频数据，断开连接，连接: {self.connection_id}")
                return True  # 返回成功，循环将检测到 final_status_received 并断开连接

            # 简化格式默认 status=1（识别中）
            self.current_status = 1

            # 处理音频数据（简化格式没有 trace_id，使用连接 trace_id）
            trace_id = self.trace_id or str(uuid4())
            return await self._process_audio_data(audio_data, trace_id)

        except Exception as e:
            logger.error(
                f"简化格式消息处理失败: {self.connection_id}，错误: {str(e)}",
                exc_info=True
            )
            return False

    async def _process_legacy_format_message(self, message: Dict[str, Any]) -> bool:
        """
        处理向后兼容格式的消息。

        Args:
            message: 消息数据

        Returns:
            处理是否成功
        """
        try:
            # 检查消息类型
            message_type = message.get("type")

            if message_type == "audio":
                return await self._process_legacy_audio_message(message)
            else:
                await self._send_error(
                    code="unsupported_message_type",
                    message=f"不支持的消息类型: {message_type}"
                )
                return False

        except Exception as e:
            logger.error(
                f"向后兼容格式消息处理失败: {self.connection_id}，错误: {str(e)}",
                exc_info=True
            )
            return False

    async def _process_legacy_audio_message(self, message: Dict[str, Any]) -> bool:
        """
        处理向后兼容格式的音频消息。

        Args:
            message: 消息数据

        Returns:
            处理是否成功
        """
        try:
            # 1. 记录音频帧接收
            await self.connection_manager.record_audio_frame(self.connection_id)

            # 2. 处理音频帧
            success, audio_array, metadata, error = self.audio_processor.full_process(
                message
            )

            if not success:
                await self._send_error_message(error)
                return False

            # 3. 使用 ASR 管道处理
            base64_audio = message.get("data", "")
            results = self.asr_pipeline.process_audio_frame(
                base64_audio=base64_audio,
                timestamp_ms=metadata.get("timestamp")
            )

            # 4. 发送结果
            for result in results:
                await self._send_json(result)
                await self.connection_manager.record_result_sent(self.connection_id)

            # 5. 记录音频帧处理完成
            await self.connection_manager.record_audio_processed(self.connection_id)

            logger.debug(
                f"向后兼容音频消息处理成功，连接: {self.connection_id}，"
                f"结果数: {len(results)}"
            )

            return True

        except Exception as e:
            logger.error(
                f"向后兼容音频消息处理异常: {self.connection_id}，错误: {str(e)}",
                exc_info=True
            )
            await self.connection_manager.record_error(self.connection_id)
            return False

    async def _process_audio_data(self, audio_data: str, trace_id: str) -> bool:
        """
        处理音频数据。

        Args:
            audio_data: base64 编码的音频数据
            trace_id: 追踪 ID

        Returns:
            处理是否成功
        """
        try:
            # 1. 记录音频帧接收
            await self.connection_manager.record_audio_frame(self.connection_id)

            # 2. 实时 VAD 状态检测
            try:
                import base64
                import numpy as np

                # 解码 base64 音频数据
                raw_audio = base64.b64decode(audio_data)

                # 调用 VAD 状态检测
                await self.vad_status_handler.process_audio_for_vad_status(
                    connection_id=self.connection_id,
                    audio_data=raw_audio,
                    sample_rate=16000,
                    timestamp_ms=int(time.time() * 1000),
                    trace_id=trace_id
                )
            except Exception as vad_error:
                logger.warning(
                    f"VAD 状态检测失败，连接: {self.connection_id}, 错误: {str(vad_error)}"
                )
                # VAD 状态检测失败不应影响音频数据处理流程

            # 3. 使用 ASR 管道处理
            results = self.asr_pipeline.process_audio_frame(
                base64_audio=audio_data,
                timestamp_ms=int(time.time() * 1000)  # 使用当前时间戳
            )

            # 4. 发送结果
            for result in results:
                # 转换为 WebSocket 响应格式
                response = self._create_websocket_response(result, trace_id)
                await self._send_json(response.dict())
                await self.connection_manager.record_result_sent(self.connection_id)

            # 5. 记录音频帧处理完成
            await self.connection_manager.record_audio_processed(self.connection_id)

            logger.debug(
                f"音频数据处理成功，连接: {self.connection_id}，"
                f"结果数: {len(results)}，trace_id: {trace_id}"
            )

            return True

        except Exception as e:
            logger.error(
                f"音频数据处理异常: {self.connection_id}，错误: {str(e)}",
                exc_info=True
            )
            await self.connection_manager.record_error(self.connection_id)
            return False

    def _create_websocket_response(self, result: Dict[str, Any], trace_id: str) -> WebSocketResponse:
        """
        创建 WebSocket 响应。

        Args:
            result: ASR 处理结果
            trace_id: 追踪 ID

        Returns:
            WebSocket 响应对象
        """
        # 使用当前状态，如果没有则默认为1（识别中）
        status = self.current_status if self.current_status is not None else 1

        header = ResponseHeader(
            code=0,
            message="成功",
            sid=self.connection_id or str(uuid4()),
            trace_id=trace_id,
            status=status
        )

        return WebSocketResponse(
            header=header,
            payload=result
        )

    async def _check_idle_timeout(self) -> None:
        """检查空闲超时"""
        try:
            idle_connections = await self.connection_manager.get_idle_connections()
            if self.connection_id in idle_connections:
                logger.info(f"连接空闲超时: {self.connection_id}")
                await self._send_error(
                    code="idle_timeout",
                    message=f"连接空闲超过 {self.connection_manager.idle_timeout} 秒"
                )
                self.running = False

        except Exception as e:
            logger.error(f"检查空闲超时失败: {str(e)}")

    async def _send_json(self, data: Dict[str, Any]) -> None:
        """发送 JSON 消息"""
        try:
            await self.websocket.send_json(data)
        except Exception as e:
            logger.error(f"发送消息失败: {str(e)}")
            raise

    async def _send_error(self, code: str, message: str) -> None:
        """发送错误消息"""
        try:
            error_msg = {
                "type": "error",
                "code": code,
                "message": message,
                "trace_id": self.trace_id or str(uuid4())
            }
            await self._send_json(error_msg)
        except Exception as e:
            logger.error(f"发送错误消息失败: {str(e)}")

    async def _send_error_message(self, error_message) -> None:
        """发送错误消息对象"""
        if error_message:
            await self._send_json(error_message.dict())

    async def _close_connection(self, status: ConnectionStatus) -> None:
        """关闭连接"""
        try:
            if self.connection_id:
                # 停止消息处理循环
                self.running = False

                # 更新连接状态
                await self.connection_manager.update_connection(
                    connection_id=self.connection_id,
                    status=status
                )

                # 关闭 ASR 管道
                if self.asr_pipeline:
                    self.asr_pipeline.close()

                # 清理 VAD 状态订阅
                try:
                    if self.vad_status_handler:
                        await self.vad_status_handler.unsubscribe_connection(self.connection_id)
                except Exception as vad_error:
                    logger.warning(f"清理 VAD 状态订阅时发生错误: {vad_error}")

                # 实际关闭 WebSocket 连接
                try:
                    await self.websocket.close()
                except Exception as close_error:
                    logger.warning(f"关闭 WebSocket 连接时发生错误: {close_error}")

                # 移除连接记录
                await self.connection_manager.remove_connection(self.connection_id)

                logger.info(f"连接已关闭，ID: {self.connection_id}，状态: {status}")

        except Exception as e:
            logger.error(f"关闭连接失败: {str(e)}", exc_info=True)


# 导出类
__all__ = [
    "WebSocketConnectionHandler",
]