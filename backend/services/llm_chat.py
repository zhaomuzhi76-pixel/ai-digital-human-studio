# =========================
# LLM Chat Plugin
# =========================

class LLMChatPlugin:

    # 插件注册名称
    name = "llm_chat"


    # =========================
    # 初始化
    # =========================
    def __init__(self):

        # 未来可以接：
        # OpenAI / Qwen / Ollama
        self.model = None


    # =========================
    # 核心执行
    # =========================
    def run(self, payload, context=None):

        text = payload.get(
            "text",
            ""
        )

        if not text:

            return {
                "status":"error",
                "reply":"empty input"
            }


        # -----------------
        # mock 测试回复
        # -----------------
        reply = f"🤖 AI: {text}"


        # -----------------
        # 未来接真实 LLM
        # -----------------
        # if self.model:
        #     reply = self.model.chat(text)


        return {
            "status":"done",
            "reply":reply
        }
