# 数据模型

基于`api_design.md`和功能规格说明书定义的数据模型。

## 请求数据模型

### WebSocket请求消息
完整的WebSocket请求消息结构，对应`api_design.md`中的请求格式。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| header | RequestHeader | 请求头信息 | 必需 | `header` |
| parameter | RequestParameter | 请求参数 | 必需 | `parameter` |
| payload | RequestPayload | 请求负载数据 | 必需 | `payload` |

### RequestHeader
请求头信息，用于上传服务相关参数。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| traceId | string | 日志跟踪id | 必需 | `header.traceId` |
| appId | string | 应用系统Id | 可选 | `header.appId` |
| bizId | string | 业务Id | 必需 | `header.bizId` |
| status | integer | 状态标识 | 必需（默认0） | `header.status` |
| resIdList | List[string] | 多用户资源ID列表 | 可选 | `header.resIdList` |

### RequestParameter
请求参数，用于原子AI能力服务参数。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| engine | Dict[str, str] | 引擎透传参数 | 可选 | `parameter.engine` |

### RequestPayload
请求负载数据，携带请求的数据。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| audio | AudioPayload | 音频数据 | 必需 | `payload.audio` |
| text | TextPayload | 文本热词 | 可选 | `payload.text` |
| swk | SwkPayload | 声纹库数据 | 可选 | `payload.swk` |

### AudioPayload
音频数据负载。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| audio | string | base64编码的音频数据 | 必需，最大16KB | `payload.audio.audio` |

### TextPayload
文本热词负载。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| text | string | 用于上传文本类型热词 | 可选 | `payload.text.text` |

### SwkPayload
声纹库负载。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| swk | Dict[str, str] | 声纹库，key为声纹id，value为base64编码的声纹内容 | 可选，第一帧传入 | `payload.swk.swk` |

## 响应数据模型

### WebSocket响应消息
完整的WebSocket响应消息结构，对应`api_design.md`中的响应格式。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| header | ResponseHeader | 响应头信息 | 必需 | `header` |
| payload | ResponsePayload | 响应负载数据 | 必需 | `payload` |

### ResponseHeader
响应头信息。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| code | integer | 错误码，0标识成功 | 必需 | `header.code` |
| message | string | 描述信息 | 必需 | `header.message` |
| sid | string | 每次会话的唯一标识 | 必需 | `header.sid` |
| traceId | string | 日志跟踪id | 必需 | `header.traceId` |
| status | integer | 识别结果是否结束标识：0开始识别，1识别中，2识别结束 | 必需 | `header.status` |

### ResponsePayload
响应负载数据。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| result | RecognitionResult | 转写结果 | 必需 | `payload.result` |

### RecognitionResult
转写结果，对应`api_design.md`中的识别结果。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| segId | integer | 段id | 必需 | `payload.result.segId` |
| bg | integer | 开始时间，单位ms，结果为sentence时必须 | 条件必需 | `payload.result.bg` |
| ed | integer | 结束时间，单位ms，结果为sentence时必须 | 条件必需 | `payload.result.ed` |
| ei | integer | 暂未使用 | 可选 | `payload.result.ei` |
| ls | boolean | 最后结果标志，true或false | 必需 | `payload.result.ls` |
| metadata | string | 暂未使用 | 可选 | `payload.result.metadata` |
| msgtype | string | 消息类型：sentence最终结果，Progressive为中间结果 | 必需 | `payload.result.msgtype` |
| sn | integer | 结果序号，结果为sentence时必须 | 条件必需 | `payload.result.sn` |
| vad | VadArray | Vad信息：ws句子信息，bg句子开始时间，ed句子结束时间 | 条件必需 | `payload.result.vad` |
| ws | List[ResultItem] | 具体转写文本 | 必需 | `payload.result.ws` |
| nameMapping | Dict[str, str] | 说话人id映射关系，转写结果中rl字段映射 | 可选 | `payload.result.nameMapping` |
| tmpSwk | Dict[str, str] | 临时声纹库，key为声纹id，value为base64编码的声纹内容 | 可选 | `payload.result.tmpSwk` |

### VadArray
VAD信息数组。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| ws | List[VadSegment] | 句子信息数组 | 必需 | `payload.result.vad.ws` |

### VadSegment
VAD句子信息。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| bg | integer | 句子开始时间 | 必需 | `payload.result.vad.ws[].bg` |
| ed | integer | 句子结束时间 | 必需 | `payload.result.vad.ws[].ed` |

### ResultItem
转写结果项。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| bg | integer | 词语开始时间（单位10ms） | 必需 | `payload.result.ws[].bg` |
| cw | List[ResultWordItem] | 词语识别结果 | 必需 | `payload.result.ws[].cw` |

### ResultWordItem
词语识别结果项。

| 字段 | 类型 | 描述 | 约束 | 对应api_design.md字段 |
|-------|------|-------------|-------------|-------------------|
| rl | integer | 角色，rl为10001表明该词开始是id为10001的说话人 | 必需 | `payload.result.ws[].cw[].rl` |
| sc | string | 置信度分数 | 必需 | `payload.result.ws[].cw[].sc` |
| sf | integer | 暂未使用 | 可选 | `payload.result.ws[].cw[].sf` |
| w | string | 词语文本 | 必需 | `payload.result.ws[].cw[].w` |
| wb | integer | 词语开始时间 | 必需 | `payload.result.ws[].cw[].wb` |
| wc | string | 词语置信度 | 必需 | `payload.result.ws[].cw[].wc` |
| we | integer | 词语结束时间 | 必需 | `payload.result.ws[].cw[].we` |
| wp | string | 词语属性 | 必需 | `payload.result.ws[].cw[].wp` |

## 内部处理数据模型

### AudioFrame
表示通过WebSocket发送的一块音频数据，用于内部处理。

| 字段 | 类型 | 描述 | 约束 |
|-------|------|-------------|-------------|
| data | string | Base64编码的音频数据 | 最大大小16KB（解码后） |
| timestamp | integer | 客户端时间戳，毫秒 | 可选 |
| sequence | integer | 用于排序的帧序列号 | 可选 |

### InternalVADSegment
内部VAD处理使用的语音片段模型。

| 字段 | 类型 | 描述 |
|-------|------|-------------|
| start | integer | 开始时间戳，毫秒 |
| end | integer | 结束时间戳，毫秒 |
| is_eou | boolean | 此片段是否标记话语端点 |
| audio_data | bytes | 原始PCM音频数据（16kHz，单声道） |

### InternalASRTask
内部ASR处理任务模型。

| 字段 | 类型 | 描述 |
|-------|------|-------------|
| connection_id | string | WebSocket连接标识符 |
| audio_segment | InternalVADSegment | 检测到的语音片段 |
| is_online | boolean | True表示在线流式，False表示离线 |
| priority | integer | 处理优先级（在线高于离线） |

## 消息类型映射

### 客户端到服务器消息类型
1. **完整请求消息**: 包含header、parameter、payload的完整JSON对象
2. **音频帧消息**: 主要包含payload.audio.audio字段

### 服务器到客户端消息类型
1. **中间结果**: `msgtype: "Progressive"`，包含部分识别结果
2. **最终结果**: `msgtype: "sentence"`，包含完整句子识别结果
3. **错误消息**: `code`不为0，`message`包含错误描述

## 字段映射说明

### 时间单位映射
- **api_design.md**: bg、ed字段单位为毫秒(ms)
- **api_design.md**: ws.bg字段单位为10ms
- **内部处理**: 统一使用毫秒(ms)为单位，在输出时转换为对应单位

### 消息类型映射
- **内部类型**: "partial" → **api类型**: "Progressive"
- **内部类型**: "sentence" → **api类型**: "sentence"
- **内部类型**: "final" → **api类型**: "sentence"（带ls: true）

### 错误码映射
- **成功**: code: 0
- **客户端错误**: code: 1xxx（参数错误、格式错误等）
- **服务器错误**: code: 2xxx（处理失败、模型错误等）
- **网络错误**: code: 3xxx（连接中断、超时等）

## 兼容性保证

为确保与基于`api_design.md`实现的客户端完全兼容，本系统保证：

1. **字段完全兼容**: 支持`api_design.md`中定义的所有字段
2. **数据类型一致**: 严格按照定义的数据类型处理
3. **单位转换正确**: 正确处理时间单位转换（ms ↔ 10ms）
4. **错误码扩展**: 在基础错误码(0,1)上扩展更详细的错误分类
5. **消息格式一致**: 请求/响应消息格式完全匹配API规范