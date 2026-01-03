"""
常量定义。

包含系统使用的所有常量：消息类型、错误代码、音频格式、配置限制等。
"""

from enum import Enum

# ============================================
# WebSocket 消息类型
# ============================================


class MessageType(str, Enum):
    """WebSocket 消息类型枚举"""

    # 客户端到服务器
    HANDSHAKE = "handshake"
    AUDIO = "audio"

    # 服务器到客户端
    READY = "ready"
    PARTIAL = "partial"
    SENTENCE = "sentence"
    FINAL = "final"
    ERROR = "error"
    HEARTBEAT = "heartbeat"


# ============================================
# 识别结果类型
# ============================================


class RecognitionResultType(str, Enum):
    """识别结果类型枚举"""

    PARTIAL = "partial"      # 中间结果
    SENTENCE = "sentence"    # 在线ASR的话语端点结果
    FINAL = "final"          # 离线ASR的校正结果


# ============================================
# 错误代码
# ============================================


class ErrorCode(str, Enum):
    """错误代码枚举"""

    # 握手错误
    INVALID_HANDSHAKE = "invalid_handshake"
    MISSING_REQUIRED_FIELD = "missing_required_field"
    INVALID_FORMAT = "invalid_format"

    # 音频错误
    INVALID_AUDIO = "invalid_audio"
    AUDIO_TOO_LARGE = "audio_too_large"
    INVALID_AUDIO_FORMAT = "invalid_audio_format"

    # 连接和限制错误
    RATE_LIMIT = "rate_limit"
    TOO_MANY_CONNECTIONS = "too_many_connections"
    CONNECTION_TIMEOUT = "connection_timeout"

    # 服务器错误
    INTERNAL_ERROR = "internal_error"
    MODEL_LOAD_FAILED = "model_load_failed"
    SERVICE_UNAVAILABLE = "service_unavailable"

    # 处理错误
    PROCESSING_TIMEOUT = "processing_timeout"
    QUEUE_FULL = "queue_full"


# ============================================
# 音频格式常量
# ============================================

# 音频采样率（Hz）
AUDIO_SAMPLE_RATE: int = 16000

# 音频声道数（单声道）
AUDIO_CHANNELS: int = 1

# 音频位深（bits）
AUDIO_BIT_DEPTH: int = 16

# 音频字节深度（bytes）
AUDIO_BYTE_DEPTH: int = AUDIO_BIT_DEPTH // 8

# 音频帧时长（毫秒）
AUDIO_FRAME_DURATION_MS: int = 20

# 每帧采样点数
SAMPLES_PER_FRAME: int = AUDIO_SAMPLE_RATE * AUDIO_FRAME_DURATION_MS // 1000

# 每帧字节数（PCM格式）
BYTES_PER_FRAME: int = SAMPLES_PER_FRAME * AUDIO_CHANNELS * AUDIO_BYTE_DEPTH

# ============================================
# WebSocket 连接常量
# ============================================

# 心跳间隔（秒）
HEARTBEAT_INTERVAL_SECONDS: int = 30

# 心跳超时（秒）
HEARTBEAT_TIMEOUT_SECONDS: int = 60

# 最大消息大小（字节）
MAX_MESSAGE_SIZE_BYTES: int = 1024 * 1024  # 1MB

# ============================================
# VAD 常量
# ============================================

# VAD 采样率（必须与模型匹配）
VAD_SAMPLE_RATE: int = 16000

# VAD 窗口大小（毫秒）
VAD_WINDOW_SIZE_MS: int = 512  # Silero-VAD 默认

# VAD 阈值（0.0-1.0）
VAD_THRESHOLD: float = 0.5

# 最小语音持续时间（毫秒）
MIN_SPEECH_DURATION_MS: int = 250

# 最大语音持续时间（毫秒）
MAX_SPEECH_DURATION_MS: int = 15000

# ============================================
# ASR 常量
# ============================================

# 在线ASR模型名称
ONLINE_ASR_MODEL_NAME: str = "paraformer-online"

# 离线ASR模型名称
OFFLINE_ASR_MODEL_NAME: str = "funasr-nano"

# 最大转录文本长度（字符）
MAX_TRANSCRIPTION_LENGTH: int = 1000

# ============================================
# 性能目标
# ============================================

# 最大延迟（毫秒）- 部分结果
MAX_LATENCY_MS: int = 500

# 目标并发连接数
TARGET_CONCURRENT_CONNECTIONS: int = 50

# ============================================
# 隐私保护常量
# ============================================

# 禁止日志记录的字段
SENSITIVE_FIELDS = [
    "data",           # 音频数据
    "text",           # 转录文本
    "voiceprint",     # 声纹数据
    "audio_data",     # 原始音频数据
]

# ============================================
# 指标名称
# ============================================

# Prometheus 指标前缀
METRICS_PREFIX: str = "asr"

# 连接指标
METRIC_CONNECTIONS_CURRENT: str = f"{METRICS_PREFIX}_connections_current"
METRIC_CONNECTIONS_TOTAL: str = f"{METRICS_PREFIX}_connections_total"
METRIC_CONNECTIONS_REJECTED: str = f"{METRICS_PREFIX}_connections_rejected"

# 处理指标
METRIC_PROCESSING_LATENCY_MS: str = f"{METRICS_PREFIX}_processing_latency_ms"
METRIC_QUEUE_DEPTH: str = f"{METRICS_PREFIX}_queue_depth"
METRIC_ERROR_RATE: str = f"{METRICS_PREFIX}_error_rate"

# VAD 指标
METRIC_VAD_DETECTIONS: str = f"{METRICS_PREFIX}_vad_detections"
METRIC_VAD_FALSE_POSITIVES: str = f"{METRICS_PREFIX}_vad_false_positives"

# ASR 指标
METRIC_ASR_REQUESTS: str = f"{METRICS_PREFIX}_asr_requests"
METRIC_ASR_SUCCESS_RATE: str = f"{METRICS_PREFIX}_asr_success_rate"
METRIC_ASR_CONFIDENCE_AVG: str = f"{METRICS_PREFIX}_asr_confidence_avg"

# ============================================
# 路径常量
# ============================================

# 默认权重目录
DEFAULT_WEIGHTS_DIR: str = "/weights"

# 模型子目录
VAD_MODEL_SUBDIR: str = "silero-vad"
ONLINE_ASR_MODEL_SUBDIR: str = "paraformer-online"
OFFLINE_ASR_MODEL_SUBDIR: str = "funasr-nano"

# ============================================
# 其他常量
# ============================================

# 应用名称
APP_NAME: str = "asr-streaming-server"

# 应用版本
APP_VERSION: str = "0.1.0"

# Trace ID 长度
TRACE_ID_LENGTH: int = 32

# 时间格式
TIMESTAMP_FORMAT: str = "%Y-%m-%d %H:%M:%S.%f"
ISO_TIMESTAMP_FORMAT: str = "%Y-%m-%dT%H:%M:%S.%fZ"