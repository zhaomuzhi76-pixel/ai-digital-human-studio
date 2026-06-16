# backend/image/qwen_image_client.py

import os
import time
import threading
import hashlib
from collections import OrderedDict
import dashscope
from dashscope.aigc.image_generation import ImageGeneration
from dashscope.api_entities.dashscope_response import Message
from dotenv import load_dotenv

from backend.core.infra.url_resolver import to_base64, save_image_from_url as download_url_to_local

load_dotenv()

dashscope.base_http_api_url = "https://dashscope.aliyuncs.com/api/v1"
os.environ["NO_PROXY"] = "*"

_qwen_lock = threading.Lock()
_last_call_time = 0
MIN_INTERVAL = 2.0

_CACHE_SIZE = 50
_cache = OrderedDict()


def _make_cache_key(image_inputs, prompt, model):
    raw = f"{str(image_inputs)}_{prompt}_{model}"
    return hashlib.md5(raw.encode()).hexdigest()


def _cache_get(key):
    return _cache.get(key)


def _cache_set(key, value):
    if key in _cache:
        _cache.move_to_end(key)
    _cache[key] = value
    if len(_cache) > _CACHE_SIZE:
        _cache.popitem(last=False)


class QwenImageClient:
    def __init__(self):
        print("[QwenImageClient] Initialized")
        self.api_key = os.getenv("DASHSCOPE_API_KEY")
        if not self.api_key:
            raise Exception("DASHSCOPE_API_KEY not found in .env")
        self.max_retry = 3
        self.model = "wan2.7-image-pro"

    def _select_model(self, prompt: str):
        if not prompt:
            return self.model
        if "不要" in prompt or "不能" in prompt:
            return "qwen-image-2.0-pro"
        return self.model

    def _call_with_retry(self, message, model):
        last_err = None
        for i in range(self.max_retry):
            try:
                global _last_call_time
                with _qwen_lock:
                    now = time.time()
                    wait = MIN_INTERVAL - (now - _last_call_time)
                    if wait > 0:
                        time.sleep(wait)
                    _last_call_time = time.time()

                rsp = ImageGeneration.call(
                    model=model,
                    api_key=self.api_key,
                    messages=[message],
                    watermark=False,
                    n=1,
                    size="2K",
                )

                if rsp.status_code == 200:
                    content_list = rsp.output.choices[0]["message"]["content"]
                    for content in content_list:
                        if content.get("type") == "image":
                            return content["image"]
                    raise Exception("No image in response")

                raise Exception(f"{rsp.status_code}: {rsp.message}")

            except Exception as e:
                last_err = e
                print(f"[Qwen Retry] attempt {i+1}: {str(e)[:100]}")
                time.sleep(2 + i * 2)

        raise Exception(f"Qwen failed: {last_err}")

    # =====================================================
    # 统一入口，自动判断单图还是多图
    # =====================================================
    def edit(self, image_input, prompt: str):
        # 补全相对路径为完整 URL
        if isinstance(image_input, str) and image_input.startswith("/"):
            image_input = f"http://localhost:8000{image_input}"
        """
        image_input 可以是:
            - 字符串: 单图 URL
            - 列表: 多图 URL 列表
        """
        model = self._select_model(prompt)

        # 判断类型
        if isinstance(image_input, list):
            # 多图：先把所有 URL 转成 Base64
            print(f"[Qwen] multi images, count: {len(image_input)}")
            base64_list = []
            for url in image_input:
                local_path = download_url_to_local(url)
                base64_list.append(to_base64(local_path))

            # 构建多图消息
            content = []
            for b64 in base64_list:
                content.append({"image": b64})
            content.append({"text": prompt})

            message = Message(role="user", content=content)

        else:
            # 单图：转 Base64
            print(f"[Qwen] single image")
            local_path = download_url_to_local(image_input)
            base64_input = to_base64(local_path)

            message = Message(
                role="user",
                content=[
                    {"text": prompt},
                    {"image": base64_input},
                ]
            )

        # 检查缓存
        cache_key = _make_cache_key(image_input, prompt, model)
        cached = _cache_get(cache_key)
        if cached:
            print("[Qwen] cache hit")
            return cached

        # 调用 API
        result_url = self._call_with_retry(message, model)

        _cache_set(cache_key, result_url)
        return result_url
