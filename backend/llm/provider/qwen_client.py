import requests
import json
import time
import os
from typing import Generator, Dict, Any, Optional


# =====================================================
# 🌐 Model Provider Config（可扩展）
# =====================================================
# ⚠️ 这里的配置在运行时才读取环境变量，避免导入时错误
def get_model_providers():
    return {
        # =========================
        # 🧠 本地 Ollama
        # =========================
        "ollama_qwen": {
            "type": "ollama",
            "base_url": "http://localhost:11434",
            "model": "qwen2.5:7b"
        },

        # =========================
        # 🌍 OpenAI（示例）
        # =========================
        "openai_gpt": {
            "type": "openai",
            "base_url": "https://api.openai.com/v1/chat/completions",
            "model": "gpt-4o-mini",
            "api_key": os.getenv("OPENAI_API_KEY", "")
        },

        # =========================
        # 🌍 预留：通义千问 API
        # =========================
        "aliyun_qwen": {
            "type": "http",
            "base_url": "",
            "model": "qwen-turbo",
            "api_key": ""
        }
    }


# =====================================================
# 🧠 Unified LLM Client（核心）
# =====================================================
class QwenClient:

    def __init__(self, provider: str = "ollama_qwen"):
        self.provider = provider
        # 获取模型提供者的配置
        self.config = get_model_providers().get(provider)

        if not self.config:
            raise ValueError(f"Unknown provider: {provider}")

        print(f"[LLM] init provider -> {provider}")

    # =====================================================
    # 🔥 统一 stream 接口
    # =====================================================
    def stream(self, prompt: str, system: str = None) -> Generator[Dict, None, None]:

        ptype = self.config["type"]

        if ptype == "ollama":
            yield from self._stream_ollama(prompt, system)

        elif ptype == "openai":
            yield from self._stream_openai(prompt, system)

        elif ptype == "http":
            yield from self._stream_http(prompt, system)

        else:
            raise ValueError(f"Unsupported provider type: {ptype}")

    # =====================================================
    # 🧠 Ollama (本地 Qwen)
    # =====================================================
    def _stream_ollama(self, prompt, system):

        url = f"{self.config['base_url']}/api/chat"

        payload = {
            "model": self.config["model"],
            "stream": True,
            "messages": [
                {"role": "system", "content": system or "You are a helpful assistant."},
                {"role": "user", "content": prompt}
            ]
        }

        try:
            with requests.post(url, json=payload, stream=True) as r:
                for line in r.iter_lines():

                    if not line:
                        continue

                    data = json.loads(line.decode("utf-8"))

                    if "message" in data:
                        text = data["message"].get("content", "")

                        if text:
                            yield {"text": text}

        except Exception as e:
            yield {"text": f"[ollama error] {str(e)}"}

    # =====================================================
    # 🌍 OpenAI streaming
    # =====================================================
    def _stream_openai(self, prompt, system):

        headers = {
            "Authorization": f"Bearer {self.config['api_key']}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.config["model"],
            "stream": True,
            "messages": [
                {"role": "system", "content": system or "You are a helpful assistant."},
                {"role": "user", "content": prompt}
            ]
        }

        try:
            with requests.post(
                self.config["base_url"],
                headers=headers,
                json=payload,
                stream=True
            ) as r:

                for line in r.iter_lines():

                    if not line:
                        continue

                    line = line.decode("utf-8")

                    if "data:" in line:
                        line = line.replace("data:", "").strip()

                    if line == "[DONE]":
                        break

                    try:
                        data = json.loads(line)
                        delta = data["choices"][0]["delta"].get("content", "")
                        if delta:
                            yield {"text": delta}
                    except:
                        continue

        except Exception as e:
            yield {"text": f"[openai error] {str(e)}"}

    # =====================================================
    # 🌍 通用 HTTP 模型接口（预留）
    # =====================================================
    def _stream_http(self, prompt, system):

        try:
            resp = requests.post(
                self.config["base_url"],
                json={
                    "prompt": prompt,
                    "system": system,
                    "model": self.config["model"]
                },
                timeout=60
            )

            data = resp.json()

            text = data.get("text", "")

            for ch in text:
                yield {"text": ch}

        except Exception as e:
            yield {"text": f"[http model error] {str(e)}"}
