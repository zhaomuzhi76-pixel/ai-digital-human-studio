import sys
import os
sys.path.append("/home/computer01/xiangmu02/ai_system")

import time
import gc
import traceback
import threading
import signal
import json

from backend.core.infra.redis_client import pop_task, save_result, save_failed
from backend.registry.plugin_registry import load_plugins, get_plugin
from backend.core.runtime.gpu_scheduler import (
    wait_gpu_free,
    acquire_gpu_lock,
    release_gpu_lock
)

# 🔥 核心修改：替换 event_bus
from backend.core.runtime.redis_event_bus import redis_event_bus


# =====================================================
# 🎬 SERVICE INFO
# =====================================================
SERVICE_NAME = "worker-video-sync"
QUEUE_NAME = "video_queue"
SERVICE_TYPE = "video"

print("\n🎬 =================================")
print(f"🎬 {SERVICE_NAME} STARTING (MULTI-MODEL VIDEO ENGINE)")
print("🎬 =================================\n")

load_plugins()
print("✅ Plugins loaded")


# =====================================================
# 🧠 GPU STATE
# =====================================================
last_task_time = time.time()
GPU_BATCH_QUEUE = []


def watchdog():
    global last_task_time

    while True:
        time.sleep(15)

        idle = time.time() - last_task_time

        if idle > 180:
            print("⚠️ VIDEO idle warning")

        if idle > 600:
            print("❌ VIDEO worker freeze risk")


threading.Thread(target=watchdog, daemon=True).start()


# =====================================================
# 🧹 GPU CLEAN
# =====================================================
def clear_gpu():
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except:
        pass
    gc.collect()


# =====================================================
# 📡 EVENT (🔥 ONLY CHANGE HERE)
# =====================================================
def emit(client_id, event_type, task_id=None, data=None):

    if not client_id:
        return

    event = {
        "type": event_type,
        "task_id": task_id,
        "data": data or {},
        "ts": time.time()
    }

    # 🔥 Redis pub/sub 发布（替代 event_bus）
    redis_event_bus.publish(task_id or client_id, event)


# =====================================================
# ⏱ TIMEOUT
# =====================================================
class TimeoutError(Exception):
    pass


def timeout_handler(signum, frame):
    raise TimeoutError()


def run_with_timeout(func, args=(), timeout=600):
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(timeout)

    try:
        return func(*args)
    finally:
        signal.alarm(0)


# =====================================================
# 🎯 VIDEO MODEL ROUTER（保持不变）
# =====================================================
def resolve_video_provider(payload: dict):

    return payload.get("provider") or payload.get("video_provider") or "local_sadtalker"


def get_video_plugin(task_type: str, provider: str):

    if provider == "local_sadtalker":
        return get_plugin(task_type)

    if provider == "runway_api":
        return get_plugin("runway_video")

    if provider == "heygen":
        return get_plugin("heygen_video")

    return get_plugin(task_type)


# =====================================================
# 🚀 TASK RUNNER (UNCHANGED LOGIC)
# =====================================================
def run_task(task):

    global last_task_time
    last_task_time = time.time()

    task_id = task.get("task_id") or task.get("id")
    task_type = task.get("type") or task.get("task_type")
    payload = task.get("payload") or {}

    client_id = task.get("client_id")

    gpu_locked = False

    try:

        print(f"\n📦 VIDEO TASK:", task_id)

        emit(client_id, "task_received", task_id)

        emit(client_id, "gpu_wait", task_id)

        wait_gpu_free()

        if not acquire_gpu_lock():
            save_failed(task_id, {"error": "gpu busy"})
            return

        gpu_locked = True
        emit(client_id, "gpu_acquired", task_id)

        video_provider = resolve_video_provider(payload)

        plugin_cls = get_video_plugin(task_type, video_provider)

        if not plugin_cls:
            raise RuntimeError(f"video plugin not found: {task_type}")

        plugin = plugin_cls()

        emit(client_id, "progress", task_id, {
            "progress": 10,
            "video_provider": video_provider
        })

        speaker_id = payload.get("speaker_id")
        audio_path = payload.get("audio_path")
        text = payload.get("text")

        sync_meta = {
            "task_id": task_id,
            "speaker_id": speaker_id,
            "audio_path": audio_path,
            "text": text,
            "video_provider": video_provider,
            "start_ts": time.time()
        }

        if task_type == "sadtalker":

            payload = {
                **payload,
                "audio_path": audio_path,
                "speaker_id": speaker_id,
                "mode": payload.get("mode", "audio_sync_avatar"),
                "provider": video_provider,
                "sync_meta": sync_meta
            }

        try:
            raw = run_with_timeout(plugin.run, (payload,), timeout=600)
        except TimeoutError:
            raise RuntimeError("video timeout")

        sync_meta["end_ts"] = time.time()

        emit(client_id, "progress", task_id, {"progress": 80})

        save_result(task_id, {
            "status": "done",
            "result": raw,
            "sync_meta": sync_meta,
            "speaker_id": speaker_id,
            "video_provider": video_provider
        })

        emit(client_id, "done", task_id, {
            "result": raw,
            "sync_meta": sync_meta,
            "speaker_id": speaker_id,
            "video_provider": video_provider
        })

        print("🎬 DONE:", task_id)

    except Exception as e:

        err = {
            "message": str(e),
            "trace": traceback.format_exc()
        }

        save_failed(task_id, {
            "status": "error",
            "error": err
        })

        emit(client_id, "error", task_id, {
            "error": str(e)
        })

        print("❌ ERROR:", task_id)

    finally:

        clear_gpu()

        if gpu_locked:
            try:
                release_gpu_lock()
            except:
                pass

        emit(client_id, "gpu_released", task_id)

        print("♻️ GPU released")


# =====================================================
# LOOP
# =====================================================
def loop():

    print("👂 VIDEO SYNC WORKER LISTENING...")

    while True:

        task = pop_task(QUEUE_NAME)

        if not task:
            time.sleep(0.1)
            continue

        run_task(task)


# =====================================================
# ENTRY
# =====================================================
if __name__ == "__main__":
    loop()
