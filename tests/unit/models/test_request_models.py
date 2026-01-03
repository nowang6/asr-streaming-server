"""
数据模型单元测试。

测试 WebSocket 请求和响应数据模型。
"""

import pytest
from src.models import (
    RequestHeader,
    RequestParameter,
    AudioPayload,
    TextPayload,
    SwkPayload,
    RequestPayload,
    WebSocketRequest,
    SimplifiedAudioRequest,
    ResponseHeader,
    WebSocketResponse,
)


class TestRequestHeader:
    """测试请求头模型"""

    def test_valid_header(self):
        """测试有效的请求头"""
        header = RequestHeader(
            trace_id="trace123",
            biz_id="biz456",
            status=0,
            app_id="app789",
            res_id_list=["res1", "res2"]
        )
        assert header.trace_id == "trace123"
        assert header.biz_id == "biz456"
        assert header.status == 0
        assert header.app_id == "app789"
        assert header.res_id_list == ["res1", "res2"]

    def test_minimal_header(self):
        """测试最小化请求头（只有必需字段）"""
        header = RequestHeader(
            trace_id="trace123",
            biz_id="biz456"
        )
        assert header.trace_id == "trace123"
        assert header.biz_id == "biz456"
        assert header.status == 0  # 默认值
        assert header.app_id is None
        assert header.res_id_list is None

    def test_invalid_status(self):
        """测试无效的状态字段"""
        with pytest.raises(ValueError, match="status 必须为 0"):
            RequestHeader(
                trace_id="trace123",
                biz_id="biz456",
                status=1  # 无效状态
            )


class TestRequestParameter:
    """测试请求参数模型"""

    def test_valid_parameter(self):
        """测试有效的请求参数"""
        parameter = RequestParameter(
            engine={"language": "zh", "mode": "fast"}
        )
        assert parameter.engine == {"language": "zh", "mode": "fast"}

    def test_empty_parameter(self):
        """测试空请求参数"""
        parameter = RequestParameter()
        assert parameter.engine is None


class TestAudioPayload:
    """测试音频负载模型"""

    def test_valid_audio_payload(self):
        """测试有效的音频负载"""
        # 模拟 base64 编码的音频数据
        audio_data = "UklGRnoAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQo="
        payload = AudioPayload(audio=audio_data)
        assert payload.audio == audio_data


class TestTextPayload:
    """测试文本负载模型"""

    def test_valid_text_payload(self):
        """测试有效的文本负载"""
        payload = TextPayload(text="热词列表")
        assert payload.text == "热词列表"

    def test_empty_text_payload(self):
        """测试空文本负载"""
        payload = TextPayload()
        assert payload.text is None


class TestSwkPayload:
    """测试声纹库负载模型"""

    def test_valid_swk_payload(self):
        """测试有效的声纹库负载"""
        swk_data = {
            "speaker1": "base64_voiceprint1",
            "speaker2": "base64_voiceprint2"
        }
        payload = SwkPayload(swk=swk_data)
        assert payload.swk == swk_data

    def test_empty_swk_payload(self):
        """测试空声纹库负载"""
        payload = SwkPayload()
        assert payload.swk is None


class TestRequestPayload:
    """测试请求负载模型"""

    def test_valid_request_payload(self):
        """测试有效的请求负载"""
        audio_payload = AudioPayload(audio="base64_audio")
        text_payload = TextPayload(text="热词")
        swk_payload = SwkPayload(swk={"speaker1": "voiceprint1"})

        payload = RequestPayload(
            audio=audio_payload,
            text=text_payload,
            swk=swk_payload
        )
        assert payload.audio == audio_payload
        assert payload.text == text_payload
        assert payload.swk == swk_payload

    def test_minimal_request_payload(self):
        """测试最小化请求负载（只有音频）"""
        audio_payload = AudioPayload(audio="base64_audio")
        payload = RequestPayload(audio=audio_payload)
        assert payload.audio == audio_payload
        assert payload.text is None
        assert payload.swk is None


class TestWebSocketRequest:
    """测试完整的 WebSocket 请求模型"""

    def test_valid_websocket_request(self):
        """测试有效的完整 WebSocket 请求"""
        header = RequestHeader(trace_id="trace123", biz_id="biz456")
        parameter = RequestParameter()
        audio_payload = AudioPayload(audio="base64_audio")
        payload = RequestPayload(audio=audio_payload)

        request = WebSocketRequest(
            header=header,
            parameter=parameter,
            payload=payload
        )
        assert request.header == header
        assert request.parameter == parameter
        assert request.payload == payload

    def test_request_dict_conversion(self):
        """测试字典转换"""
        request = WebSocketRequest(
            header=RequestHeader(trace_id="trace123", biz_id="biz456"),
            parameter=RequestParameter(),
            payload=RequestPayload(
                audio=AudioPayload(audio="base64_audio")
            )
        )

        # 转换为字典
        request_dict = request.dict()
        assert request_dict["header"]["trace_id"] == "trace123"
        assert request_dict["header"]["biz_id"] == "biz456"
        assert request_dict["payload"]["audio"]["audio"] == "base64_audio"


class TestSimplifiedAudioRequest:
    """测试简化音频请求模型"""

    def test_valid_simplified_request(self):
        """测试有效的简化音频请求"""
        request = SimplifiedAudioRequest(audio="base64_audio")
        assert request.audio == "base64_audio"


class TestResponseHeader:
    """测试响应头模型"""

    def test_valid_response_header(self):
        """测试有效的响应头"""
        header = ResponseHeader(
            code=0,
            message="成功",
            sid="session123",
            trace_id="trace456",
            status=1
        )
        assert header.code == 0
        assert header.message == "成功"
        assert header.sid == "session123"
        assert header.trace_id == "trace456"
        assert header.status == 1


class TestWebSocketResponse:
    """测试 WebSocket 响应模型"""

    def test_valid_websocket_response(self):
        """测试有效的 WebSocket 响应"""
        header = ResponseHeader(
            code=0,
            message="成功",
            sid="session123",
            trace_id="trace456",
            status=1
        )
        payload = {
            "result": {
                "text": "你好世界",
                "confidence": 0.95
            }
        }

        response = WebSocketResponse(
            header=header,
            payload=payload
        )
        assert response.header == header
        assert response.payload == payload

    def test_response_dict_conversion(self):
        """测试响应字典转换"""
        response = WebSocketResponse(
            header=ResponseHeader(
                code=0,
                message="成功",
                sid="session123",
                trace_id="trace456",
                status=1
            ),
            payload={"result": {"text": "测试"}}
        )

        response_dict = response.dict()
        assert response_dict["header"]["code"] == 0
        assert response_dict["header"]["message"] == "成功"
        assert response_dict["payload"]["result"]["text"] == "测试"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])