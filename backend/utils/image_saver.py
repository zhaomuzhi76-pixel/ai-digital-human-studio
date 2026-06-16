# backend/utils/image_saver.py

import os
import uuid
import requests
from urllib.parse import urlparse

# =====================================================
# 导入统一的 URL 解析器（只需要 get_local_static_url）
# =====================================================
from backend.core.infra.url_resolver import get_local_static_url

# =====================================================
# 本地存储目录
# =====================================================
BASE_DIR = os.path.dirname(os.path.dirname(__file__))
SAVE_DIR = os.path.abspath(os.path.join(BASE_DIR, "storage", "images"))
os.makedirs(SAVE_DIR, exist_ok=True)


def _get_ext_from_url(url: str) -> str:
    """
    从URL中提取文件后缀
    """
    try:
        path = urlparse(url).path
        ext = os.path.splitext(path)[-1]
        if ext.lower() in [".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"]:
            return ext
    except:
        pass
    return ".png"


def save_remote_image(url: str) -> str:
    """
    下载远程图片并保存到本地 storage/images
    返回：公网 URL
    """
    if not url:
        print("❌ save_remote_image: empty url")
        return ""

    try:
        # 创建目录
        os.makedirs(SAVE_DIR, exist_ok=True)

        # 文件名
        ext = _get_ext_from_url(url)
        filename = f"{uuid.uuid4().hex}{ext}"
        filepath = os.path.join(SAVE_DIR, filename)

        print(f"⬇️ 下载图片: {url}")

        # 下载
        resp = requests.get(url, timeout=20)
        resp.raise_for_status()

        # 写入文件
        with open(filepath, "wb") as f:
            f.write(resp.content)

        # 生成公网 URL
        public_url = get_local_static_url(filepath)

        print(f"✅ 已保存并生成公网 URL: {public_url}")

        return public_url

    except Exception as e:
        print("❌ 下载图片失败:", e)
        return url


def save_local_image(file_data: bytes, filename: str = None, ext: str = "png") -> dict:
    """
    保存本地图片数据到 storage/images
    返回: {"local_path": str, "public_url": str, "filename": str}
    """
    from datetime import datetime
    
    # 生成文件名
    if not filename:
        date_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{date_str}_{uuid.uuid4().hex[:8]}.{ext}"
    
    # 保存到本地
    filepath = os.path.join(SAVE_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(file_data)
    
    # 生成公网 URL
    public_url = get_local_static_url(filepath)
    
    return {
        "local_path": filepath,
        "public_url": public_url,
        "filename": filename
    }


def get_local_path(filename: str) -> str:
    """根据文件名获取本地完整路径"""
    return os.path.join(SAVE_DIR, filename)


def file_exists(filename: str) -> bool:
    """检查文件是否存在"""
    return os.path.exists(get_local_path(filename))


# =====================================================
# 导出公共接口
# =====================================================
__all__ = [
    'SAVE_DIR',
    'save_remote_image',
    'save_local_image',
    'get_local_path',
    'file_exists'
]
