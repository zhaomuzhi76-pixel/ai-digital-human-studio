import os
import uuid
import requests
from urllib.parse import urlparse

# =========================
# 内网配置（唯一配置点）
# =========================
LOCAL_BASE_URL = "http://localhost:8000"
LOCAL_STATIC_PREFIX = "/static/images"

# 本地存储目录
STORAGE_DIR = "/home/computer01/xiangmu02/ai_system/backend/storage/images"
os.makedirs(STORAGE_DIR, exist_ok=True)


def _save_bytes_to_local(file_data: bytes, filename: str = None) -> str:
    """保存二进制到本地，返回本地绝对路径"""
    if not filename:
        filename = f"{uuid.uuid4().hex}.jpg"
    filepath = os.path.join(STORAGE_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(file_data)
    return filepath


def get_local_static_url(local_path: str) -> str:
    """将本地绝对路径转为可访问的内网 URL"""
    if not local_path:
        return None

    local_path = str(local_path).strip()

    # 已经是内网 URL
    if local_path.startswith(f"{LOCAL_BASE_URL}/static/images/"):
        return local_path

    # 提取相对路径
    if "storage/images/" in local_path:
        rel_path = local_path.split("storage/images/")[1]
    else:
        rel_path = os.path.basename(local_path)

    return f"{LOCAL_BASE_URL}{LOCAL_STATIC_PREFIX}/{rel_path}"


def save_image_from_url(url: str, filename: str = None) -> str:
    url = to_full_url(url)
    """从 URL 下载图片并保存到本地，返回本地绝对路径"""
    if not url:
        return None
    
    # 如果是相对路径，补全为完整 URL
    if url.startswith('/'):
        url = f"{LOCAL_BASE_URL}{url}"
    elif not url.startswith('http'):
        url = f"{LOCAL_BASE_URL}/{url}"
    
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        return _save_bytes_to_local(resp.content, filename)
    except Exception as e:
        print(f"[url_resolver] save_image_from_url error: {e}")
        return None


def save_image_from_bytes(file_data: bytes, filename: str = None) -> str:
    """保存二进制图片到本地，返回本地绝对路径"""
    return _save_bytes_to_local(file_data, filename)


def process_ai_result(ai_temp_url: str) -> str:
    """处理 AI 返回的临时 URL，返回内网 URL"""
    local_path = save_image_from_url(ai_temp_url)
    if not local_path:
        return None
    return get_local_static_url(local_path)


def to_base64(image_input):
    """将图片转为 Base64"""
    if not image_input:
        return None
    
    # 如果是 base64 数据
    if isinstance(image_input, str) and image_input.startswith("data:image/"):
        return image_input
    
    # 如果是 HTTP URL
    if isinstance(image_input, str) and (image_input.startswith("http://") or image_input.startswith("https://")):
        try:
            resp = requests.get(image_input, timeout=30)
            import base64
            return f"data:image/jpeg;base64,{base64.b64encode(resp.content).decode()}"
        except:
            return None
    
    # 如果是本地路径
    if isinstance(image_input, str) and os.path.exists(image_input):
        import base64
        with open(image_input, "rb") as f:
            return f"data:image/jpeg;base64,{base64.b64encode(f.read()).decode()}"
    
    return None


# 导出接口
__all__ = [
    'LOCAL_BASE_URL',
    'STORAGE_DIR',
    'get_local_static_url',
    'save_image_from_url',
    'save_image_from_bytes',
    'process_ai_result',
    'to_base64',
]

# 将相对路径转为完整 URL
def to_full_url(path: str) -> str:
    if not path:
        return path
    if path.startswith('/') and not path.startswith('http'):
        return f"http://localhost:8000{path}"
    return path
