import redis
import json
import uuid
from typing import Optional

# =========================
# Redis Connection
# =========================
redis_conn = redis.Redis(
    host="localhost",
    port=6379,
    db=0,
    decode_responses=True
)

# =========================
# Queue Names
# =========================
FAST_QUEUE = "fast_queue"
GPU_QUEUE = "gpu_queue"
IMAGE_QUEUE = "image_queue"
VIDEO_QUEUE = "video_queue"
VOICE_QUEUE = "voice_queue"
LLM_QUEUE = "llm_queue"

RESULT_KEY_PREFIX = "task_result:"
STATUS_KEY_PREFIX = "task_status:"

# =========================
# Task ID
# =========================
def create_task_id():
    return str(uuid.uuid4())

# =========================
# 🚀 FINAL UNIFIED QUEUE MAP（核心）
# =========================
SERVICE_QUEUE_MAP = {
    # 🧠 LLM
    "llm": LLM_QUEUE,
    "chat": LLM_QUEUE,

    # 🎤 Voice
    "tts": VOICE_QUEUE,
    "voice": VOICE_QUEUE,
    "voice_clone": VOICE_QUEUE,

    # 🖼 Image
    "image": IMAGE_QUEUE,
    "image_edit": IMAGE_QUEUE,
    "image_generate": IMAGE_QUEUE,
    "image_enhance": IMAGE_QUEUE,
    "image_merge": IMAGE_QUEUE,  # 新增多图融合

    # 🎬 Video / Digital Human
    "video": VIDEO_QUEUE,
    "sadtalker": VIDEO_QUEUE,
    "avatar": VIDEO_QUEUE,
    "digital_human": VIDEO_QUEUE,

    # ⚡ fallback
    "default": FAST_QUEUE
}

# =========================
# choose queue（唯一入口）
# =========================
def choose_queue(task_type=None, service=None):
    key = service or task_type or "default"
    queue_name = SERVICE_QUEUE_MAP.get(key, FAST_QUEUE)
    print(f"[DEBUG] Choosing queue for task: {task_type or service}, using queue: {queue_name}")
    return queue_name

# =========================
# Push Task
# =========================
def push_task(task: dict, queue_name=None):
    if "task_id" not in task:
        task["task_id"] = create_task_id()

    service = task.get("service")
    task_type = task.get("type")

    if queue_name is None:
        queue_name = choose_queue(task_type, service)

    # Push task to Redis queue
    redis_conn.rpush(queue_name, json.dumps(task))

    # Log the push action for debugging
    print(f"[DEBUG] Task {task['task_id']} pushed to queue {queue_name}")

    # Set task status to 'queued'
    set_task_status(task["task_id"], "queued")

    return task["task_id"]

# =========================
# Blocking Pop
# =========================
def pop_task(queue_name, timeout=5) -> Optional[dict]:
    data = redis_conn.blpop(queue_name, timeout=timeout)

    if not data:
        return None

    task = json.loads(data[1])

    set_task_status(task["task_id"], "running")

    return task

# =========================
# Status
# =========================
def set_task_status(task_id, status):
    redis_conn.set(f"{STATUS_KEY_PREFIX}{task_id}", status)

    # Log status change for debugging
    print(f"[DEBUG] Task {task_id} status updated to {status}")

def get_task_status(task_id):
    status = redis_conn.get(f"{STATUS_KEY_PREFIX}{task_id}")
    print(f"[DEBUG] Retrieved status for task {task_id}: {status}")
    return status

# =========================
# Save Result
# =========================
def save_result(task_id, result: dict):
    redis_conn.set(
        f"{RESULT_KEY_PREFIX}{task_id}",
        json.dumps(result)
    )

    set_task_status(task_id, "finished")

    # Log result saving for debugging
    print(f"[DEBUG] Task {task_id} result saved and status set to 'finished'")

def save_failed(task_id, error_msg):
    redis_conn.set(
        f"{RESULT_KEY_PREFIX}{task_id}",
        json.dumps({"error": error_msg})
    )

    set_task_status(task_id, "failed")

    # Log failure for debugging
    print(f"[DEBUG] Task {task_id} failed, error message: {error_msg}")

# =========================
# Get Result
# =========================
def get_result(task_id):
    data = redis_conn.get(f"{RESULT_KEY_PREFIX}{task_id}")

    if not data:
        return None

    return json.loads(data)

# =========================
# Health
# =========================
def ping():
    try:
        return redis_conn.ping()
    except:
        return False

# =========================
# Queue Monitor
# =========================
def queue_size(queue_name):
    size = redis_conn.llen(queue_name)
    print(f"[DEBUG] Queue {queue_name} size: {size}")
    return size

# =========================
# Debug
# =========================
if __name__ == "__main__":

    print("Redis OK:", ping())

    # Test pushing a task to the queue
    test_task = {
        "task_id": create_task_id(),
        "type": "llm",
        "text": "Test task"
    }
    push_task(test_task)

    # Print task status and result
    task_id = test_task["task_id"]
    print(f"Task status for {task_id}: {get_task_status(task_id)}")
    print(f"Task result for {task_id}: {get_result(task_id)}")
