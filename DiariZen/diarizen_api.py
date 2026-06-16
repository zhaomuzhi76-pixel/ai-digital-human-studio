#!/usr/bin/env python
"""说话人分离 HTTP 服务（基于 pyannote.audio 4.x，使用社区版模型）"""

import os
import tempfile
import asyncio
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
import uvicorn

from pyannote.audio import Pipeline

pipeline = None
_pipeline_lock = asyncio.Lock()

def load_pipeline():
    global pipeline
    if pipeline is None:
        print("加载 pyannote 说话人分离模型 (community-1)...")
        pipeline = Pipeline.from_pretrained(
            "pyannote/speaker-diarization-community-1",
            token=True
        )
        import torch
        if torch.cuda.is_available():
            pipeline.to(torch.device("cuda"))
            print("已启用 GPU 加速")
        else:
            print("使用 CPU 运行")
        print("模型加载完成")
    return pipeline

app = FastAPI(title="Speaker Diarization API")

@app.post("/diarize")
async def diarize(file: UploadFile = File(...)):
    fd, audio_path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        with open(audio_path, "wb") as f:
            while chunk := await file.read(1024 * 1024):
                f.write(chunk)

        pipe = load_pipeline()
        async with _pipeline_lock:
            diarization = pipe(audio_path)

        segments = [
            {"start": seg.start, "end": seg.end, "speaker": speaker}
            for seg, _, speaker in diarization.itertracks(yield_label=True)
        ]
        # 可选合并碎片（0.5秒内同一人）
        if len(segments) > 5:
            merged = []
            min_gap = 0.5
            for cur in segments:
                if not merged:
                    merged.append(cur)
                    continue
                last = merged[-1]
                if cur["start"] - last["end"] < min_gap and cur["speaker"] == last["speaker"]:
                    last["end"] = max(last["end"], cur["end"])
                else:
                    merged.append(cur)
            segments = merged

        return JSONResponse(content={"segments": segments, "success": True})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(audio_path):
            os.unlink(audio_path)

@app.get("/health")
async def health():
    return {"status": "ok", "model_loaded": pipeline is not None}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8008)
