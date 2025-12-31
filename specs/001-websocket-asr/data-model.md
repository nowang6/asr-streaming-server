# 数据模型

## AudioFrame
表示通过WebSocket发送的一块音频数据。

| 字段 | 类型 | 描述 | 约束 |
|-------|------|-------------|-------------|
| data | string | Base64编码的音频数据 | 最大大小16KB（解码后） |
| timestamp | integer | 客户端时间戳，毫秒 | 可选 |
| sequence | integer | 用于排序的帧序列号 | 可选 |

## RecognitionResult
带有元数据的转录文本，作为WebSocket消息返回。

| 字段 | 类型 | 描述 | 约束 |
|-------|------|-------------|-------------|
| text | string | 转录文本 | |
| type | enum | "partial", "sentence", "final" | "partial": 中间结果；"sentence": 来自在线ASR的话语端点结果；"final": 来自离线ASR的校正结果 |
| bg | integer | 相对于音频开始的开始时间，毫秒 | 对词/句子必需 |
| ed | integer | 相对于音频开始的结束时间，毫秒 | 对词/句子必需 |
| confidence | float | 置信度分数，介于0.0和1.0之间 | 可选 |
| speaker_id | string | 说话人标识符（如果启用说话人分离） | 可选 |
| trace_id | string | 请求追踪ID用于关联 | 必需 |
| segment_id | string | 音频片段的唯一标识符 | 必需 |

## VADSegment
来自语音活动检测的检测到的语音片段。

| 字段 | 类型 | 描述 |
|-------|------|-------------|
| start | integer | 开始时间戳，毫秒 |
| end | integer | 结束时间戳，毫秒 |
| is_eou | boolean | 此片段是否标记话语端点 |
| audio_data | bytes | 原始PCM音频数据（16kHz，单声道） |

## SpeakerProfile
用于说话人识别的声纹数据。

| 字段 | 类型 | 描述 |
|-------|------|-------------|
| speaker_id | string | 唯一说话人标识符 |
| voiceprint | bytes | 编码的声纹数据 |
| metadata | dict | 额外的说话人元数据（名称等） |

## RequestHeader
初始WebSocket握手的元数据。

| 字段 | 类型 | 描述 | 约束 |
|-------|------|-------------|-------------|
| trace_id | string | 请求追踪标识符 | 必需 |
| app_id | string | 应用程序标识符 | 必需 |
| biz_id | string | 业务上下文标识符 | 必需 |
| res_id_list | list[string] | 多用户场景的资源ID列表 | 可选 |
| diarization_mode | enum | "off", "转折点", "角色分离" | 默认: "off" |
| voiceprint_library | list[SpeakerProfile] | 预注册的声纹库用于匹配 | 可选 |

## WebSocket消息类型

### 客户端到服务器
1. **Handshake**: 包含RequestHeader字段的JSON对象。
2. **AudioFrame**: JSON对象 `{"type": "audio", "data": "base64...", "timestamp": 123456, "sequence": 1}`

### 服务器到客户端
1. **PartialResult**: RecognitionResult，`type: "partial"`
2. **SentenceResult**: RecognitionResult，`type: "sentence"`（在线EOU）
3. **FinalResult**: RecognitionResult，`type: "final"`（离线校正）
4. **Error**: `{"type": "error", "code": string, "message": string, "trace_id": string}`
5. **Heartbeat**: `{"type": "heartbeat", "timestamp": integer}`

## 进程池数据结构

### VADTask
| 字段 | 类型 | 描述 |
|-------|------|-------------|
| connection_id | string | WebSocket连接标识符 |
| audio_frame | AudioFrame | 原始音频数据 |
| timestamp | integer | 处理时间戳 |

### ASRTask
| 字段 | 类型 | 描述 |
|-------|------|-------------|
| connection_id | string | WebSocket连接标识符 |
| audio_segment | VADSegment | 检测到的语音片段 |
| is_online | boolean | True表示在线流式，False表示离线 |
| priority | integer | 处理优先级（在线高于离线） |

### ASRResult
| 字段 | 类型 | 描述 |
|-------|------|-------------|
| connection_id | string | WebSocket连接标识符 |
| recognition_result | RecognitionResult | 转录输出 |
| processing_time | integer | 花费的时间，毫秒 |