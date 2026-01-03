# 任务清单：基于WebSocket的ASR系统

**功能分支**: `001-websocket-asr`
**创建日期**: 2026-01-02
**来源**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/websocket-api.md`
**更新说明**: 添加了用户故事1.5 - 实时VAD状态回传

## 概述

构建一个高并发、低延迟的实时语音转录服务，通过WebSocket提供实时音频流式传输。系统采用分层架构，将WebSocket网关与ASR推理工作器分离，实现轻量级网关与高性能推理的职责分离。支持双处理管道：在线管道（Paraformer-online）提供低延迟实时结果，离线管道（FunASR-Nano）提供高精度校正结果。新增功能：实时VAD状态回传给客户端。

## 技术栈

- **语言**: Python 3.11+ (pyproject.toml要求==3.11)
- **主要依赖**: FastAPI ^0.104.1, websockets ^12.0, torch ^2.8.0, silero-vad, funasr ^1.2.9, numpy ^1.24.0, pydantic ^2.5.0, multiprocessing (标准库)
- **测试**: pytest ^7.4.0, pytest-asyncio ^0.21.0, pytest-cov ^4.1.0
- **依赖管理**: uv
- **存储**: N/A (音频数据仅瞬态处理，不持久存储)
- **目标平台**: Linux服务器，支持Docker部署

## 依赖关系图

```
US1 (P1) ──┐
           ├── 所有用户故事依赖Setup和Foundational阶段
US1.5 (P2)─┤
US2 (P2) ──┘
```

**并行执行机会**:
- Setup阶段任务可以并行执行
- Foundational阶段任务可以并行执行
- US1阶段：数据模型、服务层、API层可以并行开发
- US1.5阶段：VAD状态模型、服务层扩展、API层扩展可以并行开发
- US2阶段：离线队列、离线ASR服务可以并行开发

## 阶段1: 项目设置

### 目标
建立项目基础结构，配置开发环境，准备依赖管理。

### 独立测试标准
- 项目结构符合plan.md中的定义
- uv依赖管理正常工作
- 可以运行基本的Python脚本

### 任务
- [X] T001 创建项目根目录结构（src/, tests/, weights/, samples/, specs/）
- [X] T002 [P] 创建pyproject.toml配置Python 3.11和主要依赖
- [X] T003 [P] 创建uv.lock文件并安装依赖
- [X] T004 [P] 创建.gitignore文件排除临时文件和模型权重
- [X] T005 [P] 创建README.md项目概述文档
- [X] T006 [P] 创建CLAUDE.md项目开发指南
- [X] T007 [P] 创建Dockerfile用于容器化部署
- [X] T008 [P] 创建docker-compose.yml用于本地开发和生产部署
- [X] T009 [P] 创建.env.example环境变量模板
- [X] T010 [P] 创建scripts/目录和测试客户端脚本

## 阶段2: 基础架构

### 目标
实现共享的基础设施组件，为所有用户故事提供支持。

### 独立测试标准
- 配置管理系统正常工作
- 日志系统输出结构化JSON日志
- 工具函数可以通过单元测试

### 任务
- [X] T011 [P] 创建配置管理系统src/config/settings.py
- [X] T012 [P] 创建常量定义src/config/constants.py
- [X] T013 [P] 实现结构化日志系统src/utils/logging.py
- [X] T014 [P] 实现指标收集系统src/utils/metrics.py
- [X] T015 [P] 实现数据验证工具src/utils/validation.py
- [X] T016 [P] 创建健康检查端点src/api/health/__init__.py
- [X] T017 [P] 实现进程池管理器基础类src/services/__init__.py
- [X] T018 [P] 创建权重目录结构weights/silero-vad/, weights/paraformer-online/, weights/funasr-nano/

## 阶段3: 用户故事1 - 实时语音识别 (P1)

### 故事目标
作为客户端应用程序，我希望通过WebSocket流式传输音频数据并接收低延迟的实时语音识别结果，以便在语音交互期间向最终用户提供即时反馈。

### 独立测试标准
- 可以通过WebSocket发送音频帧并接收部分识别结果
- 延迟在500ms以内
- 支持多个并发连接独立工作
- VAD检测到语音片段时触发在线ASR处理

### 数据模型任务
- [X] T019 [P] [US1] 实现完整的WebSocket请求消息模型（header、parameter、payload）src/models/request.py
- [X] T020 [P] [US1] 实现WebSocket响应消息模型（header、payload）src/models/response.py
- [X] T021 [P] [US1] 实现RecognitionResult数据模型支持sentence和Progressive类型src/models/transcription.py
- [X] T022 [P] [US1] 实现AudioPayload数据模型支持base64音频数据src/models/audio.py
- [X] T023 [P] [US1] 实现错误码枚举和错误消息模型src/models/error.py

### 服务层任务
- [X] T024 [P] [US1] 实现VAD服务src/services/vad/__init__.py
- [X] T025 [P] [US1] 实现在线ASR服务src/services/asr_online/__init__.py
- [X] T026 [P] [US1] 实现音频处理器src/services/processor/__init__.py
- [X] T027 [P] [US1] 实现消息队列管理器src/services/queue/__init__.py
- [X] T028 [US1] 集成VAD和在线ASR服务到处理管道src/services/__init__.py

### API层任务
- [X] T029 [P] [US1] 实现WebSocket端点/tuling/ast/v3的路由处理src/api/websocket/__init__.py
- [X] T030 [P] [US1] 实现请求消息验证（必需字段检查、格式验证）src/api/websocket/validation.py
- [X] T031 [P] [US1] 实现音频帧解析（支持完整JSON和简化格式）src/api/websocket/audio.py
- [X] T032 [P] [US1] 实现响应消息生成（中间结果、最终结果、错误消息）src/api/websocket/response.py
- [X] T033 [P] [US1] 实现连接状态管理（traceId、sid生成、状态跟踪）src/api/websocket/connection.py
- [X] T034a [P] [US1] 实现status字段处理逻辑（status=0开始，status=1中间，status=2结束）src/api/websocket/__init__.py
- [X] T034b [US1] 实现status=2时处理完最后音频数据后主动断开连接src/api/websocket/__init__.py
- [X] T034c [US1] 集成WebSocket端点到FastAPI应用并配置超时设置src/api/__init__.py

### 测试任务
- [X] T035 [P] [US1] 编写数据模型单元测试（验证请求/响应格式）tests/unit/models/
- [X] T036 [P] [US1] 编写WebSocket消息验证单元测试tests/unit/api/websocket/
- [X] T037 [P] [US1] 编写WebSocket API合约测试（验证完整接口规范）tests/contract/websocket/
- [X] T038 [US1] 编写集成测试测试完整管道（音频流式传输到识别结果）tests/integration/websocket/

## 阶段4: 用户故事1.5 - 实时VAD状态回传 (P2)

### 故事目标
作为客户端应用程序，我希望在流式发送音频数据的同时，服务器能够实时返回当前的VAD检测状态（如：有声/无声/端点即将到达），以便我能够在客户端侧判断用户是否已经停止说话，并在确认停止后主动结束语音采集，进入后续的业务处理流程。

### 独立测试标准
- 可以在不启用在线ASR或离线ASR的情况下测试VAD状态回传
- 服务器持续返回VAD状态事件（active/inactive/endpoint）
- 客户端收到VAD状态后可以主动停止发送音频
- VAD状态变化实时性在100ms内

### 数据模型任务
- [X] T039 [P] [US1.5] 实现VADStatus数据模型（active/inactive/endpoint状态）src/models/vad_status.py
- [X] T040 [P] [US1.5] 扩展WebSocket响应消息模型支持VAD状态字段src/models/response.py
- [X] T041 [P] [US1.5] 实现VAD状态事件数据模型（时间戳、状态、置信度）src/models/vad_status.py

### 服务层任务
- [X] T042 [P] [US1.5] 扩展VAD服务支持实时状态检测和事件触发src/services/vad/__init__.py
- [X] T043 [P] [US1.5] 实现VAD状态管理器（状态转换、阈值管理）src/services/vad/state_manager.py
- [X] T044 [P] [US1.5] 实现VAD状态发布器（事件广播到WebSocket连接）src/services/vad/publisher.py
- [X] T044a [P] [US1.5] 实现VAD进程池管理器支持多实例并发处理src/services/vad/process_pool.py
- [X] T044b [P] [US1.5] 重构VAD服务使用进程池进行模型推理（进程间无共享状态）src/services/vad/__init__.py
- [X] T045 [US1.5] 集成VAD状态回传到处理管道（实时状态反馈）src/services/__init__.py

### API层任务
- [X] T048 [P] [US1.5] 扩展WebSocket处理器支持VAD状态消息src/api/websocket/__init__.py
- [X] T049 [P] [US1.5] 实现VAD状态消息生成和序列化src/api/websocket/vad_status.py
- [X] T050 [P] [US1.5] 实现VAD状态订阅管理（连接级状态订阅）src/api/websocket/connection.py
- [X] T051 [US1.5] 集成VAD状态回传到WebSocket消息流（与识别结果并行）src/api/websocket/__init__.py

### 测试任务
- [X] T052 [P] [US1.5] 编写VAD状态数据模型单元测试tests/unit/models/vad_status/
- [X] T053 [P] [US1.5] 编写VAD状态服务单元测试（状态转换验证）tests/unit/services/vad/
- [X] T054 [P] [US1.5] 编写VAD状态API合约测试（状态消息格式）tests/contract/websocket/vad_status/
- [X] T055 [US1.5] 编写VAD状态回传集成测试（完整状态反馈流程）tests/integration/vad_status/

## 阶段5: 用户故事2 - 端点检测和离线校正 (P2)

### 故事目标
作为客户端应用程序，我希望系统检测到我何时说完话，并在处理后提供最终、更准确的转录，以便为完整的句子获得最佳的识别准确性。

### 独立测试标准
- VAD检测到话语端点（EOU）时触发离线处理
- 离线ASR处理完整音频片段并返回最终结果
- 最终结果比流式结果准确性更高
- 混合长短话语都能正确处理

### 数据模型任务
- [ ] T056 [P] [US2] 扩展RecognitionResult支持final类型和ls标志src/models/transcription.py
- [ ] T057 [P] [US2] 实现ASRTask数据模型（在线/离线任务区分）src/models/__init__.py
- [ ] T058 [P] [US2] 实现ASRResult数据模型（包含准确性比较）src/models/__init__.py

### 服务层任务
- [ ] T059 [P] [US2] 实现离线ASR服务（FunASR-Nano集成）src/services/asr_offline/__init__.py
- [ ] T060 [P] [US2] 扩展消息队列支持离线任务（优先级队列）src/services/queue/__init__.py
- [ ] T061 [P] [US2] 实现EOU检测和离线触发逻辑（VAD端点检测）src/services/vad/__init__.py
- [ ] T062 [US2] 集成离线ASR到处理管道（结果准确性比较）src/services/__init__.py

### API层任务
- [ ] T063 [P] [US2] 扩展WebSocket处理器支持final结果（ls: true）src/api/websocket/__init__.py
- [ ] T064 [P] [US2] 实现结果分发逻辑（离线结果覆盖在线结果）src/api/websocket/results.py
- [ ] T065 [US2] 更新连接状态管理支持离线结果跟踪src/api/websocket/connection.py

### 测试任务
- [ ] T066 [P] [US2] 编写离线ASR服务单元测试（准确性验证）tests/unit/services/asr_offline/
- [ ] T067 [P] [US2] 编写EOU检测单元测试（端点检测准确性）tests/unit/services/vad/
- [ ] T068 [US2] 编写离线处理集成测试（完整离线管道）tests/integration/asr_pipeline/

## 阶段6: 完善和跨领域关注点

### 目标
完善系统功能，处理边界情况，优化性能，确保生产就绪。

### 独立测试标准
- 所有边界情况都有适当处理
- 性能指标符合要求
- 系统在生产环境中稳定运行

### 完善任务
- [ ] T069 [P] 实现连接中断的优雅处理（空音频帧、超时关闭）src/api/websocket/connection.py
- [ ] T070 [P] 实现背压控制和队列管理（防止队列溢出）src/services/queue/__init__.py
- [ ] T071 [P] 实现资源清理和内存管理（进程池清理）src/services/__init__.py
- [ ] T072 [P] 实现错误处理和恢复机制（错误码映射）src/utils/error_handling.py
- [ ] T073 [P] 添加Prometheus指标端点（连接数、延迟、错误率）src/api/metrics/__init__.py
- [ ] T074 [P] 实现模型健康检查（ASR/VAD模型状态）src/api/health/model_health.py
- [ ] T075 [P] 添加连接数限制和资源保护（最大50并发）src/api/websocket/__init__.py
- [ ] T076 [P] 实现隐私保护日志规则（音频数据脱敏）src/utils/logging.py

### 性能优化任务
- [ ] T077 [P] 优化音频帧缓冲和内存使用（16KB限制处理）src/services/processor/__init__.py
- [ ] T078 [P] 实现进程池监控和动态调整（并发连接优化）src/services/__init__.py
- [ ] T079 [P] 添加延迟监控和报警（500ms SLA监控）src/utils/metrics.py
- [ ] T080 [P] 优化WebSocket消息序列化（JSON序列化优化）src/api/websocket/__init__.py

### 文档任务
- [ ] T081 [P] 编写API文档和示例（WebSocket接口示例）scripts/api_examples.py
- [ ] T082 [P] 编写部署指南（Docker容器化部署）docs/deployment.md
- [ ] T083 [P] 编写故障排除指南（常见错误码说明）docs/troubleshooting.md
- [ ] T084 [P] 更新快速入门指南（完整测试流程）specs/001-websocket-asr/quickstart.md

## 实施策略

### MVP范围（最小可行产品）
仅实现**用户故事1（实时语音识别）**，提供基本的WebSocket音频流式传输和实时识别功能。这包括：
- WebSocket网关和连接管理
- VAD语音活动检测
- 在线ASR流式处理
- 基本的数据模型和配置

### 增量交付计划
1. **迭代1**: Setup + Foundational + US1核心功能
   - 项目基础结构
   - 数据模型和配置
   - WebSocket连接和音频帧处理
   - VAD和在线ASR基本集成

2. **迭代2**: US1完整功能 + 基本测试
   - 完善服务层集成
   - 添加并发连接支持
   - 实现基本测试套件

3. **迭代3**: US1.5 VAD状态回传功能
   - VAD状态检测和事件触发
   - VAD状态消息格式和发布
   - 客户端状态反馈集成

4. **迭代4**: US2离线校正功能
   - EOU检测和离线触发
   - 离线ASR服务
   - 最终结果分发

5. **迭代5**: 完善和优化
   - 边界情况处理
   - 性能优化
   - 生产就绪功能

### 并行执行示例

**示例1: 开发人员A和B并行工作**
- A: T019-T023 (数据模型) + T035 (数据模型测试)
- B: T024-T028 (服务层) + T036 (WebSocket消息验证测试)

**示例2: 开发人员C和D并行工作**
- C: T029-T034 (API层) + T037-T038 (API测试)
- D: T039-T045 (US1.5服务层) + T052-T055 (US1.5测试)

**示例3: 开发人员E和F并行工作**
- E: T056-T062 (US2服务层) + T066-T068 (US2测试)
- F: T069-T076 (完善阶段错误处理和监控)

**示例4: 开发人员G和H并行工作**
- G: T077-T080 (性能优化)
- H: T081-T084 (文档)

## 任务统计

- **总任务数**: 84
- **Setup阶段**: 10个任务
- **Foundational阶段**: 8个任务
- **US1阶段**: 22个任务（增加2个API层任务）
- **US1.5阶段**: 17个任务（增加2个进程池相关任务）
- **US2阶段**: 13个任务
- **完善阶段**: 14个任务

- **并行任务**: 68个 (标记为[P])
- **顺序任务**: 16个

## 验证检查

✅ 所有任务遵循清单格式：`- [ ] TXXX [P] [US?] 描述`
✅ 每个任务包含明确文件路径和具体功能描述
✅ 用户故事按优先级排序（P1, P2）
✅ 每个阶段有独立测试标准
✅ 包含依赖关系图和并行执行示例
✅ 提供MVP范围和增量交付计划
✅ WebSocket接口参数详细覆盖（请求验证、消息格式、错误处理、连接管理）
✅ 添加了status字段处理任务（status=0开始，status=1中间，status=2结束并断开连接）
✅ 添加了VAD状态回传任务（用户故事1.5）

## 下一步

1. 从**阶段1: 项目设置**开始执行任务
2. 按照依赖关系顺序完成任务
3. 每个阶段完成后运行相应测试
4. 定期验证独立测试标准
5. 根据实施进度调整任务优先级

---
*生成于: 2026-01-02*
*🤖 由 [Claude Code](https://claude.com/claude-code) 生成*