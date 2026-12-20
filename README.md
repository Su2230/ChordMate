# ChordMate Studio 4.1 | 本地音视频扒谱
将本地音视频转成可跟弹的吉他谱。支持 ChordNet + CREMA 复核、节拍与调性估计、歌词分句、移调、数字级数、指法图与人工校对。

**蓝色读谱版**：分析后收起导入区；点「更换歌曲 / 设置」可重新打开。开启「专注读谱」并勾选播放跟随即可滚动。同步歌词和手动歌词按原行显示，听写按片段、停顿、标点推断；过长的句子在窄屏自然折行。用「编辑分行与歌词」回车分句，再点重新排谱。自动推断可能有误，手动对齐需在服务任务有效期内完成。

微信开发者工具可导入 mini/，点「查看离线示例谱」测试移调和查指法，真实分析需另行启动后端。详见 [RELEASE.md](RELEASE.md)。

先读 [STUDIO.md](STUDIO.md)：升级说明、双模型和演示教程。新版不需要在 Jupyter 中执行。

Windows + Python 3.11，面向个人练琴、简历演示。网页是主版本。无需 GPU、API Key 或 Jupyter。

## 开始

1. ZIP 解压到 G 盘根目录，确认 G:\ChordMateStudio\start.cmd、models\chordnet.onnx 和 server.py 存在。不要从压缩包内直接运行，不覆盖 V2。建议预留 4 GB。双击 start.cmd，保留命令窗口。默认使用 G:\conda_envs\chordmate\python.exe 建项目专属 .venv；若不存在则需要能执行 py -3.11。首次安装要联网，脚本设较长超时，失败后改用清华 PyPI 镜像。缓存、模型、项目临时文件在本项目下。浏览器自身缓存和系统文件由 Windows 管理。
2. 等网页自动打开 http://127.0.0.1:8766 。如未自动弹出，等终端出现 Uvicorn running 后手动打开。第一次分析需初始化音频库。先用原始 WAV，选 ChordNet · 弹唱、前 30 秒、关闭听写，点击「生成弹唱谱」。如果结果正常再选整首。下次使用只要双击 start.cmd。关闭时回到终端按 Ctrl+C。
3. 时间线横向滚动。点击时间播放，点击和弦查看推荐按法或改原调和弦。点「播放 / 暂停」跟随。· 表示待核对，N 表示无明确和弦。修订和弦请按原始调输入。原调可纠正，弹唱调只改谱面，斜杠低音一起移动，音频音高不变。小调以自然小调为参照。下载 CSV、JSON 或打印 PDF；清除或刷新前请保存，暂不支持 JSON 回读。
4. 需要歌词时再选择歌词来源，首次使用会另下载约 460 MB 的 faster-whisper-small。模型站点不可达可手动将 https://huggingface.co/Systran/faster-whisper-small 的 config.json、tokenizer.json、model.bin、vocabulary.txt 放在 cache\small，并在 start.cmd 的 :launch 下面加入 set "CM_MODEL=%CD%\cache\small"。歌词按词级时间戳排谱，可粘贴相同片段的正确歌词重新排谱；锚点间采用插值，不是逐字强制对齐。没有可用听写时仅显示和弦。
5. 支持 WAV、MP3、FLAC、M4A、AAC、OGG、MP4、MOV、MKV、WEBM、AVI 常见编码。FFmpeg 读取音轨，浏览器只播声音，部分容器能分析但无法播放。上限 350 MiB，整曲最多 10 分钟。30 秒模式也会将完整文件提交给本地服务，最多解码前 40 秒取上下文。文件正常解码后删除；结果在内存约 30 分钟。使用有权处理的录音。
6. 如果 pip 中断，可再次双击启动脚本，利用已有下载缓存。若提示 DLL load failed，请将终端最后 20 行及出错包名发给维护者。若更改 requirements.txt，先删除 .venv\ready3 后再启动。V2 使用 8765，与新版端口不同。

## 模式选择与算法

- ChordNet · 弹唱：建议先用。把相关类别概率按根音聚合为大、小三和弦，并尝试识别转位。挂留与增减会被简化。适合跟弹。
- ChordNet · 扩展：保留 12 根音 × 14 类（大、小、减、增、小六、大六、小七、小大七、大七、属七、减七、半减七、挂二、挂四）。另有 X、N 两类，本应用合并为 N。不是 170 种常用和弦。
- 模板对照：保留 V2 的 216 个频谱模板，含 5、add9、9、maj9、m9。可用于对照或合成音，不建议单凭此模式确定复杂和弦。
- FFmpeg 单声道 → librosa 0.11 CQT（22.05 kHz，144 频带，2048 采样步长）→ 108 帧半重叠窗口 → ONNX Runtime CPU 推理 → 加权合并、概率平滑和 Viterbi 序列解码 → 低频持续峰值估计转位 → 根音加权的音级轮廓估计全曲调性。约 93 ms 是分析步长，不是规定的换和弦间隔。斜杠低音由本项目单独估计，不是模型直接输出。暂不分段识别转调。指法为标准调弦可选形状，特殊转位没有指法时会提示，未对每个按法进行人体工学验证。
- 开发样本：257.15 秒流行歌 WAV，估计 B 大调，弹唱模式共 92 个时间区间（含 N）。参考谱首轮 6 个和弦与输出顺序相符。它参与调试，且参考谱未逐秒标注。重编码 MP4 后短和弦有漏检。请勿据此给出准确率百分比。
- 面试展示：同一首歌先播原调，再转到 C，查看和弦根音和低音同时移调、级数保持。对比扩展与弹唱模式。说明简化带来的信息损失；展示难例和纠错。项目是预训练模型推理和音乐信号处理应用，没有自主 Agent，也没有重新训练模型。
- 后续量化：留出未参与调试的歌曲，手工标记一小段参考序列和边界，按正确和弦覆盖时长 / 总标注时长评估；分别报告简化、扩展及低音结果，区分人工修改前后。

## 代码与测试

neural.py 模型和时序解码；engine.py 原有模板及调性；score.py 歌词对齐；server.py API；web/ 网页；mini/lib/music.js 是两端共用的转调、级数与吉他图。mini/ 保留原生微信实验端，仅支持音频及部分功能，未真机验证。部署说明见 RELEASE.md。开源请提交解压出的项目目录，不提交个人预览或录音。不要公开本地服务端口。

开发环境安装 requirements.txt 及 httpx，运行 python -m unittest discover -s tests、node tests/music.js 和 node tests/shapes.js。非 Windows 可用 python -m uvicorn server:app --port 8766 --no-access-log。

## 许可和来源

本项目原创代码 MIT。随附 ChordMini 权重的 ONNX 导出及配置。上游许可见 models/LICENSE-ChordMini.txt；模型卡见 models/README.md。上游 ChordMini: https://github.com/ptnghia-j/ChordMini ，Phan 等人，Enhancing Automatic Chord Recognition via Pseudo-Labeling and Knowledge Distillation。导出来源 https://huggingface.co/musetric/chordmini-onnx ，版本 8ab85fc0f61439900cd07ac21257a43eac57075c，chordnet.onnx SHA256: 1faee8e1cf168300afe0f47517e76836ac200c3841b0fb430fad7dfea5ad6394。使用原生 librosa 提取输入，本地 Python CPU 代码不依赖 WebGPU。其他软件及可选模型依各自的许可证使用。
