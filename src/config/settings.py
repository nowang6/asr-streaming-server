"""
配置管理系统。

使用 pydantic BaseSettings 从环境变量和 .env 文件加载配置。
"""

import os
from pathlib import Path
from typing import Optional, List

from pydantic import Field
from pydantic_settings import BaseSettings

from src.config.constants import APP_NAME as DEFAULT_APP_NAME, APP_VERSION as DEFAULT_APP_VERSION


class Settings(BaseSettings):
    """
    ASR Streaming Server 配置。

    所有配置都可以通过环境变量设置，支持 .env 文件。
    环境变量名称与字段名相同（大写，下划线分隔）。
    """

    # ============================================
    # 应用信息
    # ============================================

    # 应用名称
    APP_NAME: str = Field(
        default=DEFAULT_APP_NAME,
        description="应用名称"
    )

    # 应用版本
    APP_VERSION: str = Field(
        default=DEFAULT_APP_VERSION,
        description="应用版本"
    )

    # ============================================
    # WebSocket 服务器配置
    # ============================================

    # WebSocket 服务器监听地址
    ws_host: str = Field(
        default="0.0.0.0",
        description="WebSocket 服务器监听地址"
    )

    # WebSocket 服务器监听端口
    ws_port: int = Field(
        default=8000,
        description="WebSocket 服务器监听端口",
        ge=1,
        le=65535
    )

    # ============================================
    # 进程池配置
    # ============================================

    # VAD 进程池工作进程数（CPU 密集型）
    vad_process_pool_workers: int = Field(
        default=4,
        description="VAD 进程池工作进程数（CPU 密集型）",
        ge=1
    )

    # VAD 进程池队列大小
    vad_process_pool_queue_size: int = Field(
        default=100,
        description="VAD 进程池队列大小",
        ge=1
    )

    # 在线 ASR 进程工作线程数（GPU 密集型）
    online_asr_workers: int = Field(
        default=2,
        description="在线 ASR 进程工作线程数（GPU 密集型）",
        ge=1
    )

    # 离线 ASR 进程工作线程数（GPU 密集型）
    offline_asr_workers: int = Field(
        default=2,
        description="离线 ASR 进程工作线程数（GPU 密集型）",
        ge=1
    )

    # ============================================
    # 连接和性能配置
    # ============================================

    # 最大并发 WebSocket 连接数
    max_connections: int = Field(
        default=50,
        description="最大并发 WebSocket 连接数",
        ge=1
    )

    # 音频帧最大大小（KB），解码后大小
    audio_frame_size_kb: int = Field(
        default=16,
        description="音频帧最大大小（KB），解码后大小",
        ge=1
    )

    # 连接空闲超时时间（秒）
    connection_idle_timeout: int = Field(
        default=60,
        description="连接空闲超时时间（秒）",
        ge=1
    )

    # 握手超时时间（秒）
    handshake_timeout: int = Field(
        default=5,
        description="握手超时时间（秒）",
        ge=1
    )

    # ============================================
    # 日志配置
    # ============================================

    # 日志级别：DEBUG, INFO, WARNING, ERROR, CRITICAL
    log_level: str = Field(
        default="INFO",
        description="日志级别：DEBUG, INFO, WARNING, ERROR, CRITICAL"
    )

    # 日志格式：json 或 text
    log_format: str = Field(
        default="json",
        description="日志格式：json 或 text"
    )

    # 日志文件路径（留空则输出到 stdout）
    log_file: Optional[str] = Field(
        default=None,
        description="日志文件路径（留空则输出到 stdout）"
    )

    # ============================================
    # GPU 配置
    # ============================================

    # 可见的 GPU 设备（逗号分隔）
    cuda_visible_devices: str = Field(
        default="0",
        description="可见的 GPU 设备（逗号分隔）"
    )

    # GPU 内存分配策略
    torch_cuda_alloc_conf: Optional[str] = Field(
        default=None,
        description="GPU 内存分配策略"
    )

    # ============================================
    # 模型配置
    # ============================================

    # 模型权重目录路径
    model_weights_dir: Path = Field(
        default=Path("/weights"),
        description="模型权重目录路径"
    )

    # VAD 模型路径（相对于 MODEL_WEIGHTS_DIR）
    vad_model_path: Path = Field(
        default=Path("silero-vad/silero_vad.jit"),
        description="VAD 模型路径（相对于 model_weights_dir）"
    )

    # VAD 检测阈值
    vad_threshold: float = Field(
        default=0.5,
        description="VAD 检测阈值",
        ge=0.0,
        le=1.0
    )

    # VAD 最小语音持续时间（毫秒）
    vad_min_speech_duration_ms: int = Field(
        default=250,
        description="VAD 最小语音持续时间（毫秒）",
        ge=1
    )

    # VAD 最小静音持续时间（毫秒）
    vad_min_silence_duration_ms: int = Field(
        default=100,
        description="VAD 最小静音持续时间（毫秒）",
        ge=1
    )

    # VAD 语音填充（毫秒）
    vad_speech_pad_ms: int = Field(
        default=30,
        description="VAD 语音填充（毫秒）",
        ge=0
    )

    # VAD 采样率（Hz）
    vad_sample_rate: int = Field(
        default=16000,
        description="VAD 采样率（Hz）",
        ge=8000
    )

    # 在线 ASR 模型路径（相对于 MODEL_WEIGHTS_DIR）
    online_asr_model_path: Path = Field(
        default=Path("paraformer-online/"),
        description="在线 ASR 模型路径（相对于 model_weights_dir）"
    )

    # 离线 ASR 模型路径（相对于 MODEL_WEIGHTS_DIR）
    offline_asr_model_path: Path = Field(
        default=Path("Fun-ASR-Nano-2512/"),
        description="离线 ASR 模型路径（相对于 model_weights_dir）"
    )

    # ============================================
    # 队列和背压配置
    # ============================================

    # VAD 队列最大深度（每个连接）
    vad_queue_size: int = Field(
        default=100,
        description="VAD 队列最大深度（每个连接）",
        ge=1
    )

    # 在线 ASR 队列最大深度
    online_asr_queue_size: int = Field(
        default=50,
        description="在线 ASR 队列最大深度",
        ge=1
    )

    # 离线 ASR 队列最大深度（0 表示无限制）
    offline_asr_queue_size: int = Field(
        default=0,
        description="离线 ASR 队列最大深度（0 表示无限制）",
        ge=0
    )

    # ============================================
    # 监控和指标配置
    # ============================================

    # 是否启用 Prometheus 指标
    enable_metrics: bool = Field(
        default=True,
        description="是否启用 Prometheus 指标"
    )

    # 指标收集间隔（秒）
    metrics_interval: int = Field(
        default=30,
        description="指标收集间隔（秒）",
        ge=1
    )

    # ============================================
    # 高级配置（通常不需要修改）
    # ============================================

    # 是否启用 API 文档（Swagger/Redoc）
    enable_docs: bool = Field(
        default=True,
        description="是否启用 API 文档（Swagger/Redoc）"
    )

    # 是否启用 CORS
    enable_cors: bool = Field(
        default=False,
        description="是否启用 CORS"
    )

    # CORS 允许的源
    cors_origins: List[str] = Field(
        default_factory=lambda: ["*"],
        description="CORS 允许的源"
    )

    # 是否允许 CORS 凭证
    cors_allow_credentials: bool = Field(
        default=True,
        description="是否允许 CORS 凭证"
    )

    # CORS 允许的方法
    cors_allow_methods: List[str] = Field(
        default_factory=lambda: ["*"],
        description="CORS 允许的方法"
    )

    # CORS 允许的头部
    cors_allow_headers: List[str] = Field(
        default_factory=lambda: ["*"],
        description="CORS 允许的头部"
    )

    # 是否启用调试模式
    debug: bool = Field(
        default=False,
        description="是否启用调试模式"
    )

    # 工作进程启动超时时间（秒）
    worker_start_timeout: int = Field(
        default=30,
        description="工作进程启动超时时间（秒）",
        ge=1
    )

    # 模型加载超时时间（秒）
    model_load_timeout: int = Field(
        default=60,
        description="模型加载超时时间（秒）",
        ge=1
    )

    # ============================================
    # 计算属性
    # ============================================

    @property
    def vad_model_full_path(self) -> Path:
        """获取 VAD 模型的完整路径"""
        return self.model_weights_dir / self.vad_model_path

    @property
    def online_asr_model_full_path(self) -> Path:
        """获取在线 ASR 模型的完整路径"""
        return self.model_weights_dir / self.online_asr_model_path

    @property
    def offline_asr_model_full_path(self) -> Path:
        """获取离线 ASR 模型的完整路径"""
        return self.model_weights_dir / self.offline_asr_model_path

    @property
    def audio_frame_max_bytes(self) -> int:
        """获取音频帧最大字节数"""
        return self.audio_frame_size_kb * 1024

    @property
    def is_json_logging(self) -> bool:
        """是否使用 JSON 日志格式"""
        return self.log_format.lower() == "json"

    class Config:
        """Pydantic 配置"""
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False  # 环境变量不区分大小写


# 全局配置实例
settings = Settings()