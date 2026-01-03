"""
指标收集系统。

收集和暴露系统性能指标，支持 Prometheus 格式。
"""

import time
from contextlib import contextmanager
from typing import Any, Dict, Optional, Tuple
from enum import Enum

from src.config import settings, constants


class MetricType(str, Enum):
    """指标类型枚举"""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    SUMMARY = "summary"


class BaseMetricsCollector:
    """
    指标收集器基类。

    定义指标收集接口，支持不同的后端实现。
    """

    def __init__(self):
        self.metrics: Dict[str, Any] = {}

    def register_counter(self, name: str, description: str, labels: Tuple[str, ...] = ()) -> None:
        """注册计数器指标"""
        raise NotImplementedError

    def register_gauge(self, name: str, description: str, labels: Tuple[str, ...] = ()) -> None:
        """注册仪表盘指标"""
        raise NotImplementedError

    def register_histogram(self, name: str, description: str, labels: Tuple[str, ...] = ()) -> None:
        """注册直方图指标"""
        raise NotImplementedError

    def increment_counter(self, name: str, value: float = 1, labels: Dict[str, str] = None) -> None:
        """增加计数器"""
        raise NotImplementedError

    def set_gauge(self, name: str, value: float, labels: Dict[str, str] = None) -> None:
        """设置仪表盘值"""
        raise NotImplementedError

    def observe_histogram(self, name: str, value: float, labels: Dict[str, str] = None) -> None:
        """观察直方图值"""
        raise NotImplementedError

    def get_metrics(self) -> str:
        """获取指标数据（字符串格式）"""
        raise NotImplementedError


class DummyMetricsCollector(BaseMetricsCollector):
    """
    虚拟指标收集器。

    当指标收集被禁用时使用。
    """

    def register_counter(self, name: str, description: str, labels: Tuple[str, ...] = ()) -> None:
        pass

    def register_gauge(self, name: str, description: str, labels: Tuple[str, ...] = ()) -> None:
        pass

    def register_histogram(self, name: str, description: str, labels: Tuple[str, ...] = ()) -> None:
        pass

    def increment_counter(self, name: str, value: float = 1, labels: Dict[str, str] = None) -> None:
        pass

    def set_gauge(self, name: str, value: float, labels: Dict[str, str] = None) -> None:
        pass

    def observe_histogram(self, name: str, value: float, labels: Dict[str, str] = None) -> None:
        pass

    def get_metrics(self) -> str:
        return "# Metrics collection disabled\n"


try:
    from prometheus_client import (
        Counter, Gauge, Histogram, Summary,
        generate_latest, REGISTRY
    )
    from prometheus_client.core import CollectorRegistry

    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False


class PrometheusMetricsCollector(BaseMetricsCollector):
    """
    Prometheus 指标收集器。
    """

    def __init__(self):
        super().__init__()
        self.registry = CollectorRegistry()

    def register_counter(self, name: str, description: str, labels: Tuple[str, ...] = ()) -> None:
        """注册计数器指标"""
        counter = Counter(
            name,
            description,
            labelnames=labels,
            registry=self.registry
        )
        self.metrics[name] = counter

    def register_gauge(self, name: str, description: str, labels: Tuple[str, ...] = ()) -> None:
        """注册仪表盘指标"""
        gauge = Gauge(
            name,
            description,
            labelnames=labels,
            registry=self.registry
        )
        self.metrics[name] = gauge

    def register_histogram(self, name: str, description: str, labels: Tuple[str, ...] = ()) -> None:
        """注册直方图指标"""
        histogram = Histogram(
            name,
            description,
            labelnames=labels,
            registry=self.registry,
            buckets=(10, 50, 100, 250, 500, 1000, 2500, 5000, 10000)
        )
        self.metrics[name] = histogram

    def register_summary(self, name: str, description: str, labels: Tuple[str, ...] = ()) -> None:
        """注册摘要指标"""
        summary = Summary(
            name,
            description,
            labelnames=labels,
            registry=self.registry
        )
        self.metrics[name] = summary

    def increment_counter(self, name: str, value: float = 1, labels: Dict[str, str] = None) -> None:
        """增加计数器"""
        if name in self.metrics:
            metric = self.metrics[name]
            if labels:
                metric.labels(**labels).inc(value)
            else:
                metric.inc(value)

    def set_gauge(self, name: str, value: float, labels: Dict[str, str] = None) -> None:
        """设置仪表盘值"""
        if name in self.metrics:
            metric = self.metrics[name]
            if labels:
                metric.labels(**labels).set(value)
            else:
                metric.set(value)

    def observe_histogram(self, name: str, value: float, labels: Dict[str, str] = None) -> None:
        """观察直方图值"""
        if name in self.metrics:
            metric = self.metrics[name]
            if labels:
                metric.labels(**labels).observe(value)
            else:
                metric.observe(value)

    def observe_summary(self, name: str, value: float, labels: Dict[str, str] = None) -> None:
        """观察摘要值"""
        if name in self.metrics:
            metric = self.metrics[name]
            if labels:
                metric.labels(**labels).observe(value)
            else:
                metric.observe(value)

    def get_metrics(self) -> str:
        """获取指标数据（Prometheus 格式）"""
        return generate_latest(self.registry).decode('utf-8')


def create_metrics_collector() -> BaseMetricsCollector:
    """
    创建指标收集器。

    根据配置选择 Prometheus 收集器或虚拟收集器。
    """
    if settings.enable_metrics and PROMETHEUS_AVAILABLE:
        collector = PrometheusMetricsCollector()
        # 注册系统指标
        _register_system_metrics(collector)
        return collector
    else:
        return DummyMetricsCollector()


def _register_system_metrics(collector: BaseMetricsCollector) -> None:
    """注册系统指标"""
    # 连接指标
    collector.register_gauge(
        constants.METRIC_CONNECTIONS_CURRENT,
        "当前活跃连接数",
        ("app_id", "biz_id")
    )
    collector.register_counter(
        constants.METRIC_CONNECTIONS_TOTAL,
        "总连接数",
        ("app_id", "biz_id")
    )
    collector.register_counter(
        constants.METRIC_CONNECTIONS_REJECTED,
        "拒绝的连接数",
        ("app_id", "biz_id", "reason")
    )

    # 处理指标
    collector.register_histogram(
        constants.METRIC_PROCESSING_LATENCY_MS,
        "处理延迟（毫秒）",
        ("operation", "stage")
    )
    collector.register_gauge(
        constants.METRIC_QUEUE_DEPTH,
        "队列深度",
        ("queue_type",)
    )
    collector.register_gauge(
        constants.METRIC_ERROR_RATE,
        "错误率",
        ("error_type",)
    )

    # VAD 指标
    collector.register_counter(
        constants.METRIC_VAD_DETECTIONS,
        "VAD 检测次数",
        ("type",)  # speech, non_speech, eou
    )
    collector.register_counter(
        constants.METRIC_VAD_FALSE_POSITIVES,
        "VAD 误报次数"
    )

    # ASR 指标
    collector.register_counter(
        constants.METRIC_ASR_REQUESTS,
        "ASR 请求数",
        ("model", "type")  # online, offline
    )
    collector.register_gauge(
        constants.METRIC_ASR_SUCCESS_RATE,
        "ASR 成功率",
        ("model",)
    )
    collector.register_histogram(
        constants.METRIC_ASR_CONFIDENCE_AVG,
        "ASR 平均置信度",
        ("model",)
    )


class MetricsManager:
    """
    指标管理器。

    提供便捷的指标记录方法。
    """

    def __init__(self):
        self.collector = create_metrics_collector()

    def record_connection(self, app_id: str, biz_id: str) -> None:
        """记录连接建立"""
        self.collector.increment_counter(
            constants.METRIC_CONNECTIONS_TOTAL,
            labels={"app_id": app_id, "biz_id": biz_id}
        )
        self.collector.set_gauge(
            constants.METRIC_CONNECTIONS_CURRENT,
            value=1,  # 实际值需要从连接管理器获取
            labels={"app_id": app_id, "biz_id": biz_id}
        )

    def record_disconnection(self, app_id: str, biz_id: str) -> None:
        """记录连接断开"""
        self.collector.set_gauge(
            constants.METRIC_CONNECTIONS_CURRENT,
            value=-1,  # 实际值需要从连接管理器获取
            labels={"app_id": app_id, "biz_id": biz_id}
        )

    def record_processing_latency(self, operation: str, stage: str, latency_ms: float) -> None:
        """记录处理延迟"""
        self.collector.observe_histogram(
            constants.METRIC_PROCESSING_LATENCY_MS,
            latency_ms,
            labels={"operation": operation, "stage": stage}
        )

    def record_queue_depth(self, queue_type: str, depth: int) -> None:
        """记录队列深度"""
        self.collector.set_gauge(
            constants.METRIC_QUEUE_DEPTH,
            depth,
            labels={"queue_type": queue_type}
        )

    def record_error(self, error_type: str) -> None:
        """记录错误"""
        self.collector.increment_counter(
            constants.METRIC_ERROR_RATE,
            labels={"error_type": error_type}
        )

    def record_vad_detection(self, detection_type: str) -> None:
        """记录 VAD 检测"""
        self.collector.increment_counter(
            constants.METRIC_VAD_DETECTIONS,
            labels={"type": detection_type}
        )

    def record_asr_request(self, model: str, request_type: str) -> None:
        """记录 ASR 请求"""
        self.collector.increment_counter(
            constants.METRIC_ASR_REQUESTS,
            labels={"model": model, "type": request_type}
        )

    def record_asr_success(self, model: str) -> None:
        """记录 ASR 成功"""
        # 这里简化处理，实际需要计算成功率
        pass

    def record_asr_confidence(self, model: str, confidence: float) -> None:
        """记录 ASR 置信度"""
        self.collector.observe_histogram(
            constants.METRIC_ASR_CONFIDENCE_AVG,
            confidence,
            labels={"model": model}
        )

    @contextmanager
    def measure_latency(self, operation: str, stage: str):
        """测量延迟的上下文管理器"""
        start_time = time.time()
        try:
            yield
        finally:
            latency_ms = (time.time() - start_time) * 1000
            self.record_processing_latency(operation, stage, latency_ms)

    def get_metrics(self) -> str:
        """获取指标数据"""
        return self.collector.get_metrics()


# 全局指标管理器实例
metrics_manager = MetricsManager()