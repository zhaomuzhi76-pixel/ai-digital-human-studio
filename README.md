# 🚀 AI Studio

## Enterprise AI Multimedia Platform

AI Studio 是一个基于大语言模型、多媒体 AI 引擎与数字人技术构建的综合智能平台。

项目整合了：

* 数字人生成
* 数字人口播
* AI 修图
* AI 视频生成
* AI 视频翻译
* 语音克隆
* TTS 语音合成
* WebRTC 实时流媒体
* 多模型路由
* Agent 编排系统

目标是构建一个统一的 AI 多媒体生产平台，实现从文本、图片、音频到视频的完整生成链路。

---

# 🧠 UI 截图（当前系统）

当前 AI Studio 前端界面（真实运行截图）

<img width="1456" height="806" alt="image" src="https://github.com/user-attachments/assets/ee1c220e-4e02-48a0-a750-5e1c64fca0cd" />


# ✨ 功能模块

## 🎭 AI数字人客服

支持：

* 文本驱动数字人
* 语音驱动数字人
* 实时口型同步
* 表情驱动
* 数字人口播视频生成

技术栈：

* SadTalker
* WebRTC
* Streaming Pipeline

---

## 🎨 AI修图

支持：

* 图片编辑
* 图片增强
* 智能重绘
* 局部修改
* AI图像生成

技术栈：

* Qwen Image
* 图像处理 Worker

---

## 🎬 AI数字人视频

支持：

* 图片 + 音频生成数字人视频
* 批量数字人视频生成
* 视频合成
* 音视频同步

技术栈：

* SadTalker
* FFmpeg

---

## ✨ AI视频生成

支持：

* 文本生成视频
* 图片生成视频
* AI视频合成
* 视频后处理

支持接入多种视频生成模型。

---

## 🌍 AI视频翻译

支持：

* 视频上传
* 视频链接解析
* 语音识别
* 字幕翻译
* 自动配音
* 多语言视频输出

支持：

* 中文字幕
* 英文字幕
* 日语字幕
* 韩语字幕

等多语言处理能力。

---

## 🎙️ AI语音系统

支持：

* 语音克隆
* TTS
* 多语言语音生成
* 实时语音流

集成：

* GPT-SoVITS
* XTTS
* Voice-Pro

---

# 🏗 系统架构

```text
                        AI Studio
                             │
                             ▼

                    Frontend React UI

                             │
                             ▼

                     Gateway Layer

      ┌──────────────┬──────────────┬──────────────┐

      ▼              ▼              ▼

 Image Gateway  Voice Gateway  Video Gateway

      │              │              │

      ▼              ▼              ▼

 Image Worker   Voice Worker   Video Worker

      │              │              │

      └──────────────┴──────────────┘

                     Event Bus

                          │

                          ▼

                Digital Human Engine

                          │

        ┌─────────────────┼─────────────────┐

        ▼                 ▼                 ▼

    SadTalker       GPT-SoVITS       XTTS

```

---

# 📂 项目结构

```text
frontend-react/
│
├── modules/
│   ├── DigitalHumanStudio
│   ├── ImageStudio
│   ├── VideoStudio
│   ├── VideoTranslate
│   └── VoiceStudio
│

backend/
│
├── gateway/
├── workers/
├── orchestrator/
├── services/
├── streaming/
├── llm/
├── registry/
└── storage/

SadTalker/
GPT-SoVITS/
voice-pro/
DiariZen/
```

---

# ⚙️ 核心组件

## Digital Human Engine

负责：

* 数字人生成
* 实时口播
* 视频合成

---

## Worker Cluster

包含：

* worker_image.py
* worker_video.py
* worker_video_ai.py
* worker_voice_clone.py
* worker_sadtalker.py

实现异步任务处理。

---

## Gateway Layer

统一 API 入口：

* image_gateway.py
* video_gateway.py
* digitalhuman_api.py
* voice_api_gateway.py

---

## Event Bus

负责：

* 实时消息推送
* WebSocket事件
* Worker状态同步

---

# 🚀 技术栈

## Frontend

* React
* Vite
* WebSocket

## Backend

* FastAPI
* Python

## AI Models

* Qwen
* GPT-SoVITS
* XTTS
* SadTalker

## Multimedia

* FFmpeg
* WebRTC

## Infrastructure

* PM2
* Nginx
* Cloudflare Tunnel
* Docker

---

# 🚀 快速启动

启动后端：

```bash
python backend/ENTRYPOINT.py
```

启动前端：

```bash
cd frontend-react

npm install

npm run dev
```

启动 Worker：

```bash
python backend/workers/worker_image.py

python backend/workers/worker_video.py

python backend/workers/worker_voice_clone.py
```

---

# 🛣 Roadmap

* [ ] 多Agent协作系统
* [ ] AI工作流编排
* [ ] MCP工具集成
* [ ] 数字人实时互动
* [ ] 多模型自动路由
* [ ] GPU调度中心
* [ ] SaaS多用户管理
* [ ] 企业知识库接入

---

# 👨‍💻 Author

GitHub:

https://github.com/zhaomuzhi76-pixel

---

# 📜 License

MIT License

如果这个项目对你有帮助，欢迎 Star ⭐

















