# 快速入门指南

## 前提条件
- Python 3.11
- uv（Python包管理器）[安装指南](https://github.com/astral-sh/uv)
- Docker和Docker Compose（用于生产部署）

## 开发设置

1. **克隆仓库**
   ```bash
   git clone <repo-url>
   cd asr-streaming-server
   ```

2. **使用uv安装依赖**
   ```bash
   uv sync
   ```

3. **下载模型权重**
   - 权重文件已经放到`weights/`目录中
   

4. **环境配置**
   创建`.env`文件：
   ```env
   # WebSocket服务器
   WS_HOST=0.0.0.0
   WS_PORT=8000

   # 进程池
   VAD_WORKERS=4
   ONLINE_ASR_WORKERS=2
   OFFLINE_ASR_WORKERS=2

   # 日志记录
   LOG_LEVEL=INFO

   # GPU设置
   CUDA_VISIBLE_DEVICES=0
   ```

## 本地运行

### 启动开发服务器
```bash
uv run python main.py
```
服务器启动在 `ws://localhost:8000/tuling/ast/v3`

### API端点说明
- **WebSocket端点**: `ws://localhost:8000/tuling/ast/v3`
- **健康检查**: `http://localhost:8000/health`
- **就绪检查**: `http://localhost:8000/ready`

### 使用示例客户端测试
使用提供的测试客户端：
```bash
uv run python scripts/test_client.py --audio samples/hello.wav
```

### API请求示例
使用WebSocket客户端连接并发送请求：

```python
import websockets
import json
import base64

async def test_asr():
    async with websockets.connect('ws://localhost:8000/tuling/ast/v3') as websocket:
        # 发送初始请求消息
        request = {
            "header": {
                "traceId": "test_trace_001",
                "appId": "test_app",
                "bizId": "test_biz_001",
                "status": 0,
                "resIdList": []
            },
            "parameter": {
                "engine": {
                    "wdec_param_LanguageTypeChoice": "3"
                }
            },
            "payload": {
                "audio": {
                    "audio": base64.b64encode(audio_data).decode('utf-8')
                }
            }
        }

        await websocket.send(json.dumps(request))

        # 接收响应
        while True:
            response = await websocket.recv()
            result = json.loads(response)
            print(f"收到响应: {result}")

            if result['header']['code'] != 0:
                print(f"错误: {result['header']['message']}")
                break
```

### 健康检查
```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

## 测试

### 运行所有测试
```bash
uv run pytest
```

### 运行特定测试类别
```bash
uv run pytest tests/unit/
uv run pytest tests/integration/
uv run pytest tests/contract/
```

### 生成覆盖率报告
```bash
uv run pytest --cov=src/asr_streaming_server --cov-report=html
```

## Docker部署

### 构建镜像
```bash
docker build -t asr-streaming-server:latest .
```



## 配置参考

### 关键配置选项
| 环境变量 | 默认值 | 描述 |
|----------------------|---------|-------------|
| `WS_HOST` | `0.0.0.0` | WebSocket服务器主机 |
| `WS_PORT` | `8000` | WebSocket服务器端口 |
| `VAD_WORKERS` | `4` | VAD进程工作线程数 |
| `ONLINE_ASR_WORKERS` | `2` | 在线ASR工作线程数 |
| `OFFLINE_ASR_WORKERS` | `2` | 离线ASR工作线程数 |
| `MAX_CONNECTIONS` | `50` | 最大并发WebSocket连接数 |
| `AUDIO_FRAME_SIZE_KB` | `16` | 音频帧最大大小（KB） |
| `LOG_LEVEL` | `INFO` | 日志记录级别 |

### 模型配置
模型权重在容器中挂载到`/weights`。无需重建即可更新权重：
```yaml
# docker-compose.yml
volumes:
  - ./weights:/weights
```

## 监控

### 健康端点
- `GET /health`: 服务健康（如果运行则返回200）
- `GET /ready`: 就绪检查（如果所有模型加载则返回200）

### 日志
结构化JSON日志输出到stdout。包括：
- `trace_id`用于请求关联
- 延迟指标
- 错误代码（无音频/文本内容）

### 指标
通过Prometheus端点`/metrics`暴露的关键指标：
- `asr_connections_current`
- `asr_processing_latency_ms`
- `asr_queue_depth`
- `asr_error_rate`

## API兼容性说明

本系统完全兼容`api_design.md`规范，确保：

1. **请求格式兼容**: 支持完整的header、parameter、payload结构
2. **字段完全支持**: 支持所有必需和可选字段
3. **响应格式一致**: 响应消息格式与规范完全匹配
4. **错误码扩展**: 在基础错误码(0,1)上扩展更详细的错误分类
5. **时间单位正确**: 正确处理毫秒和10ms时间单位转换

### 关键兼容性要点
- **端点**: `ws://{host}:{port}/tuling/ast/v3`
- **音频格式**: base64编码，每帧不超过16KB，建议至少40ms语音
- **消息类型**: "sentence"（最终结果）和"Progressive"（中间结果）
- **连接关闭**: 最后一帧发送空数据通知服务端主动关闭

## 故障排除

### 常见问题
1. **模型加载失败**：检查`/weights`目录中是否存在模型权重。
2. **GPU内存不足**：减少`ONLINE_ASR_WORKERS`和`OFFLINE_ASR_WORKERS`。
3. **高延迟**：检查GPU利用率；考虑增加工作线程。
4. **连接限制**：根据可用资源调整`MAX_CONNECTIONS`。
5. **API兼容性问题**: 检查请求/响应格式是否完全匹配`api_design.md`

### 获取帮助
- 检查日志中的`traceId`以关联错误
- 使用调试日志：`LOG_LEVEL=DEBUG`
- 查阅`specs/001-websocket-asr/`中的架构文档
- 参考`api_design.md`确保请求格式正确
- 使用`scripts/test_client.py`进行基本功能测试