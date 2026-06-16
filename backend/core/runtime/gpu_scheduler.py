import time
import threading
import queue
import uuid

try:
    import torch
except:
    torch = None


# =====================================================
# ⚙️ GPU CONFIG (4060 optimized)
# =====================================================
MIN_FREE_MEMORY_GB = 1.5
GPU_TIMEOUT = 180          # 单任务最长执行时间（秒）
WATCHDOG_INTERVAL = 5


# =====================================================
# 🔒 GPU LOCK
# =====================================================
_gpu_lock = threading.Lock()


# =====================================================
# 📦 TASK QUEUE (v3核心)
# =====================================================
task_queue = queue.PriorityQueue()


# =====================================================
# 🧠 当前运行任务状态（用于watchdog）
# =====================================================
running_task = {
    "id": None,
    "start_time": None,
    "type": None
}


# =====================================================
# 📊 GPU 状态监控
# =====================================================
def gpu_status():

    if not torch or not torch.cuda.is_available():
        return {
            "locked": False,
            "free_gb": 0,
            "total_gb": 0
        }

    props = torch.cuda.get_device_properties(0)

    total = props.total_memory / 1e9
    reserved = torch.cuda.memory_reserved(0) / 1e9
    allocated = torch.cuda.memory_allocated(0) / 1e9

    used = max(reserved, allocated)

    return {
        "locked": _gpu_lock.locked(),
        "free_gb": round(total - used, 2),
        "total_gb": round(total, 2)
    }


# =====================================================
# 🧠 GPU 是否可用
# =====================================================
def gpu_available():

    if not torch:
        return True

    if not torch.cuda.is_available():
        return True

    return gpu_status()["free_gb"] > MIN_FREE_MEMORY_GB


# =====================================================
# ⏳ 等待 GPU 空闲
# =====================================================
def wait_gpu_free():

    while not gpu_available():
        print("[GPU v3] waiting free GPU...")
        time.sleep(0.5)


# =====================================================
# 🔒 GPU LOCK
# =====================================================
def acquire_gpu_lock():

    if _gpu_lock.locked():
        return False

    _gpu_lock.acquire()
    return True


def release_gpu_lock():

    if _gpu_lock.locked():
        _gpu_lock.release()


# =====================================================
# 📌 优先级映射（核心调度逻辑）
# 越小优先级越高
# =====================================================
PRIORITY_MAP = {
    "video": 1,
    "sadtalker": 1,
    "image": 2,
    "llm": 3
}


# =====================================================
# 🚀 enqueue_task（统一入口）
# =====================================================
def enqueue_task(fn, task_id=None, task_type="llm", payload=None):

    if task_id is None:
        task_id = str(uuid.uuid4())

    priority = PRIORITY_MAP.get(task_type, 5)

    task_queue.put((
        priority,
        time.time(),
        {
            "id": task_id,
            "fn": fn,
            "type": task_type,
            "payload": payload
        }
    ))

    return task_id


# =====================================================
# 📦 pop_task
# =====================================================
def pop_task():

    try:
        item = task_queue.get(timeout=1)
        return item[2]
    except:
        return None


# =====================================================
# 🧨 WATCHDOG（防卡死核心）
# =====================================================
def _watchdog():

    global running_task

    while True:

        time.sleep(WATCHDOG_INTERVAL)

        if running_task["id"] is None:
            continue

        elapsed = time.time() - running_task["start_time"]

        if elapsed > GPU_TIMEOUT:

            print(f"❌ [GPU-WATCHDOG] timeout -> force release GPU")

            try:
                release_gpu_lock()
            except:
                pass

            running_task["id"] = None
            running_task["start_time"] = None


threading.Thread(target=_watchdog, daemon=True).start()


# =====================================================
# 🚀 执行任务（worker调用）
# =====================================================
def execute_task(task):

    global running_task

    fn = task["fn"]
    task_id = task["id"]
    task_type = task.get("type", "llm")

    wait_gpu_free()

    if not acquire_gpu_lock():
        return False

    running_task = {
        "id": task_id,
        "start_time": time.time(),
        "type": task_type
    }

    print(f"🚀 GPU START -> {task_type} | {task_id}")

    try:
        fn()
        return True

    except Exception as e:
        print(f"❌ GPU TASK ERROR: {str(e)}")
        return False

    finally:

        try:
            release_gpu_lock()
        except:
            pass

        running_task = {
            "id": None,
            "start_time": None,
            "type": None
        }

        print(f"♻️ GPU RELEASED -> {task_id}")


# =====================================================
# 📡 debug
# =====================================================
if __name__ == "__main__":

    print(gpu_status())
    print("GPU v3 scheduler ready")
