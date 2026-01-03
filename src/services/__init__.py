"""
服务层模块。

包含核心服务：VAD、ASR、消息队列、音频处理等。
"""

import multiprocessing as mp
import queue
import time
from abc import ABC, abstractmethod
from multiprocessing import Process, Queue
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar
from uuid import uuid4

import numpy as np

from src.config import settings
from src.utils.logging import get_logger

# 类型变量
T = TypeVar('T')  # 输入类型
R = TypeVar('R')  # 输出类型

# 获取日志记录器
logger = get_logger(__name__)


class ProcessPoolError(Exception):
    """进程池错误基类"""
    pass


class ProcessPoolTimeoutError(ProcessPoolError):
    """进程池超时错误"""
    pass


class ProcessPoolWorkerError(ProcessPoolError):
    """工作进程错误"""
    pass


class Task:
    """任务类"""

    def __init__(self, task_id: str, data: Any, priority: int = 0):
        self.task_id = task_id
        self.data = data
        self.priority = priority
        self.created_at = time.time()
        self.started_at: Optional[float] = None
        self.completed_at: Optional[float] = None

    def __lt__(self, other: 'Task') -> bool:
        """优先级比较（优先级数字越小，优先级越高）"""
        return self.priority < other.priority


class Result:
    """结果类"""

    def __init__(self, task_id: str, data: Any = None, error: Optional[str] = None):
        self.task_id = task_id
        self.data = data
        self.error = error
        self.completed_at = time.time()


class ProcessPoolManager(ABC):
    """
    进程池管理器基类。

    管理一个进程池，处理任务分发和结果收集。
    """

    def __init__(
        self,
        worker_func: Callable[[T], R],
        num_workers: int = 1,
        queue_size: int = 100,
        worker_timeout: int = 30,
        name: str = "ProcessPool"
    ):
        """
        初始化进程池管理器。

        Args:
            worker_func: 工作进程函数
            num_workers: 工作进程数量
            queue_size: 任务队列大小
            worker_timeout: 工作进程启动超时（秒）
            name: 进程池名称
        """
        self.worker_func = worker_func
        self.num_workers = num_workers
        self.queue_size = queue_size
        self.worker_timeout = worker_timeout
        self.name = name

        # 进程和队列
        self.task_queue: Optional[Queue] = None
        self.result_queue: Optional[Queue] = None
        self.workers: List[Process] = []
        self.running = False

        # 任务跟踪
        self.pending_tasks: Dict[str, Task] = {}
        self.completed_results: Dict[str, Result] = {}

        # 统计信息
        self.stats = {
            "tasks_received": 0,
            "tasks_completed": 0,
            "tasks_failed": 0,
            "workers_started": 0,
            "workers_stopped": 0,
        }

        self.logger = get_logger(f"{__name__}.{name}")

    def start(self) -> None:
        """启动进程池"""
        if self.running:
            self.logger.warning(f"{self.name} 已经启动")
            return

        self.logger.info(f"启动 {self.name}，工作进程数：{self.num_workers}")

        # 创建队列
        self.task_queue = Queue(maxsize=self.queue_size)
        self.result_queue = Queue()

        # 启动工作进程
        for i in range(self.num_workers):
            worker = Process(
                target=self._worker_loop,
                args=(self.task_queue, self.result_queue, i),
                name=f"{self.name}-Worker-{i}",
                daemon=True
            )
            worker.start()
            self.workers.append(worker)
            self.stats["workers_started"] += 1

        # 启动结果收集线程
        self.running = True

        self.logger.info(f"{self.name} 启动完成")

    def stop(self, timeout: int = 30) -> None:
        """停止进程池"""
        if not self.running:
            self.logger.warning(f"{self.name} 已经停止")
            return

        self.logger.info(f"停止 {self.name}")

        # 发送停止信号
        self.running = False

        # 向任务队列发送停止信号
        for _ in range(self.num_workers):
            try:
                self.task_queue.put_nowait((None, None))  # 停止信号
            except queue.Full:
                pass

        # 等待工作进程结束
        for i, worker in enumerate(self.workers):
            worker.join(timeout=timeout)
            if worker.is_alive():
                self.logger.warning(f"工作进程 {i} 没有在 {timeout} 秒内停止，强制终止")
                worker.terminate()
            else:
                self.stats["workers_stopped"] += 1

        # 清理
        self.workers.clear()
        self.task_queue.close()
        self.result_queue.close()

        self.logger.info(f"{self.name} 已停止")

    def submit(self, data: T, priority: int = 0) -> str:
        """
        提交任务。

        Args:
            data: 任务数据
            priority: 任务优先级（数字越小优先级越高）

        Returns:
            任务ID
        """
        if not self.running:
            raise ProcessPoolError(f"{self.name} 未启动")

        task_id = str(uuid4())
        task = Task(task_id, data, priority)

        try:
            self.task_queue.put_nowait((task_id, data, priority))
            self.pending_tasks[task_id] = task
            self.stats["tasks_received"] += 1
            self.logger.debug(f"提交任务: {task_id}", extra={"task_id": task_id})
            return task_id
        except queue.Full:
            raise ProcessPoolError(f"{self.name} 任务队列已满")

    def get_result(self, task_id: str, timeout: Optional[float] = None) -> Optional[Result]:
        """
        获取任务结果。

        Args:
            task_id: 任务ID
            timeout: 超时时间（秒）

        Returns:
            任务结果，如果超时返回None
        """
        start_time = time.time()

        while timeout is None or (time.time() - start_time) < timeout:
            # 检查已完成结果
            if task_id in self.completed_results:
                result = self.completed_results.pop(task_id)
                if task_id in self.pending_tasks:
                    task = self.pending_tasks.pop(task_id)
                    if result.error:
                        self.stats["tasks_failed"] += 1
                    else:
                        self.stats["tasks_completed"] += 1
                return result

            # 尝试从结果队列获取
            try:
                task_id_result, data, error = self.result_queue.get_nowait()
                result = Result(task_id_result, data, error)
                self.completed_results[task_id_result] = result

                if task_id_result == task_id:
                    if task_id in self.pending_tasks:
                        task = self.pending_tasks.pop(task_id)
                        if error:
                            self.stats["tasks_failed"] += 1
                        else:
                            self.stats["tasks_completed"] += 1
                    return result
            except queue.Empty:
                pass

            time.sleep(0.01)  # 避免CPU占用过高

        return None

    def collect_results(self, timeout: float = 0.1) -> List[Result]:
        """
        收集所有可用结果。

        Args:
            timeout: 超时时间（秒）

        Returns:
            结果列表
        """
        results = []
        start_time = time.time()

        while (time.time() - start_time) < timeout:
            try:
                task_id, data, error = self.result_queue.get_nowait()
                result = Result(task_id, data, error)
                self.completed_results[task_id] = results.append(result)

                if task_id in self.pending_tasks:
                    task = self.pending_tasks.pop(task_id)
                    if error:
                        self.stats["tasks_failed"] += 1
                    else:
                        self.stats["tasks_completed"] += 1
            except queue.Empty:
                break

        return results

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        stats.update({
            "running": self.running,
            "num_workers": len(self.workers),
            "pending_tasks": len(self.pending_tasks),
            "completed_results": len(self.completed_results),
            "queue_size": self.queue_size,
            "queue_used": self.task_queue.qsize() if self.task_queue else 0,
        })
        return stats

    def _worker_loop(self, task_queue: Queue, result_queue: Queue, worker_id: int) -> None:
        """工作进程循环"""
        worker_name = f"{self.name}-Worker-{worker_id}"
        worker_logger = get_logger(f"{__name__}.{worker_name}")

        worker_logger.info(f"工作进程启动")

        try:
            while True:
                try:
                    # 获取任务
                    task_id, data, priority = task_queue.get()

                    # 检查停止信号
                    if task_id is None and data is None:
                        worker_logger.info("收到停止信号")
                        break

                    # 处理任务
                    start_time = time.time()
                    try:
                        result = self.worker_func(data)
                        processing_time = time.time() - start_time

                        worker_logger.debug(
                            f"任务完成: {task_id}",
                            extra={
                                "task_id": task_id,
                                "processing_time": processing_time
                            }
                        )

                        # 发送结果
                        result_queue.put((task_id, result, None))

                    except Exception as e:
                        processing_time = time.time() - start_time
                        error_msg = f"任务处理失败: {str(e)}"

                        worker_logger.error(
                            f"任务失败: {task_id}",
                            extra={
                                "task_id": task_id,
                                "processing_time": processing_time,
                                "error": str(e)
                            }
                        )

                        # 发送错误
                        result_queue.put((task_id, None, error_msg))

                except queue.Empty:
                    time.sleep(0.01)
                except Exception as e:
                    worker_logger.error(f"工作进程错误: {str(e)}", exc_info=True)
                    time.sleep(1)  # 避免错误循环

        except KeyboardInterrupt:
            worker_logger.info("工作进程被中断")
        finally:
            worker_logger.info("工作进程退出")

    def __enter__(self):
        """上下文管理器入口"""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.stop()

    def __del__(self):
        """析构函数"""
        if self.running:
            self.logger.warning(f"{self.name} 仍在运行，强制停止")
            self.stop()


class ASRProcessingPipeline:
    """
    ASR 处理管道。

    集成 VAD 和在线 ASR 服务，提供完整的音频处理流程。
    """

    def __init__(
        self,
        vad_service=None,
        asr_service=None,
        audio_processor=None,
        connection_id: str = None
    ):
        """
        初始化处理管道。

        Args:
            vad_service: VAD 服务实例，如果为 None 则创建新实例
            asr_service: 在线 ASR 服务实例，如果为 None 则创建新实例
            audio_processor: 音频处理器实例，如果为 None 则创建新实例
            connection_id: 连接 ID，如果为 None 则自动生成
        """
        from .vad import VADService, VADConfig
        from .asr_online import ASROnlineService, ASROnlineConfig
        from .processor import AudioProcessor, AudioProcessorConfig

        # 初始化服务
        self.vad_service = vad_service or VADService(VADConfig())
        self.asr_service = asr_service or ASROnlineService(ASROnlineConfig())
        self.audio_processor = audio_processor or AudioProcessor(AudioProcessorConfig())

        # 连接管理
        self.connection_id = connection_id or str(uuid4())
        self.asr_service.create_connection(self.connection_id)

        # 状态跟踪
        self.audio_buffer = []
        self.buffer_duration_ms = 0
        self.max_buffer_duration_ms = 5000  # 最大缓冲时长 5 秒

        self.logger = get_logger(f"{__name__}.ASRProcessingPipeline.{self.connection_id}")
        self.logger.info(f"ASR 处理管道初始化，连接 ID: {self.connection_id}")

    def initialize(self) -> None:
        """初始化所有服务"""
        self.vad_service.initialize()
        self.asr_service.initialize()
        self.logger.info("所有服务初始化完成")

    def process_audio_frame(
        self,
        base64_audio: str,
        timestamp_ms: int = None
    ) -> List[Dict[str, Any]]:
        """
        处理音频帧。

        Args:
            base64_audio: Base64 编码的音频数据
            timestamp_ms: 时间戳（毫秒），可选

        Returns:
            识别结果列表
        """
        try:
            # 1. 音频预处理
            audio_array = self.audio_processor.process_audio_frame(base64_audio)

            # 2. 添加到缓冲区
            self.audio_buffer.append(audio_array)
            frame_duration_ms = len(audio_array) * 1000 // 16000
            self.buffer_duration_ms += frame_duration_ms

            # 3. VAD 检测
            vad_results = self.vad_service.detect(audio_array)

            results = []
            if vad_results:
                # 检测到语音活动
                for start_ms, end_ms, is_eou in vad_results:
                    # 提取语音片段
                    start_sample = start_ms * 16000 // 1000
                    end_sample = end_ms * 16000 // 1000

                    # 从缓冲区提取完整片段（简化版本，实际需要更复杂的缓冲区管理）
                    segment_audio = self._extract_audio_segment(start_sample, end_sample)

                    # 4. ASR 处理
                    is_final = is_eou  # 如果检测到 EOU，则作为最终块处理
                    asr_results = self.asr_service.process_chunk(
                        connection_id=self.connection_id,
                        audio_chunk=segment_audio,
                        is_final=is_final
                    )

                    # 格式化结果
                    for result in asr_results:
                        formatted = {
                            "text": result.get("text", ""),
                            "type": "partial" if not is_final else "sentence",
                            "bg": start_ms,
                            "ed": end_ms,
                            "confidence": result.get("confidence", 0.0),
                            "trace_id": self.connection_id,
                            "segment_id": self.asr_service.get_segment_id(self.connection_id)
                        }
                        results.append(formatted)

                    # 如果检测到 EOU，重置 ASR 连接状态
                    if is_eou:
                        self.asr_service.reset_connection(self.connection_id)
                        self._clear_buffer()  # 清空缓冲区

            # 5. 检查缓冲区是否过大
            if self.buffer_duration_ms > self.max_buffer_duration_ms:
                self.logger.warning(f"音频缓冲区过大: {self.buffer_duration_ms}ms，清空缓冲区")
                self._clear_buffer()

            return results

        except Exception as e:
            self.logger.error(f"音频帧处理失败: {str(e)}", exc_info=True)
            raise

    def _extract_audio_segment(self, start_sample: int, end_sample: int) -> np.ndarray:
        """
        从音频缓冲区提取指定范围的音频片段。

        Args:
            start_sample: 开始样本索引
            end_sample: 结束样本索引

        Returns:
            音频片段数组
        """
        # 简化实现：假设当前帧包含整个片段
        # 实际实现需要从缓冲区中提取跨多个帧的片段
        import numpy as np

        # 将缓冲区中的所有帧连接起来
        if self.audio_buffer:
            concatenated = np.concatenate(self.audio_buffer)
            segment = concatenated[start_sample:end_sample]
            return segment
        else:
            raise ValueError("音频缓冲区为空")

    def _clear_buffer(self) -> None:
        """清空音频缓冲区"""
        self.audio_buffer.clear()
        self.buffer_duration_ms = 0
        self.logger.debug("音频缓冲区已清空")

    def close(self) -> None:
        """关闭管道，释放资源"""
        self.asr_service.close_connection(self.connection_id)
        self.vad_service.close()
        self.asr_service.close()
        self.logger.info(f"ASR 处理管道关闭，连接 ID: {self.connection_id}")

    def __enter__(self):
        """上下文管理器入口"""
        self.initialize()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()


# 导出类
__all__ = [
    "ProcessPoolManager",
    "ProcessPoolError",
    "ProcessPoolTimeoutError",
    "ProcessPoolWorkerError",
    "Task",
    "Result",
    "ASRProcessingPipeline",
]