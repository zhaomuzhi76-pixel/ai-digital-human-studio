# backend/registry/plugins/image/plugin.py

import traceback
from backend.image.image_engine import ImageEngine


class Plugin:
    # =========================
    # 🧠 元信息（必须）
    # =========================
    name = "image"
    version = "1.0.0"

    gpu = False
    async_mode = False

    def __init__(self):
        print(f"[{self.name}] plugin init")
        # =========================
        # 使用 ImageEngine 自身逻辑动态选择模型
        # 内部会使用 QwenImageClient 动态模型 + VPS URL
        # =========================
        self.engine = ImageEngine()

    # =========================
    # 🚀 核心执行入口
    # =========================
    def run(self, data, context=None):
        try:
            return self._run(data, context)
        except Exception as e:
            print(f"[{self.name}] ERROR: {e}")
            traceback.print_exc()
            return {
                "status": "error",
                "message": str(e)
            }

    # =========================
    # 真业务执行
    # =========================
    def _run(self, data, context):
        if not isinstance(data, dict):
            raise Exception("payload invalid")

        # 支持多图（images 数组）和单图（image）
        images = data.get("images")
        image = data.get("image") or data.get("input_image") or data.get("url")
        prompt = data.get("prompt") or data.get("text")

        if not prompt:
            raise Exception("prompt missing")

        # 判断是多图还是单图
        if images and isinstance(images, list) and len(images) > 0:
            # 多图融合
            print(f"[image] multi-image mode, count: {len(images)}")
            result_url = self.engine.edit(images, prompt)
        elif image:
            # 单图修图
            print(f"[image] single-image mode")
            result_url = self.engine.edit(image, prompt)
        else:
            raise Exception("image or images missing")

        if not result_url or not isinstance(result_url, str):
            raise Exception("invalid engine result")

        print("[image] done:", result_url)

        # ⚠️ 顶层返回，兼容现有 worker
        return {
            "status": "ok",
            "plugin": self.name,
            "type": "image",
            "url": result_url,
            "path": result_url
        }
