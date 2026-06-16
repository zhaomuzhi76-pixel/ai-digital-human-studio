import uuid
import time

from backend.llm.llm_router import llm_stream
from backend.core.runtime.event_bus import publish_event

from backend.aishuziren_modules.digital_human_realtime.sync_engine import SyncEngine


# =====================================================
# 🎬 REALTIME SYNC TIMELINE ENGINE (FINAL STABLE)
# =====================================================
class TimelineEngine:

    def __init__(self):

        self.sync = SyncEngine()

        print("\n🧠 Timeline Engine SYNC READY (STABLE MODE)\n")

    # =====================================================
    # 🚀 MAIN ENTRY
    # =====================================================
    def run(
        self,
        text,
        client_id,

        llm_provider="qwen_local",
        llm_model="qwen2.5:7b",

        tts_provider="xtts",
        video_provider="sadtalker",

        speaker_id=None
    ):

        workflow_id = str(uuid.uuid4())
        start_ts = time.time()

        # =========================
        # INIT WORKFLOW (FIXED)
        # =========================
        self.sync.timeline_map[workflow_id] = {
            "start_ts": start_ts
        }

        publish_event(client_id, {
            "type": "timeline_start",
            "workflow_id": workflow_id,
            "ts": start_ts
        })

        buffer = ""

        # =====================================================
        # 1️⃣ LLM STREAM
        # =====================================================
        stream = llm_stream(text, llm_provider, llm_model)

        if not stream:
            raise RuntimeError("LLM stream failed")

        # =====================================================
        # 2️⃣ TOKEN LOOP (REALTIME)
        # =====================================================
        for token in stream:

            buffer += token
            now = time.time()

            # =========================
            # CAPTION STREAM
            # =========================
            self.sync.push_caption(workflow_id, buffer)

            publish_event(client_id, {
                "type": "caption_stream",
                "text": buffer,
                "delta": token,
                "workflow_id": workflow_id,
                "ts": now
            })

            # =========================
            # SENTENCE SPLIT
            # =========================
            if self._is_sentence_end(buffer):

                sentence = buffer.strip()
                buffer = ""

                if sentence:

                    self._process_sentence(
                        sentence,
                        client_id,
                        workflow_id,
                        tts_provider,
                        video_provider,
                        speaker_id
                    )

        # flush last buffer
        if buffer.strip():

            self._process_sentence(
                buffer,
                client_id,
                workflow_id,
                tts_provider,
                video_provider,
                speaker_id
            )

        # =====================================================
        # FINAL SYNC ALIGNMENT
        # =====================================================
        result = self.sync.align(workflow_id)

        publish_event(client_id, {
            "type": "timeline_done",
            "workflow_id": workflow_id,
            "sync": result,
            "ts": time.time()
        })

        print("🏁 SYNC TIMELINE DONE")

    # =====================================================
    # 🔥 SENTENCE PIPELINE
    # =====================================================
    def _process_sentence(
        self,
        sentence,
        client_id,
        workflow_id,
        tts_provider,
        video_provider,
        speaker_id
    ):

        step_id = f"{workflow_id}_{uuid.uuid4().hex[:6]}"

        ts = time.time()

        # =========================
        # CAPTION FINAL
        # =========================
        self.sync.push_caption(workflow_id, sentence)

        publish_event(client_id, {
            "type": "caption_final",
            "text": sentence,
            "step_id": step_id,
            "ts": ts
        })

        # =========================
        # AUDIO GENERATION (SYNC RECORD)
        # =========================
        audio_path = self._fake_tts(sentence, step_id)

        audio_duration = max(1.0, len(sentence) * 0.08)

        self.sync.push_audio(
            workflow_id,
            audio_path,
            audio_duration
        )

        publish_event(client_id, {
            "type": "audio_ready",
            "audio": audio_path,
            "duration": audio_duration,
            "step_id": step_id,
            "ts": time.time()
        })

        # =========================
        # VIDEO GENERATION (SYNC)
        # =========================
        frame_count = int(audio_duration * 25)

        video_path = self._fake_video(step_id)

        self.sync.push_video(
            workflow_id,
            video_path,
            frame_count,
            fps=25
        )

        publish_event(client_id, {
            "type": "video_ready",
            "video": video_path,
            "step_id": step_id,
            "ts": time.time()
        })

        # =========================
        # SYNC ALIGNMENT CHECK
        # =========================
        self.sync.align(workflow_id)

    # =====================================================
    # 🎤 FAKE TTS (replace with real worker later)
    # =====================================================
    def _fake_tts(self, text, step_id):
        return f"/tmp/audio_{step_id}.wav"

    # =====================================================
    # 🎬 FAKE VIDEO (replace with worker_video)
    # =====================================================
    def _fake_video(self, step_id):
        return f"/tmp/video_{step_id}.mp4"

    # =====================================================
    # ✂️ sentence detect
    # =====================================================
    def _is_sentence_end(self, text):

        return any([
            text.endswith("。"),
            text.endswith("！"),
            text.endswith("？"),
            len(text) > 25
        ])
