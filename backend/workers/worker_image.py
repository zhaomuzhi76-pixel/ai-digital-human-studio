# backend/workers/worker_image.py

from PIL import Image
import requests
import sys
import os
import gc
import traceback
import time
import threading
import uuid
import dotenv
import json
import redis
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

sys.path.append("/home/computer01/xiangmu02/ai_system")

# =====================================================
# ENV LOAD
# =====================================================
dotenv.load_dotenv()

# =====================================================
# REDIS CLIENT
# =====================================================
try:
    from backend.core.infra.redis_client import pop_task, save_result, save_failed
    REDIS_ENABLED = True
except ImportError:
    REDIS_ENABLED = False

# 独立的 Redis 连接用于存储最新完成结果
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_DB = int(os.getenv("REDIS_DB", 0))
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

# =====================================================
# PLUGINS
# =====================================================
from backend.registry.plugin_registry import load_plugins, get_plugin
load_plugins()
print("✅ Plugins loaded")

# =====================================================
# GPU SCHEDULER
# =====================================================
from backend.core.runtime.gpu_scheduler import wait_gpu_free, acquire_gpu_lock, release_gpu_lock

# =====================================================
# EVENT BUS
# =====================================================
from backend.core.runtime.event_bus import publish_event

# =====================================================
# 统一的 URL 解析器（唯一配置来源）
# =====================================================
from backend.core.infra.url_resolver import get_local_static_url

# =====================================================
# IMAGE SAVER
# =====================================================
from backend.utils.image_saver import save_remote_image as original_save_remote_image

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
STATIC_ROOT = os.path.abspath(os.path.join(BASE_DIR, "storage", "images"))
os.makedirs(STATIC_ROOT, exist_ok=True)


def to_ai_public_url(filename_or_path: str) -> str:
    """
    将文件名或本地路径转换为内网 URL
    """
    return get_local_static_url(filename_or_path)


def to_local_static_url(filename_or_path: str) -> str:
    """生成本地静态 URL（供前端展示使用）"""
    return get_local_static_url(filename_or_path)


def save_remote_image(url: str) -> dict:
    """
    下载远程图片并保存，返回两种 URL
    """
    try:
        local_path = original_save_remote_image(url)
        filename = os.path.basename(local_path)
        new_path = os.path.join(STATIC_ROOT, filename)

        if not os.path.exists(new_path):
            import shutil
            if url.startswith("http"):
                r = requests.get(url, timeout=10)
                r.raise_for_status()
                with open(new_path, "wb") as f:
                    f.write(r.content)
            else:
                shutil.copy(local_path, new_path)

        return {
            "local_path": new_path,
            "static_url": to_local_static_url(filename)
        }

    except Exception as e:
        print("⚠️ save_remote_image fallback failed:", e)
        return {
            "local_path": local_path if 'local_path' in dir() else url,
            "static_url": url
        }


SERVICE_NAME = "worker-image"
QUEUE_NAME = "image_queue"
SERVICE_TYPE = "image"

print(f"\n🖼️ {SERVICE_NAME} starting, queue={QUEUE_NAME}")


def clear_gpu():
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            print("🖼️ GPU cache cleared")
    except:
        pass
    gc.collect()


def extract_image_url(raw):
    if not raw:
        return None
    if isinstance(raw, str):
        return raw
    if isinstance(raw, dict):
        for key in ["url", "image"]:
            if raw.get(key):
                return raw[key]
        if isinstance(raw.get("result"), dict):
            return extract_image_url(raw["result"])
        if isinstance(raw.get("data"), dict):
            return extract_image_url(raw["data"])
    return None


def generate_preview_from_url(url, task_id):
    try:
        if url.startswith("http"):
            tmp_path = f"/tmp/{task_id}.png"
            r = requests.get(url, timeout=10)
            r.raise_for_status()
            with open(tmp_path, "wb") as f:
                f.write(r.content)
        else:
            filename = os.path.basename(url)
            tmp_path = os.path.join(STATIC_ROOT, filename)

        img = Image.open(tmp_path).convert("RGB")
        img.thumbnail((300, 300))

        save_path = os.path.join(STATIC_ROOT, f"{task_id}_preview.jpg")
        img.save(save_path, "JPEG", quality=60)

        return {
            "static_url": to_local_static_url(f"{task_id}_preview.jpg")
        }

    except Exception as e:
        print("⚠️ preview生成失败:", e)
        return None


last_task_time = time.time()


def watchdog():
    global last_task_time
    while True:
        time.sleep(10)
        idle = time.time() - last_task_time
        if idle > 120:
            print("⚠️ worker idle")
        if idle > 300:
            print("❌ worker frozen")


threading.Thread(target=watchdog, daemon=True).start()


def emit(client_id, event_type, data=None, task_id=None):
    if client_id:
        publish_event(client_id, {
            "type": event_type,
            "task_id": task_id,
            "data": data or {}
        })


def run_with_timeout(func, args=(), timeout=300):
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(func, *args)
        try:
            return future.result(timeout=timeout)
        except FuturesTimeoutError:
            raise TimeoutError("timeout")
        except Exception as e:
            raise e


def normalize_result_urls(obj):
    """递归转换结果为内网 URL"""
    if isinstance(obj, dict):
        return {k: normalize_result_urls(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [normalize_result_urls(v) for v in obj]
    elif isinstance(obj, str):
        if obj.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")):
            return get_local_static_url(obj)
        return obj
    else:
        return obj


def run_task(task):
    global last_task_time
    last_task_time = time.time()

    task_id = task.get("task_id") or str(uuid.uuid4())
    task_type = task.get("type")
    payload = task.get("payload") or {}
    client_id = task.get("client_id")

    gpu_locked = False

    try:
        print(f"\n📦 Task: {task_id}")
        emit(client_id, "task_received", {}, task_id)

        wait_gpu_free()
        if not acquire_gpu_lock():
            save_failed(task_id, {"error": "gpu busy"})
            return
        gpu_locked = True

        # 处理 image_merge 类型，使用 image 插件
        if task_type == "image_merge":
            plugin_cls = get_plugin("image")
        else:
            plugin_cls = get_plugin(task_type)

        if not plugin_cls:
            save_failed(task_id, {"error": "plugin not found"})
            return

        plugin = plugin_cls()

        raw = run_with_timeout(plugin.run, (payload,), timeout=300)

        image_url = extract_image_url(raw)
        if not image_url:
            raise RuntimeError(f"no image url: {raw}")

        # 保存图片，获取内网 URL
        save_result_urls = save_remote_image(image_url)

        # 生成预览图
        preview = generate_preview_from_url(save_result_urls["static_url"], task_id)

        result = {
            "type": "image",
            "url": save_result_urls["static_url"],
            "preview": preview["static_url"] if preview else None,
            "raw": raw
        }

        result = normalize_result_urls(result)

        if REDIS_ENABLED:
            save_result(task_id, {"status": "ok", "result": result})

        # ===== 新增：保存最新完成结果到 Redis 固定键 =====
        latest_result = {
            "success": True,
            "task_id": task_id,
            "type": task_type,
            "result_url": result["url"],
            "preview_url": result.get("preview"),
            "timestamp": time.time()
        }
        r.setex("image:latest_completed", 86400, json.dumps(latest_result))
        print("📌 已保存最新图片结果到 Redis", flush=True)

        emit(client_id, "done", result, task_id)
        print("🖼️ DONE:", task_id)

    except Exception as e:
        if REDIS_ENABLED:
            save_failed(task_id, {"error": str(e)})
        print("❌ ERROR:", e)
        traceback.print_exc()

    finally:
        if gpu_locked:
            release_gpu_lock()
        clear_gpu()


def worker_loop():
    print("🖼️ Worker loop started...")

    while True:
        try:
            if REDIS_ENABLED:
                task = pop_task(QUEUE_NAME)
                if task:
                    if isinstance(task, str):
                        task = json.loads(task)
                    run_task(task)
                else:
                    time.sleep(1)
            else:
                time.sleep(3)
        except Exception as e:
            print("loop error:", e)
            traceback.print_exc()
            time.sleep(5)


if __name__ == "__main__":
    print("🖼️ worker running...")
    threading.Thread(target=worker_loop, daemon=True).start()
    while True:
        time.sleep(1000)
