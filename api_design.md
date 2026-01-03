端点：ws(wss)://[ip]:[port]/tuling/ast/v3


### 1、请求参数示例

    {
        "header": {
            "traceId": "traceId123456"
            "appId": "123456",
            "bizId": "39769795890",
            "status": 0,
            "resIdList": [
              "234567",
              "345678",
                ...
            ]
        },
        "parameter": {
        	"engine":{
              "wdec_param_LanguageTypeChoice": "3" //引擎参数设置示例，非必传
        	}
        },
        "payload": {
        	"audio":{
              "audio": "JiuY3iK9AAB..."  //音频
        	},
            "text":{
              "text": "张三疯"     //热词设置示例，非必传
            },
            "swk":{              //声纹库，第一帧时传入，非必传
              "swk": {
              	"1", "ZmRjPJzz...",
              	"2", "RpslvCDy...",
              	...
              }  
            }
        }
    }
参数说明：

| 参数名称                | 类型           | 必传   | 说明                                       |
| :------------------ | :----------- | ---- | :--------------------------------------- |
| header              | Object       | 是    | 用于上传服务相关参数                               |
| header.traceId      | String       | 是    | 日志跟踪id                                   |
| header.appId        | String       | 否    | 应用系统Id                                   |
| header.bizId        | String       | 是    | (必需值)业务Id                                |
| header.resIdList    | List<String> | 否    | 当有多个用户时，第一个用户id以bizId传入，其余用户id用resIdList存储后传入 |
| parameter           | Object       | 是    | 用于原子AI能力服务服务参数                           |
| parameter.engine    | Map          | 否    | 引擎透传参数                                   |
| payload             | Object       | 是    | 数据段，携带请求的数据                              |
| payload.audio.audio | String       | 是    | base64编码后输入的音频数据                         |
| payload.text.text   | String       | 否    | 用于上传文本类型热词                               |
| payload.swk.swk     | Map          | 否    | 第一帧中，以Map<key,value>格式传入声纹库，其中key为声纹id，value为base64编码后的声纹内容； |

### 2、数据传输

1.音频 buffer 字节数组，一般按4096字节提交，原则上总大小不要超过 16KB，建议提交至少 40ms 的语音。

2.最后一帧要发空数据过去通知服务端主动关闭连接，正常处理状态下客户端不要主动关闭。

### 3、返回结果 

    {
      "header": {
        "code": 0,
        "message": "success",
        "sid": "AST_MKMZO0WX2SLZ4",
        "traceId": "traceId123456",
        "status": 1
      },
      "payload": {
        "result": {...}   //识别结果
      }
    }
识别结果样例：

    {
      "segId": 0,
      "bg": 140,
      "ed": 3230,
      "ei": 0,
      "ls": false,
      "metadata": "",
      "msgtype": "sentence,
      "sn": 1,
      "pa": 0,
      "vad": {
        "ws": [{
          "bg": 14,
          "ed": 323
        }]
      }
      "ws": [
        {
          "bg": 17,
          "cw": [{
          	  "rl":10001,  # 角色，rl为10001，表明该词开始是id为10001的说话人；
                                  # 引擎参数：wfep_param_nOnlineSpkdia_on 设置为0-关闭说话人分离,设置为1-开启实时转折点,设置为2-开启实时角色分离；
                                  # 转折：在转折点方案是某个词的rl字段标记为1，表示从该词发生转折。不发生转折的词上默认rl字段标记为0；
                                  # 角色分离：在角色分离方案是某个词的rl字段标记为id号，例如rl 标记为2，表示从该词开始是id为2的说话人，后面词上rl字段默认标记为0.直到某个词上标记为另一个id号，即为下一个说话人开始；
              "sc": "0.00",
              "sf": 0,
              "w": "你好",
              "wb": 17,
              "wc": "0.00",
              "we": 56,
              "wp": "n"
          }]
        },
          "bg": 57,
          "cw": [
            {
              "rl":0,
              "sc": "0.00",
              "sf": 0,
              "w": "兄弟",
              "wb": 57,
              "wc": "0.00",
              "we": 84,
              "wp": "n"
            }
          ]
        }
      ],
      "nameMapping":{"10001", "张三"}, #说话人id映射：nameMapping(id,name)
      "tmpSwk": {     #临时声纹库
        "1", "ZmRjPJzz...",
        "2", "RpslvCDy...",
        ...
      }  
    }
字段说明

| 名称                         | 类型               | 说明                                       |
| :------------------------- | :--------------- | :--------------------------------------- |
| header                     | Object           | 服务返回相关参数                                 |
| header.code                | Int              | 错误码，0标识成功                                |
| header.message             | String           | 描述信息                                     |
| header.sid                 | String           | 每次会话的唯一标识                                |
| header.traceId             | String           | 日志跟踪id                                   |
| header.status              | Int              | 识别结果是否结束标识：0：开始识别，1：识别中，2：识别结束           |
| payload                    | Object           | 数据段，用于携带响应的数据                            |
| payload.result             | Object           | 转写结果                                     |
| payload.result.segId       | Int              | 段id                                      |
| payload.result.bg          | Int              | 开始时间，单位ms 结果为sentence时必须                 |
| payload.result.ed          | Int              | 结束时间，单位ms 结果为sentence时必须                 |
| payload.result.ei          | Int              | 暂未使用                                     |
| payload.result.ls          | Bool             | 最后结果标志，true或false                        |
| payload.result.metadata    | String           | 暂未使用                                     |
| payload.result.msgtype     | String           | 消息类型：sentence最终结果，Progressive为中间结果       |
| payload.result.sn          | Int              | 结果序号，结果为sentence时必须                      |
| payload.result.vad         | VadArray         | Vad信息：ws句子信息，bg句子开始时间，ed句子结束时间，结果为sentence时必须 |
| payload.result.ws          | ResultItem[]     | 具体转写文本                                   |
| payload.result.ws.bg       | int              | 词语开始时间（单位10ms）                           |
| payload.result.ws.cw       | ResultWordItem[] | 词语识别结果                                   |
| payload.result.nameMapping | Map              | 说话人id映射关系，转写结果中rl字段映射                    |
| payload.result.tmpSwk      | Map              | 以Map<key, value>格式返回临时声纹库，其中key为声纹id，value为base64编码后的声纹内容； |

### 4、错误码

| 错误码  | 描述   |
| ---- | ---- |
| 0    | 成功   |
| 1    | 未知错误 |


