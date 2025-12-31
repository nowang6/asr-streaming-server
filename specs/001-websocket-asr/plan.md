# Implementation Plan: 基于WebSocket的ASR系统

**Branch**: `001-websocket-asr` | **Date**: 2025-12-31 | **Spec**: `/specs/001-websocket-asr/spec.md`
**Input**: Feature specification from `/specs/001-websocket-asr/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command. See `.specify/templates/commands/plan.md` for the execution workflow.

## Summary

构建一个高并发、低延迟的实时语音转录服务，通过WebSocket提供实时音频流式传输。系统采用分层架构，将WebSocket网关与ASR推理工作器分离，实现轻量级网关与高性能推理的职责分离。支持双处理管道：在线管道（Paraformer-online）提供低延迟实时结果，离线管道（FunASR-Nano）提供高精度校正结果。

## Technical Context

**Language/Version**: Python 3.11+ (pyproject.toml要求==3.11)
**Primary Dependencies**: FastAPI ^0.104.1, websockets ^12.0, torch ^2.8.0, silero-vad, funasr ^0.9.0, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (标准库)
**Storage**: N/A (音频数据仅瞬态处理，不持久存储)
**Testing**: pytest (根据CLAUDE.md)
**Target Platform**: Linux服务器，支持Docker部署
**Project Type**: 单项目（后端服务）
**Performance Goals**: 50个并发连接，最大延迟500ms，音频帧粒度20ms
**Constraints**: 首个令牌延迟<500ms，离线处理允许秒级延迟，无会话亲和性，进程级别隔离
**Scale/Scope**: 50个并发WebSocket连接，支持水平扩展，无状态网关设计

## 宪法检查

*关卡：必须在阶段0研究前通过。阶段1设计后重新检查。*

**P1: 关注点分离** - [状态：通过]
**理由**: 特征规范明确将WebSocket网关与ASR推理工作器分离，VAD、在线ASR和离线ASR在进程级别隔离

**P2: 在线管道尽力而为** - [状态：通过]
**理由**: 在线ASR结果可能不完整，可能被离线结果覆盖，不提供正确性保证，符合尽力而为原则

**P3: 离线管道确定性** - [状态：通过]
**理由**: 离线ASR仅由VAD话语结束（EOU）事件触发，输入是完整、不可变的音频数据，相同的音频输入产生可重现的输出

**P4: 通过多进程+无共享状态实现并发** - [状态：通过]
**理由**: 使用进程池进行并发处理，进程不共享模型实例、GPU/NPU上下文或可变状态，组件间通信使用MP队列/IPC

**P5: 可观察性要求** - [状态：通过]
**理由**: 实现结构化日志记录，所有日志包含traceId，提供健康检查端点（/health, /ready），监控关键指标

**P6: 隐私保护** - [状态：通过]
**理由**: 音频数据仅瞬态处理，不持久存储，转录结果仅返回给客户端，不存储在服务器端

**语言规范** - [状态：通过]
**理由**: 所有文档、注释、提交信息使用中文，符合宪法语言规范要求

## Project Structure

### Documentation (this feature)

```text
specs/001-websocket-asr/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

```text
src/
├── api/                 # WebSocket网关和HTTP端点
│   ├── websocket/       # WebSocket连接处理
│   ├── health/          # 健康检查端点
│   └── middleware/      # 中间件（认证、日志等）
├── services/            # 核心服务层
│   ├── vad/             # VAD语音活动检测服务
│   ├── asr_online/      # 在线ASR流式处理服务
│   ├── asr_offline/     # 离线ASR批处理服务
│   ├── queue/           # 消息队列管理
│   └── processor/       # 音频数据处理
├── models/              # 数据模型和DTO
│   ├── audio.py         # 音频数据模型
│   ├── transcription.py # 转录结果模型
│   └── request.py       # 请求/响应模型
├── utils/               # 工具函数
│   ├── logging.py       # 结构化日志
│   ├── metrics.py       # 指标收集
│   └── validation.py    # 数据验证
└── config/              # 配置管理
    ├── settings.py      # 应用设置
    └── constants.py     # 常量定义

tests/
├── unit/                # 单元测试
│   ├── api/
│   ├── services/
│   └── models/
├── integration/         # 集成测试
│   ├── websocket/
│   └── asr_pipeline/
└── contract/            # 合约测试
    └── websocket/

weights/                 # 模型权重文件（容器挂载）
├── silero-vad/          # VAD模型权重
├── paraformer-online/   # 在线ASR模型权重
└── funasr-nano/         # 离线ASR模型权重

samples/                 # 示例音频和测试数据
├── audio/               # 测试音频文件
└── scripts/             # 测试脚本
```

**Structure Decision**: 采用单项目结构（Option 1），因为这是一个单一的后端服务。项目结构遵循关注点分离原则，将WebSocket网关、ASR服务和工具功能分离到不同的模块中。模型权重文件单独存放在weights目录中，通过容器卷挂载，避免嵌入到镜像中。

## Complexity Tracking

> **无宪法违反，无需复杂性跟踪**
