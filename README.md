# ASR Streaming Server

高并发、低延迟的实时语音转录服务，通过 WebSocket 提供实时音频流式传输。

## 功能特性

- **实时语音识别**: 通过 WebSocket 流式传输音频数据并接收低延迟的实时识别结果
- **双处理管道**: 在线管道（Paraformer-online）提供低延迟实时结果，离线管道（FunASR-Nano）提供高精度校正结果
- **语音活动检测**: 使用 Silero-VAD 检测语音片段和话语端点
- **高并发支持**: 支持 50 个并发 WebSocket 连接
- **低延迟**: 部分结果延迟 < 500ms
- **进程隔离**: VAD、在线 ASR、离线 ASR 在进程级别隔离，确保稳定性

## 技术栈

- **Python**: 3.11+
- **Web 框架**: FastAPI ^0.104.1 + websockets ^12.0
- **ASR 模型**: FunASR (Paraformer-online + FunASR-Nano)
- **VAD 模型**: Silero-VAD
- **深度学习**: torch ^2.8.0
- **数据处理**: numpy ^1.24.0
- **数据验证**: pydantic ^2.5.0
- **并发处理**: multiprocessing (标准库)
- **依赖管理**: uv

## 快速开始

### 前提条件

- Python 3.11
- uv（Python 包管理器）
- Docker 和 Docker Compose（用于生产部署）

### 开发设置

1. **克隆仓库**
   ```bash
   git clone <repo-url>
   cd asr-streaming-server
   ```

2. **使用 uv 安装依赖**
   ```bash
   uv sync
   ```

3. **下载模型权重**
   - 权重文件已经放到 `weights/` 目录中

4. **环境配置**
   创建 `.env` 文件：
   ```bash
   cp .env.example .env
   ```
   编辑 `.env` 文件（可选）：
   ```env
   # WebSocket 服务器
   WS_HOST=0.0.0.0
   WS_PORT=8000

   # 进程池
   VAD_WORKERS=4
   ONLINE_ASR_WORKERS=2
   OFFLINE_ASR_WORKERS=2

   # 日志记录
   LOG_LEVEL=INFO

   # GPU 设置
   CUDA_VISIBLE_DEVICES=0
   ```

## 🚀 启动服务

选择以下任一方法启动 ASR 流式服务器：

### 方法一：使用 uv 运行（推荐，开发环境）
```bash
# 1. 安装依赖（如果尚未安装）
uv sync

# 2. 启动服务
uv run python main.py
```

### 方法二：直接使用 uvicorn
```bash
uv run uvicorn src.api:app --host 0.0.0.0 --port 8000 --reload
```

### 方法三：使用 Docker（生产环境）
```bash
# 1. 构建镜像
docker build -t asr-streaming-server:latest .

# 2. 启动服务
docker-compose up -d
```

### 方法四：使用 Docker Compose（开发环境）
```bash
# 直接启动所有服务
docker-compose up
```

服务启动后，WebSocket 端点将在 `ws://localhost:8000/tuling/ast/v3` 可用。

## ✅ 验证服务运行

服务启动后，检查以下端点确认服务正常运行：

### 1. 健康检查
```bash
curl http://localhost:8000/api/v1/health
```
应返回：
```json
{
  "status": "healthy",
  "service": "asr-streaming-server",
  "version": "0.1.0"
}
```

### 2. 就绪检查
```bash
curl http://localhost:8000/api/v1/ready
```
应返回：
```json
{
  "status": "ready",
  "model_loaded": true
}
```

### 3. 服务信息
```bash
curl http://localhost:8000/
```

### 4. 查看当前连接（管理端点）
```bash
curl http://localhost:8000/api/v1/connections
```

## ⚙️ 配置说明

### 环境变量（可选）
如果需要自定义配置，复制环境变量模板：
```bash
cp .env.example .env
```
编辑 `.env` 文件修改配置，如：
```env
# WebSocket 服务器配置
WS_HOST=0.0.0.0
WS_PORT=8000

# 连接限制
MAX_CONNECTIONS=50

# 日志级别
LOG_LEVEL=INFO
```

### 默认配置
- **WebSocket 端点**: `ws://localhost:8000/tuling/ast/v3`
- **HTTP API 文档**: http://localhost:8000/docs（如果启用）
- **健康检查**: http://localhost:8000/api/v1/health
- **就绪检查**: http://localhost:8000/api/v1/ready

## ✅ 验证服务运行

服务启动后，检查以下端点：

### 1. 健康检查
```bash
curl http://localhost:8000/api/v1/health
```
应返回：
```json
{
  "status": "healthy",
  "service": "asr-streaming-server",
  "version": "0.1.0"
}
```

### 2. 就绪检查
```bash
curl http://localhost:8000/api/v1/ready
```
应返回：
```json
{
  "status": "ready",
  "model_loaded": true
}
```

### 3. 服务信息
```bash
curl http://localhost:8000/
```

### 4. 查看当前连接（管理端点）
```bash
curl http://localhost:8000/api/v1/connections
```

## 🔧 高级选项

### 调试模式
```bash
# 设置环境变量
export DEBUG=true
export LOG_LEVEL=DEBUG

# 启动服务
uv run python main.py
```

### 自定义端口
```bash
# 方法1：环境变量
export WS_PORT=9000
uv run python main.py

# 方法2：命令行参数
uv run uvicorn src.api:app --host 0.0.0.0 --port 9000
```

## 🐛 故障排除

### 常见问题

1. **端口已被占用**
   ```bash
   # 检查占用进程
   lsof -i :8000

   # 或更改端口
   export WS_PORT=9000
   ```

2. **模型加载失败**
   - 确认 `weights/` 目录存在且包含正确的模型文件
   - 检查文件权限：`ls -la weights/`

3. **依赖安装问题**
   ```bash
   # 清理并重新安装
   rm -rf .venv
   uv sync
   ```

4. **内存不足**
   - GPU 模型需要足够显存
   - 可减少工作进程数：`export ONLINE_ASR_WORKERS=1`

### 日志查看
服务启动后，控制台会显示结构化日志。如需查看详细日志：
```bash
# 设置详细日志级别
export LOG_LEVEL=DEBUG
uv run python main.py
```

## 📞 测试连接

使用 WebSocket 客户端测试连接：
```python
# 示例：使用 Python websockets 库测试
import asyncio
import websockets
import json

async def test_connection():
    uri = "ws://localhost:8000/tuling/ast/v3"
    async with websockets.connect(uri) as websocket:
        # 发送握手消息
        handshake = {
            "type": "handshake",
            "traceId": "test_123",
            "appId": "test_app",
            "bizId": "test_biz"
        }
        await websocket.send(json.dumps(handshake))

        # 接收响应
        response = await websocket.recv()
        print(f"服务器响应: {response}")

asyncio.run(test_connection())
```

## 🛑 停止服务

### 正常停止
- 按 `Ctrl+C` 终止进程

### Docker 停止
```bash
docker-compose down
```

## 本地运行

#### 启动开发服务器
```bash
uv run python main.py
```
服务器启动在 `ws://localhost:8000/tuling/ast/v3`

#### 使用示例客户端测试
使用提供的测试客户端：
```bash
uv run python scripts/test_client.py --audio samples/hello.wav
```

#### 健康检查
```bash
curl http://localhost:8000/api/v1/health
curl http://localhost:8000/api/v1/ready
```

### 测试

#### 运行所有测试
```bash
uv run pytest
```

#### 运行特定测试类别
```bash
uv run pytest tests/unit/
uv run pytest tests/integration/
uv run pytest tests/contract/
```

#### 生成覆盖率报告
```bash
uv run pytest --cov=src --cov-report=html
```

## Docker 部署

### 构建镜像
```bash
docker build -t asr-streaming-server:latest .
```

### 使用 Docker Compose 运行
```bash
docker-compose up -d
```

## 架构设计

### 系统架构
```
客户端 → WebSocket 网关 → 消息队列 → 进程池 → 结果返回
    │          │              │          │
    │          │              │          ├── VAD 进程池 (CPU)
    │          │              │          ├── 在线 ASR 进程池 (GPU)
    │          │              │          └── 离线 ASR 进程池 (GPU)
    │          │              │
    │          │              └── 背压控制
    │          │
    │          └── 连接管理、握手验证、音频帧处理
    │
    └── 接收部分结果、句子结果、最终结果
```

### 数据流
1. 客户端通过 WebSocket 连接并发送握手消息
2. 服务器验证握手并建立连接
3. 客户端连续发送音频帧（Base64 编码的 PCM 音频）
4. VAD 检测语音活动并分割音频片段
5. 在线 ASR 处理语音片段并返回部分结果
6. VAD 检测到话语端点时触发离线处理
7. 离线 ASR 处理完整音频片段并返回最终校正结果

## API 文档

### WebSocket 端点
- `ws://{host}:{port}/tuling/ast/v3`

### 消息格式
详细 API 合约请参考 `specs/001-websocket-asr/contracts/websocket-api.md`

### 健康检查端点
- `GET /health`: 服务健康状态
- `GET /ready`: 服务就绪状态（模型加载完成）
- `GET /metrics`: Prometheus 指标端点

## 配置参考

### 关键配置选项
| 环境变量 | 默认值 | 描述 |
|----------------------|---------|-------------|
| `WS_HOST` | `0.0.0.0` | WebSocket 服务器主机 |
| `WS_PORT` | `8000` | WebSocket 服务器端口 |
| `VAD_WORKERS` | `4` | VAD 进程工作线程数 |
| `ONLINE_ASR_WORKERS` | `2` | 在线 ASR 工作线程数 |
| `OFFLINE_ASR_WORKERS` | `2` | 离线 ASR 工作线程数 |
| `MAX_CONNECTIONS` | `50` | 最大并发 WebSocket 连接数 |
| `AUDIO_FRAME_SIZE_KB` | `16` | 音频帧最大大小（KB） |
| `LOG_LEVEL` | `INFO` | 日志记录级别 |

### 模型配置
模型权重在容器中挂载到 `/weights`。无需重建即可更新权重：
```yaml
# docker-compose.yml
volumes:
  - ./weights:/weights
```

## 监控

### 健康端点
- `GET /health`: 服务健康（如果运行则返回 200）
- `GET /ready`: 就绪检查（如果所有模型加载则返回 200）

### 日志
结构化 JSON 日志输出到 stdout。包括：
- `trace_id` 用于请求关联
- 延迟指标
- 错误代码（无音频/文本内容）

### 指标
通过 Prometheus 端点 `/metrics` 暴露的关键指标：
- `asr_connections_current`: 当前连接数
- `asr_processing_latency_ms`: 处理延迟
- `asr_queue_depth`: 队列深度
- `asr_error_rate`: 错误率

## 故障排除

### 常见问题
1. **模型加载失败**: 检查 `/weights` 目录中是否存在模型权重。
2. **GPU 内存不足**: 减少 `ONLINE_ASR_WORKERS` 和 `OFFLINE_ASR_WORKERS`。
3. **高延迟**: 检查 GPU 利用率；考虑增加工作线程。
4. **连接限制**: 根据可用资源调整 `MAX_CONNECTIONS`。

### 获取帮助
- 检查日志中的 `trace_id` 以关联错误。
- 使用调试日志：`LOG_LEVEL=DEBUG`
- 查阅 `specs/001-websocket-asr/` 中的架构文档

## 开发指南

### 项目结构
```
asr-streaming-server/
├── src/                    # 源代码
│   ├── api/               # WebSocket 网关和 HTTP 端点
│   ├── services/          # 核心服务层
│   ├── models/            # 数据模型和 DTO
│   ├── utils/             # 工具函数
│   └── config/            # 配置管理
├── tests/                 # 测试
│   ├── unit/              # 单元测试
│   ├── integration/       # 集成测试
│   └── contract/          # 合约测试
├── weights/               # 模型权重文件
├── samples/               # 示例音频和测试数据
├── scripts/               # 工具脚本
└── specs/                 # 规范和设计文档
```

### 代码风格
- 使用 `ruff` 进行代码格式化
- 使用 `black` 进行代码格式化
- 使用 `mypy` 进行类型检查
- 遵循 Python 3.11 最佳实践

### 提交规范
- 提交信息使用中文
- 遵循 Conventional Commits 规范

## 许可证

[待添加]

## 贡献

[待添加]