# backend/registry/service_registry.py

# =========================
# 🧠 Service Registry（微服务路由中心）
# =========================

SERVICE_MAP = {
    # image 系列
    "image_edit": "image",
    "image": "image",

    # llm 系列
    "llm": "llm",
    "chat": "llm",

    # video 系列
    "video": "video",
    "sadtalker": "video",
    "sadtalker_realtime": "video",
}


QUEUE_MAP = {
    "image": "image_queue",
    "llm": "llm_queue",
    "video": "video_queue",
}


# =========================
# service 解析
# =========================
def get_service(task_type: str) -> str:

    if not task_type:
        raise Exception("task_type is empty")

    service = SERVICE_MAP.get(task_type)

    if not service:
        # ⚠️ 不让 gateway 崩，直接 fallback
        print(f"[WARN] unknown task_type -> {task_type}, fallback=llm")
        return "llm"

    return service


# =========================
# queue 解析
# =========================
def get_queue(service: str) -> str:

    if not service:
        return "fast_queue"

    return QUEUE_MAP.get(service, "fast_queue")
