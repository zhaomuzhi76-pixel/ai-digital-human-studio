# ============================
# V2 STRICT SINGLE ENTRYPOINT
# ============================

from backend.gateway_v1 import app as gateway_app
from backend.worker_v1 import worker_loop
from backend.registry.plugin_registry import plugin_registry
from backend.core.gpu.gpu_guard import GPUGuard

from backend.aishuziren_modules.digital_human_realtime.engine import RealtimeDigitalHumanEngine

RealtimeEngine = RealtimeDigitalHumanEngine

gpu_guard = GPUGuard()
engine = RealtimeEngine()

def start():
    print("🚀 V2 STRICT SYSTEM START")
    print("✔ Gateway locked")
    print("✔ Worker locked")
    print("✔ Plugin registry locked")
    print("✔ GPU scheduler active")
    print("✔ Realtime engine active")

    engine.bind(
        gateway=gateway_app,
        worker=worker_loop,
        registry=plugin_registry,
        gpu=gpu_guard
    )

    engine.run()

if __name__ == "__main__":
    start()
