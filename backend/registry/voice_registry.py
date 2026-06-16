import uuid
import time
import json
import os
from typing import List, Dict, Optional


# =========================================================
# 🎤 Voice Asset Model（语音资产标准结构）
# =========================================================
class VoiceAsset:

    def __init__(
        self,
        voice_id: str = None,
        user_id: str = "",
        embedding: dict = None,
        provider: str = "xtts",
        audio_path: str = "",
        tags: list = None,
        meta: dict = None,
        created_at: float = None
    ):

        self.voice_id = voice_id or str(uuid.uuid4())
        self.user_id = user_id

        # 🎧 声音 embedding（可以是向量 / 云ID / 文件路径）
        self.embedding = embedding or {}

        # 🧠 来源模型
        self.provider = provider

        # 🎵 原始音频（用于复训 / 迁移）
        self.audio_path = audio_path

        # 🏷️ 标签（SaaS核心能力）
        self.tags = tags or []

        # 📦 扩展字段（情绪 / 风格 / 语言）
        self.meta = meta or {}

        # ⏱️ 创建时间
        self.created_at = created_at or time.time()

    def to_dict(self):
        return {
            "voice_id": self.voice_id,
            "user_id": self.user_id,
            "embedding": self.embedding,
            "provider": self.provider,
            "audio_path": self.audio_path,
            "tags": self.tags,
            "meta": self.meta,
            "created_at": self.created_at
        }

    @staticmethod
    def from_dict(data: dict):
        return VoiceAsset(**data)


# =========================================================
# 🧠 Voice Registry Engine（语音资产中台）
# =========================================================
class VoiceRegistry:

    def __init__(self, db_path="/tmp/voice_registry.json"):

        self.db_path = db_path

        # 🧠 内存缓存（高性能查询）
        self.cache: Dict[str, VoiceAsset] = {}

        self._load()

    # =========================================================
    # 📥 load DB
    # =========================================================
    def _load(self):

        if not os.path.exists(self.db_path):
            return

        try:
            with open(self.db_path, "r") as f:
                data = json.load(f)

            for item in data:
                asset = VoiceAsset.from_dict(item)
                self.cache[asset.voice_id] = asset

        except Exception as e:
            print("⚠️ VoiceRegistry load failed:", e)

    # =========================================================
    # 💾 save DB
    # =========================================================
    def _save(self):

        try:
            data = [v.to_dict() for v in self.cache.values()]

            with open(self.db_path, "w") as f:
                json.dump(data, f, indent=2)

        except Exception as e:
            print("⚠️ VoiceRegistry save failed:", e)

    # =========================================================
    # ➕ register voice asset
    # =========================================================
    def register(self, asset: VoiceAsset):

        self.cache[asset.voice_id] = asset
        self._save()

        return asset.voice_id

    # =========================================================
    # 🔍 get by id
    # =========================================================
    def get(self, voice_id: str) -> Optional[VoiceAsset]:

        return self.cache.get(voice_id)

    # =========================================================
    # 👤 list user voices
    # =========================================================
    def list_by_user(self, user_id: str) -> List[VoiceAsset]:

        return [
            v for v in self.cache.values()
            if v.user_id == user_id
        ]

    # =========================================================
    # 🏷️ tag search（SaaS核心能力）
    # =========================================================
    def search_by_tag(self, tag: str) -> List[VoiceAsset]:

        return [
            v for v in self.cache.values()
            if tag in v.tags
        ]

    # =========================================================
    # 🧠 provider filter（多模型关键）
    # =========================================================
    def list_by_provider(self, provider: str) -> List[VoiceAsset]:

        return [
            v for v in self.cache.values()
            if v.provider == provider
        ]

    # =========================================================
    # ✏️ update voice
    # =========================================================
    def update(self, voice_id: str, **kwargs):

        asset = self.cache.get(voice_id)

        if not asset:
            return False

        for k, v in kwargs.items():
            if hasattr(asset, k):
                setattr(asset, k, v)

        self._save()
        return True

    # =========================================================
    # ❌ delete voice
    # =========================================================
    def delete(self, voice_id: str):

        if voice_id in self.cache:
            del self.cache[voice_id]
            self._save()
            return True

        return False

    # =========================================================
    # 📊 stats (SaaS分析用)
    # =========================================================
    def stats(self):

        providers = {}
        users = set()

        for v in self.cache.values():

            providers[v.provider] = providers.get(v.provider, 0) + 1
            users.add(v.user_id)

        return {
            "total_voices": len(self.cache),
            "total_users": len(users),
            "provider_stats": providers
        }


# =========================================================
# 🧪 Test
# =========================================================
if __name__ == "__main__":

    registry = VoiceRegistry()

    asset = VoiceAsset(
        user_id="user_001",
        provider="xtts",
        audio_path="/tmp/demo.wav",
        tags=["default", "male", "news"]
    )

    voice_id = registry.register(asset)

    print("Created voice_id:", voice_id)

    print("Stats:", registry.stats())
