import requests
import json


class OllamaClient:

    def __init__(self, model="qwen2.5:7b"):
        self.model = model
        self.url = "http://localhost:11434/api/generate"


    def generate_workflow(self, prompt: str):

        system_prompt = """
你是工业级AI任务规划器。

请把用户输入拆解为多模态workflow。

必须严格输出JSON，不允许任何解释。

格式：
{
  "steps": [
    {
      "type": "llm | image_edit | sadtalker | xtts",
      "payload": {}
    }
  ]
}

规则：
1. 必须可执行
2. 不允许空步骤
3. 必须符合AI生成流程逻辑
"""

        payload = {
            "model": self.model,
            "prompt": system_prompt + "\n用户输入：" + prompt,
            "stream": False
        }

        res = requests.post(self.url, json=payload)
        text = res.json()["response"]

        try:
            return json.loads(text)
        except Exception as e:
            print("⚠️ JSON解析失败：", text)

            return {
                "steps": [
                    {
                        "type": "llm",
                        "payload": {"prompt": prompt}
                    }
                ]
            }
