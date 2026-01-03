# WebSocket API合约

基于`api_design.md`规范的完整WebSocket API合约。

## 端点
`ws://{host}:{port}/tuling/ast/v3` 或 `wss://{host}:{port}/tuling/ast/v3`（安全连接）

## 连接建立
1. 客户端打开到端点的WebSocket连接。
2. 客户端发送第一条消息，必须包含完整的请求格式（header、parameter、payload）。
3. 服务器验证请求格式，如果验证通过则开始处理音频流。
4. 如果验证失败，服务器返回错误消息并关闭连接。

## 请求消息格式
完整的请求消息格式，对应`api_design.md`中的规范。

```json
{
  "header": {
    "traceId": "traceId123456",
    "appId": "123456",
    "bizId": "39769795890",
    "status": 0,
    "resIdList": ["234567", "345678"]
  },
  "parameter": {
    "engine": {
      "wdec_param_LanguageTypeChoice": "3"
    }
  },
  "payload": {
    "audio": {
      "audio": "JiuY3iK9AAB..."
    },
    "text": {
      "text": "张三疯"
    },
    "swk": {
      "swk": {
        "1": "ZmRjPJzz...",
        "2": "RpslvCDy..."
      }
    }
  }
}
```

**必需字段**:
- `header.traceId`: 日志跟踪id（必需）
- `header.bizId`: 业务Id（必需）
- `payload.audio.audio`: base64编码的音频数据（必需）

**可选字段**:
- `header.appId`: 应用系统Id
- `header.resIdList`: 多用户资源ID列表
- `parameter.engine`: 引擎透传参数
- `payload.text.text`: 文本热词
- `payload.swk.swk`: 声纹库（第一帧传入）

**字段说明**:
- `header.status`: 状态标识，固定为0
- `payload.audio.audio`: base64编码的音频数据，每帧不超过16KB，建议至少40ms语音
- `payload.swk.swk`: 第一帧中传入，key为声纹id，value为base64编码的声纹内容

## 音频流式传输
验证通过后，客户端连续发送音频帧消息。

### 音频帧消息格式
后续的音频帧消息可以只包含必要的音频数据字段：

```json
{
  "payload": {
    "audio": {
      "audio": "base64-encoded-audio-data"
    }
  }
}
```

**简化格式**（支持）:
```json
{
  "audio": "base64-encoded-audio-data"
}
```

**约束**:
- `audio`: Base64编码的PCM音频数据，16kHz采样率，单声道，16位有符号整数
- 每帧音频数据解码后大小不超过16KB
- 建议每帧包含至少40ms的语音数据（约1280个采样点）
- 音频帧粒度：20ms（约640个采样点）
- 最后一帧发送空数据通知服务端主动关闭连接

**数据传输说明**:
1. 音频buffer字节数组，一般按4096字节提交
2. 原则上总大小不要超过16KB
3. 最后一帧要发空数据过去通知服务端主动关闭连接
4. 正常处理状态下客户端不要主动关闭连接

## 服务器响应

### 响应消息格式
完整的响应消息格式，对应`api_design.md`中的规范。

```json
{
  "header": {
    "code": 0,
    "message": "success",
    "sid": "AST_MKMZO0WX2SLZ4",
    "traceId": "traceId123456",
    "status": 1
  },
  "payload": {
    "result": {
      "segId": 0,
      "bg": 140,
      "ed": 3230,
      "ei": 0,
      "ls": false,
      "metadata": "",
      "msgtype": "sentence",
      "sn": 1,
      "vad": {
        "ws": [{
          "bg": 14,
          "ed": 323
        }]
      },
      "ws": [
        {
          "bg": 17,
          "cw": [{
            "rl": 10001,
            "sc": "0.00",
            "sf": 0,
            "w": "你好",
            "wb": 17,
            "wc": "0.00",
            "we": 56,
            "wp": "n"
          }]
        },
        {
          "bg": 57,
          "cw": [
            {
              "rl": 0,
              "sc": "0.00",
              "sf": 0,
              "w": "兄弟",
              "wb": 57,
              "wc": "0.00",
              "we": 84,
              "wp": "n"
            }
          ]
        }
      ],
      "nameMapping": {"10001": "张三"},
      "tmpSwk": {
        "1": "ZmRjPJzz...",
        "2": "RpslvCDy..."
      }
    }
  }
}
```

### 消息类型说明

#### 中间结果（Progressive）
在语音流式传输期间，当中间转录可用时发送。
- `msgtype`: "Progressive"
- `ls`: false（不是最后结果）
- 包含部分识别文本和时间信息

#### 最终结果（sentence）
当VAD检测到话语端点且ASR产生完整句子时发送。
- `msgtype`: "sentence"
- `ls`: false（在线结果）或 true（离线校正最终结果）
- 包含完整句子识别结果和时间信息

#### 字段说明
- `header.code`: 错误码，0表示成功
- `header.message`: 描述信息
- `header.sid`: 每次会话的唯一标识
- `header.status`: 识别状态（0:开始识别，1:识别中，2:识别结束）
- `result.msgtype`: 消息类型（"sentence"或"Progressive"）
- `result.ls`: 最后结果标志（true/false）
- `result.bg/ed`: 开始/结束时间（毫秒）
- `result.ws[].bg`: 词语开始时间（10ms单位）
- `result.ws[].cw[].w`: 词语文本
- `result.ws[].cw[].rl`: 角色标识（说话人id）

### 错误消息
当发生错误时返回的错误消息格式：

```json
{
  "header": {
    "code": 1001,
    "message": "参数错误：缺少必需字段traceId",
    "sid": "AST_ERROR_001",
    "traceId": "traceId123456",
    "status": 2
  },
  "payload": {
    "result": {}
  }
}
```

**错误码体系**:
- `0`: 成功
- `1`: 未知错误（基础错误码）
- `1xxx`: 客户端错误（参数错误、格式错误等）
- `2xxx`: 服务器错误（处理失败、模型错误等）
- `3xxx`: 网络错误（连接中断、超时等）

**常见错误码**:
- `1001`: 缺少必需字段
- `1002`: 字段格式错误
- `1003`: 音频数据超过大小限制
- `2001`: 模型加载失败
- `2002`: 处理超时
- `3001`: 连接中断
- `3002`: 网络超时

## 流程示例

### 正常流程
```
Client -> Server: 完整请求消息（包含header、parameter、payload）
Server -> Client: 验证通过，开始处理

Client -> Server: {"audio": "base64音频数据1"}
Server -> Client: {"header": {...}, "payload": {"result": {"msgtype": "Progressive", ...}}}

Client -> Server: {"audio": "base64音频数据2"}
Server -> Client: {"header": {...}, "payload": {"result": {"msgtype": "Progressive", ...}}}

... VAD检测到话语端点 ...
Server -> Client: {"header": {...}, "payload": {"result": {"msgtype": "sentence", "ls": false, ...}}}

... 离线处理完成 ...
Server -> Client: {"header": {...}, "payload": {"result": {"msgtype": "sentence", "ls": true, ...}}}

Client -> Server: {"audio": ""}  # 空数据，通知结束
Server -> Client: 关闭连接
```

### 错误流程
```
Client -> Server: 不完整的请求消息（缺少必需字段）
Server -> Client: {"header": {"code": 1001, "message": "缺少必需字段traceId", ...}, ...}
Server -> Client: 关闭连接
```

## 连接关闭
- **客户端主动关闭**: 客户端可随时关闭连接
- **服务端主动关闭**:
  - 收到空音频数据帧（最后一帧）
  - 60秒不活动后关闭连接
  - 连接后5秒内未收到有效请求消息
  - 发生严重内部错误无法恢复
- **网络中断**: 连接异常中断时，服务端清理相关资源

## 性能要求
- **最大并发连接数**: 50个WebSocket连接
- **延迟SLA**: 音频输入500ms内返回实时识别结果
- **音频帧粒度**: 20ms音频帧
- **最大帧大小**: 16KB（base64编码前）
- **处理能力**: 支持50个并发连接下的实时处理
- **准确性**: 离线校正比流式结果至少提高15%的词准确性

## 兼容性说明
本API合约完全兼容`api_design.md`规范，确保：
1. 请求/响应字段完全匹配
2. 数据类型和格式一致
3. 错误码体系扩展但向后兼容
4. 时间单位转换正确
5. 消息类型映射准确