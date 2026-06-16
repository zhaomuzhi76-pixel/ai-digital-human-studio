import os
import json
import uuid
from typing import Dict, Optional


# =====================================================
# 🎤 Voice Registry（工业级语音管理中心）
# =====================================================
class VoiceRegistry:

    def __init__(self):

        # =========================
        # 📦 内存存储（可后续换 Redis / DB）
        # =========================
        self.voices: Dict[str, dict] = {}

        # =========================
        # 📁 默认语音库
        # =========================
        self.default_voice_path = "/home/computer01/xiangmu02/ai_system/assets/default.wav"

        print("\n🎤 VoiceRegistry READY (voice_id manager)\n")

    # =====================================================
    # 🧠 注册 voice
    # =====================================================
    def register(self, voice_obj):

        voice_id = getattr(voice_obj, "voice_id", None) or str(uuid.uuid4())

        data = {
            "voice_id": voice_id,
            "provider": getattr(voice_obj, "provider", "xtts"),
            "audio_path": getattr(voice_obj, "audio_path", None),
            "embedding": getattr(voice_obj, "embedding", None),
            "tags": getattr(voice_obj, "tags", []),
            "created_at": __import__("time").time()
        }

        self.voices[voice_id] = data

        print(f"🎤 REGISTER VOICE: {voice_id}")

        return voice_id

    # =====================================================
    # 🔍 GET voice
    # =====================================================
    def get(self, voice_id: str) -> Optional[dict]:

        return self.voices.get(voice_id)

    # =====================================================
    # 🎯 resolve wav path（核心）
    # =====================================================
    def resolve_wav(self, voice_id: str) -> str:

        """
        👉 worker_voice_clone / XTTS 专用
        """

        if not voice_id:
            return self.default_voice_path

        voice = self.voices.get(voice_id)

        if not voice:
            print(f"⚠️ voice_id not found: {voice_id}")
            return self.default_voice_path

        path = voice.get("audio_path")

        if path and os.path.exists(path):
            return path

        return self.default_voice_path

    # =====================================================
    # 📋 list voices
    # =====================================================
    def list_by_user(self, user_id: str):

        return [
            v for v in self.voices.values()
        ]

    # =====================================================
    # ❌ delete voice
    # =====================================================
    def delete(self, voice_id: str):

        if voice_id in self.voices:
            del self.voices[voice_id]
            print(f"🗑️ DELETE VOICE: {voice_id}")
