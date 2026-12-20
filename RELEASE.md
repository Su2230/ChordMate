# 部署和上线检查

本包是单进程、小规模试用版本。不要把本机调试端口直接暴露给公网。

## 接口

- GET /health 检查进程；不代表模型加载成功。POST /api/jobs?seconds=30&mode=rich&lyrics=true 表单字段 file，返回 id。seconds 可为 30 或 600，mode 可为 simple、rich 或 template。音频上限 350 MiB，整曲不超过 10 分钟。
- GET /api/jobs/{id} 轮询，status 为阶段名称、done 或 error。完成后 result 含 key、rows、words、lines、duration、warning。POST /api/jobs/{id}/align 传 JSON {"text":"第一行\n第二行"}，返回修订后的 lines。DELETE 同一任务地址删除暂存结果，不中断已开始的计算。用户修改保存在客户端。
- 同时最多四个已接收任务，串行分析。随机任务 ID 相当于访问凭证；完成约 30 分钟后清理，服务重启丢失。不要记录含 ID 的路径。临时文件解码后删除，异常退出时另需清扫磁盘。多实例前须迁移到共享队列和持久任务库。

## 后端

    docker build -t chordmate .
    docker run --rm -p 127.0.0.1:8766:8766 -v cm-cache:/app/cache chordmate

生产前先在预发布环境用授权样本预热模型。用带证书的 HTTPS 域名反向代理到本机 8766，限制上传 351 MiB 及超时，禁用请求体、任务地址日志与代理缓存，配置按用户和 IP 限流。当前服务未接入账号鉴权；公开前在网关和客户端接入登录、用户任务归属校验、滥用防护。保护媒体解码进程，限制 CPU、内存、磁盘和网络权限，配置依赖锁定、补丁更新、异常退出清理。不要把 AppSecret 写入前端或仓库。

## 微信端

先试不需要服务器的「查看离线示例谱」，它使用内置合成谱面，不含播放与在线分析。真实识别用 start.cmd 启动电脑后端，再在同机模拟器上传。

1. 用微信开发者工具导入 mini 目录（不是整个项目），使用自己的 AppID 替换 touristappid。本地模拟器连接 127.0.0.1 仅供调试，需要按工具设置放行本地请求；真机的 127.0.0.1 指向手机。
2. 将 mini/config.js 改为自己的 https://域名/api/jobs，在后台配置 request 和 uploadFile 合法域名。恢复域名校验。小程序从微信聊天记录选择音视频文件；优先拿小 MP3 联调。实测 iOS、Android 的文件选择、音频格式、播放定位、退后台、弱网、长任务、清除与复制。平台上传限制可能低于服务限制。
3. 对照账号的最新要求，完成服务类目、主体与备案核验、隐私保护指引、所需授权与审核。告知处理目的、范围、保存期限、服务商、删除方式和联系方式。上传确认弹窗不能替代平台隐私流程。自测后上传体验版，确认无误再提审发布。
4. 当前未在微信开发者工具、真机或生产域名做验证。上线前还要完成真实样本准确率验收、负载测试、故障回滚和用户反馈路径。

## 开源边界

LICENSE 仅适用于本项目原创代码。依赖通过 requirements.txt 安装，ChordNet 权重和配置随包提供（见 models），Whisper 权重运行时获取。发布镜像或商业服务前核对所用版本的许可、署名及再分发条件，特别是 FFmpeg 的实际构建、imageio-ffmpeg、OpenCC 词典、faster-whisper 与模型。勿提交第三方录音、歌词、导出谱面、模型缓存、个人配置和密钥。

- https://github.com/SYSTRAN/faster-whisper
- https://huggingface.co/Systran/faster-whisper-small
- https://github.com/yichen0831/opencc-python
- https://ffmpeg.org/legal.html
- https://developers.weixin.qq.com/miniprogram/dev/framework/ability/network.html
