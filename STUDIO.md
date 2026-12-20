# ChordMate Studio 4 · 本地网页版

已有 V3.1–3.3：关闭原服务，解压补丁，把里面的文件夹和文件一起复制到原来 start.cmd 同目录，选择替换同名文件。保留 .venv、cache、models 里其他文件。重新启动并 Ctrl+F5，右上角显示 STUDIO / 04。没有新 Python 依赖。完整包可解压到 G 盘根目录，双击 G:\ChordMateStudio\start.cmd。网页 http://127.0.0.1:8766 。

## 一分钟演示

选 demo/Seven.wav，保留 ChordNet 弹唱和精细复核，不开人声分离；歌词选导入本地 LRC，选 demo/Seven.lrc，生成。试音是合成器乐，没有人唱，文字和时间均为自编排版样例。检查 C G Am F Dm G C，最后一句有 3 个和弦，7.5 至 8 秒为短 G。弹唱调改 D，和弦变为 D A Bm G Em A D，数字级数不变。点时间试听，点和弦修改，选择 0.8× 或循环本段，最后导出 CSV。

## 用自己的歌

优先试整曲、原音、双模型复核。只发送歌名和歌手给可选的 LRCLIB；找不到同步歌词时可能下载 Whisper。普通 LRC 仅有行级时间。增强型 LRC 可写成 [00:01.00]<00:01.00>春<00:01.50>天；每行都需有词标记。自动听写使用 Whisper 词时间，中文可能一个词多个字。开启分离后，普通同步歌词按分离的人声音量估计句内位置，非精确逐字强制对齐；手调偏移会用普通时间插值重排。无歌词时按四个和弦一组排版，不代表节拍或小节。

复核模式将 ChordNet 的 14 类和弦按根音汇总，与 CREMA 的根音预测联合打分。调内音和相邻和弦只提供轻微加权。先保留原有分段，再查找段内持续出现的不同根音。满足时长、两模型支持度和边界要求时才补入；冲突则提示试听。节拍边界最多移动 105 毫秒。不承诺所有短和弦都能找回，BPM 可能是实际速度的半倍或两倍。专业录音以原音优先；人声压过乐器时再勾选人声分离对比。此选项首次从 Hugging Face 下载两个 ONNX 文件到项目 cache/stems；失败回退原音。该路径使用单声道的双通道复制和半采样率等频点 STFT，是轻量近似。与主旋律重叠的吉他也可能被削弱。低音转位由频谱估计，第二模型只复核根音。

## 评估与局限

运行 python benchmark.py，10 秒合成器乐的 7 段真值已知。按原调名称去掉斜杠低音后计算匹配时长占比，不含低音准确度。固定 3 组随机相位，同一个进行，不代表 3 首歌。开发环境测得基础 97.35%，精细 98.28%，主要差别来自边界；两者都检出七段。运行 python -m unittest discover -s tests，另执行 node tests/music.js 和 node tests/shapes.js。仅在开发环境实测，未在用户 Windows 终端直接执行。

两首用户授权分析的录音仅用于调试，不随仓库发布。原音双模型结果：B 大调约 92 BPM，92 段含 N，35 个边界微调；G 大调约 117 BPM，83 段含 N，48 个边界微调。两首均未自动补新段，第二首 14、18、22 秒的 Em7、G、Em7 由已有乐句模块检出。开启分离后分别为 91 和 82 段，不能依据段数判断准确率。无独立逐秒人工真值。勿用合成数字作为真实歌曲准确率。微信端保留旧版供实验；本次特性仅面向本地网页。

## 依赖来源

- models/crema_chords.onnx 来自 https://huggingface.co/thebluescreen/crema-chords-onnx 。原作者 Brian McFee、Juan Pablo Bello；原始许可和转换说明见 models/CREMA-LICENSE.txt、models/CREMA-NOTICE.md。转换者说明中对分发方式的描述针对其原始应用；这里随包提供该模型。
- 可选分离模型来源 https://huggingface.co/csukuangfj/sherpa-onnx-spleeter-2stems-fp16 ，原项目 https://github.com/deezer/spleeter 。不随源码包分发。studio.py 校验两个文件 SHA256。
- 其他依赖及运行方式见 README.md。请勿将自己的音频、歌词、下载缓存及个人导出文件发布到 GitHub。
