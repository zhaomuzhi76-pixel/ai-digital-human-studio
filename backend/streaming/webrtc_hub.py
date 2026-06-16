import time
import threading
import queue
import uuid


class WebRTCHub:
    """
    🎥 AI直播 WebRTC 中枢 v3.2（稳定生产版）
    """

    def __init__(self):

        self.sessions = {}

        self.audio_streams = {}
        self.video_streams = {}
        self.text_streams = {}

        # broadcast（session隔离）
        self.broadcast_video = {}
        self.broadcast_text = {}

        self.lock = threading.Lock()

        print("[WebRTC-HUB] 🚀 v3.2 initialized")

    # =====================================================
    # SESSION
    # =====================================================
    def create_session(self, session_id=None):

        session_id = session_id or str(uuid.uuid4())

        with self.lock:

            self.sessions[session_id] = {
                "created_at": time.time(),
                "active": True,
                "mode": "idle"
            }

            self.audio_streams[session_id] = queue.Queue(maxsize=200)
            self.video_streams[session_id] = queue.Queue(maxsize=200)
            self.text_streams[session_id] = queue.Queue(maxsize=200)

            self.broadcast_video[session_id] = queue.Queue(maxsize=300)
            self.broadcast_text[session_id] = queue.Queue(maxsize=300)

        print(f"[WebRTC-HUB] session created: {session_id}")
        return session_id

    # =====================================================
    # MODE
    # =====================================================
    def set_mode(self, session_id, mode: str):

        if session_id in self.sessions:
            self.sessions[session_id]["mode"] = mode

    # =====================================================
    # AUDIO
    # =====================================================
    def push_audio(self, session_id, audio_chunk):

        q = self.audio_streams.get(session_id)
        if not q:
            return

        try:
            q.put_nowait({
                "type": "audio",
                "data": audio_chunk,
                "ts": time.time()
            })
        except queue.Full:
            pass

    # =====================================================
    # TEXT (主入口🔥)
    # =====================================================
    def push_text(self, session_id, text: str):

        self._push_text(session_id, text)

    # =====================================================
    # 🔥 COMPAT: push_subtitle（关键补丁）
    # =====================================================
    def push_subtitle(self, session_id, subtitle: dict):

        if isinstance(subtitle, dict):
            text = subtitle.get("text", "")
        else:
            text = str(subtitle)

        self._push_text(session_id, text)

    # =====================================================
    # INTERNAL TEXT PIPE
    # =====================================================
    def _push_text(self, session_id, text: str):

        if session_id not in self.text_streams:
            return

        msg = {
            "type": "subtitle",
            "text": text,
            "ts": time.time()
        }

        try:
            self.text_streams[session_id].put_nowait(msg)
        except queue.Full:
            pass

        try:
            self.broadcast_text[session_id].put_nowait(msg)
        except queue.Full:
            pass

    # =====================================================
    # VIDEO
    # =====================================================
    def push_video(self, session_id, frame):

        if session_id not in self.video_streams:
            return

        msg = {
            "type": "video",
            "frame": frame,
            "ts": time.time()
        }

        try:
            self.video_streams[session_id].put_nowait(msg)
        except queue.Full:
            pass

        try:
            self.broadcast_video[session_id].put_nowait(msg)
        except queue.Full:
            pass

    # =====================================================
    # POP AUDIO
    # =====================================================
    def pop_audio(self, session_id):
        try:
            return self.audio_streams[session_id].get_nowait()
        except:
            return None

    # =====================================================
    # POP TEXT
    # =====================================================
    def pop_text(self, session_id):

        try:
            return self.broadcast_text[session_id].get_nowait()
        except:
            pass

        try:
            return self.text_streams[session_id].get_nowait()
        except:
            return None

    # =====================================================
    # POP VIDEO
    # =====================================================
    def pop_video(self, session_id):

        try:
            return self.broadcast_video[session_id].get_nowait()
        except:
            pass

        try:
            return self.video_streams[session_id].get_nowait()
        except:
            return None

    # =====================================================
    # CLOSE
    # =====================================================
    def close_session(self, session_id):

        with self.lock:

            self.sessions.pop(session_id, None)
            self.audio_streams.pop(session_id, None)
            self.video_streams.pop(session_id, None)
            self.text_streams.pop(session_id, None)
            self.broadcast_video.pop(session_id, None)
            self.broadcast_text.pop(session_id, None)

        print(f"[WebRTC-HUB] session closed: {session_id}")

    # =====================================================
    # STATUS
    # =====================================================
    def status(self, session_id):
        return self.sessions.get(session_id, {"active": False})


# =====================================================
# GLOBAL
# =====================================================
webrtc_hub = WebRTCHub()
