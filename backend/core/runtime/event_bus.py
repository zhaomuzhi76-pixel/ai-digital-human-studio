import asyncio
from typing import Any, Dict, Callable

from backend.core.runtime.redis_event_bus import redis_event_bus


# =====================================================
# 🌐 EVENT BUS CORE (COMPAT + REDIS BACKEND)
# =====================================================
class EventBusCompat:

    def __init__(self):
        # ws / debug handlers
        self.handlers: Dict[str, Callable] = {}

        # ws_server / gateway 用
        self.loop = None

    # =================================================
    # 📡 register handler (ws bridge / debug)
    # =================================================
    def register(self, name: str, handler: Callable):

        self.handlers[name] = handler
        print(f"📡 client registered: {name}")

    # =================================================
    # 🚀 SYNC publish (worker 用)
    # =================================================
    def publish(self, task_id: str, event: Dict[str, Any]):

        """
        worker / sync engine 调用入口
        """

        try:
            # 优先 async 方式推 Redis
            try:
                asyncio.run(redis_event_bus.publish(task_id, event))
            except RuntimeError:
                # already running loop
                loop = asyncio.get_event_loop()
                loop.create_task(redis_event_bus.publish(task_id, event))

        except Exception as e:
            print("❌ event_bus publish error:", e)

    # =================================================
    # 🚀 ASYNC publish (gateway / engine)
    # =================================================
    async def publish_async(self, task_id: str, event: Dict[str, Any]):

        await redis_event_bus.publish(task_id, event)

    # =================================================
    # 📡 dispatch (ws bridge -> memory handlers)
    # =================================================
    def dispatch(self, packet: Dict[str, Any]):

        for name, handler in self.handlers.items():

            try:
                if self.loop and self.loop.is_running():

                    asyncio.run_coroutine_threadsafe(
                        handler(packet),
                        self.loop
                    )
                else:
                    handler(packet)

            except Exception as e:
                print(f"❌ handler error [{name}]:", e)


# =====================================================
# 🌐 GLOBAL INSTANCE (🔥关键修复点)
# =====================================================
event_bus = EventBusCompat()


# =====================================================
# 🚀 PUBLIC API (保持你所有旧代码兼容)
# =====================================================

def publish_event(task_id: str, event: Dict[str, Any]):
    """
    ⭐ worker / gateway / engine 全部用这个
    """
    event_bus.publish(task_id, event)


def register(name: str, handler: Callable):
    event_bus.register(name, handler)


def set_loop(loop):
    event_bus.loop = loop


def dispatch(packet: Dict[str, Any]):
    event_bus.dispatch(packet)


def get_event_bus():
    return event_bus
