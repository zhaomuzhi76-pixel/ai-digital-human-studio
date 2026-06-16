import os
os.environ["COQUI_TOS_AGREED"] = "1"

# backend/gateway/xtts_gateway.py
"""
XTTS Gateway Service - 语音合成网关
端口: 8003
功能: 文本转语音，支持音色克隆
音频存储: backend/storage/xtts/
静态访问: /static/xtts/
"""

import os
import sys
import json
import logging
import tempfile
import base64
import time
import asyncio
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File, Form
from fastapi.responses import Response, JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn

# 添加项目路径
PROJECT_ROOT = Path("/home/computer01/xiangmu02/ai_system")
sys.path.insert(0, str(PROJECT_ROOT))

# ==================== 路径配置 ====================
class PathConfig:
    """路径配置 - 适配您的项目结构"""
    
    # 项目根目录
    PROJECT_ROOT = PROJECT_ROOT
    
    # XTTS 存储目录（合成后的音频）
    XTTS_STORAGE = PROJECT_ROOT / "backend" / "storage" / "xtts"
    
    # 静态文件访问路径
    STATIC_PREFIX = "/static/xtts"
    
    # 参考音频目录（用于音色克隆）
    VOICES_DIR = PROJECT_ROOT / "backend" / "storage" / "voices"
    
    # 临时目录
    TEMP_DIR = PROJECT_ROOT / "storage" / "temp"
    
    # 日志目录
    LOG_DIR = PROJECT_ROOT / "logs"
    
    @classmethod
    def init_dirs(cls):
        """创建所有必要的目录"""
        cls.XTTS_STORAGE.mkdir(parents=True, exist_ok=True)
        cls.VOICES_DIR.mkdir(parents=True, exist_ok=True)
        cls.TEMP_DIR.mkdir(parents=True, exist_ok=True)
        cls.LOG_DIR.mkdir(parents=True, exist_ok=True)
        
        print(f"📁 XTTS 存储目录: {cls.XTTS_STORAGE}")
        print(f"📁 静态访问路径: {cls.STATIC_PREFIX}")
        print(f"📁 参考音频目录: {cls.VOICES_DIR}")
        
    @classmethod
    def get_audio_url(cls, filename: str) -> str:
        """获取音频文件的静态访问 URL"""
        return f"{cls.STATIC_PREFIX}/{filename}"
    
    @classmethod
    def get_audio_path(cls, filename: str) -> Path:
        """获取音频文件的存储路径"""
        return cls.XTTS_STORAGE / filename

# 初始化目录
PathConfig.init_dirs()

# ==================== 配置 ====================
class Config:
    MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"
    USE_GPU = True  # 使用 GPU
    SAMPLE_RATE = 24000
    DEFAULT_LANGUAGE = "zh"
    
    # 默认参考音频（音色克隆用）
    DEFAULT_SPEAKER_WAV = None
    
    @classmethod
    def find_default_speaker(cls):
        """查找默认的参考音频"""
        search_paths = [
            PathConfig.VOICES_DIR / "reference.wav",
            PathConfig.VOICES_DIR / "default.wav",
            PathConfig.VOICES_DIR / "speaker.wav",
            PathConfig.VOICES_DIR / "test.wav",
            PathConfig.PROJECT_ROOT / "storage/voices/test.wav",
            PathConfig.PROJECT_ROOT / "test.wav",
        ]
        
        for path in search_paths:
            if path and path.exists():
                cls.DEFAULT_SPEAKER_WAV = str(path)
                logging.getLogger("xtts-gateway").info(f"✅ 找到参考音频: {path}")
                return str(path)
        
        logging.getLogger("xtts-gateway").warning("⚠️ 未找到参考音频，将使用模型默认音色")
        return None

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(PathConfig.LOG_DIR / "xtts_gateway.log", encoding='utf-8')
    ]
)
logger = logging.getLogger("xtts-gateway")

# ==================== 请求/响应模型 ====================
class TTSRequest(BaseModel):
    text: str = Field(..., description="要合成的文本", min_length=1, max_length=5000)
    speaker_wav: Optional[str] = Field(None, description="参考音频路径（用于音色克隆）")
    language: Optional[str] = Field(Config.DEFAULT_LANGUAGE, description="语言 (zh/en/es/fr/de/ja/ko)")
    speed: float = Field(1.0, description="语速 (0.5-2.0)", ge=0.5, le=2.0)
    return_audio_url: bool = Field(True, description="是否返回音频URL")
    task_id: Optional[str] = Field(None, description="任务ID")

class TTSResponse(BaseModel):
    success: bool
    task_id: Optional[str]
    audio_url: Optional[str] = None
    audio_path: Optional[str] = None
    duration: Optional[float] = None
    text_length: int
    text: Optional[str] = None
    error: Optional[str] = None
    processing_time_ms: float

class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    model_name: str
    gpu_available: bool
    default_speaker: Optional[str]
    uptime_seconds: float
    storage_dir: str
    static_prefix: str
    voices_count: int
    stored_audios_count: int

# ==================== XTTS 服务类 ====================
class XTTSService:
    """XTTS 语音合成服务"""
    
    def __init__(self):
        self.tts = None
        self.model_loaded = False
        self.start_time = time.time()
        self.model_name = Config.MODEL_NAME
        
    def load_model(self):
        """加载 XTTS 模型"""
        try:
            from TTS.api import TTS
            
            logger.info(f"🔄 正在加载 XTTS 模型: {self.model_name}")
            logger.info(f"   GPU 模式: {Config.USE_GPU}")
            
            self.tts = TTS(self.model_name, gpu=Config.USE_GPU)
            self.model_loaded = True
            
            logger.info("✅ XTTS 模型加载成功")
            return True
            
        except ImportError as e:
            logger.error(f"❌ TTS 库未安装: {e}")
            self.model_loaded = False
            return False
            
        except Exception as e:
            logger.error(f"❌ 模型加载失败: {e}")
            self.model_loaded = False
            return False
    
    def synthesize(self, text: str, speaker_wav: Optional[str] = None, 
                   language: str = "zh", speed: float = 1.0) -> Optional[bytes]:
        """合成语音"""
        if not self.model_loaded:
            logger.error("模型未加载")
            return None
        
        try:
            ref_wav = speaker_wav or Config.DEFAULT_SPEAKER_WAV
            
            if ref_wav and not Path(ref_wav).exists():
                logger.warning(f"参考音频不存在: {ref_wav}")
                ref_wav = None
            
            logger.info(f"🎤 合成语音: text='{text[:50]}...', lang={language}, speed={speed}")
            
            output = self.tts.tts(
                text=text,
                speaker_wav=ref_wav,
                language=language,
                speed=speed
            )
            
            import soundfile as sf
            import numpy as np
            
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                sf.write(tmp.name, np.array(output), Config.SAMPLE_RATE)
                tmp_path = tmp.name
            
            with open(tmp_path, "rb") as f:
                audio_data = f.read()
            
            os.unlink(tmp_path)
            
            logger.info(f"✅ 合成成功，音频大小: {len(audio_data)} bytes")
            return audio_data
            
        except Exception as e:
            logger.error(f"❌ 合成失败: {e}", exc_info=True)
            return None
    
    def save_audio_permanently(self, audio_data: bytes, task_id: str = None) -> str:
        """永久保存音频到 backend/storage/xtts/"""
        if task_id:
            filename = f"{task_id}.wav"
        else:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
            filename = f"tts_{timestamp}.wav"
        
        filepath = PathConfig.get_audio_path(filename)
        
        with open(filepath, "wb") as f:
            f.write(audio_data)
        
        logger.info(f"💾 音频已保存: {filepath}")
        return filename
    
    def get_audio_url(self, filename: str) -> str:
        return PathConfig.get_audio_url(filename)
    
    def get_uptime(self) -> float:
        return time.time() - self.start_time
    
    def get_voices_count(self) -> int:
        if PathConfig.VOICES_DIR.exists():
            return len(list(PathConfig.VOICES_DIR.glob("*.wav")))
        return 0
    
    def get_stored_audios_count(self) -> int:
        if PathConfig.XTTS_STORAGE.exists():
            return len(list(PathConfig.XTTS_STORAGE.glob("*.wav")))
        return 0

# ==================== 创建 FastAPI 应用 ====================
app = FastAPI(
    title="XTTS Gateway",
    description="语音合成服务网关 - 支持音色克隆",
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

# 初始化服务
xtts_service = XTTSService()

# 挂载静态文件目录
app.mount(
    "/static/xtts",
    StaticFiles(directory=str(PathConfig.XTTS_STORAGE), html=False),
    name="xtts_static"
)
logger.info(f"📁 静态目录已挂载: {PathConfig.XTTS_STORAGE} -> /static/xtts")

# ==================== 启动/关闭事件 ====================
@app.on_event("startup")
async def startup_event():
    logger.info("=" * 60)
    logger.info("🚀 XTTS Gateway 启动中...")
    logger.info(f"📡 服务端口: 8003")
    logger.info(f"📚 API 文档: http://localhost:8003/docs")
    logger.info(f"💾 音频存储: {PathConfig.XTTS_STORAGE}")
    logger.info(f"🔗 静态访问: /static/xtts/")
    logger.info("=" * 60)
    
    Config.find_default_speaker()
    
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, xtts_service.load_model)

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("🛑 XTTS Gateway 关闭")

# ==================== API 端点 ====================
@app.get("/", tags=["基础"])
async def root():
    return {
        "service": "XTTS Gateway",
        "version": "1.0.0",
        "status": "running",
        "storage": {
            "directory": str(PathConfig.XTTS_STORAGE),
            "static_url": "/static/xtts/"
        },
        "endpoints": {
            "docs": "/docs",
            "health": "/health",
            "tts": "/tts",
            "tts_raw": "/tts/raw",
            "speakers": "/speakers/list"
        }
    }

@app.get("/health", response_model=HealthResponse, tags=["基础"])
async def health_check():
    return HealthResponse(
        status="healthy" if xtts_service.model_loaded else "degraded",
        model_loaded=xtts_service.model_loaded,
        model_name=xtts_service.model_name,
        gpu_available=Config.USE_GPU,
        default_speaker=Config.DEFAULT_SPEAKER_WAV,
        uptime_seconds=xtts_service.get_uptime(),
        storage_dir=str(PathConfig.XTTS_STORAGE),
        static_prefix=PathConfig.STATIC_PREFIX,
        voices_count=xtts_service.get_voices_count(),
        stored_audios_count=xtts_service.get_stored_audios_count()
    )

@app.post("/tts", response_model=TTSResponse, tags=["语音合成"])
async def text_to_speech(request: TTSRequest):
    import time
    start_time = time.time()
    
    task_id = request.task_id or f"tts_{int(start_time * 1000)}"
    
    if not request.text or len(request.text.strip()) == 0:
        return TTSResponse(
            success=False,
            task_id=task_id,
            text_length=0,
            processing_time_ms=(time.time() - start_time) * 1000,
            error="文本不能为空"
        )
    
    audio_data = xtts_service.synthesize(
        text=request.text,
        speaker_wav=request.speaker_wav,
        language=request.language,
        speed=request.speed
    )
    
    if audio_data is None:
        return TTSResponse(
            success=False,
            task_id=task_id,
            text_length=len(request.text),
            processing_time_ms=(time.time() - start_time) * 1000,
            error="语音合成失败"
        )
    
    processing_time = (time.time() - start_time) * 1000
    duration = len(audio_data) / (Config.SAMPLE_RATE * 2)
    
    filename = xtts_service.save_audio_permanently(audio_data, task_id)
    audio_url = xtts_service.get_audio_url(filename)
    
    return TTSResponse(
        success=True,
        task_id=task_id,
        audio_url=audio_url,
        duration=duration,
        text_length=len(request.text),
        text=request.text[:200],
        processing_time_ms=processing_time
    )

@app.post("/tts/raw", tags=["语音合成"])
async def text_to_speech_raw(request: TTSRequest):
    start_time = time.time()
    
    if not request.text or len(request.text.strip()) == 0:
        raise HTTPException(status_code=400, detail="文本不能为空")
    
    audio_data = xtts_service.synthesize(
        text=request.text,
        speaker_wav=request.speaker_wav,
        language=request.language,
        speed=request.speed
    )
    
    if audio_data is None:
        raise HTTPException(status_code=503, detail="语音合成失败")
    
    processing_time = (time.time() - start_time) * 1000
    duration = len(audio_data) / (Config.SAMPLE_RATE * 2)
    
    return Response(
        content=audio_data,
        media_type="audio/wav",
        headers={
            "X-Processing-Time-Ms": f"{processing_time:.0f}",
            "X-Duration-Seconds": f"{duration:.2f}"
        }
    )

@app.get("/speakers/list", tags=["音色管理"])
async def list_speaker_audios():
    speakers = []
    if PathConfig.VOICES_DIR.exists():
        for wav_file in sorted(PathConfig.VOICES_DIR.glob("*.wav"), key=lambda x: x.stat().st_mtime, reverse=True):
            speakers.append({
                "name": wav_file.name,
                "path": str(wav_file),
                "size_kb": round(wav_file.stat().st_size / 1024, 1),
                "modified": datetime.fromtimestamp(wav_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            })
    
    return {
        "speakers": speakers,
        "default": Config.DEFAULT_SPEAKER_WAV,
        "directory": str(PathConfig.VOICES_DIR)
    }

@app.post("/speakers/upload", tags=["音色管理"])
async def upload_speaker_audio(file: UploadFile = File(...)):
    import uuid
    
    if not file.filename.endswith(('.wav', '.mp3', '.m4a')):
        raise HTTPException(status_code=400, detail="仅支持 wav/mp3/m4a 格式")
    
    safe_name = f"speaker_{uuid.uuid4().hex[:8]}.wav"
    filepath = PathConfig.VOICES_DIR / safe_name
    
    content = await file.read()
    with open(filepath, "wb") as f:
        f.write(content)
    
    return {
        "success": True,
        "speaker_wav": str(filepath),
        "filename": safe_name,
        "size_kb": round(len(content) / 1024, 1)
    }

@app.get("/audios/list", tags=["音频管理"])
async def list_generated_audios(limit: int = 50):
    audios = []
    if PathConfig.XTTS_STORAGE.exists():
        for wav_file in sorted(PathConfig.XTTS_STORAGE.glob("*.wav"), key=lambda x: x.stat().st_mtime, reverse=True)[:limit]:
            audios.append({
                "filename": wav_file.name,
                "url": PathConfig.get_audio_url(wav_file.name),
                "size_kb": round(wav_file.stat().st_size / 1024, 1),
                "created": datetime.fromtimestamp(wav_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            })
    
    return {
        "audios": audios,
        "total": len(audios),
        "directory": str(PathConfig.XTTS_STORAGE),
        "static_prefix": PathConfig.STATIC_PREFIX
    }

@app.get("/stats", tags=["管理"])
async def get_stats():
    stored_files = list(PathConfig.XTTS_STORAGE.glob("*.wav")) if PathConfig.XTTS_STORAGE.exists() else []
    total_size_mb = sum(f.stat().st_size for f in stored_files) / 1024 / 1024
    
    return {
        "uptime_seconds": xtts_service.get_uptime(),
        "model_loaded": xtts_service.model_loaded,
        "voices_available": xtts_service.get_voices_count(),
        "generated_audios": {
            "count": len(stored_files),
            "total_size_mb": round(total_size_mb, 2),
            "directory": str(PathConfig.XTTS_STORAGE)
        },
        "static_url": PathConfig.STATIC_PREFIX
    }

# ==================== 主入口 ====================
if __name__ == "__main__":
    uvicorn.run(
        "xtts_gateway:app",
        host="0.0.0.0",
        port=8003,
        reload=False,
        log_level="info",
        access_log=True
    )
