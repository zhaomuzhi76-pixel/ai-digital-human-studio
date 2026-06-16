import os
import uuid
import json
import time
from fastapi import APIRouter, FastAPI, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import redis
import uvicorn

# =====================================================
# 🔧 Redis Config
# =====================================================
r = redis.Redis(host="localhost", port=6379, db=0, decode_responses=True)

# =====================================================
# 🎬 Router
# =====================================================
router = APIRouter()

# =====================================================
# 🌟 配置存储路径
# =====================================================
BASE_STORAGE = os.path.join(os.getcwd(), "backend/storage")
VIDEO_STORAGE = os.path.join(BASE_STORAGE, "video")
SADTALKER_STORAGE = os.path.join(BASE_STORAGE, "sadtalker")

os.makedirs(VIDEO_STORAGE, exist_ok=True)
os.makedirs(SADTALKER_STORAGE, exist_ok=True)

# =====================================================
# 🎯 上传视频任务
# =====================================================
@router.post("/api/task/video")
async def create_video_task(
    client_id: str = Form(...),
    workflow_id: str = Form(...),
    image_file: UploadFile = File(...),
    audio_file: UploadFile = File(...),
    mode: str = Form("audio_sync_avatar")
):
    task_id = str(uuid.uuid4())
    print(f"[VideoGateway] 收到任务: task_id={task_id}, client_id={client_id}, mode={mode}")

    # 保存文件
    out_dir = os.path.join(SADTALKER_STORAGE, task_id)
    os.makedirs(out_dir, exist_ok=True)

    # 保存音频
    audio_path = os.path.join(out_dir, audio_file.filename)
    with open(audio_path, "wb") as f:
        f.write(await audio_file.read())
    print(f"[VideoGateway] 音频已保存: {audio_path}")

    # 保存图片
    image_path = os.path.join(out_dir, image_file.filename)
    with open(image_path, "wb") as f:
        f.write(await image_file.read())
    print(f"[VideoGateway] 图片已保存: {image_path}")

    # 创建任务 payload
    task_payload = {
        "task_id": task_id,
        "client_id": client_id,
        "workflow_id": workflow_id,
        "type": "sadtalker",
        "status": "queued",
        "created_at": time.time(),
        "payload": {
            "audio_path": audio_path,
            "image_path": image_path,
            "mode": mode
        }
    }

    # 保存任务状态到 Redis
    task_key = f"sadtalker:task:{task_id}"
    r.set(task_key, json.dumps(task_payload))
    print(f"[VideoGateway] 任务状态已保存到 Redis: {task_key}")

    # 放入 Redis 队列
    QUEUE_KEY = "sadtalker:queue"
    r.lpush(QUEUE_KEY, json.dumps(task_payload))
    print(f"[VideoGateway] 任务已入队: {QUEUE_KEY}, 队列长度: {r.llen(QUEUE_KEY)}")

    return {
        "status": "queued",
        "task_id": task_id,
        "message": "Video task queued successfully"
    }

# =====================================================
# 🎯 查询任务状态
# =====================================================
@router.get("/api/task/video/status/{task_id}")
def get_video_status(task_id: str):
    task_key = f"sadtalker:task:{task_id}"
    task_data = r.get(task_key)
    
    if task_data:
        task_info = json.loads(task_data)
        # 如果任务完成且有视频文件，生成静态访问 URL
        if task_info.get('status') == 'completed' and task_info.get('video_path'):
            video_filename = os.path.basename(task_info['video_path'])
            task_info['video_url'] = f"/static/videos/{video_filename}"
        return task_info
    else:
        return {
            "status": "not_found",
            "task_id": task_id,
            "message": "Task not found"
        }

# =====================================================
# 🚀 创建 FastAPI 应用
# =====================================================
app = FastAPI(title="Video Gateway")

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载静态文件目录
app.mount("/static/videos", StaticFiles(directory=VIDEO_STORAGE), name="static_videos")

# 注册路由
app.include_router(router)

# =====================================================
# 🚀 健康检查
# =====================================================
@app.get("/health")
def health_check():
    return {"status": "ok", "service": "video_gateway", "port": 8002}

@app.get("/")
def root():
    return {"service": "Video Gateway", "version": "1.0"}
