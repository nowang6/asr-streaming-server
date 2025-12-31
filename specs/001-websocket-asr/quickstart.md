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

### 使用示例客户端测试
使用提供的测试客户端：
```bash
uv run python scripts/test_client.py --audio samples/hello.wav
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

## 故障排除

### 常见问题
1. **模型加载失败**：检查`/models`目录中是否存在模型权重。
2. **GPU内存不足**：减少`ONLINE_ASR_WORKERS`和`OFFLINE_ASR_WORKERS`。
3. **高延迟**：检查GPU利用率；考虑增加工作线程。
4. **连接限制**：根据可用资源调整`MAX_CONNECTIONS`。

### 获取帮助
- 检查日志中的`trace_id`以关联错误。
- 使用调试日志：`LOG_LEVEL=DEBUG`
- 查阅`specs/001-websocket-asr/`中的架构文档