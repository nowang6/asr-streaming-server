# Implementation Plan: 基于WebSocket的ASR系统

**Branch**: `001-websocket-asr` | **Date**: 2026-01-02 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-websocket-asr/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command. See `.specify/templates/commands/plan.md` for the execution workflow.

## Summary

构建一个高并发、低延迟的实时语音转录服务，通过WebSocket接收音频流，使用VAD进行语音活动检测，通过双管道（在线流式ASR + 离线高精度ASR）提供实时体验和高质量最终结果。新增功能：实时VAD状态回传给客户端。

## Technical Context

**Language/Version**: Python 3.11+
**Primary Dependencies**: FastAPI ^0.104.1, websockets ^12.0, torch ^2.8.0, silero-vad, funasr ^0.8.8, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing
**Storage**: N/A (音频数据仅瞬态处理，不持久存储)
**Testing**: pytest ^7.4.0, pytest-asyncio ^0.21.0, pytest-cov ^4.1.0
**Target Platform**: Linux服务器（Docker容器化部署）
**Project Type**: 单项目后端服务
**Performance Goals**: 50个并发WebSocket连接，音频输入500ms内返回实时识别结果
**Constraints**: 最大延迟500ms，音频帧20ms粒度，每帧不超过16KB
**Scale/Scope**: 50个并发连接，支持实时VAD状态回传和双管道ASR处理

## 宪法检查

*关卡：必须在阶段0研究前通过。阶段1设计后重新检查。*

**P1: 关注点分离** - 状态：通过
- WebSocket网关与ASR推理工作器分离
- VAD、在线ASR和离线ASR在进程级别隔离
- 符合架构概览中的分层设计

**P2: 在线管道尽力而为** - 状态：通过
- 在线ASR结果可能不完整，可能被离线结果覆盖
- 在线管道不提供正确性保证
- 符合用户故事1的描述

**P3: 离线管道确定性** - 状态：通过
- 离线ASR仅由VAD话语结束（EOU）事件触发
- 输入必须是完整、不可变的音频数据
- 符合用户故事2的描述

**P4: 通过多进程+无共享状态实现并发** - 状态：通过
- 推理组件使用进程池
- 进程不共享模型实例、GPU/NPU上下文或可变状态
- 组件间通信使用MP队列/IPC
- 符合架构决策中的描述

**P5: 可观察性要求** - 状态：通过
- 结构化日志记录，所有日志包含traceId
- 健康检查端点（/health, /ready）
- 监控关键指标：连接数、请求延迟、VAD/ASR处理时间、错误率
- 符合可观察性和监控部分的描述

**P6: 隐私保护** - 状态：通过
- 音频数据仅瞬态处理，不持久存储
- 转录结果仅返回给客户端，不存储在服务器端
- 符合数据安全部分的描述

**P7: 语言规范** - 状态：通过
- 所有文档、注释使用中文
- spec和plan文件均为中文
- 符合宪法中的语言规范要求

## Project Structure

### Documentation (this feature)

```text
specs/001-websocket-asr/
├── plan.md              # 本文件 (/speckit.plan 命令输出)
├── research.md          # 阶段0输出 (/speckit.plan 命令)
├── data-model.md        # 阶段1输出 (/speckit.plan 命令)
├── quickstart.md        # 阶段1输出 (/speckit.plan 命令)
├── contracts/           # 阶段1输出 (/speckit.plan 命令)
└── tasks.md             # 阶段2输出 (/speckit.tasks 命令 - 不由 /speckit.plan 创建)
```

### Source Code (repository root)

```text
src/
├── api/                 # WebSocket网关和HTTP端点
│   ├── websocket.py     # WebSocket连接处理
│   ├── health.py        # 健康检查端点
│   └── __init__.py
├── services/            # 核心服务层
│   ├── vad/             # VAD语音活动检测服务
│   ├── asr_online/      # 在线流式ASR服务
│   ├── asr_offline/     # 离线高精度ASR服务
│   ├── queue/           # 消息队列服务
│   ├── processor/       # 音频处理服务
│   └── __init__.py
├── models/              # 数据模型和DTO
│   ├── audio.py         # 音频数据模型
│   ├── request.py       # 请求模型
│   ├── transcription.py # 转录结果模型
│   └── __init__.py
├── utils/               # 工具函数
│   ├── audio_utils.py   # 音频处理工具
│   ├── logging_utils.py # 日志工具
│   └── __init__.py
└── config/              # 配置管理
    ├── constants.py     # 常量配置
    ├── settings.py      # 应用设置
    └── __init__.py

tests/
├── unit/                # 单元测试
├── integration/         # 集成测试
└── contract/            # 合约测试

weights/                 # 模型权重文件
samples/                 # 示例音频和测试数据
scripts/                 # 工具脚本
```

**Structure Decision**: 采用单项目后端服务结构，符合Python FastAPI项目的最佳实践。目录结构清晰分离了API层、服务层、模型层和工具层，便于维护和测试。

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| [e.g., 4th project] | [current need] | [why 3 projects insufficient] |
| [e.g., Repository pattern] | [specific problem] | [why direct DB access insufficient] |
