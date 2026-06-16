# backend/gateway/router.py

import uuid
import time
from typing import Dict, Any

from backend.core.runtime.task_queue import create_task
from backend.core.runtime.event_bus import publish_event
from backend.llm.llm_router import llm_generate
from backend.core.service.task_service import task_status
from backend.core.infra.redis_client import choose_queue


# =====================================================
# 🧠 AI Router v3 (Unified Orchestrator)
# =====================================================

class AIRouterV3:

    def __init__(self):
        print("\n🧠 ================================")
        print("🧠 AI Router v3 - CLEAN ARCH MODE")
        print("🧠 ================================\n")

    # =====================================================
    # 🚀 ENTRY POINT
    # =====================================================
    def run(self, request: Dict[str, Any], client_id: str = None) -> Dict[str, Any]:

        workflow_id = str(uuid.uuid4())

        task_type = request.get("type")
        payload = request.get("payload") or {}

        print(f"\n🚀 workflow: {workflow_id}")
        print("🧠 task_type:", task_type)

        self._emit(client_id, {
            "type": "router_start",
            "workflow_id": workflow_id,
            "task_type": task_type
        })

        # =====================================================
        # 1️⃣ LLM (sync path)
        # =====================================================
        if task_type in ["llm", "chat"]:

            result = llm_generate(payload.get("text", ""))

            self._emit(client_id, {
                "type": "llm_done",
                "workflow_id": workflow_id,
                "data": result
            })

            return {
                "workflow_id": workflow_id,
                "mode": "llm",
                "result": result
            }

        # =====================================================
        # 2️⃣ async task (image/video/voice/ai_video)
        # =====================================================
        return self._dispatch_task(workflow_id, task_type, payload, client_id)

    # =====================================================
    # 🧠 TASK DISPATCHER
    # =====================================================
    def _dispatch_task(self, workflow_id, task_type, payload, client_id):

        service = self._map_service(task_type)
        queue = choose_queue(task_type)

        task = {
            "id": workflow_id,
            "type": task_type,
            "service": service,
            "queue": queue,
            "payload": payload,
            "ts": time.time()
        }

        create_task(task)

        self._emit(client_id, {
            "type": "task_created",
            "workflow_id": workflow_id,
            "service": service,
            "queue": queue,
            "task": task
        })

        return {
            "workflow_id": workflow_id,
            "mode": "async_task",
            "task": task
        }

    # =====================================================
    # 🧠 SERVICE MAPPING（新增 ai_video）
    # =====================================================
    def _map_service(self, task_type: str) -> str:

        # 图片相关：包括单图修图和多图融合
        if task_type in ["image", "image_edit", "image_generate", "image_enhance", "image_merge"]:
            return "image"

        # 传统数字人视频（SadTalker）
        if task_type in ["video", "sadtalker", "digital_human", "avatar", "dh"]:
            return "video"

        # 🆕 AI创意视频生成（阿里云万相）
        if task_type in ["ai_video", "text_to_video", "image_to_video"]:
            return "ai_video"

        if task_type in ["voice", "voice_clone", "tts"]:
            return "voice"

        return "llm"

    # =====================================================
    # 📡 EVENT BUS
    # =====================================================
    def _emit(self, client_id: str, event: Dict[str, Any]):

        if client_id:
            publish_event(client_id, event)


# =====================================================
# 🔥 COMPAT LAYER（不破坏旧API）
# =====================================================

_router_instance = AIRouterV3()


def submit_task(request: dict, client_id: str = None):
    return _router_instance.run(request, client_id)


# =====================================================
# ✅ task_status wrapper
# =====================================================
def task_status_wrapper(task_id: str):
    return task_status(task_id)
