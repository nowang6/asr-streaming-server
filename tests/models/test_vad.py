import torch
import torchaudio
from silero_vad import load_silero_vad, VADIterator

WAV_PATH = "samples/120报警电话16k.wav"
SAMPLE_RATE = 16000

ASR_CHUNK_MS = 20
ASR_CHUNK_SIZE = 320

VAD_CHUNK_SIZE = 512  # ✅ Silero 最小要求

# 1. Load model
model = load_silero_vad()
vad = VADIterator(
    model,
    sampling_rate=SAMPLE_RATE,
    threshold=0.5,
    min_silence_duration_ms=300,
    speech_pad_ms=30
)

# 2. Load audio
waveform, sr = torchaudio.load(WAV_PATH)
if sr != SAMPLE_RATE:
    waveform = torchaudio.functional.resample(waveform, sr, SAMPLE_RATE)
if waveform.size(0) > 1:
    waveform = waveform.mean(dim=0)

audio = waveform.squeeze(0)

# 3. Streaming simulation
vad_buffer = torch.empty(0)
segments = []
current = None

for i in range(0, audio.numel(), ASR_CHUNK_SIZE):
    pcm_20ms = audio[i:i + ASR_CHUNK_SIZE]
    if pcm_20ms.numel() < ASR_CHUNK_SIZE:
        break

    vad_buffer = torch.cat([vad_buffer, pcm_20ms])

    if vad_buffer.numel() < VAD_CHUNK_SIZE:
        continue

    vad_chunk = vad_buffer[:VAD_CHUNK_SIZE]
    vad_buffer = vad_buffer[VAD_CHUNK_SIZE:]

    result = vad(vad_chunk)

    if result:
        if "start" in result:
            current = {"start": result["start"] / SAMPLE_RATE}
            print(f"[VAD] start @ {current['start']:.2f}s")

        if "end" in result and current:
            current["end"] = result["end"] / SAMPLE_RATE
            segments.append(current)
            print(f"[VAD] end   @ {current['end']:.2f}s")
            current = None

print("\nFinal segments:")
for s in segments:
    print(s)
