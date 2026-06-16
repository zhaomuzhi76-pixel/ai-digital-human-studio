# backend/core/service/task_service.py

from typing import Optional, Dict, Any, Union
from backend.core.infra.redis_client import get_task_status, get_result

# =====================================================
# 导入统一的 URL 解析器
# =====================================================
from backend.core.infra.url_resolver import get_local_static_url


# =====================================================
# 向后兼容：定义 to_ai_public_url 别名
# =====================================================
def to_ai_public_url(path: str) -> str:
    """向后兼容函数"""
    return get_local_static_url(path)


# =====================================================
# 🧠 Task Service Layer
# =====================================================

def task_status(task_id: str) -> Dict[str, Any]:
    status = get_task_status(task_id)
    result = get_result(task_id)

    if status is None:
        return {"task_id": task_id, "status": "not_found", "result": None}

    if status in ["queued", "running"]:
        return {"task_id": task_id, "status": "running", "result": None}

    if status == "processing":
        return {"task_id": task_id, "status": "running", "result": None}

    if status == "finished":
        if isinstance(result, dict):
            result = _normalize_result_urls(result)
        elif isinstance(result, list):
            result = [_normalize_result_urls(r) if isinstance(r, dict) else r for r in result]
        return {"task_id": task_id, "status": "finished", "result": result}

    if status == "failed":
        return {"task_id": task_id, "status": "failed", "result": result}

    return {"task_id": task_id, "status": "running", "result": result}


def task_result(task_id: str) -> Optional[Dict[str, Any]]:
    result = get_result(task_id)
    if isinstance(result, dict):
        return _normalize_result_urls(result)
    return result


def is_task_done(task_id: str) -> bool:
    status = get_task_status(task_id)
    return status in ["finished", "failed"]


def is_task_running(task_id: str) -> bool:
    status = get_task_status(task_id)
    return status in ["queued", "running"]


def _normalize_result_urls(obj: Union[Dict, list, str]) -> Union[Dict, list, str]:
    """递归转换结果中的图片路径为内网 URL"""
    if isinstance(obj, dict):
        return {k: _normalize_result_urls(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_normalize_result_urls(v) for v in obj]
    elif isinstance(obj, str):
        if obj.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")):
            return get_local_static_url(obj)
        return obj
    else:
        return obj


__all__ = [
    'task_status',
    'task_result',
    'is_task_done',
    'is_task_running',
    'to_ai_public_url'
]
