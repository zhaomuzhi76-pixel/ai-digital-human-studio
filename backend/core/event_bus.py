import time
import json
import threading
from collections import defaultdict, deque


# =====================================================
# 🚀 Event Bus（生产级：轻量 + 可扩展 + 实时流）
# =====================================================

class EventBus:

    def __init__(self, buffer_size=5000):

        # event_type -> callbacks
        self.subscribers = defaultdict(list)

        # event history buffer (for WS reconnect / UI restore)
        self.buffer = deque(maxlen=buffer_size)

        # thread safety
        self.lock = threading.RLock()

        print("[EventBus] initialized (production mode)")

    # =====================================================
    # 📡 发布事件（核心入口）
    # =====================================================
    def publish(self, event_type: str, data: dict, source: str = None):

        event = {
            "type": event_type,
            "data": data,
            "source": source,
            "ts": time.time()
        }

        # 1️⃣ 写入 buffer（UI恢复用）
        with self.lock:
            self.buffer.append(event)

        # 2️⃣ 推送订阅者（实时流）
        callbacks = self.subscribers.get(event_type, [])

        if not callbacks:
            return

        for cb in callbacks:
            try:
                cb(event)
            except Exception as e:
                print(f"[EventBus] callback error: {e}")

    # =====================================================
    # 👂 订阅事件
    # =====================================================
    def subscribe(self, event_type: str, callback):

        with self.lock:
            self.subscribers[event_type].append(callback)

        print(f"[EventBus] subscribed -> {event_type}")

    # =====================================================
    # ❌ 取消订阅
    # =====================================================
    def unsubscribe(self, event_type: str, callback):

        with self.lock:
            if callback in self.subscribers[event_type]:
                self.subscribers[event_type].remove(callback)

        print(f"[EventBus] unsubscribed -> {event_type}")

    # =====================================================
    # 📦 获取历史事件（UI断线恢复）
    # =====================================================
    def get_history(self, limit: int = 100):

        with self.lock:
            return list(self.buffer)[-limit:]

    # =====================================================
    # 🔥 批量广播（worker进度流用）
    # =====================================================
    def publish_progress(self, task_id: str, progress: int, meta=None):

        self.publish("progress", {
            "task_id": task_id,
            "progress": progress,
            "meta": meta or {}
        })

    # =====================================================
    # 🧠 token流（LLM专用）
    # =====================================================
    def publish_token(self, task_id: str, token: str):

        self.publish("llm_token", {
            "task_id": task_id,
            "token": token
        })

    # =====================================================
    # 🎬 video frame流（未来 Runway 核心）
    # =====================================================
    def publish_frame(self, task_id: str, frame_url: str, idx: int):

        self.publish("video_frame", {
            "task_id": task_id,
            "frame": frame_url,
            "index": idx
        })


# =====================================================
# 🌍 Singleton（全系统唯一事件总线）
# =====================================================
_bus = None


def get_event_bus():

    global _bus

    if _bus is None:
        _bus = EventBus()

    return _bus


# =====================================================
# 🚀 便捷全局API（worker直接用）
# =====================================================

def emit(event_type: str, data: dict, source=None):
    get_event_bus().publish(event_type, data, source)


def emit_progress(task_id: str, progress: int):
    get_event_bus().publish_progress(task_id, progress)


def emit_token(task_id: str, token: str):
    get_event_bus().publish_token(task_id, token)


def emit_frame(task_id: str, frame_url: str, idx: int):
    get_event_bus().publish_frame(task_id, frame_url, idx)
