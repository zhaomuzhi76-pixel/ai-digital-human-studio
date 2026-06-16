#!/usr/bin/env python
# backend/gateway/video_ai_gateway.py
"""
AI视频生成Gateway - 独立服务
端口: 8005
功能: 文本生成视频、图片生成视频（使用本地 Wan2.2 模型）
"""

import os
import sys
import json
import uuid
import time
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import redis
import uvicorn

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# ============================================================
# 配置
# ============================================================

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_DB = int(os.getenv("REDIS_DB", 0))

QUEUE_NAME = "video_ai:queue"
TASK_PREFIX = "video_ai:task:"

# 存储路径
STORAGE_DIR = "/home/computer01/xiangmu02/ai_system/backend/storage/ai_video"
os.makedirs(STORAGE_DIR, exist_ok=True)

r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

# ============================================================
# Pydantic模型
# ============================================================

class TextToVideoRequest(BaseModel):
    prompt: str
    # 本地 Wan2.2 模型不支持 duration/resolution/ratio 参数，由模型自动处理
    # 保留这些参数是为了兼容前端，实际不使用

class ImageToVideoRequest(BaseModel):
    prompt: str
    image_url: str

class TaskResponse(BaseModel):
    success: bool
    task_id: str
    status: str
    message: str

class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    video_url: Optional[str] = None
    error: Optional[str] = None

# ============================================================
# FastAPI应用
# ============================================================

app = FastAPI(title="AI Video Generation Gateway", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件服务（视频播放）
app.mount("/static/ai_video", StaticFiles(directory=STORAGE_DIR), name="static_ai_video")

# ============================================================
# API接口
# ============================================================

@app.get("/")
async def root():
    return {
        "service": "AI Video Generation Gateway",
        "version": "2.0.0",
        "port": 8005,
        "backend": "Wan2.2 (Local)",
        "endpoints": {
            "text_to_video": "POST /api/video/text",
            "image_to_video": "POST /api/video/image",
            "task_status": "GET /api/video/task/{task_id}",
            "health": "GET /health"
        }
    }

@app.get("/health")
async def health():
    return {"status": "ok", "service": "video_ai_gateway", "port": 8005, "backend": "Wan2.2"}

@app.post("/api/video/text", response_model=TaskResponse)
async def text_to_video(request: TextToVideoRequest):
    """提交文本生成视频任务（使用本地 Wan2.2 模型）"""
    task_id = str(uuid.uuid4())

    task = {
        "task_id": task_id,
        "mode": "text",
        "prompt": request.prompt,
        "created_at": time.time()
    }

    # 保存初始状态
    r.set(f"{TASK_PREFIX}{task_id}", json.dumps({
        "task_id": task_id, "status": "queued", "created_at": time.time()
    }))

    # 入队
    r.lpush(QUEUE_NAME, json.dumps(task))

    return TaskResponse(
        success=True,
        task_id=task_id,
        status="queued",
        message="视频生成任务已提交，请轮询查询状态（生成约需1-3分钟）"
    )

@app.post("/api/video/image", response_model=TaskResponse)
async def image_to_video(request: ImageToVideoRequest):
    """提交图片生成视频任务（使用本地 Wan2.2 模型）"""
    task_id = str(uuid.uuid4())

    task = {
        "task_id": task_id,
        "mode": "image",
        "prompt": request.prompt,
        "image_url": request.image_url,
        "created_at": time.time()
    }

    r.set(f"{TASK_PREFIX}{task_id}", json.dumps({
        "task_id": task_id, "status": "queued", "created_at": time.time()
    }))

    r.lpush(QUEUE_NAME, json.dumps(task))

    return TaskResponse(
        success=True,
        task_id=task_id,
        status="queued",
        message="图片生成视频任务已提交，请轮询查询状态（生成约需1-3分钟）"
    )

@app.get("/api/video/task/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str):
    """查询视频生成任务状态"""
    data = r.get(f"{TASK_PREFIX}{task_id}")
    if not data:
        raise HTTPException(status_code=404, detail="任务不存在")

    task = json.loads(data)
    return TaskStatusResponse(
        task_id=task.get("task_id", task_id),
        status=task.get("status", "unknown"),
        video_url=task.get("video_url"),
        error=task.get("error")
    )

# ============================================================
# 长视频合成接口（使用本地 Wan2.2）
# ============================================================

class LongVideoRequest(BaseModel):
    script: str
    output_name: str = "composed_video"

@app.post("/api/video/long")
async def create_long_video_api(request: LongVideoRequest):
    """生成长视频（自动分段+拼接，使用本地模型）"""
    task_id = str(uuid.uuid4())

    # 保存初始状态
    r.set(f"{TASK_PREFIX}{task_id}", json.dumps({
        "task_id": task_id, "status": "queued", "created_at": time.time()
    }))

    # 创建分段任务
    segments = _parse_script_to_segments(request.script)
    
    # 为每个片段创建子任务
    sub_tasks = []
    for i, seg in enumerate(segments):
        sub_task_id = str(uuid.uuid4())
        sub_task = {
            "task_id": sub_task_id,
            "mode": "text",
            "prompt": seg,
            "parent_task_id": task_id,
            "segment_index": i,
            "created_at": time.time()
        }
        r.lpush(QUEUE_NAME, json.dumps(sub_task))
        sub_tasks.append(sub_task_id)
    
    # 保存父任务信息
    r.set(f"{TASK_PREFIX}{task_id}", json.dumps({
        "task_id": task_id,
        "status": "processing",
        "sub_tasks": sub_tasks,
        "created_at": time.time()
    }))

    return {
        "success": True,
        "task_id": task_id,
        "message": f"长视频任务已提交，共 {len(segments)} 个片段，请轮询查询状态"
    }


def _parse_script_to_segments(script: str) -> list:
    """解析脚本为多个片段"""
    import re
    segments = []
    
    # 匹配时间戳格式 [0-5秒] xxx
    pattern = r'\[(\d+)-(\d+)秒\]\s*([^[]+)'
    matches = re.findall(pattern, script)
    
    if matches:
        for start, end, prompt in matches:
            segments.append(prompt.strip())
    else:
        # 按句号分割
        for sent in script.split('。'):
            if sent.strip():
                segments.append(sent.strip())
    
    return segments if segments else [script]


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8005)
