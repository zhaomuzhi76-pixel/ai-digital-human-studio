import uuid
import time
import redis

# =========================
# 🧠 LLM Streaming
# =========================
from backend.llm.llm_router import llm_stream

# =========================
# 📡 Event Bus
# =========================
from backend.core.runtime.event_bus import publish_event


# =====================================================
# 🔧 Redis（TTS / Video 队列）
# =====================================================
r = redis.Redis(host="localhost", port=6379, db=0)


# =====================================================
# 🧠 Digital Human Engine（REALTIME STREAM VERSION）
# =====================================================
class DigitalHumanEngine:

    def __init__(self):
        print("\n🧠 DigitalHumanEngine READY (STREAM MODE)\n")

    # =====================================================
    # 🚀 主入口（流式版本）
    # =====================================================
    def run_stream(
        self,
        text: str,
        client_id: str = None,

        # =========================
        # LLM
        # =========================
        llm_provider: str = "qwen_local",
        llm_model: str = "qwen2.5:7b",

        # =========================
        # TTS / VIDEO
        # =========================
        tts_provider: str = "xtts",
        video_provider: str = "sadtalker",

        speaker_id: str = None
    ):

        workflow_id = str(uuid.uuid4())

        self._emit(client_id, {
            "type": "dh_start",
            "workflow_id": workflow_id
        })

        print("🚀 STREAM START:", workflow_id)

        # =====================================================
        # 1️⃣ LLM STREAM
        # =====================================================
        stream = llm_stream(
            text=text,
            provider=llm_provider,
            model=llm_model
        )

        if stream is None:
            raise RuntimeError("❌ LLM stream not supported")

        buffer = ""

        # =====================================================
        # 2️⃣ TOKEN LOOP
        # =====================================================
        for token in stream:

            buffer += token

            # =========================
            # 📺 实时字幕（token级）
            # =========================
            self._emit(client_id, {
                "type": "caption_stream",
                "workflow_id": workflow_id,
                "text": buffer,
                "delta": token,
                "ts": time.time()
            })

            # =========================
            # ✂️ 句子切分触发
            # =========================
            if self._is_sentence_end(buffer):

                sentence = buffer.strip()
                buffer = ""

                if sentence:

                    step_id = f"{workflow_id}_{uuid.uuid4().hex[:6]}"

                    # =========================
                    # 🔊 TTS QUEUE
                    # =========================
                    audio_path = self._push_tts(
                        sentence,
                        step_id,
                        tts_provider,
                        speaker_id
                    )

                    # =========================
                    # 🎬 VIDEO QUEUE
                    # =========================
                    self._push_video(
                        audio_path,
                        client_id,
                        workflow_id,
                        step_id,
                        video_provider,
                        speaker_id
                    )

        # =====================================================
        # flush remaining buffer
        # =====================================================
        if buffer.strip():

            step_id = f"{workflow_id}_final"

            audio_path = self._push_tts(
                buffer,
                step_id,
                tts_provider,
                speaker_id
            )

            self._push_video(
                audio_path,
                client_id,
                workflow_id,
                step_id,
                video_provider,
                speaker_id
            )

        # =====================================================
        # DONE
        # =====================================================
        self._emit(client_id, {
            "type": "dh_done",
            "workflow_id": workflow_id
        })

        print("🏁 STREAM DONE:", workflow_id)

    # =====================================================
    # ✂️ sentence detect
    # =====================================================
    def _is_sentence_end(self, text: str):

        return any([
            text.endswith("。"),
            text.endswith("！"),
            text.endswith("？"),
            text.endswith("."),
            len(text) > 25
        ])

    # =====================================================
    # 🔊 TTS QUEUE PUSH
    # =====================================================
    def _push_tts(self, text, step_id, provider, speaker_id):

        task_id = str(uuid.uuid4())

        task = {
            "task_id": task_id,
            "type": provider,
            "payload": {
                "text": text,
                "speaker_id": speaker_id
            }
        }

        r.lpush("voice_queue", str(task))

        self._emit("system", {
            "type": "tts_queued",
            "task_id": task_id,
            "step_id": step_id
        })

        return f"backend/storage/audio/{task_id}.wav"

    # =====================================================
    # 🎬 VIDEO QUEUE PUSH
    # =====================================================
    def _push_video(self, audio_path, client_id, workflow_id, step_id, provider, speaker_id):

        task_id = str(uuid.uuid4())

        task = {
            "task_id": task_id,
            "type": provider,
            "client_id": client_id,
            "payload": {
                "audio_path": audio_path,
                "speaker_id": speaker_id,
                "workflow_id": workflow_id,
                "step_id": step_id,
                "mode": "realtime_avatar"
            }
        }

        r.lpush("video_queue", str(task))

        self._emit(client_id, {
            "type": "video_queued",
            "task_id": task_id,
            "step_id": step_id
        })

    # =====================================================
    # 📡 EVENT EMIT
    # =====================================================
    def _emit(self, client_id, event):

        if not client_id:
            return

        publish_event(client_id, event)


# =====================================================
# 🧪 TEST
# =====================================================
if __name__ == "__main__":

    engine = DigitalHumanEngine()

    engine.run_stream(
        text="你好，我是AI数字人。我正在实时生成语音和视频。",
        client_id="test",

        llm_provider="qwen_local",
        llm_model="qwen2.5:7b",

        tts_provider="xtts",
        video_provider="sadtalker",

        speaker_id="speaker_001"
    )
