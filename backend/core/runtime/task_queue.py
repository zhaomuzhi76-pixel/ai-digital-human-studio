import uuid
import time
import threading
import json

from backend.core.infra.redis_client import redis_conn


# =====================================
# QUEUE NAME
# =====================================
IMAGE_QUEUE = "image_queue"
VIDEO_QUEUE = "video_queue"
STREAM_QUEUE = "stream_queue"


# =====================================
# MEMORY STORE
# =====================================
TASK_RESULT = {}
LOCK = threading.Lock()


# =====================================
# TASK TYPE
# =====================================
class TaskType:
    IMAGE = "image"
    VIDEO = "video"
    REALTIME = "realtime"
    STREAM = "stream"
    WS = "websocket"
    LLM = "llm"
    VOICE = "voice"


# =====================================
# STATUS (统一标准)
# =====================================
class TaskStatus:
    QUEUED = "queued"
    RUNNING = "running"
    PROCESSING = "processing"
    FINISHED = "finished"
    FAILED = "failed"


# =====================================
# CREATE TASK
# =====================================
def create_task(data: dict):

    task_id = data.get("task_id") or str(uuid.uuid4())

    task_type = data.get("type", TaskType.IMAGE)

    now = time.time()

    with LOCK:

        TASK_RESULT[task_id] = {
            "task_id": task_id,
            "type": task_type,
            "status": TaskStatus.QUEUED,
            "progress": 0,

            "created_at": now,
            "updated_at": now,
            "started_at": None,
            "finished_at": None,

            "input": data,
            "result": None,
            "error": None
        }

    task_packet = {
        "task_id": task_id,
        "type": task_type,
        "payload": data
    }

    # =====================================
    # ROUTE QUEUE
    # =====================================
    if task_type in [TaskType.VIDEO]:
        q = VIDEO_QUEUE

    elif task_type in [TaskType.IMAGE]:
        q = IMAGE_QUEUE

    else:
        q = STREAM_QUEUE

    redis_conn.rpush(q, json.dumps(task_packet))

    print(f"[QUEUE PUSH] {q} -> {task_id}")

    return task_id


# =====================================
# UPDATE TASK
# =====================================
def update_task(task_id, status=None, progress=None, **kwargs):

    with LOCK:

        task = TASK_RESULT.get(task_id)
        if not task:
            return

        if status:
            task["status"] = status

            if status == TaskStatus.RUNNING:
                task["started_at"] = task["started_at"] or time.time()

            if status in [TaskStatus.FINISHED, TaskStatus.FAILED]:
                task["finished_at"] = time.time()

        if progress is not None:
            task["progress"] = progress

        task["updated_at"] = time.time()

        for k, v in kwargs.items():
            task[k] = v


# =====================================
# SET RESULT（🔥关键统一）
# =====================================
def set_result(task_id, result):

    with LOCK:

        task = TASK_RESULT.get(task_id)
        if not task:
            return

        task.update({
            "status": TaskStatus.FINISHED,
            "progress": 100,
            "result": result,
            "finished_at": time.time(),
            "updated_at": time.time()
        })


# =====================================
# SET ERROR
# =====================================
def set_error(task_id, msg):

    with LOCK:

        task = TASK_RESULT.get(task_id)
        if not task:
            return

        task.update({
            "status": TaskStatus.FAILED,
            "error": msg,
            "finished_at": time.time(),
            "updated_at": time.time()
        })


# =====================================
# GET RESULT
# =====================================
def get_result(task_id):

    with LOCK:

        return TASK_RESULT.get(task_id, {
            "task_id": task_id,
            "status": "not_found"
        })


# =====================================
# STREAM SUPPORT
# =====================================
def push_stream(task_id, chunk):

    with LOCK:

        task = TASK_RESULT.get(task_id)
        if not task:
            return

        task.setdefault("stream_buffer", []).append(chunk)
        task["updated_at"] = time.time()


# =====================================
# CLEAN
# =====================================
def clean_tasks(expire_sec=3600):

    now = time.time()

    with LOCK:

        for k in list(TASK_RESULT.keys()):

            task = TASK_RESULT.get(k)
            if not task:
                continue

            if now - task.get("created_at", now) > expire_sec:
                TASK_RESULT.pop(k, None)
