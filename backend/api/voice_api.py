from fastapi import APIRouter, UploadFile, File
from fastapi.responses import FileResponse
import os
import uuid

router = APIRouter()

# =========================
# 目录配置（统一结构）
# =========================
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
VOICE_DIR = os.path.abspath(os.path.join(BASE_DIR, "../storage/audio"))

os.makedirs(VOICE_DIR, exist_ok=True)


# =========================================================
# 上传语音（用于克隆）
# =========================================================
@router.post("/upload")
async def upload_voice(file: UploadFile = File(...)):
    try:
        # =========================
        # 1. 校验格式
        # =========================
        if not file.filename.lower().endswith((".wav", ".mp3", ".m4a")):
            return {
                "success": False,
                "error": "仅支持 wav/mp3/m4a"
            }

        # =========================
        # 2. 生成文件名
        # =========================
        filename = f"{uuid.uuid4().hex}.wav"
        save_path = os.path.join(VOICE_DIR, filename)

        # =========================
        # 3. 保存文件
        # =========================
        with open(save_path, "wb") as f:
            f.write(await file.read())

        # =========================
        # 4. 返回结果（🔥关键）
        # =========================
        return {
            "success": True,

            # XTTS / 后端用
            "voice_path": save_path,

            # 前端可访问（需要你已 mount /static）
            "url": f"/static/audio/{filename}",

            # 下载接口
            "download": f"/api/voice/download/{filename}",

            "filename": filename
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


# =========================================================
# 下载语音（点击下载）
# =========================================================
@router.get("/download/{filename}")
def download_voice(filename: str):

    file_path = os.path.join(VOICE_DIR, filename)

    if not os.path.exists(file_path):
        return {
            "success": False,
            "error": "file not found"
        }

    return FileResponse(
        file_path,
        media_type="application/octet-stream",
        filename=filename
    )
