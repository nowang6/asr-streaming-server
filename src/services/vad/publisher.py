"""
VAD 状态发布器。

将 VAD 状态事件广播到 WebSocket 连接。
"""

import asyncio
from typing import Dict, Set, Any, Optional, List
from dataclasses import dataclass, field
from collections import defaultdict

from src.models.vad_status import VADStatusEvent, VADStatusMessage
from src.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class SubscriberInfo:
    """订阅者信息"""
    connection_id: str
    websocket: Any  # WebSocket 连接对象
    last_active_ms: int
    metadata: Dict[str, Any] = field(default_factory=dict)


class VADStatusPublisher:
    """
    VAD 状态发布器。

    管理 VAD 状态事件的订阅和发布。
    """

    def __init__(self):
        """初始化发布器"""
        self.subscribers: Dict[str, SubscriberInfo] = {}  # connection_id -> SubscriberInfo
        self.connection_subscriptions: Dict[str, Set[str]] = defaultdict(set)  # connection_id -> event_types
        self.event_queue: asyncio.Queue = asyncio.Queue()
        self.is_running: bool = False
        self.publisher_task: Optional[asyncio.Task] = None

        logger.debug("VAD 状态发布器初始化")

    async def start(self) -> None:
        """启动发布器"""
        if self.is_running:
            return

        self.is_running = True
        self.publisher_task = asyncio.create_task(self._publish_loop())

        logger.info("VAD 状态发布器启动")

    async def stop(self) -> None:
        """停止发布器"""
        self.is_running = False

        if self.publisher_task:
            self.publisher_task.cancel()
            try:
                await self.publisher_task
            except asyncio.CancelledError:
                pass

        # 清空队列
        while not self.event_queue.empty():
            try:
                self.event_queue.get_nowait()
            except asyncio.QueueEmpty:
                break

        logger.info("VAD 状态发布器停止")

    async def subscribe(
        self,
        connection_id: str,
        websocket: Any,
        event_types: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        订阅 VAD 状态事件。

        Args:
            connection_id: 连接 ID
            websocket: WebSocket 连接对象
            event_types: 事件类型列表，如果为 None 则订阅所有类型
            metadata: 订阅元数据
        """
        import time

        if event_types is None:
            event_types = ["active", "inactive", "endpoint"]

        subscriber = SubscriberInfo(
            connection_id=connection_id,
            websocket=websocket,
            last_active_ms=int(time.time() * 1000),
            metadata=metadata or {}
        )

        self.subscribers[connection_id] = subscriber
        self.connection_subscriptions[connection_id] = set(event_types)

        logger.debug(
            f"连接 {connection_id} 订阅 VAD 状态事件，"
            f"事件类型: {event_types}"
        )

    async def unsubscribe(self, connection_id: str) -> None:
        """
        取消订阅 VAD 状态事件。

        Args:
            connection_id: 连接 ID
        """
        if connection_id in self.subscribers:
            del self.subscribers[connection_id]

        if connection_id in self.connection_subscriptions:
            del self.connection_subscriptions[connection_id]

        logger.debug(f"连接 {connection_id} 取消订阅 VAD 状态事件")

    async def publish_event(self, event: VADStatusEvent) -> None:
        """
        发布 VAD 状态事件。

        Args:
            event: VAD 状态事件
        """
        await self.event_queue.put(event)

        logger.debug(
            f"VAD 状态事件发布到队列，"
            f"连接: {event.connection_id}, 状态: {event.state.value}"
        )

    async def _publish_loop(self) -> None:
        """发布循环"""
        while self.is_running:
            try:
                # 从队列获取事件
                event = await self.event_queue.get()

                # 处理事件
                await self._process_event(event)

                # 标记任务完成
                self.event_queue.task_done()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"发布循环错误: {str(e)}", exc_info=True)
                await asyncio.sleep(0.1)  # 防止错误导致无限循环

    async def _process_event(self, event: VADStatusEvent) -> None:
        """处理单个事件"""
        import time

        connection_id = event.connection_id

        # 检查订阅者
        if connection_id not in self.subscribers:
            logger.debug(f"连接 {connection_id} 未订阅 VAD 状态事件，跳过")
            return

        subscriber = self.subscribers[connection_id]
        subscriptions = self.connection_subscriptions.get(connection_id, set())

        # 检查事件类型订阅
        if event.state.value not in subscriptions:
            logger.debug(
                f"连接 {connection_id} 未订阅 {event.state.value} 事件类型，跳过"
            )
            return

        # 更新最后活动时间
        subscriber.last_active_ms = int(time.time() * 1000)

        try:
            # 转换为消息
            message = VADStatusMessage.from_event(event)
            message_dict = message.to_dict()

            # 发送消息
            await subscriber.websocket.send_json(message_dict)

            logger.debug(
                f"VAD 状态消息发送成功，"
                f"连接: {connection_id}, 状态: {event.state.value}, "
                f"置信度: {event.confidence:.3f}"
            )

        except Exception as e:
            logger.error(
                f"发送 VAD 状态消息失败，"
                f"连接: {connection_id}, 错误: {str(e)}"
            )

            # 如果发送失败，移除订阅者
            await self.unsubscribe(connection_id)

    async def broadcast_event(
        self,
        event: VADStatusEvent,
        filter_func: Optional[callable] = None
    ) -> None:
        """
        广播事件到所有订阅者。

        Args:
            event: VAD 状态事件
            filter_func: 过滤函数，接受 SubscriberInfo 返回 bool
        """
        import time

        successful_sends = 0
        failed_sends = 0

        message = VADStatusMessage.from_event(event)
        message_dict = message.to_dict()

        for connection_id, subscriber in list(self.subscribers.items()):
            # 应用过滤器
            if filter_func and not filter_func(subscriber):
                continue

            # 检查事件类型订阅
            subscriptions = self.connection_subscriptions.get(connection_id, set())
            if event.state.value not in subscriptions:
                continue

            try:
                # 更新最后活动时间
                subscriber.last_active_ms = int(time.time() * 1000)

                # 发送消息
                await subscriber.websocket.send_json(message_dict)
                successful_sends += 1

            except Exception as e:
                logger.error(
                    f"广播 VAD 状态消息失败，"
                    f"连接: {connection_id}, 错误: {str(e)}"
                )
                failed_sends += 1

                # 如果发送失败，移除订阅者
                await self.unsubscribe(connection_id)

        if successful_sends > 0 or failed_sends > 0:
            logger.debug(
                f"VAD 状态事件广播完成，"
                f"成功: {successful_sends}, 失败: {failed_sends}, "
                f"状态: {event.state.value}"
            )

    def get_subscriber_count(self) -> int:
        """获取订阅者数量"""
        return len(self.subscribers)

    def get_subscriber_info(self, connection_id: str) -> Optional[Dict[str, Any]]:
        """获取订阅者信息"""
        if connection_id not in self.subscribers:
            return None

        subscriber = self.subscribers[connection_id]
        subscriptions = self.connection_subscriptions.get(connection_id, set())

        return {
            "connection_id": subscriber.connection_id,
            "last_active_ms": subscriber.last_active_ms,
            "metadata": subscriber.metadata,
            "subscriptions": list(subscriptions)
        }

    def cleanup_inactive_subscribers(self, max_inactive_ms: int = 30000) -> int:
        """
        清理不活动的订阅者。

        Args:
            max_inactive_ms: 最大不活动时间（毫秒）

        Returns:
            清理的订阅者数量
        """
        import time

        current_time_ms = int(time.time() * 1000)
        inactive_connections = []

        for connection_id, subscriber in self.subscribers.items():
            inactive_time = current_time_ms - subscriber.last_active_ms
            if inactive_time > max_inactive_ms:
                inactive_connections.append(connection_id)

        # 异步清理
        for connection_id in inactive_connections:
            asyncio.create_task(self.unsubscribe(connection_id))

        if inactive_connections:
            logger.info(
                f"清理 {len(inactive_connections)} 个不活动的 VAD 状态订阅者"
            )

        return len(inactive_connections)


# 全局发布器实例
_global_publisher: Optional[VADStatusPublisher] = None


def get_global_publisher() -> VADStatusPublisher:
    """获取全局发布器实例"""
    global _global_publisher
    if _global_publisher is None:
        _global_publisher = VADStatusPublisher()
    return _global_publisher


# 导出类
__all__ = [
    "VADStatusPublisher",
    "SubscriberInfo",
    "get_global_publisher"
]