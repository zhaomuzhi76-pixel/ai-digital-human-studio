import json
import time
import asyncio
from typing import Dict, Any, Callable, Optional

import redis.asyncio as redis


# =====================================================
# 🚀 Redis Event Bus (Production Grade)
# =====================================================
class RedisEventBus:

    def __init__(
        self,
        redis_url: str = "redis://127.0.0.1:6379/0",
        channel_prefix: str = "event_bus"
    ):

        self.redis_url = redis_url
        self.channel_prefix = channel_prefix

        self.redis: Optional[redis.Redis] = None
        self.pubsub: Optional[redis.client.PubSub] = None

        self.subscribers: list[Callable[[Dict[str, Any]], Any]] = []

        print("\n📡 ================================")
        print("📡 Redis EventBus (PRODUCTION)")
        print("📡 pub/sub cross-process enabled")
        print("📡 ================================\n")

    # =================================================
    # 🔌 connect redis
    # =================================================
    async def connect(self):
        self.redis = redis.from_url(self.redis_url, decode_responses=True)
        self.pubsub = self.redis.pubsub()
        print("📡 Redis connected")

    # =================================================
    # 📌 channel
    # =================================================
    def _channel(self, task_id: str) -> str:
        return f"{self.channel_prefix}:{task_id}"

    # =================================================
    # 📤 async publish (标准API)
    # =================================================
    async def publish(self, task_id: str, event: Dict[str, Any]):

        if not self.redis:
            raise RuntimeError("RedisEventBus not connected")

        packet = {
            "task_id": task_id,
            "timestamp": time.time(),
            "event": event
        }

        channel = self._channel(task_id)

        await self.redis.publish(
            channel,
            json.dumps(packet, ensure_ascii=False)
        )

        print("\n📡 [REDIS PUBLISH]")
        print(f"channel = {channel}")
        print(json.dumps(packet, ensure_ascii=False, indent=2))

    # =================================================
    # 🚀🔥 新增：sync publish（worker专用，关键）
    # =================================================
    def publish_sync(self, task_id: str, event: Dict[str, Any]):
        """
        worker / sync code 使用
        不需要 await
        """

        try:
            if not self.redis:
                # lazy init fallback
                self.redis = redis.from_url(self.redis_url, decode_responses=True)

            packet = {
                "task_id": task_id,
                "timestamp": time.time(),
                "event": event
            }

            channel = self._channel(task_id)

            # 直接创建 asyncio task（兼容 worker）
            loop = asyncio.get_event_loop()

            if loop.is_running():
                asyncio.create_task(
                    self.redis.publish(
                        channel,
                        json.dumps(packet, ensure_ascii=False)
                    )
                )
            else:
                loop.run_until_complete(
                    self.redis.publish(
                        channel,
                        json.dumps(packet, ensure_ascii=False)
                    )
                )

            print("\n📡 [SYNC REDIS PUBLISH]")
            print(f"channel = {channel}")
            print(json.dumps(packet, ensure_ascii=False, indent=2))

        except Exception as e:
            print("❌ publish_sync error:", e)

    # =================================================
    # 📡 subscribe (ws server)
    # =================================================
    async def subscribe(self, task_id: str):

        if not self.pubsub:
            raise RuntimeError("RedisEventBus not connected")

        channel = self._channel(task_id)

        await self.pubsub.subscribe(channel)

        print(f"📡 subscribed channel: {channel}")

    # =================================================
    # 👂 listener loop
    # =================================================
    async def listen(self):

        if not self.pubsub:
            raise RuntimeError("RedisEventBus not connected")

        print("📡 Redis listener started")

        async for msg in self.pubsub.listen():

            if msg["type"] != "message":
                continue

            try:
                packet = json.loads(msg["data"])

                for handler in self.subscribers:
                    try:
                        if asyncio.iscoroutinefunction(handler):
                            await handler(packet)
                        else:
                            handler(packet)
                    except Exception as e:
                        print("❌ handler error:", e)

            except Exception as e:
                print("❌ parse error:", e)

    # =================================================
    # 🔗 register handler
    # =================================================
    def register(self, handler: Callable[[Dict[str, Any]], Any]):
        self.subscribers.append(handler)
        print("📡 handler registered")


# =====================================================
# 🌍 global instance
# =====================================================
redis_event_bus = RedisEventBus()


# =====================================================
# 🚀 async API
# =====================================================
async def publish_event(task_id: str, event: Dict[str, Any]):
    await redis_event_bus.publish(task_id, event)


# =====================================================
# 🚀 sync API（🔥你worker必须用这个）
# =====================================================
def publish_event_sync(task_id: str, event: Dict[str, Any]):
    redis_event_bus.publish_sync(task_id, event)


# =====================================================
# 🚀 subscribe API
# =====================================================
async def subscribe_task(task_id: str):
    await redis_event_bus.subscribe(task_id)


# =====================================================
# 🚀 handler register
# =====================================================
def register_handler(handler):
    redis_event_bus.register(handler)
