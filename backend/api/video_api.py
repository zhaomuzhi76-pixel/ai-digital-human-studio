from fastapi import APIRouter, UploadFile, File
import uuid
import os
import redis
import json

router = APIRouter()

# =========================
# Redis 连接
# =========================
r = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

UPLOAD_DIR = "/tmp"


# =========================================================
# 🚀 提交任务（只入队，不做任何推理）
# =========================================================
@router.post("/generate")
async def generate_video(
    voice: UploadFile = File(...),
    image: UploadFile = File(...)
):

    task_id = uuid.uuid4().hex

    voice_path = f"{UPLOAD_DIR}/{task_id}_voice.wav"
    image_path = f"{UPLOAD_DIR}/{task_id}_face.jpg"

    # =========================
    # 保存文件
    # =========================
    with open(voice_path, "wb") as f:
        f.write(await voice.read())

    with open(image_path, "wb") as f:
        f.write(await image.read())

    # =========================
    # 创建任务对象
    # =========================
    task = {
        "task_id": task_id,
        "type": "video",
        "engine": "sadtalker",
        "voice_path": voice_path,
        "image_path": image_path,
        "status": "queued"
    }

    # =========================
    # 写入 Redis 状态
    # =========================
    r.set(
        f"sadtalker:task:{task_id}",
        json.dumps(task)
    )

    # =========================
    # 🚀 入队（核心改造点）
    # =========================
    r.lpush(
        "sadtalker:queue",
        json.dumps(task)
    )

    return {
        "success": True,
        "task_id": task_id,
        "status": "queued"
    }


# =========================================================
# 状态查询（从 Redis 读取）
# =========================================================
@router.get("/status/{task_id}")
def video_status(task_id: str):

    data = r.get(f"sadtalker:task:{task_id}")

    if not data:
        return {
            "success": False,
            "status": "not_found"
        }

    return json.loads(data)
