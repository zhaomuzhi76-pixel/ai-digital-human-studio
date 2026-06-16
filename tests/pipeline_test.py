import asyncio
import websockets
import json
import time


# =====================================================
# 配置区
# =====================================================
WS_URL = "ws://127.0.0.1:8000/ws/test_001"


# =====================================================
# 测试结果收集器
# =====================================================
class TestReport:

    def __init__(self):
        self.events = []
        self.llm_stream_count = 0
        self.has_ack = False
        self.has_done = False

    def add(self, msg):

        self.events.append(msg)

        try:
            data = json.loads(msg)
        except:
            return

        t = data.get("type")

        if t == "ack":
            self.has_ack = True

        elif t == "llm_stream":
            self.llm_stream_count += 1

        elif t == "llm_done":
            self.has_done = True

    def summary(self):

        print("\n================ TEST RESULT ================\n")

        print(f"ACK RECEIVED: {self.has_ack}")
        print(f"STREAM CHUNKS: {self.llm_stream_count}")
        print(f"DONE RECEIVED: {self.has_done}")

        print("\nEVENT TRACE:")
        for e in self.events:
            print(" ->", e)

        print("\n============================================\n")

        if self.has_ack and self.has_done and self.llm_stream_count > 0:
            print("✅ FULL PIPELINE PASS")
        else:
            print("❌ PIPELINE BROKEN")


# =====================================================
# 核心测试流程
# =====================================================
async def run_test():

    report = TestReport()

    print("🚀 Connecting WebSocket...")

    async with websockets.connect(WS_URL) as ws:

        # =================================================
        # STEP 1: 发送测试输入
        # =================================================
        test_payload = {
            "type": "chat",
            "text": "讲一个AI行业新闻"
        }

        await ws.send(json.dumps(test_payload))

        print("📤 Sent:", test_payload)

        # =================================================
        # STEP 2: 接收流式数据
        # =================================================
        start_time = time.time()

        while True:

            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=10)
                print("📥", msg)

                report.add(msg)

                # 结束条件
                if report.has_done:
                    break

                # 超时保护
                if time.time() - start_time > 30:
                    print("⛔ TIMEOUT")
                    break

            except asyncio.TimeoutError:
                print("⛔ WAIT TIMEOUT")
                break

    report.summary()


# =====================================================
# 入口
# =====================================================
if __name__ == "__main__":
    asyncio.run(run_test())
