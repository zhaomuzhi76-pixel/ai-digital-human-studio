# backend/gateway/ws_gateway.py
"""
WebSocket Gateway Server (FastAPI 版本)
端口: 8001
功能: WebSocket 实时通信服务
支持 AI 视频生成消息订阅
"""

import asyncio
import json
import uuid
import time
import os
from typing import Dict, Set, Optional, Any
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import uvicorn

# =====================================================
# 导入原有的 event_bus
# =====================================================
try:
    from backend.core.runtime.event_bus import event_bus
    EVENT_BUS_AVAILABLE = True
    print("✅ EventBus connected")
except ImportError as e:
    EVENT_BUS_AVAILABLE = False
    print(f"⚠️ EventBus not available: {e}")

# =====================================================
# Redis 支持（可选）
# =====================================================
try:
    import redis
    REDIS_AVAILABLE = True
    print("✅ Redis available")
except ImportError:
    REDIS_AVAILABLE = False
    print("⚠️ Redis not available")


# =====================================================
# 请求/响应模型
# =====================================================
class BroadcastMessage(BaseModel):
    message: dict
    exclude_client: Optional[str] = None


class SubscribeRequest(BaseModel):
    task_id: str


# =====================================================
# 🌐 WS Connection Manager
# =====================================================
class WSConnectionManager:
    """WebSocket 连接管理器 - 保持原有逻辑"""

    def __init__(self):
        self.clients: Dict[str, WebSocket] = {}
        self.task_subscribers: Dict[str, Set[str]] = {}
        self.last_heartbeat: Dict[str, float] = {}
        self.loop = None
        self.redis_client = None

        # 初始化 Redis 连接
        if REDIS_AVAILABLE:
            try:
                self.redis_client = redis.Redis(
                    host='localhost',
                    port=6379,
                    db=0,
                    decode_responses=True
                )
                print("✅ Redis client connected")
            except Exception as e:
                print(f"⚠️ Redis connection failed: {e}")
                self.redis_client = None

        print("🧠 WSConnectionManager init done")

    async def connect(self, websocket: WebSocket, client_id: str):
        """接受新的 WebSocket 连接"""
        await websocket.accept()
        self.clients[client_id] = websocket
        self.last_heartbeat[client_id] = time.time()
        print(f"🔌 Client connected: {client_id} (total: {len(self.clients)})")

        # 发送连接确认
        await self.send(client_id, {
            "type": "connected",
            "client_id": client_id,
            "timestamp": time.time(),
            "server": "ws_gateway",
            "version": "1.0.0"
        })

    def disconnect(self, client_id: str):
        """断开 WebSocket 连接"""
        # 移除客户端
        self.clients.pop(client_id, None)
        self.last_heartbeat.pop(client_id, None)

        # 从所有订阅中移除
        for task_id in list(self.task_subscribers.keys()):
            self.task_subscribers[task_id].discard(client_id)

            # 如果订阅集为空，删除该任务
            if not self.task_subscribers[task_id]:
                del self.task_subscribers[task_id]

        print(f"❌ Client disconnected: {client_id} (total: {len(self.clients)})")

    async def send(self, client_id: str, msg: dict):
        """发送消息到指定客户端"""
        ws = self.clients.get(client_id)
        if not ws:
            return False

        try:
            await ws.send_json(msg)
            return True
        except Exception as e:
            print(f"❌ Send error to {client_id}: {e}")
            self.disconnect(client_id)
            return False

    async def broadcast(self, message: dict, exclude: str = None):
        """广播消息到所有客户端"""
        disconnected = []

        for client_id, ws in self.clients.items():
            if client_id == exclude:
                continue

            try:
                await ws.send_json(message)
            except Exception:
                disconnected.append(client_id)

        # 清理断开的连接
        for client_id in disconnected:
            self.disconnect(client_id)

        return len(self.clients) - len(disconnected)

    def subscribe(self, client_id: str, task_id: str):
        """订阅任务更新"""
        if not task_id:
            print("⚠️ Empty task_id, ignoring subscribe")
            return False

        # 确保客户端存在
        if client_id not in self.clients:
            print(f"⚠️ Client {client_id} not found, cannot subscribe")
            return False

        self.task_subscribers.setdefault(task_id, set()).add(client_id)
        print(f"📌 Subscribe: {client_id} -> {task_id}")
        return True

    def unsubscribe(self, client_id: str, task_id: str):
        """取消订阅"""
        if task_id in self.task_subscribers:
            self.task_subscribers[task_id].discard(client_id)
            print(f"📌 Unsubscribe: {client_id} -> {task_id}")
            return True
        return False

    async def handle_event(self, packet: dict):
        """处理 EventBus 事件并转发给订阅者"""
        print(f"📥 WS handle event: {packet}")

        # 兼容不同的消息格式
        event = packet.get("event") or packet
        task_id = event.get("task_id")

        if not task_id:
            print("⚠️ Event missing task_id:", event)
            return

        # 构建转发消息
        msg = {
            "type": event.get("type", "event"),
            "task_id": task_id,
            "data": event,
            "timestamp": time.time()
        }

        # 获取订阅该任务的客户端
        subscribers = self.task_subscribers.get(task_id, set())

        if not subscribers:
            print(f"⚠️ No subscribers for task_id={task_id}")
            return

        # 发送给所有订阅者
        delivered = 0
        for client_id in list(subscribers):
            if await self.send(client_id, msg):
                delivered += 1

        print(f"📡 Event delivered: task_id={task_id}, subscribers={len(subscribers)}, delivered={delivered}")

    async def heartbeat_loop(self):
        """心跳检测循环"""
        while True:
            await asyncio.sleep(10)

            now = time.time()
            timeout_clients = []

            for client_id, last_heartbeat in self.last_heartbeat.items():
                if now - last_heartbeat > 60:  # 60秒超时
                    timeout_clients.append(client_id)

            for client_id in timeout_clients:
                print(f"💀 Heartbeat timeout: {client_id}")
                self.disconnect(client_id)

    def update_heartbeat(self, client_id: str):
        """更新心跳时间"""
        if client_id in self.last_heartbeat:
            self.last_heartbeat[client_id] = time.time()

    def get_stats(self) -> dict:
        """获取连接统计"""
        return {
            "total_connections": len(self.clients),
            "active_subscriptions": len(self.task_subscribers),
            "clients": list(self.clients.keys()),
            "subscriptions": {
                task_id: list(subscribers)
                for task_id, subscribers in self.task_subscribers.items()
            },
            "redis_available": self.redis_client is not None,
            "event_bus_available": EVENT_BUS_AVAILABLE
        }


# =====================================================
# EventBus 桥接（保持原有逻辑）
# =====================================================
def start_event_bridge(manager: WSConnectionManager):
    """启动 EventBus 桥接，将事件转发到 WebSocket 客户端"""
    if not EVENT_BUS_AVAILABLE:
        print("⚠️ EventBus not available, bridge not started")
        return

    # 获取或创建事件循环
    try:
        loop = asyncio.get_running_loop()
        manager.loop = loop
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        manager.loop = loop

    print("📡 EventBus bridge INIT")

    def handler(packet):
        """EventBus 事件处理器"""
        try:
            if manager.loop and manager.loop.is_running():
                print(f"📡 Bridge received event: {packet.get('event', {}).get('type', 'unknown')}")

                # 将事件转发到 WebSocket 管理器
                asyncio.run_coroutine_threadsafe(
                    manager.handle_event(packet),
                    manager.loop
                )
            else:
                print("⚠️ Event loop not ready")
        except Exception as e:
            print(f"❌ Bridge error: {e}")

    # 注册到 EventBus
    try:
        event_bus.register("ws_bridge", handler)
        print("✅ EventBus bridge connected")
    except Exception as e:
        print(f"❌ Failed to register bridge: {e}")


# =====================================================
# AI 视频消息订阅（新增）
# =====================================================
async def subscribe_ai_video_messages(manager: WSConnectionManager):
    """订阅 AI 视频生成的消息并推送给订阅者"""
    if not manager.redis_client:
        print("⚠️ Redis 不可用，无法订阅 AI 视频消息")
        return
    
    pubsub = manager.redis_client.pubsub()
    pubsub.subscribe("ws:video")
    
    print("📡 已订阅 AI 视频消息频道: ws:video")
    
    for message in pubsub.listen():
        if message["type"] == "message":
            try:
                data = json.loads(message["data"])
                task_id = data.get("task_id")
                msg_type = data.get("type")
                
                if not task_id:
                    continue
                
                # 查找订阅该任务的客户端
                subscribers = manager.task_subscribers.get(task_id, set())
                
                if subscribers:
                    # 推送消息给订阅者
                    push_msg = {
                        "type": msg_type,
                        "task_id": task_id,
                        "data": data.get("data", {}),
                        "timestamp": time.time()
                    }
                    
                    for client_id in subscribers:
                        await manager.send(client_id, push_msg)
                    
                    print(f"📡 推送AI视频消息: task_id={task_id}, type={msg_type}, subscribers={len(subscribers)}")
            except Exception as e:
                print(f"处理AI视频消息失败: {e}")


# =====================================================
# 创建 FastAPI 应用
# =====================================================
app = FastAPI(
    title="WebSocket Gateway",
    description="WebSocket 实时通信网关 - 支持任务订阅和事件推送",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局连接管理器
manager = WSConnectionManager()


# =====================================================
# HTTP 端点
# =====================================================
@app.get("/")
async def root():
    """根路径"""
    return {
        "service": "WebSocket Gateway",
        "version": "1.0.0",
        "status": "running",
        "port": 8001,
        "websocket_endpoint": "/ws",
        "endpoints": {
            "docs": "/docs",
            "health": "/health",
            "stats": "/stats",
            "broadcast": "/broadcast",
            "websocket": "ws://localhost:8001/ws"
        }
    }


@app.get("/health")
async def health():
    """健康检查"""
    return {
        "status": "healthy",
        "service": "websocket_gateway",
        "version": "1.0.0",
        "active_connections": len(manager.clients),
        "event_bus_available": EVENT_BUS_AVAILABLE,
        "redis_available": REDIS_AVAILABLE,
        "timestamp": time.time()
    }


@app.get("/stats")
async def get_stats():
    """获取连接统计"""
    return manager.get_stats()


@app.post("/broadcast")
async def broadcast_message(broadcast: BroadcastMessage):
    """广播消息到所有连接的客户端"""
    count = await manager.broadcast(broadcast.message, broadcast.exclude_client)
    return {
        "status": "broadcasted",
        "message": broadcast.message,
        "clients_reached": count,
        "excluded": broadcast.exclude_client
    }


@app.post("/push/{task_id}")
async def push_to_subscribers(task_id: str, data: dict):
    """手动推送消息到订阅者"""
    subscribers = manager.task_subscribers.get(task_id, set())

    if not subscribers:
        return {
            "status": "no_subscribers",
            "task_id": task_id,
            "message": "No subscribers for this task"
        }

    msg = {
        "type": "push",
        "task_id": task_id,
        "data": data,
        "timestamp": time.time()
    }

    delivered = 0
    for client_id in list(subscribers):
        if await manager.send(client_id, msg):
            delivered += 1

    return {
        "status": "pushed",
        "task_id": task_id,
        "subscribers": len(subscribers),
        "delivered": delivered
    }


@app.delete("/client/{client_id}")
async def disconnect_client(client_id: str):
    """强制断开客户端连接"""
    if client_id in manager.clients:
        manager.disconnect(client_id)
        return {"status": "disconnected", "client_id": client_id}
    else:
        raise HTTPException(status_code=404, detail=f"Client {client_id} not found")


# =====================================================
# WebSocket 端点
# =====================================================
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 连接端点"""
    client_id = str(uuid.uuid4())

    await manager.connect(websocket, client_id)

    try:
        while True:
            # 接收消息
            data = await websocket.receive_json()
            msg_type = data.get("type")

            print(f"📥 Received from {client_id}: {msg_type}")

            # 订阅任务
            if msg_type == "subscribe":
                task_id = data.get("task_id")
                if manager.subscribe(client_id, task_id):
                    await manager.send(client_id, {
                        "type": "subscribed",
                        "task_id": task_id,
                        "success": True,
                        "timestamp": time.time()
                    })
                else:
                    await manager.send(client_id, {
                        "type": "error",
                        "error": f"Failed to subscribe to {task_id}",
                        "task_id": task_id,
                        "timestamp": time.time()
                    })

            # 取消订阅
            elif msg_type == "unsubscribe":
                task_id = data.get("task_id")
                if manager.unsubscribe(client_id, task_id):
                    await manager.send(client_id, {
                        "type": "unsubscribed",
                        "task_id": task_id,
                        "success": True,
                        "timestamp": time.time()
                    })
                else:
                    await manager.send(client_id, {
                        "type": "error",
                        "error": f"Failed to unsubscribe from {task_id}",
                        "task_id": task_id
                    })

            # 心跳
            elif msg_type == "ping":
                manager.update_heartbeat(client_id)
                await manager.send(client_id, {
                    "type": "pong",
                    "timestamp": time.time()
                })

            # 获取状态
            elif msg_type == "stats":
                await manager.send(client_id, {
                    "type": "stats",
                    "data": manager.get_stats(),
                    "timestamp": time.time()
                })

            # 其他消息 - 回显
            else:
                await manager.send(client_id, {
                    "type": "echo",
                    "data": data,
                    "timestamp": time.time()
                })

    except WebSocketDisconnect:
        manager.disconnect(client_id)
    except json.JSONDecodeError as e:
        print(f"❌ JSON decode error from {client_id}: {e}")
        await manager.send(client_id, {
            "type": "error",
            "error": "Invalid JSON format"
        })
    except Exception as e:
        print(f"❌ WebSocket error for {client_id}: {e}")
        manager.disconnect(client_id)


# =====================================================
# 启动事件
# =====================================================
@app.on_event("startup")
async def startup_event():
    """服务启动时的初始化"""
    print("\n" + "=" * 60)
    print("🚀 WebSocket Gateway 启动中...")
    print(f"📡 WebSocket 端点: ws://localhost:8001/ws")
    print(f"📚 API 文档: http://localhost:8001/docs")
    print(f"🔍 健康检查: http://localhost:8001/health")
    print("=" * 60 + "\n")

    # 启动 EventBus 桥接
    start_event_bridge(manager)

    # 启动心跳检测任务
    asyncio.create_task(manager.heartbeat_loop())

    # 启动 AI 视频消息订阅（新增）
    asyncio.create_task(subscribe_ai_video_messages(manager))
    print("✅ AI 视频消息订阅已启动")

    print("✅ WebSocket Gateway 启动完成")


@app.on_event("shutdown")
async def shutdown_event():
    """服务关闭时的清理"""
    print("\n🛑 WebSocket Gateway 关闭中...")

    # 关闭所有 WebSocket 连接
    for client_id in list(manager.clients.keys()):
        manager.disconnect(client_id)

    # 关闭 Redis 连接
    if manager.redis_client:
        manager.redis_client.close()

    print("✅ WebSocket Gateway 已关闭\n")


# =====================================================
# 主入口
# =====================================================
if __name__ == "__main__":
    port = int(os.getenv("WS_PORT", "8001"))
    uvicorn.run(
        "ws_gateway:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        log_level="info",
        access_log=True
    )
