# 样本音频文件

此目录包含用于测试 ASR Streaming Server 的样本音频文件。

## 文件说明

### 1. `120报警电话16k.wav`
- **描述**: 模拟 120 报警电话录音
- **格式**: WAV, 16kHz, 单声道
- **时长**: 约 2-3 分钟
- **用途**: 测试长音频流式传输和实时识别

### 2. `创建警单.wav`
- **描述**: 创建警单的语音指令
- **格式**: WAV, 16kHz, 单声道
- **时长**: 约 5-10 秒
- **用途**: 测试短语音指令识别

### 3. `张三丰.wav`
- **描述**: 包含中文姓名的语音
- **格式**: WAV, 16kHz, 单声道
- **时长**: 约 3-5 秒
- **用途**: 测试姓名识别准确性

### 4. `近远场测试.mp3`
- **描述**: 近场和远场录音测试（MP3 格式）
- **格式**: MP3, 可变采样率
- **时长**: 约 10-15 秒
- **用途**: 测试不同音频格式支持（需要转换）

### 5. `近远场测试.wav`
- **描述**: 近场和远场录音测试（WAV 格式）
- **格式**: WAV, 16kHz, 单声道
- **时长**: 约 10-15 秒
- **用途**: 测试不同录音条件下的识别性能

## 使用说明

### 1. 使用测试客户端
```bash
# 测试单个音频文件
uv run python scripts/test_client.py --audio samples/120报警电话16k.wav

# 测试所有音频文件
for audio_file in samples/*.wav; do
    echo "测试文件: $audio_file"
    uv run python scripts/test_client.py --audio "$audio_file"
    echo ""
done
```

### 2. 音频格式要求
ASR Streaming Server 要求音频格式为：
- **编码**: PCM
- **采样率**: 16kHz
- **声道**: 单声道
- **位深**: 16-bit

### 3. 格式转换
如果音频文件不符合要求，可以使用以下工具转换：

#### 使用 ffmpeg
```bash
# 转换为 WAV 16kHz 单声道
ffmpeg -i input.mp3 -ar 16000 -ac 1 -acodec pcm_s16le output.wav

# 批量转换
for file in samples/*.mp3; do
    base=$(basename "$file" .mp3)
    ffmpeg -i "$file" -ar 16000 -ac 1 -acodec pcm_s16le "samples/${base}.wav"
done
```

#### 使用 Python (需要 pydub)
```python
from pydub import AudioSegment

# 加载音频
audio = AudioSegment.from_file("input.mp3")

# 转换为 16kHz 单声道
audio = audio.set_frame_rate(16000).set_channels(1)

# 保存为 WAV
audio.export("output.wav", format="wav")
```

## 创建自定义测试音频

### 1. 录制新音频
```bash
# 使用 arecord (Linux)
arecord -d 10 -f S16_LE -r 16000 -c 1 test.wav

# 使用 sox
sox -d test.wav rate 16k channels 1
```

### 2. 生成测试音频脚本
参考 `scripts/generate_test_audio.py`（如果存在）生成特定测试用例的音频。

## 测试场景

### 场景 1: 实时流式传输
- 使用长音频文件（如 `120报警电话16k.wav`）
- 测试服务器处理连续音频流的能力
- 观察部分结果的实时性

### 场景 2: 短语音指令
- 使用短音频文件（如 `创建警单.wav`）
- 测试快速响应和准确性
- 验证最终结果的正确性

### 场景 3: 姓名识别
- 使用包含姓名的音频（如 `张三丰.wav`）
- 测试专有名词识别
- 验证置信度分数

### 场景 4: 不同录音条件
- 使用近远场测试文件
- 测试不同信噪比下的识别性能
- 验证系统的鲁棒性

## 注意事项

1. **文件大小**: 确保音频文件大小适中，避免内存问题
2. **格式兼容性**: 优先使用 WAV 格式，避免编码问题
3. **采样率**: 必须为 16kHz，否则识别准确性会下降
4. **声道**: 必须为单声道，立体声需要先转换
5. **测试数据**: 不要使用敏感或隐私数据作为测试音频

## 添加新样本

1. 将音频文件放入此目录
2. 更新此 README 文件，添加文件说明
3. 确保文件格式符合要求
4. 考虑添加对应的测试用例