# backend/gateway/image_gateway.py

from fastapi import FastAPI, UploadFile, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import uvicorn
import os
import uuid
import redis
import json
from datetime import datetime
from pathlib import Path

# =========================
# 导入统一的 URL 解析器
# =========================
from backend.core.infra.url_resolver import (
    get_local_static_url,
    save_image_from_bytes
)

# =========================
# 本地存储目录
# =========================
BASE_DIR = Path(__file__).parent.parent
LOCAL_STORAGE = BASE_DIR / "storage" / "images"
LOCAL_STORAGE.mkdir(parents=True, exist_ok=True)

# =========================
# Redis 连接配置
# =========================
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_DB = int(os.getenv("REDIS_DB", 0))
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

# =========================
# FastAPI App
# =========================
app = FastAPI(title="AI Gateway v3 - Image Only")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================
# 挂载静态文件目录
# =========================
app.mount("/static/images", StaticFiles(directory=str(LOCAL_STORAGE)), name="static-images")


# =========================
# 保存图片到本地
# =========================
def save_image_locally(file_data: bytes, ext: str = "jpg") -> dict:
    """保存图片到本地，返回内网 URL"""
    date_str = datetime.now().strftime("%Y/%m/%d")
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}.{ext}"

    # 保存到本地
    local_path = save_image_from_bytes(file_data, filename)

    # 生成内网 URL
    static_url = get_local_static_url(local_path)

    return {
        "local_path": local_path,
        "url": static_url,
        "filename": filename
    }


# =========================
# 上传图片接口
# =========================
@app.post("/api/upload")
async def upload_image(file: UploadFile):
    ext = file.filename.split(".")[-1]
    file_data = await file.read()

    result = save_image_locally(file_data, ext=ext)

    return {
        "status": "success",
        "filename": result["filename"],
        "url": result["url"],
        "local_path": result["local_path"]
    }


# =========================
# 列出已有图片接口
# =========================
@app.get("/api/images")
def list_images():
    images = []

    if not LOCAL_STORAGE.exists():
        return {"status": "success", "images": images}

    for file_path in LOCAL_STORAGE.rglob("*"):
        if file_path.is_file() and file_path.suffix.lower() in [".png", ".jpg", ".jpeg", ".gif"]:
            images.append({
                "filename": file_path.name,
                "path": str(file_path.relative_to(LOCAL_STORAGE)),
                "url": get_local_static_url(str(file_path)),
                "local_path": str(file_path)
            })

    images.sort(key=lambda x: x.get("filename", ""), reverse=True)

    return {"status": "success", "images": images}


# =========================
# Task 路由
# =========================
def route_task(body: dict):
    task_type = body.get("type", "image")
    task_id = body.get("task_id") or str(uuid.uuid4())
    task = {
        "task_id": task_id,
        "type": task_type,
        "payload": body.get("payload", body),
        "client_id": body.get("client_id"),
    }

    # 支持 image, image_edit, image_enhance, image_merge
    if task_type in ["image", "image_edit", "image_enhance", "image_merge"]:
        return task, "image_queue"

    return None, None


# =========================
# 提交任务接口
# =========================
@app.post("/api/task")
async def submit_task_unified(request: Request):
    from backend.gateway.router import submit_task
    from backend.core.infra.redis_client import push_task

    body = await request.json()
    task, queue = route_task(body)

    if not task:
        return {"status": "error", "message": "task routing failed"}

    payload = task.get("payload", {})

    # 转换 payload 中的图片路径为内网 URL
    def convert_value(v):
        if isinstance(v, str) and v.lower().endswith((".png", ".jpg", ".jpeg", ".gif")):
            return get_local_static_url(v)
        elif isinstance(v, dict):
            return {k: convert_value(val) for k, val in v.items()}
        elif isinstance(v, list):
            return [convert_value(item) for item in v]
        return v

    task["payload"] = convert_value(payload)

    # 提交任务
    result = submit_task(task)

    # 推送 Redis 队列
    try:
        push_task(task, queue)
    except Exception as e:
        print("[Redis error]", e)

    return {"status": "ok", "task_id": task["task_id"], "queue": queue, "result": result}


# =========================
# 查询任务状态
# =========================
from backend.core.service.task_service import task_status
@app.get("/api/task/status/{task_id}")
def status(task_id: str):
    return task_status(task_id)


# =========================
# 获取最新完成的图片任务结果
# =========================
@app.get("/api/latest_completed")
async def get_latest_completed():
    data = r.get("image:latest_completed")
    if data:
        return json.loads(data)
    return {"success": False, "message": "No completed task found"}


# =========================
# 健康检查
# =========================
@app.get("/health")
def health():
    return {
        "status": "ok",
        "storage": str(LOCAL_STORAGE),
        "environment": "local"
    }


# =========================
# 运行 App
# =========================
def run():
    uvicorn.run("backend.gateway.image_gateway:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    run()
