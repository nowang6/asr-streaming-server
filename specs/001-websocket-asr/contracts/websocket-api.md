# WebSocket API合约

## 端点
`ws://{host}:{port}/tuling/ast/v3`

## 连接建立
1. 客户端打开到端点的WebSocket连接。
2. 客户端必须在连接后的第一条消息中发送握手消息。
3. 服务器在成功握手后响应`{"type": "ready", "trace_id": "..."}`。
4. 如果握手验证失败，服务器发送错误并关闭连接。

## 握手消息格式
```json
{
  "type": "handshake",
  "trace_id": "string",
  "app_id": "string",
  "biz_id": "string",
  "res_id_list": ["string"],
  "diarization_mode": "off",
  "voiceprint_library": [
    {
      "speaker_id": "string",
      "voiceprint": "base64",
      "metadata": {}
    }
  ]
}
```

**必需字段**: `trace_id`, `app_id`, `biz_id`

**默认值**: `diarization_mode`默认为`"off"`。

## 音频流式传输
握手后，客户端连续发送音频帧。

### 音频帧消息
```json
{
  "type": "audio",
  "data": "base64-encoded-audio",
  "timestamp": 1234567890,
  "sequence": 1
}
```

**约束**:
- `data`: Base64编码的PCM音频，16kHz，单声道，16位有符号。解码后大小≤16KB。
- `timestamp`: 客户端时间戳，毫秒（可选）。
- `sequence`: 每个连接单调递增的序列号（可选）。

## 服务器响应

### 部分结果
在语音流式传输期间，当中间转录可用时发送。
```json
{
  "type": "partial",
  "text": "recognized text so far",
  "bg": 100,
  "ed": 500,
  "confidence": 0.85,
  "speaker_id": "spk1",
  "trace_id": "req123",
  "segment_id": "seg456"
}
```

### 句子结果（在线EOU）
当VAD检测到话语端点且在线ASR产生最终句子时发送。
```json
{
  "type": "sentence",
  "text": "complete sentence from online ASR",
  "bg": 100,
  "ed": 1500,
  "confidence": 0.90,
  "speaker_id": "spk1",
  "trace_id": "req123",
  "segment_id": "seg456"
}
```

### 最终结果（离线校正）
离线ASR处理完成后发送，可能覆盖先前结果。
```json
{
  "type": "final",
  "text": "corrected final transcription",
  "bg": 100,
  "ed": 1500,
  "confidence": 0.95,
  "speaker_id": "spk1",
  "trace_id": "req123",
  "segment_id": "seg456"
}
```

### 错误消息
```json
{
  "type": "error",
  "code": "invalid_handshake",
  "message": "Missing required field: trace_id",
  "trace_id": "req123"
}
```

**常见错误代码**:
- `invalid_handshake`: 握手验证失败。
- `invalid_audio`: 音频数据格式错误或超过大小限制。
- `rate_limit`: 连接限制超出。
- `internal_error`: 服务器端处理错误。

### 心跳
服务器可能发送定期心跳以保持连接活跃。
```json
{
  "type": "heartbeat",
  "timestamp": 1234567890
}
```

## 流程示例
```
Client -> Server: handshake {trace_id: "abc", app_id: "app1", biz_id: "biz1"}
Server -> Client: ready {trace_id: "abc"}
Client -> Server: audio {data: "base64...", sequence: 1}
Server -> Client: partial {text: "hello", ...}
Client -> Server: audio {data: "...", sequence: 2}
Server -> Client: partial {text: "hello world", ...}
... (VAD检测到EOU) ...
Server -> Client: sentence {text: "Hello world.", ...}
... (离线处理) ...
Server -> Client: final {text: "Hello world!", ...}
```

## 连接关闭
- 客户端可随时关闭连接。
- 服务器在60秒不活动后关闭连接。
- 服务器如果在连接后5秒内未收到握手，则关闭连接。
- 服务器可能因内部错误关闭连接。

## 性能要求
- 最大并发连接数: 50
- 延迟SLA: 部分结果<500ms
- 音频帧粒度: 20ms
- 最大帧大小: 16KB