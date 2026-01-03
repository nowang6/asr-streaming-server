# asr-streaming-server 开发指南

根据所有功能计划自动生成。最后更新：2025-12-31

## 当前使用的技术栈

- Python 3.11 + FastAPI ^0.104.1, websockets ^12.0, uv (依赖管理器), torch ^2.8.0, silero-vad, funasr ^0.8.8, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (标准库) (001-websocket-asr)
- 测试: pytest ^7.4.0, pytest-asyncio ^0.21.0, pytest-cov ^4.1.0, ruff ^0.1.0, black ^23.0, mypy ^1.6.0

## 项目结构

```text
src/                    # 源代码
├── api/               # WebSocket网关和HTTP端点
├── services/          # 核心服务层
├── models/            # 数据模型和DTO
├── utils/             # 工具函数
└── config/            # 配置管理
tests/                 # 测试
├── unit/              # 单元测试
├── integration/       # 集成测试
└── contract/          # 合约测试
weights/               # 模型权重文件
samples/               # 示例音频和测试数据
scripts/               # 工具脚本
specs/                 # 规范和设计文档
```

## 常用命令

```bash
# 安装依赖
uv sync

# 运行开发服务器
uv run python main.py

# 运行测试
uv run pytest
uv run pytest tests/unit/
uv run pytest tests/integration/

# 代码质量检查
uv run ruff check .
uv run ruff format .
uv run black --check src/
uv run mypy src/

# Docker 构建和运行
docker build -t asr-streaming-server:latest .
docker-compose up -d

# 测试客户端
uv run python scripts/test_client.py --audio samples/hello.wav
uv run python scripts/check_server.py
```

## 代码风格

- Python 3.11：遵循标准约定
- 使用 ruff 进行代码格式化和 linting
- 使用 black 进行代码格式化
- 使用 mypy 进行类型检查
- 行长度限制：88 字符
- 引号风格：双引号

## 开发工作流

1. **设置环境**
   ```bash
   uv sync
   cp .env.example .env
   # 编辑 .env 文件配置环境变量
   ```

2. **运行测试**
   ```bash
   uv run pytest
   ```

3. **代码质量检查**
   ```bash
   uv run ruff check .
   uv run mypy src/
   ```

4. **本地运行**
   ```bash
   uv run python main.py
   ```

5. **Docker 部署**
   ```bash
   docker-compose up -d
   ```

## 最近变更

- 001-websocket-asr: 添加了 Python 3.11 + FastAPI ^0.104.1, websockets ^12.0, uv (依赖管理器), torch ^2.8.0, silero-vad, funasr ^0.8.8, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (标准库)
- 创建了完整的项目结构、配置文件和工具脚本


# 语言
简体中文

## Active Technologies
- Python 3.11+ (pyproject.toml要求>=3.11,<3.12) + FastAPI ^0.104.1, websockets ^12.0, torch ^2.8.0, silero-vad, funasr ^0.8.8, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (标准库) (001-websocket-asr)
- N/A (音频数据仅瞬态处理，不持久存储) (001-websocket-asr)
- Python 3.11+ + FastAPI ^0.104.1, websockets ^12.0, torch ^2.8.0, silero-vad, funasr ^0.8.8, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (001-websocket-asr)

## Recent Changes
- 001-websocket-asr: Added Python 3.11+ (pyproject.toml要求>=3.11,<3.12) + FastAPI ^0.104.1, websockets ^12.0, torch ^2.8.0, silero-vad, funasr ^0.8.8, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (标准库)
- Created complete project structure, configuration files, and utility scripts
