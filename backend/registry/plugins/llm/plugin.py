class Plugin:
    name = "llm"

    def __init__(self):
        pass

    def run(self, data):
        return {"status": "ok", "data": data}
