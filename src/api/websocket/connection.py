"""
WebSocket 连接状态管理器。

管理 WebSocket 连接的生命周期和状态。
"""

import asyncio
import time
import uuid
from typing import Dict, List, Optional, Set, Any
from dataclasses import dataclass, field
from enum import Enum

from src.utils.logging import get_logger

logger = get_logger(__name__)


class ConnectionStatus(str, Enum):
    """连接状态枚举"""
    CONNECTING = "connecting"  # 连接中（握手前）
    READY = "ready"  # 就绪（握手成功）
    PROCESSING = "processing"  # 处理音频中
    ERROR = "error"  # 错误状态
    CLOSING = "closing"  # 关闭中
    CLOSED = "closed"  # 已关闭


@dataclass
class ConnectionInfo:
    """连接信息"""
    connection_id: str
    client_ip: str
    client_port: int
    user_agent: Optional[str] = None
    trace_id: Optional[str] = None
    app_id: Optional[str] = None
    biz_id: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    last_activity_at: float = field(default_factory=time.time)
    status: ConnectionStatus = ConnectionStatus.CONNECTING

    # 统计信息
    audio_frames_received: int = 0
    audio_frames_processed: int = 0
    results_sent: int = 0
    errors_occurred: int = 0

    # 缓冲区
    audio_buffer: List[bytes] = field(default_factory=list)
    pending_results: List[Dict[str, Any]] = field(default_factory=list)

    def update_activity(self) -> None:
        """更新最后活动时间"""
        self.last_activity_at = time.time()

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "connection_id": self.connection_id,
            "client_ip": self.client_ip,
            "client_port": self.client_port,
            "user_agent": self.user_agent,
            "trace_id": self.trace_id,
            "app_id": self.app_id,
            "biz_id": self.biz_id,
            "created_at": self.created_at,
            "last_activity_at": self.last_activity_at,
            "status": self.status.value,
            "audio_frames_received": self.audio_frames_received,
            "audio_frames_processed": self.audio_frames_processed,
            "results_sent": self.results_sent,
            "errors_occurred": self.errors_occurred,
            "audio_buffer_size": len(self.audio_buffer),
            "pending_results_count": len(self.pending_results),
        }


class ConnectionManager:
    """
    WebSocket 连接管理器。

    管理所有活跃的 WebSocket 连接，提供连接状态跟踪和资源管理。
    """

    def __init__(self, max_connections: int = 50, idle_timeout: int = 60):
        """
        初始化连接管理器。

        Args:
            max_connections: 最大并发连接数
            idle_timeout: 空闲超时时间（秒）
        """
        self.max_connections = max_connections
        self.idle_timeout = idle_timeout

        # 连接存储
        self.connections: Dict[str, ConnectionInfo] = {}

        # 锁，用于线程安全
        self._lock = asyncio.Lock()

        logger.info(
            f"连接管理器初始化，最大连接数: {max_connections}，"
            f"空闲超时: {idle_timeout}秒"
        )

    async def start(self) -> None:
        """启动连接管理器"""
        # 连接管理器在初始化时就已经准备好，这里可以添加启动逻辑
        pass

    async def stop(self) -> None:
        """停止连接管理器"""
        # 清理所有连接
        await self.close_all_connections()

    async def create_connection(
        self,
        client_ip: str,
        client_port: int,
        user_agent: Optional[str] = None
    ) -> str:
        """
        创建新连接。

        Args:
            client_ip: 客户端 IP 地址
            client_port: 客户端端口
            user_agent: 用户代理字符串

        Returns:
            连接 ID
        """
        async with self._lock:
            # 检查连接数限制
            if len(self.connections) >= self.max_connections:
                raise RuntimeError(f"达到最大连接数限制: {self.max_connections}")

            # 生成连接 ID
            connection_id = str(uuid.uuid4())

            # 创建连接信息
            connection = ConnectionInfo(
                connection_id=connection_id,
                client_ip=client_ip,
                client_port=client_port,
                user_agent=user_agent,
                status=ConnectionStatus.CONNECTING
            )

            # 存储连接
            self.connections[connection_id] = connection

            logger.info(
                f"创建新连接，ID: {connection_id}，"
                f"客户端: {client_ip}:{client_port}"
            )

            return connection_id

    async def update_connection(
        self,
        connection_id: str,
        trace_id: Optional[str] = None,
        app_id: Optional[str] = None,
        biz_id: Optional[str] = None,
        status: Optional[ConnectionStatus] = None
    ) -> None:
        """
        更新连接信息。

        Args:
            connection_id: 连接 ID
            trace_id: 追踪 ID
            app_id: 应用 ID
            biz_id: 业务 ID
            status: 连接状态
        """
        async with self._lock:
            if connection_id not in self.connections:
                raise KeyError(f"连接不存在: {connection_id}")

            connection = self.connections[connection_id]
            connection.update_activity()

            if trace_id is not None:
                connection.trace_id = trace_id
            if app_id is not None:
                connection.app_id = app_id
            if biz_id is not None:
                connection.biz_id = biz_id
            if status is not None:
                connection.status = status

            logger.debug(f"更新连接，ID: {connection_id}，状态: {status}")

    async def get_connection(self, connection_id: str) -> ConnectionInfo:
        """
        获取连接信息。

        Args:
            connection_id: 连接 ID

        Returns:
            连接信息
        """
        async with self._lock:
            if connection_id not in self.connections:
                raise KeyError(f"连接不存在: {connection_id}")

            connection = self.connections[connection_id]
            connection.update_activity()
            return connection

    async def record_audio_frame(self, connection_id: str) -> None:
        """
        记录音频帧接收。

        Args:
            connection_id: 连接 ID
        """
        async with self._lock:
            if connection_id in self.connections:
                connection = self.connections[connection_id]
                connection.audio_frames_received += 1
                connection.update_activity()

    async def record_audio_processed(self, connection_id: str) -> None:
        """
        记录音频帧处理完成。

        Args:
            connection_id: 连接 ID
        """
        async with self._lock:
            if connection_id in self.connections:
                connection = self.connections[connection_id]
                connection.audio_frames_processed += 1
                connection.update_activity()

    async def record_result_sent(self, connection_id: str) -> None:
        """
        记录结果发送。

        Args:
            connection_id: 连接 ID
        """
        async with self._lock:
            if connection_id in self.connections:
                connection = self.connections[connection_id]
                connection.results_sent += 1
                connection.update_activity()

    async def record_error(self, connection_id: str) -> None:
        """
        记录错误发生。

        Args:
            connection_id: 连接 ID
        """
        async with self._lock:
            if connection_id in self.connections:
                connection = self.connections[connection_id]
                connection.errors_occurred += 1
                connection.update_activity()

    async def add_pending_result(
        self,
        connection_id: str,
        result: Dict[str, Any]
    ) -> None:
        """
        添加待发送结果。

        Args:
            connection_id: 连接 ID
            result: 结果字典
        """
        async with self._lock:
            if connection_id in self.connections:
                connection = self.connections[connection_id]
                connection.pending_results.append(result)
                connection.update_activity()

    async def get_pending_results(
        self,
        connection_id: str
    ) -> List[Dict[str, Any]]:
        """
        获取所有待发送结果。

        Args:
            connection_id: 连接 ID

        Returns:
            待发送结果列表
        """
        async with self._lock:
            if connection_id not in self.connections:
                return []

            connection = self.connections[connection_id]
            results = connection.pending_results.copy()
            connection.pending_results.clear()
            connection.update_activity()

            return results

    async def remove_connection(self, connection_id: str) -> Optional[ConnectionInfo]:
        """
        移除连接。

        Args:
            connection_id: 连接 ID

        Returns:
            被移除的连接信息，如果连接不存在则返回 None
        """
        async with self._lock:
            if connection_id in self.connections:
                connection = self.connections.pop(connection_id)
                connection.status = ConnectionStatus.CLOSED

                logger.info(
                    f"移除连接，ID: {connection_id}，"
                    f"持续时间: {time.time() - connection.created_at:.1f}秒"
                )

                return connection
            return None

    async def get_idle_connections(self) -> List[str]:
        """
        获取空闲超时的连接 ID 列表。

        Returns:
            空闲连接 ID 列表
        """
        async with self._lock:
            idle_connections = []
            current_time = time.time()

            for connection_id, connection in self.connections.items():
                idle_time = current_time - connection.last_activity_at
                if idle_time > self.idle_timeout:
                    idle_connections.append(connection_id)

            return idle_connections

    async def get_all_connections(self) -> List[ConnectionInfo]:
        """
        获取所有连接信息。

        Returns:
            连接信息列表
        """
        async with self._lock:
            connections = list(self.connections.values())
            for connection in connections:
                connection.update_activity()

            return connections

    async def get_stats(self) -> Dict[str, Any]:
        """
        获取连接管理器统计信息。

        Returns:
            统计信息字典
        """
        async with self._lock:
            total_connections = len(self.connections)

            status_counts = {status.value: 0 for status in ConnectionStatus}
            total_frames_received = 0
            total_frames_processed = 0
            total_results_sent = 0
            total_errors = 0

            for connection in self.connections.values():
                status_counts[connection.status.value] += 1
                total_frames_received += connection.audio_frames_received
                total_frames_processed += connection.audio_frames_processed
                total_results_sent += connection.results_sent
                total_errors += connection.errors_occurred

            return {
                "total_connections": total_connections,
                "max_connections": self.max_connections,
                "idle_timeout": self.idle_timeout,
                "status_counts": status_counts,
                "total_frames_received": total_frames_received,
                "total_frames_processed": total_frames_processed,
                "total_results_sent": total_results_sent,
                "total_errors": total_errors,
            }

    async def cleanup_idle_connections(self) -> List[str]:
        """
        清理空闲超时的连接。

        Returns:
            被清理的连接 ID 列表
        """
        idle_connections = await self.get_idle_connections()
        cleaned = []

        for connection_id in idle_connections:
            try:
                connection = await self.remove_connection(connection_id)
                if connection:
                    cleaned.append(connection_id)
                    logger.info(
                        f"清理空闲连接，ID: {connection_id}，"
                        f"空闲时间: {time.time() - connection.last_activity_at:.1f}秒"
                    )
            except Exception as e:
                logger.error(f"清理连接失败: {connection_id}，错误: {str(e)}")

        return cleaned

    async def close_all_connections(self) -> None:
        """关闭所有连接"""
        async with self._lock:
            connection_ids = list(self.connections.keys())
            for connection_id in connection_ids:
                try:
                    connection = self.connections[connection_id]
                    connection.status = ConnectionStatus.CLOSING
                    logger.debug(f"标记连接为关闭中，ID: {connection_id}")
                except Exception as e:
                    logger.error(f"标记连接失败: {connection_id}，错误: {str(e)}")

            logger.info(f"准备关闭所有连接，总数: {len(connection_ids)}")


# 导出类
__all__ = [
    "ConnectionManager",
    "ConnectionInfo",
    "ConnectionStatus",
]