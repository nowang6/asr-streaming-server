---
description: "基于WebSocket的ASR系统功能实现的任务列表"
---

# 任务：基于WebSocket的ASR系统

**输入**: 设计文档来自 `/specs/001-websocket-asr/`
**前提条件**: plan.md（必需）, spec.md（用户故事必需）, research.md, data-model.md, contracts/

**测试**: 包含基于plan.md和research.md中定义的测试策略的测试任务。

**组织**: 任务按用户故事分组，以实现每个故事的独立实现和测试。

## 格式: `[ID] [P?] [Story] 描述`

- **[P]**: 可以并行运行（不同文件，无依赖）
- **[Story]**: 此任务属于哪个用户故事（例如，US1、US2、US3）
- 在描述中包含确切的文件路径

## 路径约定

- **单一项目**: `src/`, `tests/` 在仓库根目录（根据plan.md结构）
- 源代码包: `src/asr_streaming_server/` 包含子目录：gateway/, vad/, asr/, models/, services/, utils/
- 测试目录: `tests/unit/`, `tests/integration/`, `tests/contract/`

## 阶段1：设置（共享基础设施）

**目的**: 项目初始化和基本结构

- [ ] T001 按照实施计划在 `src/asr_streaming_server/` 中创建项目结构及子目录
- [ ] T002 使用uv依赖管理初始化Python项目：`pyproject.toml`
- [ ] T003 [P] 配置代码检查和格式化工具（ruff, black）
- [ ] T004 [P] 设置环境配置系统：`.env` 文件和配置模块
- [ ] T005 [P] 创建容器部署的Dockerfile和docker-compose.yml
- [ ] T006 [P] 创建模型权重目录结构：`models/` 带README

---

## 阶段2：基础（阻塞性前提条件）

**目的**: 核心基础设施，必须在任何用户故事实现之前完成

**⚠️ 关键**: 在此阶段完成前不能开始任何用户故事工作

- [ ] T007 在 `src/asr_streaming_server/utils/logging.py` 中设置结构化日志记录基础设施
- [ ] T008 在 `src/asr_streaming_server/config.py` 中实现配置管理
- [ ] T009 [P] 根据data-model.md在 `src/asr_streaming_server/models/__init__.py` 中创建基础Pydantic模型
- [ ] T010 [P] 在 `src/asr_streaming_server/gateway/health.py` 中实现健康检查端点
- [ ] T011 [P] 在 `src/asr_streaming_server/gateway/connection_manager.py` 中创建基础WebSocket连接管理器
- [ ] T012 [P] 在 `src/asr_streaming_server/gateway/validation.py` 中实现WebSocket消息验证工具
- [ ] T013 在 `src/asr_streaming_server/utils/process_pool.py` 中设置进程池基类
- [ ] T014 在 `src/asr_streaming_server/utils/queue_manager.py` 中实现多进程队列管理
- [ ] T015 在 `src/asr_streaming_server/utils/errors.py` 中创建错误类型和处理
- [ ] T016 在 `src/asr_streaming_server/utils/metrics.py` 中设置监控指标收集

**检查点**: 基础就绪 - 现在可以并行开始用户故事实现

---

## 阶段3：用户故事1 - 实时语音识别（优先级: P1）🎯 MVP

**目标**: 通过WebSocket流式传输音频数据并接收低延迟（<500ms）的实时语音识别结果

**独立测试**: 通过WebSocket发送音频帧并验证在500ms内返回部分识别结果。即使没有离线校正，系统也能工作。

### 用户故事1的测试

> **注意：首先编写这些测试，确保在实现前它们失败**

- [ ] T017 [P] [US1] 在 `tests/contract/test_handshake.py` 中的WebSocket握手合约测试
- [ ] T018 [P] [US1] 在 `tests/contract/test_audio_frame.py` 中的音频帧处理合约测试
- [ ] T019 [P] [US1] 在 `tests/integration/test_realtime_pipeline.py` 中的实时识别管道集成测试
- [ ] T020 [P] [US1] 在 `tests/unit/test_vad_pool.py` 中的VAD进程池单元测试
- [ ] T021 [P] [US1] 在 `tests/unit/test_online_asr_pool.py` 中的在线ASR进程池单元测试

### 用户故事1的实现

- [ ] T022 [P] [US1] 在 `src/asr_streaming_server/gateway/server.py` 中实现WebSocket网关服务器
- [ ] T023 [P] [US1] 在 `src/asr_streaming_server/gateway/handshake.py` 中实现握手处理
- [ ] T024 [P] [US1] 在 `src/asr_streaming_server/gateway/audio_pipeline.py` 中实现音频帧处理管道
- [ ] T025 [P] [US1] 在 `src/asr_streaming_server/vad/pool.py` 中创建VAD进程池实现
- [ ] T026 [P] [US1] 在 `src/asr_streaming_server/vad/model.py` 中集成Silero-VAD模型
- [ ] T027 [P] [US1] 在 `src/asr_streaming_server/asr/online_pool.py` 中创建在线ASR进程池
- [ ] T028 [P] [US1] 在 `src/asr_streaming_server/asr/online_model.py` 中集成Paraformer-online模型
- [ ] T029 [US1] 在 `src/asr_streaming_server/services/realtime_service.py` 中实现实时结果聚合
- [ ] T030 [US1] 在 `src/asr_streaming_server/gateway/orchestrator.py` 中将网关连接到VAD和在线ASR池
- [ ] T031 [US1] 在 `src/asr_streaming_server/gateway/backpressure.py` 中添加音频帧的背压处理
- [ ] T032 [US1] 在 `src/asr_streaming_server/utils/privacy.py` 中实现隐私保护（不记录音频/文本）

**检查点**: 此时，用户故事1应完全功能且可独立测试

---

## 阶段4：用户故事2 - 端点检测和离线校正（优先级: P2）

**目标**: 检测话语端点并在离线处理后提供最终、更准确的转录

**独立测试**: 发送完整的音频片段并验证接收到实时部分结果和最终校正结果。离线校正可独立于并发连接处理进行测试。

### 用户故事2的测试

- [ ] T033 [P] [US2] 在 `tests/contract/test_final_result.py` 中的最终结果交付合约测试
- [ ] T034 [P] [US2] 在 `tests/integration/test_offline_pipeline.py` 中的离线校正管道集成测试
- [ ] T035 [P] [US2] 在 `tests/unit/test_offline_asr_pool.py` 中的离线ASR进程池单元测试
- [ ] T036 [P] [US2] 在 `tests/unit/test_eou_detection.py` 中的EOU检测逻辑单元测试

### 用户故事2的实现

- [ ] T037 [P] [US2] 在 `src/asr_streaming_server/vad/eou_detector.py` 中增强VAD以检测话语端点
- [ ] T038 [P] [US2] 在 `src/asr_streaming_server/asr/offline_pool.py` 中创建离线ASR进程池
- [ ] T039 [P] [US2] 在 `src/asr_streaming_server/asr/offline_model.py` 中集成FunASR-Nano模型
- [ ] T040 [US2] 在 `src/asr_streaming_server/services/offline_queue.py` 中实现离线任务队列管理
- [ ] T041 [US2] 在 `src/asr_streaming_server/gateway/result_delivery.py` 中添加向WebSocket客户端交付最终结果
- [ ] T042 [US2] 在 `src/asr_streaming_server/gateway/orchestrator.py` 中将离线管道与网关协调器集成
- [ ] T043 [US2] 在 `src/asr_streaming_server/services/correction_service.py` 中实现结果校正（在线与离线）逻辑

**检查点**: 此时，用户故事1和2都应独立工作

---

## 阶段5：用户故事3 - 说话人分离和声纹支持（优先级: P3）

**目标**: 识别音频中的不同说话人，并可选择使用声纹匹配进行说话人归属

**独立测试**: 发送多说话人音频并验证说话人ID在结果中正确分配。声纹功能可单独测试。

### 用户故事3的测试

- [ ] T044 [P] [US3] 在 `tests/contract/test_diarization.py` 中的说话人分离模式握手合约测试
- [ ] T045 [P] [US3] 在 `tests/integration/test_diarization_pipeline.py` 中的说话人分离管道集成测试
- [ ] T046 [P] [US3] 在 `tests/unit/test_speaker_profile.py` 中的说话人配置文件处理单元测试

### 用户故事3的实现

- [ ] T047 [P] [US3] 在 `src/asr_streaming_server/services/diarization_service.py` 中实现说话人分离模式
- [ ] T048 [P] [US3] 在 `src/asr_streaming_server/models/speaker_profile.py` 中创建说话人配置文件模型和存储
- [ ] T049 [P] [US3] 在 `src/asr_streaming_server/services/voiceprint_service.py` 中添加声纹库处理
- [ ] T050 [US3] 在 `src/asr_streaming_server/services/diarization_integration.py` 中将说话人分离与识别管道集成
- [ ] T051 [US3] 在 `src/asr_streaming_server/services/result_enrichment.py` 中增强识别结果，包含说话人ID
- [ ] T052 [US3] 在 `src/asr_streaming_server/gateway/message_formatter.py` 中更新WebSocket消息以包含说话人元数据

**检查点**: 此时，所有用户故事都应独立功能

---

## 阶段6：完善和跨领域关注点

**目的**: 影响多个用户故事的改进

- [ ] T053 [P] `docs/` 和 README.md 中的文档更新
- [ ] T054 [P] 跨所有模块的代码清理和重构
- [ ] T055 [P] 跨所有故事的性能优化
- [ ] T056 [P] `tests/unit/` 中的边界情况额外单元测试
- [ ] T057 安全加固（输入验证、速率限制）
- [ ] T058 运行 quickstart.md 端到端验证
- [ ] T059 实现生产监控的全面日志记录
- [ ] T060 添加 Prometheus 指标端点 `/metrics`

---

## 依赖关系和执行顺序

### 阶段依赖

- **设置（阶段1）**: 无依赖 - 可以立即开始
- **基础（阶段2）**: 依赖于设置完成 - 阻塞所有用户故事
- **用户故事（阶段3+）**: 都依赖于基础阶段完成
  - 然后可以并行进行用户故事（如果有人员）
  - 或按优先级顺序（P1 → P2 → P3）顺序进行
- **完善（最后阶段）**: 依赖于所有所需用户故事完成

### 用户故事依赖

- **用户故事1（P1）**: 可以在基础（阶段2）之后开始 - 不依赖其他故事
- **用户故事2（P2）**: 可以在基础（阶段2）之后开始 - 依赖于US1的VAD和在线ASR基础设施
- **用户故事3（P3）**: 可以在基础（阶段2）之后开始 - 依赖于US1的识别管道，可以独立于US2

### 每个用户故事内部

- 测试（如果包含）必须在实现前编写并失败
- 模型先于服务
- 服务先于端点
- 核心实现先于集成
- 故事完成后再转到下一个优先级

### 并行机会

- 所有标记为[P]的设置任务可以并行运行
- 所有标记为[P]的基础任务可以并行运行（在阶段2内）
- 一旦基础阶段完成，所有用户故事可以并行开始（如果团队容量允许）
- 用户故事中所有标记为[P]的测试可以并行运行
- 故事中标记为[P]的模型可以并行运行
- 不同的用户故事可以由不同的团队成员并行工作

---

## 并行示例：用户故事1

```bash
# 同时启动用户故事1的所有测试：
任务："在tests/contract/test_handshake.py中的WebSocket握手合约测试"
任务："在tests/contract/test_audio_frame.py中的音频帧处理合约测试"
任务："在tests/integration/test_realtime_pipeline.py中的实时识别管道集成测试"

# 同时启动用户故事1的所有模型：
任务："在src/asr_streaming_server/vad/pool.py中创建VAD进程池实现"
任务："在src/asr_streaming_server/vad/model.py中集成Silero-VAD模型"
任务："在src/asr_streaming_server/asr/online_pool.py中创建在线ASR进程池"
```

---

## 实施策略

### MVP优先（仅用户故事1）

1. 完成阶段1：设置
2. 完成阶段2：基础（关键 - 阻塞所有故事）
3. 完成阶段3：用户故事1
4. **停止并验证**: 独立测试用户故事1
5. 如果准备就绪，部署/演示

### 增量交付

1. 完成设置 + 基础 → 基础就绪
2. 添加用户故事1 → 独立测试 → 部署/演示（MVP！）
3. 添加用户故事2 → 独立测试 → 部署/演示
4. 添加用户故事3 → 独立测试 → 部署/演示
5. 每个故事在不破坏先前故事的情况下增加价值

### 并行团队策略

有多名开发人员时：

1. 团队一起完成设置 + 基础
2. 一旦基础完成：
   - 开发人员A：用户故事1
   - 开发人员B：用户故事2
   - 开发人员C：用户故事3
3. 故事独立完成和集成

---

## 注意事项

- [P] 任务 = 不同文件，无依赖
- [Story] 标签将任务映射到特定用户故事以实现可追溯性
- 每个用户故事应独立完成和可测试
- 在实现前验证测试失败
- 每个任务或逻辑组后提交
- 在任何检查点停止以独立验证故事
- 避免：模糊的任务，相同文件冲突，破坏独立性的跨故事依赖