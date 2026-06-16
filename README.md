# 🚀 AI Studio · Digital Human & Multimedia Intelligence Platform

一站式 **AI 多媒体智能平台（Digital Human + Video + Voice + Image + RAG + Real-time Streaming）**

基于多模型、多服务、多 Agent 架构构建，支持：

* 🎥 AI 视频处理 / 视频翻译 / 视频生成
* 🧑‍💻 数字人实时驱动（SadTalker + WebRTC）
* 🗣️ 语音合成 / 语音克隆（GPT-SoVITS / XTTS / Voice-Pro）
* 🧠 多 Agent 编排（Backend Orchestrator）
* 📡 WebSocket 实时事件流
* 🧩 插件化 AI 服务注册体系
* 🖥️ 商业级 AI Studio 前端大屏（React）

---

# 🧠 UI 截图（当前系统）

当前 AI Studio 前端界面（真实运行截图）

<img width="1456" height="806" alt="image" src="https://github.com/user-attachments/assets/ee1c220e-4e02-48a0-a750-5e1c64fca0cd" />




# ✨ 核心功能模块

## 🎬 1. AI 视频翻译器（核心模块）

支持：

* 🎙️ 视频语音识别（ASR）
* 🌍 多语言字幕翻译
* 🧾 自动字幕生成
* 🔊 智能配音（TTS）
* 🎥 视频合成输出

特点：

* 支持 MP4 / AVI / MKV
* 支持 URL 输入 / 本地上传
* 支持 GPU 加速

---

## 🧑‍💻 2. AI 数字人系统

基于：

* SadTalker（驱动口型 + 表情）
* WebRTC 实时流
* Frame Streaming Pipeline

功能：

* 文本 → 语音 → 数字人口播
* 实时视频生成
* 动态表情驱动
* 流式推送

---

## 🗣️ 3. 语音系统（Voice Stack）

集成多 TTS 引擎：

* GPT-SoVITS
* XTTS
* Voice-Pro
* Edge TTS

能力：

* 语音克隆
* 情感语音
* 多语言支持
* 实时语音流

---

## 🧠 4. AI 图像与视频处理

模块：

* AI 修图
* 视频增强
* AI 视频生成
* 视频 AI 检测（红框识别）

支持：

* YOLO / CV detection pipeline
* worker_video_ai
* 实时推理 overlay

---

## 📡 5. 实时通信系统（核心）

### WebSocket Event Bus

路径：

```
backend/core/event_bus.py
backend/streaming/webrtc_hub.py
backend/gateway/ws_gateway.py
```

能力：

* 实时状态推送
* AI 任务进度流
* 视频帧流
* 告警推送（红色闪烁 UI）

---

## 🎯 6. AI Studio 前端（React）

路径：

```
frontend-react/
```

核心模块：

* App.jsx（主控制台）
* modules/

  * DigitalHumanStudio
  * VideoTranslate
  * ImageStudio
* event/

  * websocket client
* hooks/

  * useStream
  * useWebSocket

特性：

* 商业级 Dashboard UI
* 实时状态灯（GPU / Worker / Queue）
* 左侧模块导航
* 视频上传 + 预览 + 流式反馈

---

# 🏗️ 系统架构（完整）

```text
                    ┌──────────────────────┐
                    │     Frontend UI      │
                    │   (React AI Studio)  │
                    └─────────┬────────────┘
                              │ WebSocket
                              ▼
              ┌────────────────────────────────┐
              │        Gateway Layer           │
              │ ws_gateway / video_gateway    │
              └────────────┬───────────────────┘
                           │
          ┌────────────────┼───────────────────┐
          ▼                ▼                   ▼

   Video AI Service   Voice Service     Image Service
   (SadTalker)        (TTS/Clone)       (Qwen Image)

          │                │                   │
          ▼                ▼                   ▼

   Worker Pool       GPU Scheduler      AI Models

          └──────────────┬────────────────────┘
                         ▼
              Core Event Bus (Redis / Memory)
                         ▼
                  Orchestrator Engine
          (digital_human_engine.py)
```

---

# 🧩 后端核心模块

## 📦 backend/gateway

* video_gateway.py → 视频处理入口
* image_gateway.py → 图像处理
* ws_gateway.py → WebSocket
* voice_api_gateway.py → TTS API
* xtts_gateway.py → XTTS

---

## 🧠 backend/orchestrator

```
digital_human_engine.py
```

负责：

* 任务编排
* 多 Agent 调度
* 视频→语音→合成 pipeline

---

## ⚙️ backend/workers

* worker_video.py
* worker_video_ai.py
* worker_image.py
* worker_voice_clone.py
* worker_sadtalker.py

👉 全部异步 GPU worker

---

## 🧠 backend/llm

* llm_router.py
* GPT / Qwen / DeepSeek 调度

---

# 🎥 视频处理流程（核心）

```text
Upload Video / URL
        │
        ▼
ASR (Whisper / Faster-Whisper)
        │
        ▼
Translation (LLM)
        │
        ▼
TTS (SoVITS / XTTS)
        │
        ▼
SadTalker Lip Sync
        │
        ▼
Video Composer
        │
        ▼
Final Output Stream
```

---

# 📡 WebSocket 实时事件

支持事件：

* task_start
* progress_update
* frame_stream
* warning_alert
* gpu_status

前端表现：

* 🔴 红色闪烁告警
* 📊 进度条实时更新
* 🎥 视频流窗口更新
* 🟢 GPU 在线状态灯

---

# 🧪 测试模式（无摄像头）

支持三种模拟输入：

## 1️⃣ 图片模拟摄像头

* 上传图片
* 转换为视频帧流
* 模拟实时 detection

## 2️⃣ 视频模拟摄像头

* 上传 MP4
* 按帧播放 + WebSocket 推流

## 3️⃣ URL 模拟流

* 视频链接输入
* 后端拉流处理

---

# 🚀 快速启动

## 1️⃣ 后端

```bash
python backend/ENTRYPOINT.py
```

---

## 2️⃣ WebSocket Gateway

```bash
python backend/gateway/ws_gateway.py
```

---

## 3️⃣ 前端

```bash
cd frontend-react
npm install
npm run dev
```

---

## 4️⃣ AI Worker

```bash
python backend/workers/worker_video_ai.py
```

---

# 🐳 Docker（可选）

```bash
docker compose up -d
```

---

# 📊 系统能力总结

| 模块          | 状态 |
| ----------- | -- |
| 视频AI        | ✅  |
| 数字人         | ✅  |
| 语音克隆        | ✅  |
| 实时WebSocket | ✅  |
| 前端大屏        | ✅  |
| GPU Worker  | ✅  |

---

# 🧭 Roadmap

* [ ] AI Studio 任务编排 UI
* [ ] Redis Event Bus 升级
* [ ] 多 GPU 调度
* [ ] WebRTC 数字人实时互动
* [ ] 3D Avatar 引擎
* [ ] 多人会议数字人

---

# 👨‍💻 Author

GitHub: https://github.com/zhaomuzhi76-pixel

---

# ⭐ 如果这个项目有帮助，请点 Star
