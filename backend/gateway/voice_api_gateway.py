import uuid
import time
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from typing import Dict, Any

# =========================
# CORE ROUTERS
# =========================
from backend.core.runtime.redis_event_bus import redis_event_bus
from backend.llm.llm_router import llm_router
from backend.voice.voice_router import voice_router
from backend.sync.sync_engine import SyncEngine
from backend.aishuziren_modules.digital_human_realtime.engine import RealtimeDigitalHumanEngine


# =========================================================
# 🚀 APP
# =========================================================
app = FastAPI(title="REALTIME DIGITAL HUMAN GATEWAY")

sync_engine = SyncEngine()
dh_engine = RealtimeDigitalHumanEngine()


# =========================================================
# 🧠 SESSION
# =========================================================
class SessionManager:

    def __init__(self):
        self.ws_map: Dict[str, WebSocket] = {}

    def add(self, sid, ws):
        self.ws_map[sid] = ws

    def remove(self, sid):
        self.ws_map.pop(sid, None)


sessions = SessionManager()


# =========================================================
# 🔥 EVENT WRAPPER (Redis Pub/Sub)
# =========================================================
def emit(session_id: str, event: dict):

    """
    🔥 统一事件出口：
    原来：event_bus (内存)
    现在：redis_event_bus (跨进程)
    """

    try:
        redis_event_bus.publish(session_id, event)
    except Exception as e:
        print("⚠️ redis_event_bus publish failed:", e)


# =========================================================
# 🚀 REALTIME STREAM GATEWAY
# =========================================================
@app.websocket("/realtime/stream")
async def realtime_stream(ws: WebSocket):

    await ws.accept()

    session_id = str(uuid.uuid4())
    sessions.add(session_id, ws)

    print(f"\n🔌 NEW SESSION: {session_id}\n")

    try:

        while True:

            req = await ws.receive_json()

            text = req.get("text", "")

            # =====================================================
            # ⭐ FRONTEND CONTROL
            # =====================================================
            llm_provider = req.get("llm_provider", "qwen_local")
            llm_model = req.get("llm_model")

            tts_provider = req.get("tts_provider", "xtts_local")
            voice_id = req.get("voice_id")

            video_provider = req.get("video_provider", "sadtalker")
            mode = req.get("mode", "avatar")

            workflow_id = str(uuid.uuid4())

            start_msg = {
                "type": "start",
                "workflow_id": workflow_id,
                "ts": time.time()
            }

            await ws.send_json(start_msg)
            emit(session_id, start_msg)

            buffer = ""

            # =================================================
            # 1️⃣ LLM STREAM
            # =================================================
            async for token, ts in llm_router.stream_with_timestamp(
                text,
                provider=llm_provider,
                model=llm_model
            ):

                buffer += token

                msg = {
                    "type": "llm_token",
                    "text": token,
                    "buffer": buffer,
                    "provider": llm_provider,
                    "model": llm_model,
                    "ts": ts
                }

                await ws.send_json(msg)
                emit(session_id, msg)

                # =========================
                # sentence detection
                # =========================
                if sync_engine.is_sentence_ready(buffer):

                    sentence = buffer.strip()
                    buffer = ""

                    step_id = str(uuid.uuid4())

                    # =================================================
                    # 2️⃣ TTS STREAM
                    # =================================================
                    audio_result = await voice_router.stream_generate(
                        text=sentence,
                        provider=tts_provider,
                        voice_id=voice_id,
                        speaker_id=voice_id
                    )

                    audio_msg = {
                        "type": "audio_ready",
                        "audio": audio_result["audio_path"],
                        "duration": audio_result["duration"],
                        "provider": tts_provider,
                        "voice_id": voice_id,
                        "step_id": step_id,
                        "ts": audio_result["ts"]
                    }

                    await ws.send_json(audio_msg)
                    emit(session_id, audio_msg)

                    # =================================================
                    # 3️⃣ VIDEO STREAM
                    # =================================================
                    if mode == "avatar":

                        async for frame in dh_engine.stream(
                            audio_path=audio_result["audio_path"],
                            text=sentence,
                            duration=audio_result["duration"],
                            provider=video_provider,
                            voice_id=voice_id
                        ):

                            frame_msg = {
                                "type": "video_frame",
                                "frame": frame,
                                "provider": video_provider,
                                "step_id": step_id,
                                "ts": time.time()
                            }

                            await ws.send_json(frame_msg)
                            emit(session_id, frame_msg)

            # =================================================
            # flush buffer
            # =================================================
            if buffer.strip():

                audio_result = await voice_router.stream_generate(
                    text=buffer,
                    provider=tts_provider,
                    voice_id=voice_id,
                    speaker_id=voice_id
                )

                final_audio_msg = {
                    "type": "final_audio",
                    "audio": audio_result["audio_path"],
                    "provider": tts_provider
                }

                await ws.send_json(final_audio_msg)
                emit(session_id, final_audio_msg)

            # =================================================
            # DONE
            # =================================================
            done_msg = {
                "type": "done",
                "workflow_id": workflow_id,
                "llm_provider": llm_provider,
                "tts_provider": tts_provider,
                "video_provider": video_provider,
                "ts": time.time()
            }

            await ws.send_json(done_msg)
            emit(session_id, done_msg)

    except WebSocketDisconnect:
        sessions.remove(session_id)
        print(f"❌ SESSION CLOSED: {session_id}")

    except Exception as e:

        err = {
            "type": "error",
            "message": str(e),
            "session_id": session_id,
            "ts": time.time()
        }

        try:
            await ws.send_json(err)
        except:
            pass

        emit(session_id, err)
        sessions.remove(session_id)

        print("❌ GATEWAY ERROR:", str(e))
