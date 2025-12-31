# asr-streaming-server 开发指南

根据所有功能计划自动生成。最后更新：2025-12-29

## 当前使用的技术栈

- Python 3.11 + FastAPI ^0.104.1, websockets ^12.0, uv (依赖管理器), torch ^2.8.0, silero-vad, funasr ^0.9.0, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (标准库) (001-websocket-asr)

## 项目结构

```text
src/
tests/
```

## 常用命令

cd src [仅限当前使用的技术栈][仅限当前使用的技术栈] pytest [仅限当前使用的技术栈][仅限当前使用的技术栈] ruff check .

## 代码风格

Python 3.11：遵循标准约定

## 最近变更

- 001-websocket-asr: 添加了 Python 3.11 + FastAPI ^0.104.1, websockets ^12.0, uv (依赖管理器), torch ^2.8.0, silero-vad, funasr ^0.9.0, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (标准库)


# 语言
简体中文

## Active Technologies
- Python 3.11+ (pyproject.toml要求>=3.12) + FastAPI ^0.104.1, websockets ^12.0, torch ^2.8.0, silero-vad, funasr ^0.9.0, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (标准库) (001-websocket-asr)
- N/A (音频数据仅瞬态处理，不持久存储) (001-websocket-asr)

## Recent Changes
- 001-websocket-asr: Added Python 3.11+ (pyproject.toml要求>=3.12) + FastAPI ^0.104.1, websockets ^12.0, torch ^2.8.0, silero-vad, funasr ^0.9.0, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (标准库)
