import time
import uuid
import threading
from collections import deque

from backend.core.runtime.event_bus import publish_event


# =====================================================
# 🎯 SYNC ENGINE (GPT-4o STYLE FINAL CORE)
# =====================================================
class SyncEngine:

    def __init__(self):

        print("\n🧠 SyncEngine READY (GPT-4o GRADE)\n")

        # =========================
        # 📦 STREAM BUFFERS
        # =========================
        self.audio_queue = deque()
        self.video_queue = deque()
        self.caption_queue = deque()

        # =========================
        # 🕒 GLOBAL CLOCK (CRITICAL)
        # =========================
        self.start_time = time.time()

        # =========================
        # 🎯 TIMELINE STATE MAP
        # =========================
        self.timeline = {}

        # =========================
        # 🔒 SYNC LOCK
        # =========================
        self.lock = threading.Lock()

        # =========================
        # 🎬 FRAME SCHEDULER THREAD
        # =========================
        self.scheduler_running = True
        threading.Thread(target=self._scheduler_loop, daemon=True).start()

    # =====================================================
    # 🚀 AUDIO PUSH (MASTER CLOCK DRIVER)
    # =====================================================
    def push_audio(self, task_id, audio_path, duration):

        now = time.time()

        item = {
            "task_id": task_id,
            "audio_path": audio_path,
            "duration": duration,
            "start_ts": now,
            "end_ts": now + duration
        }

        with self.lock:
            self.audio_queue.append(item)
            self.timeline.setdefault(task_id, {})["audio"] = item

        self._emit("audio_sync", item)

    # =====================================================
    # 🎬 VIDEO PUSH (SLAVE CLOCK)
    # =====================================================
    def push_video(self, task_id, video_path, frame_count, fps=25):

        now = time.time()
        duration = frame_count / fps

        item = {
            "task_id": task_id,
            "video_path": video_path,
            "frames": frame_count,
            "fps": fps,
            "duration": duration,
            "start_ts": now,
            "end_ts": now + duration
        }

        with self.lock:
            self.video_queue.append(item)
            self.timeline.setdefault(task_id, {})["video"] = item

        self._emit("video_sync", item)

    # =====================================================
    # 📝 CAPTION STREAM
    # =====================================================
    def push_caption(self, task_id, text):

        item = {
            "task_id": task_id,
            "text": text,
            "ts": time.time()
        }

        with self.lock:
            self.caption_queue.append(item)
            self.timeline.setdefault(task_id, {})["caption"] = item

        self._emit("caption_sync", item)

    # =====================================================
    # 🎯 REAL SYNC ALIGNMENT (CORE)
    # =====================================================
    def align(self, task_id):

        data = self.timeline.get(task_id, {})

        audio = data.get("audio")
        video = data.get("video")

        if not audio or not video:
            return None

        drift = abs(audio["duration"] - video["duration"])

        sync_score = max(0.0, 1.0 - drift / max(audio["duration"], 1.0))

        result = {
            "task_id": task_id,

            "audio_duration": audio["duration"],
            "video_duration": video["duration"],

            "drift": drift,
            "sync_score": sync_score,

            # GPT-4o quality level
            "quality": (
                "perfect" if sync_score > 0.97 else
                "good" if sync_score > 0.85 else
                "desync"
            ),

            # timing alignment
            "audio_start": audio["start_ts"],
            "video_start": video["start_ts"],
        }

        self._emit("sync_result", result)

        return result

    # =====================================================
    # 🎬 FRAME SCHEDULER (REAL-TIME ENGINE)
    # =====================================================
    def _scheduler_loop(self):

        """
        🔥 核心：提前控制视频播放节奏（GPT-4o关键）
        """

        while self.scheduler_running:

            time.sleep(0.01)

            with self.lock:

                for task_id, data in self.timeline.items():

                    audio = data.get("audio")
                    video = data.get("video")

                    if not audio or not video:
                        continue

                    now = time.time()

                    # =========================
                    # 🎯 AUDIO DRIVEN CLOCK
                    # =========================
                    elapsed = now - audio["start_ts"]

                    expected_video_time = elapsed

                    # =========================
                    # 🎬 FRAME EMISSION CONTROL
                    # =========================
                    fps = video["fps"]
                    frame_interval = 1.0 / fps

                    frame_id = int(elapsed / frame_interval)

                    frame_event = {
                        "task_id": task_id,
                        "frame_id": frame_id,
                        "ts": now,
                        "video_path": video["video_path"]
                    }

                    self._emit("video_frame", frame_event)

    # =====================================================
    # 🎤 LIP SYNC CORRECTION (HOOK)
    # =====================================================
    def lip_sync_adjust(self, audio_duration, video_duration):

        ratio = audio_duration / max(video_duration, 0.001)

        if ratio > 1.05:
            return {"action": "slow_video", "factor": ratio}

        if ratio < 0.95:
            return {"action": "speed_up_video", "factor": 1 / ratio}

        return {"action": "perfect_sync", "factor": 1.0}

    # =====================================================
    # 🔒 GPU SYNC GATE
    # =====================================================
    def gpu_sync_gate(self, gpu_state: dict):

        video_busy = gpu_state.get("video_busy", False)
        voice_busy = gpu_state.get("voice_busy", False)

        # 防止同时抢GPU
        return not (video_busy and voice_busy)

    # =====================================================
    # 📡 EVENT SYSTEM
    # =====================================================
    def _emit(self, event_type, data):

        publish_event("sync_engine", {
            "type": event_type,
            "data": data,
            "ts": time.time()
        })
         

         # =====================================================
    # ✂️ SENTENCE TRIGGER (REALTIME PIPELINE CONTROL)
    # =====================================================
    def is_sentence_ready(self, text: str):

        """
        🎯 判断一句话是否可以触发 TTS / Video
        用于：
        - LLM token streaming
        - 实时数字人 pipeline
        """

        if not text:
            return False

        return any([
            text.endswith("。"),
            text.endswith("！"),
            text.endswith("？"),
            len(text) > 20
        ])


# =====================================================
# 🧪 TEST
# =====================================================
if __name__ == "__main__":

    sync = SyncEngine()

    task = "demo"

    sync.push_audio(task, "audio.wav", 3.5)
    sync.push_video(task, "video.mp4", 90, 25)
    sync.push_caption(task, "hello world")

    time.sleep(1)

    print(sync.align(task))
