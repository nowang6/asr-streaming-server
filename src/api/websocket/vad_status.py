"""
VAD 状态消息处理。

处理 VAD 状态消息的生成、序列化和发送。
"""

import asyncio
import time
from typing import Dict, Any, Optional, List

from src.models.vad_status import VADStatusMessage, VADStatusEvent, VADState
from src.services.vad import VADService, VADStateManager
from src.utils.logging import get_logger

logger = get_logger(__name__)


class VADStatusHandler:
    """
    VAD 状态处理器。

    管理 VAD 状态消息的生成和发送。
    """

    def __init__(self, vad_service: Optional[VADService] = None):
        """
        初始化 VAD 状态处理器。

        Args:
            vad_service: VAD 服务实例，如果为 None 则创建新实例
        """
        self.vad_service = vad_service or VADService()
        self.subscribed_connections: Dict[str, Dict[str, Any]] = {}

        logger.debug("VAD 状态处理器初始化")

    async def initialize(self) -> None:
        """初始化 VAD 服务"""
        self.vad_service.initialize()
        logger.debug("VAD 服务初始化完成")

    async def subscribe_connection(
        self,
        connection_id: str,
        websocket: Any,
        event_types: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        订阅连接以接收 VAD 状态消息。

        Args:
            connection_id: 连接 ID
            websocket: WebSocket 连接对象
            event_types: 事件类型列表，如果为 None 则订阅所有类型
            metadata: 订阅元数据
        """
        if event_types is None:
            event_types = ["active", "inactive", "endpoint"]

        await self.vad_service.subscribe_to_vad_status(
            connection_id=connection_id,
            websocket=websocket,
            event_types=event_types,
            metadata=metadata
        )

        self.subscribed_connections[connection_id] = {
            "websocket": websocket,
            "event_types": event_types,
            "metadata": metadata or {},
            "subscribed_at": time.time()
        }

        logger.debug(
            f"连接 {connection_id} 已订阅 VAD 状态消息，"
            f"事件类型: {event_types}"
        )

    async def unsubscribe_connection(self, connection_id: str) -> None:
        """
        取消订阅连接的 VAD 状态消息。

        Args:
            connection_id: 连接 ID
        """
        await self.vad_service.unsubscribe_from_vad_status(connection_id)

        if connection_id in self.subscribed_connections:
            del self.subscribed_connections[connection_id]

        logger.debug(f"连接 {connection_id} 已取消订阅 VAD 状态消息")

    async def process_audio_for_vad_status(
        self,
        connection_id: str,
        audio_data: bytes,
        sample_rate: int = 16000,
        timestamp_ms: Optional[int] = None,
        audio_frame_index: Optional[int] = None,
        trace_id: Optional[str] = None
    ) -> Optional[VADStatusEvent]:
        """
        处理音频数据以检测 VAD 状态。

        Args:
            connection_id: 连接 ID
            audio_data: 原始音频数据（字节）
            sample_rate: 采样率，必须为 16000 Hz
            timestamp_ms: 时间戳（毫秒）
            audio_frame_index: 音频帧索引
            trace_id: 追踪 ID

        Returns:
            VAD 状态事件（如果状态发生变化），否则为 None
        """
        try:
            # 转换为 numpy 数组
            import numpy as np
            import struct

            # 假设音频数据为 16 位有符号 PCM
            audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0

            # 检测 VAD 状态
            status_event = await self.vad_service.detect_realtime_status(
                connection_id=connection_id,
                audio_data=audio_array,
                sample_rate=sample_rate,
                timestamp_ms=timestamp_ms,
                audio_frame_index=audio_frame_index,
                trace_id=trace_id
            )

            return status_event

        except Exception as e:
            logger.error(
                f"处理音频 VAD 状态失败，连接: {connection_id}, 错误: {str(e)}",
                exc_info=True
            )
            return None

    async def send_vad_status_message(
        self,
        connection_id: str,
        status_event: VADStatusEvent
    ) -> bool:
        """
        发送 VAD 状态消息到指定连接。

        Args:
            connection_id: 连接 ID
            status_event: VAD 状态事件

        Returns:
            发送是否成功
        """
        if connection_id not in self.subscribed_connections:
            logger.debug(f"连接 {connection_id} 未订阅 VAD 状态消息，跳过发送")
            return False

        try:
            # 转换为消息
            message = VADStatusMessage.from_event(status_event)
            message_dict = message.to_dict()

            # 获取 WebSocket 连接
            websocket = self.subscribed_connections[connection_id]["websocket"]

            # 发送消息
            await websocket.send_json(message_dict)

            logger.debug(
                f"VAD 状态消息发送成功，连接: {connection_id}, "
                f"状态: {status_event.state.value}, "
                f"置信度: {status_event.confidence:.3f}"
            )

            return True

        except Exception as e:
            logger.error(
                f"发送 VAD 状态消息失败，连接: {connection_id}, 错误: {str(e)}"
            )

            # 发送失败，取消订阅
            await self.unsubscribe_connection(connection_id)
            return False

    async def broadcast_vad_status_message(
        self,
        status_event: VADStatusEvent,
        filter_func: Optional[callable] = None
    ) -> Dict[str, Any]:
        """
        广播 VAD 状态消息到所有订阅者。

        Args:
            status_event: VAD 状态事件
            filter_func: 过滤函数，接受连接信息字典返回 bool

        Returns:
            广播统计信息
        """
        stats = {
            "total_subscribers": len(self.subscribed_connections),
            "successful_sends": 0,
            "failed_sends": 0,
            "filtered_out": 0
        }

        message = VADStatusMessage.from_event(status_event)
        message_dict = message.to_dict()

        for connection_id, connection_info in list(self.subscribed_connections.items()):
            # 应用过滤器
            if filter_func and not filter_func(connection_info):
                stats["filtered_out"] += 1
                continue

            # 检查事件类型订阅
            event_types = connection_info.get("event_types", [])
            if status_event.state.value not in event_types:
                stats["filtered_out"] += 1
                continue

            try:
                websocket = connection_info["websocket"]
                await websocket.send_json(message_dict)
                stats["successful_sends"] += 1

            except Exception as e:
                logger.error(
                    f"广播 VAD 状态消息失败，连接: {connection_id}, 错误: {str(e)}"
                )
                stats["failed_sends"] += 1

                # 发送失败，取消订阅
                await self.unsubscribe_connection(connection_id)

        if stats["successful_sends"] > 0 or stats["failed_sends"] > 0:
            logger.debug(
                f"VAD 状态消息广播完成，成功: {stats['successful_sends']}, "
                f"失败: {stats['failed_sends']}, 过滤: {stats['filtered_out']}"
            )

        return stats

    def get_connection_state(
        self,
        connection_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        获取连接的 VAD 状态信息。

        Args:
            connection_id: 连接 ID

        Returns:
            状态信息字典，如果连接不存在则返回 None
        """
        state_manager = self.vad_service.get_connection_state_manager(connection_id)
        if not state_manager:
            return None

        state_info = state_manager.get_current_status()

        # 添加订阅信息
        if connection_id in self.subscribed_connections:
            subscription = self.subscribed_connections[connection_id]
            state_info.update({
                "subscribed": True,
                "event_types": subscription["event_types"],
                "subscribed_at": subscription["subscribed_at"]
            })
        else:
            state_info["subscribed"] = False

        return state_info

    def get_subscribed_connections(self) -> List[str]:
        """获取所有已订阅的连接 ID"""
        return list(self.subscribed_connections.keys())

    def cleanup_inactive_connections(self, max_inactive_seconds: int = 30) -> int:
        """
        清理不活动的连接。

        Args:
            max_inactive_seconds: 最大不活动时间（秒）

        Returns:
            清理的连接数量
        """
        current_time = time.time()
        inactive_connections = []

        for connection_id, connection_info in self.subscribed_connections.items():
            inactive_time = current_time - connection_info["subscribed_at"]
            if inactive_time > max_inactive_seconds:
                inactive_connections.append(connection_id)

        # 异步清理
        for connection_id in inactive_connections:
            asyncio.create_task(self.unsubscribe_connection(connection_id))

        if inactive_connections:
            logger.info(
                f"清理 {len(inactive_connections)} 个不活动的 VAD 状态连接"
            )

        return len(inactive_connections)

    async def close(self) -> None:
        """关闭 VAD 状态处理器"""
        # 取消所有订阅
        for connection_id in list(self.subscribed_connections.keys()):
            await self.unsubscribe_connection(connection_id)

        # 关闭 VAD 服务
        self.vad_service.close()

        logger.debug("VAD 状态处理器已关闭")


# 全局 VAD 状态处理器实例
_global_vad_status_handler: Optional[VADStatusHandler] = None


def get_global_vad_status_handler() -> VADStatusHandler:
    """获取全局 VAD 状态处理器实例"""
    global _global_vad_status_handler
    if _global_vad_status_handler is None:
        _global_vad_status_handler = VADStatusHandler()
    return _global_vad_status_handler


# 导出类
__all__ = [
    "VADStatusHandler",
    "get_global_vad_status_handler"
]