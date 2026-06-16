from backend.services.base import Plugin
import time
import threading
import queue
import uuid
import os

# 🔥 XTTS
from TTS.api import TTS


OUTPUT_DIR = "backend/storage/audio"
os.makedirs(OUTPUT_DIR, exist_ok=True)


class XTTSStreamPlugin(Plugin):

    name = "xtts_stream"

    def __init__(self):

        # ===== stream mode =====
        self.text_queue = queue.Queue(maxsize=200)
        self.audio_queue = queue.Queue(maxsize=200)

        self.running = False
        self.session_id = None

        # 👉 默认直接用真实模式（别再mock了）
        self.mode = "real"

        # downstream (SadTalker stream)
        self.downstream = None

        # ===== XTTS模型（只加载一次）=====
        print("🔥 Loading XTTS model...")
        self.tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cuda")
        print("✅ XTTS loaded")

    # =====================================================
    # 🟢 同步模式（数字人主链路用） ⭐⭐⭐
    # =====================================================
    def run(self, payload, context=None):

        """
        text → audio file（路径）
        支持 voice clone
        """

        text = payload.get("text")
        ref_audio = payload.get("ref_audio")

        if not text:
            return None

        print(f"[XTTS] synthesize: {text[:30]}...")

        # 👉 生成音频文件
        path = self._synthesize_full(text, ref_audio)

        return path

    # =====================================================
    # 🔊 真正TTS逻辑（核心）
    # =====================================================
    def _synthesize_full(self, text: str, ref_audio=None):

        # ❌ 不允许没有声音（XTTS必须要）
        if not ref_audio or not os.path.exists(ref_audio):
            raise ValueError(f"❌ ref_audio不存在: {ref_audio}")

        file_id = str(uuid.uuid4())
        path = f"{OUTPUT_DIR}/{file_id}.wav"

        start = time.time()

        # 🔥 真正XTTS调用
        self.tts.tts_to_file(
            text=text,
            speaker_wav=ref_audio,
            language="zh",
            file_path=path
        )

        cost = time.time() - start

        print(f"🎧 XTTS done | {cost:.2f}s | {path}")

        return path

    # =====================================================
    # 🟡 流式模式（可选）
    # =====================================================
    def start(self, session_id: str):

        self.session_id = session_id
        self.running = True

        threading.Thread(target=self._loop, daemon=True).start()

        return {
            "status": "started",
            "session_id": session_id
        }

    def stop(self):
        self.running = False

    def push_text(self, text: str):

        if not self.running:
            return

        try:
            self.text_queue.put_nowait(text)
        except queue.Full:
            pass

    def _loop(self):

        buffer = []
        last_time = time.time()

        while self.running:

            try:

                try:
                    text = self.text_queue.get(timeout=0.1)
                    buffer.append(text)
                except queue.Empty:
                    pass

                now = time.time()

                if buffer and (now - last_time > 0.5):

                    full_text = " ".join(buffer)
                    buffer = []
                    last_time = now

                    audio_chunk = self._synthesize_stream(full_text)

                    self.audio_queue.put(audio_chunk)

                    # downstream（SadTalker）
                    if self.downstream and hasattr(self.downstream, "push_audio"):
                        self.downstream.push_audio(audio_chunk["audio_path"])

            except Exception as e:
                print("[XTTS ERROR]", str(e))

    # =====================================================
    # 🔊 流式合成（简化版）
    # =====================================================
    def _synthesize_stream(self, text: str):

        # ⚠️ 流式暂时还是单次生成（后续可优化）
        try:
            path = self._synthesize_full(text, None)
        except:
            return None

        return {
            "audio_path": path,
            "text": text,
            "ts": time.time()
        }

    def pop_audio(self):

        try:
            return self.audio_queue.get_nowait()
        except:
            return None
