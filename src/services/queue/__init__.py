"""
消息队列管理器。

管理组件间的消息传递，使用 multiprocessing.Queue 实现进程间通信。
"""

import multiprocessing as mp
import queue
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from src.utils.logging import get_logger

logger = get_logger(__name__)


class MessageType(str, Enum):
    """消息类型枚举"""
    AUDIO_FRAME = "audio_frame"  # 原始音频帧
    VAD_SEGMENT = "vad_segment"  # VAD 检测到的语音片段
    ASR_RESULT = "asr_result"  # ASR 识别结果
    EOU_DETECTED = "eou_detected"  # 话语端点检测
    ERROR = "error"  # 错误消息
    CONTROL = "control"  # 控制消息


@dataclass
class Message:
    """消息数据类"""
    message_id: str
    message_type: MessageType
    data: Any
    timestamp: float
    priority: int = 0  # 优先级（数字越小优先级越高）
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    def __lt__(self, other: 'Message') -> bool:
        """优先级比较（用于优先队列）"""
        return self.priority < other.priority


@dataclass
class QueueStats:
    """队列统计信息"""
    messages_received: int = 0
    messages_processed: int = 0
    messages_dropped: int = 0
    queue_size: int = 0
    max_queue_size: int = 0
    avg_processing_time: float = 0.0


class MessageQueueManager:
    """
    消息队列管理器。

    管理多个消息队列，支持优先级和流量控制。
    """

    def __init__(
        self,
        max_queue_size: int = 1000,
        max_workers: int = 4,
        enable_priority: bool = True
    ):
        """
        初始化消息队列管理器。

        Args:
            max_queue_size: 每个队列的最大大小
            max_workers: 最大工作线程数（用于异步处理）
            enable_priority: 是否启用优先级队列
        """
        self.max_queue_size = max_queue_size
        self.max_workers = max_workers
        self.enable_priority = enable_priority

        # 主消息队列（进程安全）
        self.queue = mp.Queue(maxsize=max_queue_size)

        # 消息回调注册表：message_type -> [callbacks]
        self.callbacks: Dict[MessageType, List[callable]] = {}

        # 统计信息
        self.stats = QueueStats()
        self.stats.max_queue_size = max_queue_size

        # 控制标志
        self.running = False
        self.workers = []

        logger.info(
            f"消息队列管理器初始化，最大队列大小: {max_queue_size}，"
            f"最大工作线程: {max_workers}"
        )

    def start(self) -> None:
        """启动消息队列管理器"""
        if self.running:
            logger.warning("消息队列管理器已经启动")
            return

        self.running = True

        # 启动工作线程
        for i in range(self.max_workers):
            worker = mp.Process(
                target=self._worker_loop,
                args=(i,),
                name=f"MessageQueueWorker-{i}",
                daemon=True
            )
            worker.start()
            self.workers.append(worker)

        logger.info(f"消息队列管理器启动，工作线程数: {self.max_workers}")

    def stop(self, timeout: int = 30) -> None:
        """停止消息队列管理器"""
        if not self.running:
            logger.warning("消息队列管理器已经停止")
            return

        logger.info("停止消息队列管理器")

        # 发送停止信号
        self.running = False

        # 向队列发送停止信号
        for _ in range(self.max_workers):
            try:
                self.queue.put_nowait(None)  # None 作为停止信号
            except queue.Full:
                pass

        # 等待工作线程结束
        for i, worker in enumerate(self.workers):
            worker.join(timeout=timeout)
            if worker.is_alive():
                logger.warning(f"工作线程 {i} 没有在 {timeout} 秒内停止")

        self.workers.clear()
        logger.info("消息队列管理器已停止")

    def publish(
        self,
        message_type: MessageType,
        data: Any,
        priority: int = 0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        发布消息到队列。

        Args:
            message_type: 消息类型
            data: 消息数据
            priority: 消息优先级（数字越小优先级越高）
            metadata: 元数据

        Returns:
            消息 ID
        """
        if not self.running:
            raise RuntimeError("消息队列管理器未启动")

        message_id = str(uuid.uuid4())
        message = Message(
            message_id=message_id,
            message_type=message_type,
            data=data,
            timestamp=time.time(),
            priority=priority,
            metadata=metadata or {}
        )

        try:
            self.queue.put_nowait(message)
            self.stats.messages_received += 1
            self.stats.queue_size = self.queue.qsize()

            logger.debug(
                f"消息发布成功，ID: {message_id}，类型: {message_type}，"
                f"优先级: {priority}"
            )

            return message_id

        except queue.Full:
            self.stats.messages_dropped += 1
            logger.warning(
                f"消息队列已满，消息被丢弃，类型: {message_type}"
            )
            raise queue.Full(f"消息队列已满，最大大小: {self.max_queue_size}")

    def subscribe(
        self,
        message_type: MessageType,
        callback: callable
    ) -> None:
        """
        订阅特定类型的消息。

        Args:
            message_type: 要订阅的消息类型
            callback: 回调函数，接收 Message 对象作为参数
        """
        if message_type not in self.callbacks:
            self.callbacks[message_type] = []

        self.callbacks[message_type].append(callback)
        logger.debug(f"消息订阅添加，类型: {message_type}")

    def unsubscribe(
        self,
        message_type: MessageType,
        callback: callable
    ) -> None:
        """
        取消订阅消息。

        Args:
            message_type: 消息类型
            callback: 要移除的回调函数
        """
        if message_type in self.callbacks:
            if callback in self.callbacks[message_type]:
                self.callbacks[message_type].remove(callback)
                logger.debug(f"消息订阅移除，类型: {message_type}")

                # 如果回调列表为空，删除该消息类型的条目
                if not self.callbacks[message_type]:
                    del self.callbacks[message_type]
            else:
                logger.warning(f"回调函数未找到，类型: {message_type}")
        else:
            logger.warning(f"消息类型未找到: {message_type}")

    def get_stats(self) -> QueueStats:
        """获取队列统计信息"""
        stats = QueueStats(
            messages_received=self.stats.messages_received,
            messages_processed=self.stats.messages_processed,
            messages_dropped=self.stats.messages_dropped,
            queue_size=self.queue.qsize(),
            max_queue_size=self.stats.max_queue_size,
            avg_processing_time=self.stats.avg_processing_time
        )
        return stats

    def _worker_loop(self, worker_id: int) -> None:
        """工作线程循环"""
        worker_name = f"MessageQueueWorker-{worker_id}"
        worker_logger = get_logger(f"{__name__}.{worker_name}")

        worker_logger.info(f"工作线程启动")

        try:
            while self.running:
                try:
                    # 获取消息（阻塞，但有超时以检查 running 标志）
                    try:
                        message = self.queue.get(timeout=1.0)
                    except queue.Empty:
                        continue

                    # 检查停止信号
                    if message is None:
                        worker_logger.info("收到停止信号")
                        break

                    # 处理消息
                    start_time = time.time()
                    self._process_message(message)
                    processing_time = time.time() - start_time

                    # 更新统计信息
                    self.stats.messages_processed += 1
                    self.stats.queue_size = self.queue.qsize()

                    # 更新平均处理时间（指数移动平均）
                    alpha = 0.1
                    self.stats.avg_processing_time = (
                        alpha * processing_time +
                        (1 - alpha) * self.stats.avg_processing_time
                    )

                    worker_logger.debug(
                        f"消息处理完成，ID: {message.message_id}，"
                        f"类型: {message.message_type}，"
                        f"处理时间: {processing_time:.3f}s"
                    )

                except Exception as e:
                    worker_logger.error(f"消息处理错误: {str(e)}", exc_info=True)
                    time.sleep(0.1)  # 避免错误循环

        except KeyboardInterrupt:
            worker_logger.info("工作线程被中断")
        finally:
            worker_logger.info("工作线程退出")

    def _process_message(self, message: Message) -> None:
        """处理单个消息"""
        message_type = message.message_type

        # 检查是否有该消息类型的回调
        if message_type not in self.callbacks:
            logger.debug(f"没有找到消息类型的回调: {message_type}")
            return

        # 调用所有注册的回调
        callbacks = self.callbacks[message_type]
        for callback in callbacks:
            try:
                callback(message)
            except Exception as e:
                logger.error(
                    f"消息回调执行失败，类型: {message_type}，错误: {str(e)}",
                    exc_info=True
                )

    def clear_queue(self) -> None:
        """清空队列"""
        try:
            while True:
                self.queue.get_nowait()
        except queue.Empty:
            pass

        logger.info("消息队列已清空")

    def __enter__(self):
        """上下文管理器入口"""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.stop()


# 导出类
__all__ = [
    "MessageQueueManager",
    "Message",
    "MessageType",
    "QueueStats",
]