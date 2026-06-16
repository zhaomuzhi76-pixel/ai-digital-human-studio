# backend/image/image_engine.py

import traceback

from backend.image.qwen_image_client import QwenImageClient
from backend.core.infra.url_resolver import process_ai_result
from dotenv import load_dotenv

load_dotenv()


class ImageEngine:

    def __init__(self):
        self.client = QwenImageClient()
        print("[ImageEngine] Initialized")

    def edit(self, image_input, prompt: str):
        """
        image_input 可以是:
            - 字符串: 单图 URL
            - 列表: 多图 URL 列表
        """
        try:
            if not image_input:
                raise ValueError("Image cannot be empty")
            if not prompt:
                raise ValueError("Prompt cannot be empty")

            # 统一调用 client.edit（内部自动判断单图/多图）
            result_url = self.client.edit(image_input, prompt)

            # 统一交给 url_resolver 处理
            final_url = process_ai_result(result_url)

            return final_url

        except Exception as e:
            print(f"[ImageEngine ERROR] {str(e)}")
            traceback.print_exc()
            return None
