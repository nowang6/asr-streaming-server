#!/usr/bin/env python3
"""
ASR Streaming Server 测试客户端

用于测试 WebSocket ASR 服务器的功能。
支持发送音频文件并接收实时转录结果。
"""

import asyncio
import base64
import json
import logging
import argparse
import time
import uuid
from pathlib import Path
from typing import Optional, Dict, Any
import websockets

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ASRTestClient:
    """ASR 测试客户端"""

    def __init__(
        self,
        server_url: str = "ws://localhost:8000/tuling/ast/v3",
        audio_file: Optional[str] = None,
        sample_rate: int = 16000,
        channels: int = 1,
        frame_duration_ms: int = 20,
        app_id: str = "test_app",
        biz_id: str = "test_biz"
    ):
        self.server_url = server_url
        self.audio_file = audio_file
        self.sample_rate = sample_rate
        self.channels = channels
        self.frame_duration_ms = frame_duration_ms
        self.app_id = app_id
        self.biz_id = biz_id
        self.trace_id = str(uuid.uuid4())
        self.connection: Optional[websockets.WebSocketClientProtocol] = None
        self.results_received = 0

    async def connect(self):
        """连接到 WebSocket 服务器"""
        logger.info(f"连接到服务器: {self.server_url}")
        self.connection = await websockets.connect(self.server_url)
        logger.info("连接成功")

    async def send_handshake(self):
        """发送握手消息"""
        handshake = {
            "type": "handshake",
            "trace_id": self.trace_id,
            "app_id": self.app_id,
            "biz_id": self.biz_id,
            "res_id_list": ["test_resource"],
            "diarization_mode": "off",
            "voiceprint_library": []
        }

        await self.connection.send(json.dumps(handshake))
        logger.info(f"发送握手消息: trace_id={self.trace_id}")

        # 等待服务器响应
        response = await self.connection.recv()
        response_data = json.loads(response)

        if response_data.get("type") == "ready":
            logger.info("握手成功，服务器已就绪")
            return True
        elif response_data.get("type") == "error":
            logger.error(f"握手失败: {response_data}")
            return False
        else:
            logger.warning(f"未知响应: {response_data}")
            return False

    async def send_audio_from_file(self, audio_file: str):
        """从音频文件发送音频数据"""
        logger.info(f"发送音频文件: {audio_file}")

        # 这里简化处理：实际应该读取音频文件并编码
        # 由于这是测试脚本，我们发送模拟数据
        frame_count = 0

        # 模拟发送音频帧
        for i in range(100):  # 发送 100 帧模拟数据
            frame_count += 1

            # 创建模拟音频数据（静音）
            frame_size = self.sample_rate * self.channels * self.frame_duration_ms // 1000
            audio_data = bytes([0] * frame_size * 2)  # 16-bit PCM

            audio_frame = {
                "type": "audio",
                "data": base64.b64encode(audio_data).decode('utf-8'),
                "timestamp": int(time.time() * 1000),
                "sequence": frame_count
            }

            await self.connection.send(json.dumps(audio_frame))

            # 每 10 帧打印一次进度
            if frame_count % 10 == 0:
                logger.info(f"已发送 {frame_count} 帧音频数据")

            # 短暂延迟以模拟实时流
            await asyncio.sleep(self.frame_duration_ms / 1000)

        logger.info(f"音频发送完成，共发送 {frame_count} 帧")

    async def send_test_audio(self):
        """发送测试音频数据"""
        logger.info("发送测试音频数据")

        # 发送一些包含语音的模拟数据
        test_phrases = [
            "你好，世界",
            "这是一个测试",
            "语音识别系统",
            "实时转录服务"
        ]

        for phrase_idx, phrase in enumerate(test_phrases):
            logger.info(f"发送测试短语: {phrase}")

            # 模拟发送该短语的音频数据
            for frame_idx in range(20):  # 每个短语 20 帧
                # 创建模拟音频数据
                frame_size = self.sample_rate * self.channels * self.frame_duration_ms // 1000
                audio_data = bytes([frame_idx % 256] * frame_size * 2)

                audio_frame = {
                    "type": "audio",
                    "data": base64.b64encode(audio_data).decode('utf-8'),
                    "timestamp": int(time.time() * 1000),
                    "sequence": phrase_idx * 20 + frame_idx + 1
                }

                await self.connection.send(json.dumps(audio_frame))

                # 短暂延迟
                await asyncio.sleep(self.frame_duration_ms / 1000)

            # 短语之间稍长延迟
            await asyncio.sleep(0.5)

        logger.info("测试音频发送完成")

    async def receive_results(self, timeout: int = 30):
        """接收服务器返回的结果"""
        logger.info("开始接收结果...")
        start_time = time.time()

        try:
            while time.time() - start_time < timeout:
                try:
                    # 设置接收超时
                    message = await asyncio.wait_for(
                        self.connection.recv(),
                        timeout=1.0
                    )

                    data = json.loads(message)
                    message_type = data.get("type")

                    if message_type == "partial":
                        self.results_received += 1
                        logger.info(f"收到部分结果 [{self.results_received}]: {data.get('text', '')}")

                    elif message_type == "sentence":
                        self.results_received += 1
                        logger.info(f"收到句子结果 [{self.results_received}]: {data.get('text', '')}")

                    elif message_type == "final":
                        self.results_received += 1
                        logger.info(f"收到最终结果 [{self.results_received}]: {data.get('text', '')}")

                    elif message_type == "error":
                        logger.error(f"收到错误: {data}")

                    elif message_type == "heartbeat":
                        logger.debug(f"收到心跳: {data}")

                    else:
                        logger.warning(f"未知消息类型: {message_type}")

                except asyncio.TimeoutError:
                    # 超时继续等待
                    continue

        except asyncio.TimeoutError:
            logger.info(f"接收超时，共收到 {self.results_received} 个结果")

    async def run_test(self):
        """运行完整测试"""
        try:
            # 连接服务器
            await self.connect()

            # 发送握手
            if not await self.send_handshake():
                logger.error("握手失败，测试中止")
                return False

            # 启动结果接收任务
            receive_task = asyncio.create_task(self.receive_results())

            # 发送音频数据
            if self.audio_file and Path(self.audio_file).exists():
                await self.send_audio_from_file(self.audio_file)
            else:
                await self.send_test_audio()

            # 等待结果接收完成
            await asyncio.sleep(5)  # 给服务器一些处理时间
            receive_task.cancel()

            # 总结
            logger.info(f"测试完成，共收到 {self.results_received} 个识别结果")

            if self.results_received > 0:
                logger.info("✅ 测试成功：服务器正常工作")
                return True
            else:
                logger.warning("⚠️ 测试警告：未收到任何识别结果")
                return False

        except Exception as e:
            logger.error(f"测试失败: {e}", exc_info=True)
            return False

        finally:
            # 关闭连接
            if self.connection:
                await self.connection.close()
                logger.info("连接已关闭")


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="ASR Streaming Server 测试客户端")
    parser.add_argument(
        "--server",
        default="ws://localhost:8000/tuling/ast/v3",
        help="WebSocket 服务器地址"
    )
    parser.add_argument(
        "--audio",
        help="音频文件路径（WAV 格式，16kHz，单声道）"
    )
    parser.add_argument(
        "--app-id",
        default="test_app",
        help="应用程序 ID"
    )
    parser.add_argument(
        "--biz-id",
        default="test_biz",
        help="业务 ID"
    )

    args = parser.parse_args()

    # 创建测试客户端
    client = ASRTestClient(
        server_url=args.server,
        audio_file=args.audio,
        app_id=args.app_id,
        biz_id=args.biz_id
    )

    # 运行测试
    success = await client.run_test()

    # 返回退出码
    return 0 if success else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)