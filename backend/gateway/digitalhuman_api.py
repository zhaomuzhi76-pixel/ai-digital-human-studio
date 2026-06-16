"""
数字人 Agent HTTP API
端口: 8004
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict
import uvicorn

from backend.agent.digitalhuman_agent import digitalhuman_agent

app = FastAPI(title="Digital Human Agent API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    digital_human_id: str
    message: str
    session_id: Optional[str] = None
    context: Optional[Dict] = {}

@app.get("/")
async def root():
    return {"service": "Digital Human Agent", "status": "running"}

@app.get("/api/digital_humans")
async def list_digital_humans():
    return {
        "success": True,
        "digital_humans": digitalhuman_agent.get_available_digital_humans()
    }

@app.post("/api/chat")
async def chat(request: ChatRequest):
    # 从 context 中获取 user_id
    user_id = "default"
    if request.context:
        user_id = request.context.get("user_id", "default")
    
    result = digitalhuman_agent.run(
        user_input=request.message,
        context={
            "digital_human_id": request.digital_human_id,
            "user_input": request.message,
            "session_id": request.session_id,
            "user_id": user_id
        }
    )
    return result

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8004)
