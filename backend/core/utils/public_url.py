# backend/core/utils/public_url.py
"""
公共模块：统一生成公网 URL
适用于所有 AI 模块（worker / gateway / Qwen client / 视频等）
"""

import os
from dotenv import load_dotenv

# 自动加载 .env
load_dotenv()

# =========================
# VPS 公网地址（固定，不变）
# =========================
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://39.106.223.120:8000").rstrip("/")


def to_ai_public_url(filename: str) -> str:
    """
    将本地 /static/images/... 文件名映射为公网 URL

    参数:
        filename: 本地路径或文件名，例如 /home/.../images/xxx.png 或 xxx.png
    返回:
        VPS 公网 URL，例如 http://39.106.223.120:8000/static/images/xxx.png
    """
    if not filename:
        return None

    # 只取文件名部分
    fname = os.path.basename(filename)

    # 拼接公网 URL
    return f"{PUBLIC_BASE_URL}/static/images/{fname}"
