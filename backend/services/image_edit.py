from backend.services.base import Plugin
from backend.image.image_engine import ImageEngine
import os


# =========================
# Image Edit Plugin
# =========================
class ImageEditPlugin(Plugin):

    # =========================
    # 插件名称（必须与 registry / task_type 对齐）
    # =========================
    name = "image_edit"

    def __init__(self):
        self.engine = ImageEngine()

    # =========================
    # 核心逻辑
    # =========================
    def run(self, task, context=None):

        # =========================
        # 1. 兼容多种字段输入
        # =========================
        image = (
            task.get("image")
            or task.get("file")
            or task.get("file_name")
            or task.get("image_path")
        )

        prompt = task.get("prompt", "")

        # =========================
        # 2. fallback（无图测试专用）
        # =========================
        if not image:
            image = (
                "https://help-static-aliyun-doc.aliyuncs.com/"
                "file-manage-files/zh-CN/20250925/thtclx/input1.png"
            )
            print("[Plugin Patch] official image fallback injected")

        # =========================
        # 3. 路径处理（修复URL误判）
        # =========================
        if not (
            str(image).startswith("http://")
            or str(image).startswith("https://")
            or str(image).startswith("data:image")
        ):
            if not os.path.exists(image):
                image = os.path.join(
                    "tests/tupian",
                    os.path.basename(image)
                )

        print("[ImageEditPlugin] image:", image)
        print("[ImageEditPlugin] prompt:", prompt)

        # =========================
        # 4. 调用真实 AI 修图引擎
        # =========================
        result = self.engine.edit(
            image,
            prompt
        )

        # =========================
        # 5. 失败保护
        # =========================
        if isinstance(result, dict) and result.get("status") == "error":
            return result

        # =========================
        # 6. 返回标准结构
        # =========================
        return {
            "status": "done",
            "type": "image_edit",
            "result": result
        }


# =========================
# 注册入口（保持兼容 worker）
# =========================
Plugin = ImageEditPlugin
