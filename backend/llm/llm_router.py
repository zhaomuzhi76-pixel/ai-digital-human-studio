import requests
import os
import time
import json

# =====================================================
# 🧠 API KEY
# =====================================================
QWEN_API_KEY = os.getenv("QWEN_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GROK_API_KEY = os.getenv("GROK_API_KEY", "")

# =====================================================
# 🧠 Registry
# =====================================================
MODEL_REGISTRY = {

    "qwen_local": {
        "type": "ollama",
        "models": ["qwen2.5:7b"],
        "default": "qwen2.5:7b",
        "url": "http://127.0.0.1:11434/api/generate"
    },

    "qwen_online": {
        "type": "qwen_api",
        "models": ["qwen-turbo", "qwen-plus"],
        "default": "qwen-turbo"
    },

    "openai": {
        "type": "openai",
        "models": ["gpt-4o", "gpt-4o-mini"],
        "default": "gpt-4o-mini",
        "url": "https://api.openai.com/v1/chat/completions"
    },

    "grok": {
        "type": "grok",
        "models": ["grok-1"],
        "default": "grok-1"
    }
}

# =====================================================
# 🚀 NON STREAM WRAPPER
# =====================================================
def llm_generate(prompt: str, provider: str, model: str = None):

    text = ""

    for item in llm_stream(prompt, provider, model):
        if isinstance(item, dict):
            text += item.get("token", "")
        else:
            text += str(item)

    return {
        "success": True,
        "response": text,
        "provider": provider,
        "model": model
    }

# =====================================================
# 🚀 ⭐ TRUE STREAM CORE
# =====================================================
def llm_stream(prompt: str, provider: str, model: str = None):

    if provider not in MODEL_REGISTRY:
        yield {"token": "❌ provider not found", "finished": True}
        return

    config = MODEL_REGISTRY[provider]
    model = model or config["default"]

    # =====================================================
    # 🟢 OLLAMA (REAL STREAM)
    # =====================================================
    if config["type"] == "ollama":

        try:
            resp = requests.post(
                config["url"],
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": True
                },
                stream=True,
                timeout=300
            )

            for line in resp.iter_lines():

                if not line:
                    continue

                try:
                    data = json.loads(line.decode("utf-8"))
                    token = data.get("response", "")

                    if token:
                        yield {
                            "token": token,
                            "provider": provider,
                            "finished": False
                        }

                except:
                    continue

        except Exception as e:
            yield {"token": f"[OLLAMA ERROR] {e}", "finished": True}
            return

    # =====================================================
    # 🌐 QWEN (pseudo stream but safe)
    # =====================================================
    elif config["type"] == "qwen_api":

        if not QWEN_API_KEY:
            yield {"token": "❌ missing QWEN_API_KEY", "finished": True}
            return

        headers = {
            "Authorization": f"Bearer {QWEN_API_KEY}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": model,
            "input": {"prompt": prompt},
            "parameters": {"temperature": 0.7}
        }

        try:
            resp = requests.post(
                "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation",
                headers=headers,
                json=payload,
                timeout=60
            )

            data = resp.json()
            text = data.get("output", {}).get("text", "")

            # pseudo stream (stable)
            for ch in text:
                yield {
                    "token": ch,
                    "provider": provider,
                    "finished": False
                }

        except Exception as e:
            yield {"token": f"[QWEN ERROR] {e}", "finished": True}

    # =====================================================
    # 🔵 OPENAI GPT-4o REAL STREAM
    # =====================================================
    elif config["type"] == "openai":

        if not OPENAI_API_KEY:
            yield {"token": "❌ missing OPENAI_API_KEY", "finished": True}
            return

        headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True
        }

        try:
            resp = requests.post(
                config["url"],
                headers=headers,
                json=payload,
                stream=True,
                timeout=300
            )

            for line in resp.iter_lines():

                if not line:
                    continue

                line = line.decode("utf-8")

                if "data:" not in line:
                    continue

                data_str = line.replace("data: ", "")

                if data_str.strip() == "[DONE]":
                    break

                try:
                    data = json.loads(data_str)
                    token = data["choices"][0]["delta"].get("content", "")

                    if token:
                        yield {
                            "token": token,
                            "provider": provider,
                            "finished": False
                        }

                except:
                    continue

        except Exception as e:
            yield {"token": f"[OPENAI ERROR] {e}", "finished": True}

    # =====================================================
    # 🔴 GROK fallback
    # =====================================================
    elif config["type"] == "grok":

        yield {"token": "[GROK STREAM NOT READY]", "finished": True}

    else:

        yield {"token": "❌ unknown provider", "finished": True}
