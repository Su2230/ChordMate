# 这里有谱 · ChordMate

[![自动化测试](https://github.com/Su2230/ChordMate/actions/workflows/check.yml/badge.svg)](https://github.com/Su2230/ChordMate/actions/workflows/check.yml) · [MIT](LICENSE) · Python 3.11 · CPU 推理

把一段音频或视频变成可以边听边改的吉他弹唱谱。和弦和数字级数标在歌词上方，点歌词回听原声，点和弦查看指法。如果一句里有一次很快的换弦，可以放慢、循环试听，再手动拆分。

**[在线试弹](https://su2230.github.io/ChordMate/)**　·　**[下载交互示例](https://github.com/Su2230/ChordMate/raw/refs/heads/main/demo/ChordMate-Blue.html)**　·　[本地运行](#本地运行)　·　[识别流程](#识别流程)　·　[部署说明](RELEASE.md)

![这里有谱：七段和弦的时间线、数字级数和分行歌词，弹唱调从 C 改为 D](docs/score.png)

点击「在线试弹」直接体验，或下载 HTML 后离线打开。示例内置 10 秒合成器乐、自编歌词和预先计算的和弦，可试听、转调和查看指法。分析自己的歌曲需要启动本地服务。

## 试弹最后一句

在时间线上点 **0:06.0** 附近，从第三句开始听。中间的 G 只持续约半秒，适合用 0.65 倍速反复练习。把弹唱调从 C 改为 D，对照和弦名称和级数：

| 谱面 | 第一句 | 第二句 | 第三句 |
| --- | --- | --- | --- |
| 原调 C | C → G | Am → F | Dm → G → C |
| 转到 D | D → A | Bm → G | Em → A → D |
| 数字级数 | 1 → 5 | 6 → 4 | 2 → 5 → 1 |

移调只改变谱面，原录音音高不变。遇到斜杠和弦时，根音和低音一起移动，例如 C 调的 G/B 转到 D 调后是 A/C♯。

## 本地运行

**Windows 快速启动**：安装 Python 3.11，并确认可以运行 `py -3.11`。将[源码包](https://github.com/Su2230/ChordMate/archive/refs/heads/main.zip)解压到 G 盘，双击项目里的 `start.cmd`。首次启动需联网安装依赖，保留终端窗口，浏览器打开 [本地工作室](http://127.0.0.1:8766)。脚本优先使用已有的 `G:\conda_envs\chordmate\python.exe`，在项目内创建独立环境。

**其他盘符或系统**：在项目根目录用 Python 3.11 虚拟环境运行：

```bash
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8766 --no-access-log
```

1. 选择 [Seven.wav](demo/Seven.wav)，保留「ChordNet · 弹唱」和「精细复核」。
2. 歌词选「导入本地 LRC」，选择 [Seven.lrc](demo/Seven.lrc)，点「生成弹唱谱」。示例没有人声，听写无法生成这段文字。
3. 点和弦校对，或在「编辑分行与歌词」里按回车分句。刷新前可导出 CSV、JSON 或打印为 PDF。暂不支持重新载入 JSON。

<details>
<summary>查看导入界面与可选设置</summary>

![导入歌曲：选择识别模式、分析长度和歌词来源](docs/import.png)

- 支持 WAV、MP3、FLAC、M4A、AAC、OGG、MP4、MOV、MKV、WEBM、AVI 等常见格式。单文件上限 350 MiB，分析前 30 秒或整曲（最多 10 分钟）。个别格式浏览器无法试听，但后端仍可能解码。
- 在本机启动时，文件交给本地服务解码。即使只分析前 30 秒，也会提交整个文件。正常解码后删除临时副本，任务结果在内存中保留约 30 分钟。
- 有同步歌词时优先导入 LRC。选择自动搜索会将歌名和歌手发给 LRCLIB，匹配失败后尝试本地听写。Whisper 小模型和可选的人声分离模型首次使用时需下载。详见[歌词说明](LYRICS.md)。

</details>

## 识别流程

```mermaid
flowchart TD
    A[音频或视频] --> B[FFmpeg 解码]
    B --> C[原音或分离后的伴奏]
    C --> D[ChordNet 和弦预测]
    C --> E[CREMA 根音复核 · 可选]
    D --> F[时序解码与换弦校对]
    E --> F
    F --> G[和弦时间线与调性]
    B --> H[Whisper 听写 · 可选]
    I[本地或在线同步歌词] --> J[按时间对齐与分句]
    H --> J
    G --> J
    J --> K[弹唱谱 · 转调 · 指法 · 导出]
```

| 模式 | 适合场景 | 取舍 |
| --- | --- | --- |
| ChordNet · 弹唱 | 先抓住主干和弦 | 以大小三和弦为主，尝试识别转位，省略部分色彩音 |
| ChordNet · 扩展 | 核对七和弦、增减和弦、挂留和弦 | 12 个根音 × 14 类和弦，相近类别可能混淆 |
| 模板对照 | 比较五度和弦、九和弦等候选 | 使用 216 个频谱模板，复杂混音下容易受泛音干扰 |

**为什么不会每隔半秒换一次和弦？** 系统用 librosa 提取恒 Q 频谱（CQT），由 ONNX Runtime 在 CPU 上执行预训练模型推理。相邻窗口的预测经加权合并，再用 Viterbi 算法寻找连贯的和弦序列。约 93 毫秒是特征采样间隔，和弦可以持续任意多个分析帧。精细复核还参考根音、调性和附近节拍。

**哪些地方要靠耳朵确认？** 快速经过和弦可能被合并，贝斯走向可能导致转位误判。普通 LRC 只提供行首时间，句内位置需要估算；听写也可能漏词。示例用于验证功能，不能代表真实歌曲的识别准确率。更多细节见[模型与示例说明](STUDIO.md)。

## 代码与测试

- [server.py](server.py)：FastAPI 服务、媒体解码和任务管理。
- [neural.py](neural.py) · [studio.py](studio.py) · [engine.py](engine.py)：模型推理、节拍复核与模板对照。
- [lyriclib.py](lyriclib.py) · [score.py](score.py)：歌词检索、时间对齐和分句。
- [web](web/) · [共享乐理模块](mini/lib/music.js)：网页播放器、级数计算和吉他指法。微信端为实验版本。

安装项目依赖后，使用 Python 和 Node.js 运行测试：

```bash
python -m pip install httpx
python -m unittest discover -s tests
node tests/music.js
node tests/shapes.js
```

## 许可和来源

项目采用 AI 辅助开发。原创代码使用 [MIT 许可](LICENSE)。CREMA 模型的来源及许可见[署名说明](models/CREMA-NOTICE.md)与[许可原文](models/CREMA-LICENSE.txt)。

本项目原创代码 MIT。随附 ChordMini 权重的 ONNX 导出及配置。上游许可见 models/LICENSE-ChordMini.txt；模型卡见 models/README.md。上游 ChordMini: https://github.com/ptnghia-j/ChordMini ，Phan 等人，Enhancing Automatic Chord Recognition via Pseudo-Labeling and Knowledge Distillation。导出来源 https://huggingface.co/musetric/chordmini-onnx ，版本 8ab85fc0f61439900cd07ac21257a43eac57075c，chordnet.onnx SHA256: 1faee8e1cf168300afe0f47517e76836ac200c3841b0fb430fad7dfea5ad6394。使用原生 librosa 提取输入，本地 Python CPU 代码不依赖 WebGPU。其他软件及可选模型依各自的许可证使用。
