"""Voice-Pro API - 多说话人自动聚类配音，优化背景分离和混音（电影级效果）"""

import os, sys, uuid, time, json, tempfile, subprocess, shutil, asyncio, random, traceback, signal
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Tuple, Dict
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import torch
import torchaudio
import numpy as np
import re
import aiohttp

# 歌声检测
try:
    import librosa
    from silero_vad import load_silero_vad, get_speech_timestamps
    VAD_MODEL = load_silero_vad()
    VAD_AVAILABLE = True
    print("✅ Silero VAD 已加载", flush=True)
except ImportError:
    print("⚠️ silero-vad 未安装，歌声检测将降级", flush=True)
    VAD_AVAILABLE = False
    VAD_MODEL = None

# ==================== 使用 pyannote.audio ====================
PYANNOTE_AVAILABLE = False
try:
    from pyannote.audio import Pipeline
    from pyannote.audio import Inference
    from pyannote.core import Segment
    PYANNOTE_AVAILABLE = True
    print("✅ pyannote.audio 已安装，将使用 pyannote 说话人分离", flush=True)
except ImportError:
    print("⚠️ pyannote.audio 未安装，将降级为性别区分", flush=True)

# ==================== 尝试导入 sklearn 用于自动聚类 ====================
SKLEARN_AVAILABLE = False
SCIPY_AVAILABLE = False
try:
    from sklearn.cluster import AgglomerativeClustering
    from sklearn.metrics import silhouette_score
    import numpy as np
    SKLEARN_AVAILABLE = True
    print("✅ scikit-learn 已安装，将使用自动聚类", flush=True)
except ImportError:
    print("⚠️ scikit-learn 未安装，将使用动态阈值聚类", flush=True)
    try:
        from scipy.spatial.distance import pdist
        SCIPY_AVAILABLE = True
    except ImportError:
        SCIPY_AVAILABLE = False

# ==================== 配置 ====================
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_DB = int(os.getenv("REDIS_DB", 0))

import redis
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)
LONG_TASK_PREFIX = "voice:long_task:"
CANCEL_PREFIX = "voice:cancel:"

OUTPUT_DIR = Path("/home/computer01/xiangmu02/ai_system/backend/storage/ai_video")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 参考音频存储目录
REF_AUDIO_DIR = Path("/home/computer01/xiangmu02/ai_system/voice-pro/output/voice-muban")
REF_AUDIO_DIR.mkdir(parents=True, exist_ok=True)

# 限制翻译并发数，避免触发 Google 反爬
TRANSLATE_SEMAPHORE = asyncio.Semaphore(3)

# XTTS 服务配置（端口 8003）
XTTS_URL = "http://localhost:8003/tts"
XTTS_HEALTH_CHECK_URL = "http://localhost:8003/health"
TTS_TIMEOUT = 300
TTS_RETRY = 3

DUBBING_CONCURRENCY = 1
DUBBING_VOLUME_GAIN_DB = 8.0

PITCH_THRESHOLD = 120

# Edge-TTS 语音映射
EDGE_TTS_VOICE_MAP = {
    "zh-CN": {"male": "zh-CN-YunxiNeural", "female": "zh-CN-XiaoxiaoNeural"},
    "en": {"male": "en-US-GuyNeural", "female": "en-US-JennyNeural"},
    "ja": {"male": "ja-JP-KeitaNeural", "female": "ja-JP-NanamiNeural"},
    "ko": {"male": "ko-KR-InJoonNeural", "female": "ko-KR-SunHiNeural"},
    "fr": {"male": "fr-FR-HenriNeural", "female": "fr-FR-DeniseNeural"},
    "de": {"male": "de-DE-ConradNeural", "female": "de-DE-KatjaNeural"},
    "es": {"male": "es-ES-AlvaroNeural", "female": "es-ES-ElviraNeural"},
    "ru": {"male": "ru-RU-DmitryNeural", "female": "ru-RU-DariyaNeural"},
    "it": {"male": "it-IT-DiegoNeural", "female": "it-IT-ElsaNeural"},
    "pt": {"male": "pt-BR-AntonioNeural", "female": "pt-BR-FranciscaNeural"},
    "ar": {"male": "ar-EG-ShakirNeural", "female": "ar-EG-AminaNeural"},
    "th": {"male": "th-TH-NiwatNeural", "female": "th-TH-AcharaNeural"},
    "vi": {"male": "vi-VN-HoaiMyNeural", "female": "vi-VN-HoaiMyNeural"},
}
DEFAULT_EDGE_VOICE = "zh-CN-XiaoxiaoNeural"

# 聚类配置
MIN_SEGMENT_DURATION = 0.5
SIMILARITY_THRESHOLD = 0.75

# 无意义短语过滤
MEANINGLESS_PHRASES = [
    r"谢谢观看", r"感谢观看", r"感谢您的观看", r"感谢收看", r"谢谢收看",
    r"请关注", r"请订阅", r"点赞", r"投币", r"收藏", r"转发",
    r"关注我", r"订阅我", r"求关注", r"求点赞", r"求订阅",
    r"记得三连", r"一键三连", r"三连支持", r"感谢支持", r"感谢大家",
    r"下期再见", r"再见", r"拜拜", r"like and subscribe", r"subscribe",
    r"follow me", r"share this video", r"thanks for watching",
]
MEANINGLESS_REGEX = re.compile("|".join(MEANINGLESS_PHRASES), re.IGNORECASE)

def filter_meaningless_text(text: str) -> str:
    if not text:
        return ""
    cleaned = MEANINGLESS_REGEX.sub("", text)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    if len(cleaned) <= 1 and cleaned in ".,!?;:。，！？；：":
        return ""
    return cleaned

# ==================== 全局 ====================
gender_classifier = None
gender_classifier_lock = asyncio.Lock()
pyannote_pipeline = None
speaker_embedding_model = None
xtts_healthy = False

DEMUCS_AVAILABLE = False
try:
    import demucs
    DEMUCS_AVAILABLE = True
    print("✅ Demucs 已安装", flush=True)
except ImportError:
    print("⚠️ Demucs 未安装，背景分离将不可用", flush=True)

# Whisper
from faster_whisper import WhisperModel
whisper_model = WhisperModel("large-v3-turbo", device="cuda", compute_type="int8_float16")
print("Whisper 模型加载完成", flush=True)

app = FastAPI(title="Voice-Pro API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

# ==================== 性别识别 ====================
try:
    from speechbrain.inference import EncoderClassifier
except ImportError:
    from speechbrain.pretrained import EncoderClassifier

async def load_gender_classifier():
    global gender_classifier
    async with gender_classifier_lock:
        if gender_classifier is None:
            print("加载性别识别模型...", flush=True)
            gender_classifier = EncoderClassifier.from_hparams(
                source="speechbrain/spkrec-ecapa-voxceleb",
                savedir="tmp_spkrec"
            )
            print("性别识别模型加载完成", flush=True)
    return gender_classifier

async def predict_gender(audio_file, start, end):
    try:
        await load_gender_classifier()
        target_sr = 16000
        duration = end - start
        if duration <= 0.5:
            return 'male'
        wf, sr = torchaudio.load(audio_file, frame_offset=int(start*target_sr), num_frames=int(duration*target_sr))
        if sr != target_sr:
            wf = torchaudio.transforms.Resample(sr, target_sr)(wf)
        tmp = f"/tmp/gender_{uuid.uuid4()}.wav"
        torchaudio.save(tmp, wf, target_sr)
        y, _ = librosa.load(tmp, sr=target_sr)
        os.unlink(tmp)
        pitches, mags = librosa.piptrack(y=y, sr=target_sr)
        pitch_vals = []
        for t in range(pitches.shape[1]):
            idx = mags[:, t].argmax()
            p = pitches[idx, t]
            if p > 0:
                pitch_vals.append(p)
        if not pitch_vals:
            return 'male'
        avg = np.mean(pitch_vals)
        return 'female' if avg > 200 else 'male'
    except Exception as e:
        print(f"性别识别失败: {e}", flush=True)
        traceback.print_exc()
        return 'male'

# ==================== XTTS 健康检查 ====================
async def check_xtts():
    global xtts_healthy
    while True:
        try:
            async with aiohttp.ClientSession() as sess:
                async with sess.get(XTTS_HEALTH_CHECK_URL, timeout=30) as resp:
                    if resp.status == 200:
                        xtts_healthy = True
                        print("✓ XTTS 健康检查通过", flush=True)
                    else:
                        xtts_healthy = False
                        print(f"⚠️ XTTS 健康检查失败 (HTTP {resp.status})", flush=True)
        except asyncio.TimeoutError:
            xtts_healthy = False
            print("⚠️ XTTS 健康检查超时", flush=True)
        except Exception as e:
            xtts_healthy = False
            print(f"⚠️ XTTS 健康检查异常: {e}", flush=True)
        await asyncio.sleep(60)

# ==================== 声纹嵌入模型 ====================
async def load_speaker_embedding_model():
    global speaker_embedding_model
    if speaker_embedding_model is None and PYANNOTE_AVAILABLE:
        print("加载 pyannote 声纹嵌入模型...", flush=True)
        try:
            from pyannote.audio import Model
            model = Model.from_pretrained("pyannote/embedding", use_auth_token=True)
            model.eval()
            if torch.cuda.is_available():
                model.to(torch.device("cuda"))
            speaker_embedding_model = Inference(model, window="whole")
            print("声纹嵌入模型加载完成", flush=True)
        except Exception as e:
            print(f"声纹嵌入模型加载失败: {e}", flush=True)
            speaker_embedding_model = None
    return speaker_embedding_model

# ==================== 自适应聚类合并 ====================
async def merge_by_speaker_embedding_auto(segments: List[Dict], audio_path: str):
    if len(segments) <= 1:
        return segments
    model = await load_speaker_embedding_model()
    if model is None:
        print("无法加载声纹嵌入模型，跳过聚类", flush=True)
        return segments
    embeddings = []
    valid_indices = []
    for i, seg in enumerate(segments):
        start = seg["start"]
        end = seg["end"]
        if end - start < MIN_SEGMENT_DURATION:
            embeddings.append(None)
            valid_indices.append(False)
            continue
        try:
            emb = model(audio_path, start=start, end=end)
            if isinstance(emb, torch.Tensor):
                emb = emb.cpu().numpy().flatten()
            else:
                emb = np.array(emb).flatten()
            embeddings.append(emb)
            valid_indices.append(True)
        except Exception as e:
            print(f"片段 {i} ({start:.2f}-{end:.2f}) 嵌入提取失败: {e}", flush=True)
            embeddings.append(None)
            valid_indices.append(False)
    valid_embeddings = [embeddings[i] for i in range(len(segments)) if valid_indices[i]]
    valid_orig_indices = [i for i in range(len(segments)) if valid_indices[i]]
    if len(valid_embeddings) == 0:
        groups = [[i] for i in range(len(segments))]
    elif len(valid_embeddings) == 1:
        groups = [valid_orig_indices]
        for i in range(len(segments)):
            if not valid_indices[i]:
                groups.append([i])
    else:
        X = np.array(valid_embeddings)
        max_clusters = min(len(valid_embeddings) - 1, 20)
        best_n = 1
        best_score = -1
        if SKLEARN_AVAILABLE and max_clusters >= 2:
            for n_clusters in range(2, max_clusters + 1):
                clustering = AgglomerativeClustering(n_clusters=n_clusters, metric='cosine', linkage='average')
                labels = clustering.fit_predict(X)
                if len(set(labels)) < 2:
                    continue
                try:
                    score = silhouette_score(X, labels, metric='cosine')
                    if score > best_score:
                        best_score = score
                        best_n = n_clusters
                except:
                    continue
            print(f"自动选择聚类数: {best_n} (轮廓系数 {best_score:.3f})", flush=True)
            clustering = AgglomerativeClustering(n_clusters=best_n, metric='cosine', linkage='average')
            cluster_labels = clustering.fit_predict(X)
        else:
            if SCIPY_AVAILABLE and len(valid_embeddings) >= 2:
                from scipy.spatial.distance import pdist
                distances = pdist(X, metric='cosine')
                mean_dist = np.mean(distances)
                threshold = min(0.5, mean_dist * 0.8)
                print(f"动态阈值 {threshold:.3f} (平均余弦距离 {mean_dist:.3f})", flush=True)
                clustering = AgglomerativeClustering(distance_threshold=threshold, n_clusters=None, metric='cosine', linkage='average')
                cluster_labels = clustering.fit_predict(X)
                best_n = len(set(cluster_labels))
                print(f"动态阈值聚类得到 {best_n} 个簇", flush=True)
            else:
                cluster_labels = list(range(len(valid_embeddings)))
                best_n = len(valid_embeddings)
        groups = []
        for cl in range(best_n):
            group_indices = [valid_orig_indices[i] for i, lab in enumerate(cluster_labels) if lab == cl]
            groups.append(group_indices)
        for i in range(len(segments)):
            if not valid_indices[i]:
                groups.append([i])
    print(f"声纹聚类结果: 原始片段数 {len(segments)} -> 最终组数 {len(groups)}", flush=True)
    for g_idx, idx_list in enumerate(groups):
        if len(idx_list) > 0:
            spks = [segments[idx]["speaker"] for idx in idx_list[:3]]
            print(f"  组 {g_idx}: 包含 {len(idx_list)} 个片段，示例原始标签 {set(spks)}", flush=True)
    new_segments = []
    for group_idx, indices in enumerate(groups):
        new_speaker = f"SPEAKER_{group_idx:02d}"
        for idx in indices:
            new_seg = segments[idx].copy()
            new_seg["speaker"] = new_speaker
            new_segments.append(new_seg)
    new_segments.sort(key=lambda x: x["start"])
    return new_segments

# ==================== pyannote 说话人分离 ====================
async def load_pyannote_pipeline():
    global pyannote_pipeline
    if not PYANNOTE_AVAILABLE:
        return None
    if pyannote_pipeline is None:
        print("加载 pyannote 说话人分离模型 (community-1)...", flush=True)
        try:
            pyannote_pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-community-1",
                use_auth_token=True
            )
            if torch.cuda.is_available():
                pyannote_pipeline.to(torch.device("cuda"))
                print("pyannote 模型已加载到 GPU", flush=True)
            else:
                print("pyannote 模型使用 CPU", flush=True)
            print("pyannote 模型加载完成", flush=True)
        except Exception as e:
            print(f"pyannote 模型加载失败: {e}", flush=True)
            pyannote_pipeline = None
    return pyannote_pipeline

async def diarize_audio(audio_path: str) -> List[Dict]:
    pipeline = await load_pyannote_pipeline()
    if pipeline is None:
        return []
    try:
        result = pipeline(audio_path)
        anno = result.exclusive_speaker_diarization
        segments = []
        for seg, track, speaker in anno.itertracks(yield_label=True):
            segments.append({"start": seg.start, "end": seg.end, "speaker": speaker})
        if not segments:
            print("pyannote 未识别到任何说话人分段", flush=True)
            return []
        merged_by_time = []
        min_gap = 1.0
        for cur in segments:
            if not merged_by_time:
                merged_by_time.append(cur)
                continue
            last = merged_by_time[-1]
            if cur["start"] - last["end"] < min_gap and cur["speaker"] == last["speaker"]:
                last["end"] = max(last["end"], cur["end"])
            else:
                merged_by_time.append(cur)
        print(f"时间合并后片段数: {len(merged_by_time)}", flush=True)
        clustered_segments = await merge_by_speaker_embedding_auto(merged_by_time, audio_path)
        forced_merged = []
        if clustered_segments:
            model = await load_speaker_embedding_model()
            if model:
                i = 0
                while i < len(clustered_segments):
                    cur = clustered_segments[i]
                    merged_end = cur["end"]
                    j = i + 1
                    while j < len(clustered_segments):
                        nxt = clustered_segments[j]
                        if nxt["start"] - merged_end < min_gap:
                            try:
                                emb_cur = model(audio_path, start=cur["start"], end=merged_end)
                                emb_nxt = model(audio_path, start=nxt["start"], end=nxt["end"])
                                if isinstance(emb_cur, torch.Tensor):
                                    emb_cur = emb_cur.cpu().numpy().flatten()
                                else:
                                    emb_cur = np.array(emb_cur).flatten()
                                if isinstance(emb_nxt, torch.Tensor):
                                    emb_nxt = emb_nxt.cpu().numpy().flatten()
                                else:
                                    emb_nxt = np.array(emb_nxt).flatten()
                                cos_sim = np.dot(emb_cur, emb_nxt) / (np.linalg.norm(emb_cur) * np.linalg.norm(emb_nxt))
                                if cos_sim > SIMILARITY_THRESHOLD:
                                    merged_end = max(merged_end, nxt["end"])
                                    j += 1
                                    continue
                            except Exception as e:
                                print(f"二次合并计算相似度失败: {e}", flush=True)
                        break
                    new_seg = cur.copy()
                    new_seg["end"] = merged_end
                    forced_merged.append(new_seg)
                    i = j
            else:
                forced_merged = clustered_segments
        else:
            forced_merged = clustered_segments
        speaker_map = {}
        next_idx = 0
        for seg in forced_merged:
            spk = seg["speaker"]
            if spk not in speaker_map:
                speaker_map[spk] = f"SPEAKER_{next_idx:02d}"
                next_idx += 1
            seg["speaker"] = speaker_map[spk]
        print(f"最终说话人分离: {len(forced_merged)} 个片段，{next_idx} 个不同说话人", flush=True)
        return forced_merged
    except Exception as e:
        print(f"pyannote 分离失败: {e}", flush=True)
        traceback.print_exc()
        return []

# ==================== 背景分离（兼容多种 Demucs 输出） ====================
async def extract_background_stems(audio_path, out_dir):
    """使用 Demucs 提取纯背景音，适配不同输出格式"""
    bg_path = audio_path.replace(".mp3", "_background.mp3")
    python_exe = sys.executable

    if not DEMUCS_AVAILABLE:
        raise Exception("Demucs 未安装")

    try:
        print(f"🔧 使用 Demucs 分离人声: {audio_path}", flush=True)
        cmd = [python_exe, "-m", "demucs", "-o", out_dir, "--two-stems=vocals", audio_path]
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise Exception(f"Demucs 执行失败: {stderr.decode()}")

        stem_dir = Path(out_dir) / "htdemucs" / Path(audio_path).stem
        if not stem_dir.exists():
            stem_dir = Path(out_dir) / "separated" / "htdemucs" / Path(audio_path).stem
        if not stem_dir.exists():
            raise Exception(f"未找到 Demucs 输出目录，尝试过: {stem_dir}")

        print(f"Demucs 输出目录: {stem_dir}", flush=True)

        bg_file = stem_dir / "accompaniment.wav"
        if not bg_file.exists():
            bg_file = stem_dir / "no_vocals.wav"
        if not bg_file.exists():
            drums = stem_dir / "drums.wav"
            bass = stem_dir / "bass.wav"
            other = stem_dir / "other.wav"
            if drums.exists() and bass.exists() and other.exists():
                temp_mix = bg_path.replace(".mp3", "_temp.wav")
                mix_cmd = [
                    "ffmpeg", "-i", str(drums), "-i", str(bass), "-i", str(other),
                    "-filter_complex", "[0:a][1:a][2:a]amix=inputs=3:duration=longest[aout]",
                    "-map", "[aout]", "-ac", "2", "-ar", "44100", temp_mix, "-y"
                ]
                await run_cmd(mix_cmd)
                convert = ["ffmpeg", "-i", temp_mix, "-acodec", "libmp3lame", "-q:a", "2", bg_path, "-y"]
                await run_cmd(convert)
                os.unlink(temp_mix)
                print("✅ 通过混合 drums, bass, other 生成背景音", flush=True)
                return bg_path
            else:
                files = [f.name for f in stem_dir.iterdir()]
                raise Exception(f"未找到背景音文件，目录内容: {files}")

        convert = ["ffmpeg", "-i", str(bg_file), "-acodec", "libmp3lame", "-q:a", "2", bg_path, "-y"]
        await run_cmd(convert)
        print(f"✅ 背景分离成功: {bg_path}", flush=True)
        return bg_path

    except Exception as e:
        raise Exception(f"背景分离失败: {e}")

# ==================== 音量处理 ====================
async def apply_volume_gain(input_mp3, output_mp3, gain_db=8.0):
    cmd = [
        "ffmpeg", "-i", input_mp3,
        "-af", f"loudnorm=I=-16:LRA=11:TP=-1.0,volume={gain_db}dB",
        "-y", output_mp3
    ]
    await run_cmd(cmd)
    return output_mp3

# ==================== XTTS TTS 调用 ====================
async def xtts_tts(text, ref_audio, out_mp3, language, retry=0):
    if not os.path.exists(ref_audio):
        raise Exception(f"参考音频不存在: {ref_audio}")
    payload = {
        "text": text,
        "language": language,
        "speaker_wav": ref_audio
    }
    try:
        async with aiohttp.ClientSession() as sess:
            async with sess.post(XTTS_URL, json=payload, timeout=TTS_TIMEOUT) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    raise Exception(f"XTTS 返回 {resp.status}: {error_text}")
                data = await resp.json()
                if not data.get("success"):
                    raise Exception(f"XTTS 失败: {data.get('error')}")
                audio_url = data.get("audio_url")
                if not audio_url:
                    raise Exception("XTTS 响应中无 audio_url")
                full_url = f"http://localhost:8003{audio_url}"
                async with sess.get(full_url) as audio_resp:
                    if audio_resp.status != 200:
                        raise Exception(f"下载音频失败: {audio_resp.status}")
                    audio_bytes = await audio_resp.read()
                with open(out_mp3, "wb") as f:
                    f.write(audio_bytes)
                if os.path.getsize(out_mp3) < 1000:
                    raise Exception("XTTS 生成文件过小")
                temp_gain = out_mp3.replace(".mp3", "_gain.mp3")
                await apply_volume_gain(out_mp3, temp_gain, gain_db=DUBBING_VOLUME_GAIN_DB)
                os.replace(temp_gain, out_mp3)
                dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", out_mp3]
                stdout, _ = await run_cmd(dur_cmd)
                duration = float(stdout.decode().strip()) if stdout else 0.0
                if duration < 0.1:
                    raise Exception(f"XTTS 生成音频时长过短 ({duration:.2f}s)")
                print(f"✓ XTTS 成功 (时长 {duration:.2f}s, 增益 {DUBBING_VOLUME_GAIN_DB}dB)", flush=True)
    except Exception as e:
        if retry < TTS_RETRY:
            print(f"XTTS 失败，重试 ({retry+1}/{TTS_RETRY}): {e}", flush=True)
            await asyncio.sleep(2)
            return await xtts_tts(text, ref_audio, out_mp3, language, retry+1)
        else:
            raise Exception(f"XTTS 最终失败: {e}")

# ==================== Edge-TTS 和 gTTS 回退 ====================
async def edge_tts_speak(text, out_mp3, voice):
    edge_bin = "/home/computer01/xiangmu02/ai_system/voice-pro/installer_files/env/bin/edge-tts"
    if not os.path.exists(edge_bin):
        edge_bin = shutil.which("edge-tts")
    if not edge_bin:
        raise Exception("edge-tts 命令未找到")
    cmd = [edge_bin, "--voice", voice, "--text", text, "--write-media", out_mp3]
    stdout, stderr = await run_cmd(cmd)
    temp_gain = out_mp3.replace(".mp3", "_gain.mp3")
    await apply_volume_gain(out_mp3, temp_gain, gain_db=6.0)
    os.replace(temp_gain, out_mp3)
    return out_mp3

async def gtts_speak(text, out_mp3, lang):
    from gtts import gTTS
    tts = gTTS(text=text, lang=lang, slow=False)
    tts.save(out_mp3)
    temp_gain = out_mp3.replace(".mp3", "_gain.mp3")
    await apply_volume_gain(out_mp3, temp_gain, gain_db=6.0)
    os.replace(temp_gain, out_mp3)
    return out_mp3

async def generate_tts_with_gender(text, ref_audio, out_mp3, target_lang, target_gender, speaker_label):
    lang_code = target_lang.split('-')[0]
    if ref_audio and os.path.exists(ref_audio):
        print(f"🎤 说话人 {speaker_label} 使用参考音频: {ref_audio}", flush=True)
        try:
            await xtts_tts(text, ref_audio, out_mp3, lang_code)
            print(f"✓ 说话人 {speaker_label} XTTS 成功（声音克隆）", flush=True)
            return
        except Exception as e:
            print(f"❌ 说话人 {speaker_label} XTTS 失败: {e}，切换到 Edge-TTS", flush=True)
    else:
        print(f"⚠️ 说话人 {speaker_label} 无参考音频，使用 Edge-TTS 性别 {target_gender}", flush=True)
    voice_map = EDGE_TTS_VOICE_MAP.get(target_lang, {})
    if target_gender == 'female':
        voice = voice_map.get('female', DEFAULT_EDGE_VOICE)
    else:
        voice = voice_map.get('male', DEFAULT_EDGE_VOICE)
    try:
        await edge_tts_speak(text, out_mp3, voice)
        print(f"✓ 说话人 {speaker_label} Edge-TTS 成功 (性别: {target_gender})", flush=True)
        return
    except Exception as e:
        print(f"❌ 说话人 {speaker_label} Edge-TTS 失败: {e}，切换到 gTTS", flush=True)
    try:
        await gtts_speak(text, out_mp3, lang_code)
        print(f"✓ 说话人 {speaker_label} gTTS 成功", flush=True)
    except Exception as e:
        raise Exception(f"所有 TTS 引擎均失败: {e}")

# ==================== 从原始音频截取片段 ====================
async def extract_audio_segment(original_audio_path, start, end, out_path):
    cmd = [
        "ffmpeg", "-i", original_audio_path, "-ss", str(start), "-to", str(end),
        "-c", "copy", "-avoid_negative_ts", "make_zero", out_path, "-y"
    ]
    await run_cmd(cmd)
    if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
        cmd = [
            "ffmpeg", "-i", original_audio_path, "-ss", str(start), "-to", str(end),
            "-acodec", "libmp3lame", "-q:a", "2", out_path, "-y"
        ]
        await run_cmd(cmd)
    return out_path

# ==================== 多说话人全配音生成 ====================
async def generate_full_dubbing(sentences, work_dir, target_lang, total_dur, speaker_ref_map, original_audio_path, speaker_gender_map):
    if not sentences:
        return None

    async def gen_one(idx, sent):
        text = sent["translated"]
        if not text.strip():
            return (idx, None, 0.0)
        spk = sent["speaker"]
        ref_audio = speaker_ref_map.get(spk, None)
        gender = speaker_gender_map.get(spk, 'male')
        out_mp3 = os.path.join(work_dir, f"seg_{idx:04d}_{spk}.mp3")
        try:
            await asyncio.wait_for(
                generate_tts_with_gender(text, ref_audio, out_mp3, target_lang, gender, spk),
                timeout=TTS_TIMEOUT
            )
            if not os.path.exists(out_mp3) or os.path.getsize(out_mp3) < 1000:
                raise Exception("生成的文件无效")
            dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", out_mp3]
            stdout, _ = await run_cmd(dur_cmd)
            duration = float(stdout.decode().strip()) if stdout else 0.0
            if duration < 0.1:
                raise Exception(f"时长过短 ({duration:.2f}s)")
        except asyncio.TimeoutError:
            print(f"句子 {idx} TTS 超时", flush=True)
            return (idx, None, 0.0)
        except Exception as e:
            print(f"句子 {idx} TTS 失败: {e}", flush=True)
            fallback = os.path.join(work_dir, f"seg_{idx:04d}_fallback_original.mp3")
            try:
                await extract_audio_segment(original_audio_path, sent["start"], sent["end"], fallback)
                await apply_volume_gain(fallback, fallback, gain_db=4.0)
                dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", fallback]
                stdout, _ = await run_cmd(dur_cmd)
                duration = float(stdout.decode().strip()) if stdout else (sent["end"] - sent["start"])
                print(f"句子 {idx} 降级保留原声", flush=True)
                return (idx, fallback, duration)
            except:
                return (idx, None, 0.0)
        print(f"🎙️ 生成配音句子 {idx} (说话人 {spk})", flush=True)
        return (idx, out_mp3, duration)

    tasks = [gen_one(i, sent) for i, sent in enumerate(sentences)]
    results = await asyncio.gather(*tasks)

    segs = []
    for idx, path, dur in sorted(results, key=lambda x: x[0]):
        if path and dur > 0:
            start = sentences[idx]["start"]
            segs.append((start, path, dur))

    if not segs:
        print("未生成任何有效的配音片段", flush=True)
        return None

    silence = os.path.join(work_dir, "silence.mp3")
    silence_cmd = ["ffmpeg", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=stereo", "-t", str(total_dur), "-q:a", "2", silence, "-y"]
    await run_cmd(silence_cmd)

    filter_parts, inputs = [], []
    for i, (start, path, _) in enumerate(segs):
        delay_ms = int(start * 1000)
        filter_parts.append(f"[{i}:a]adelay={delay_ms}|{delay_ms}[a{i}]")
        inputs.extend(["-i", path])
    filter_parts.append(f"{''.join([f'[a{i}]' for i in range(len(segs))])}amix=inputs={len(segs)}:duration=longest[aout]")
    filter_chain = ";".join(filter_parts)
    out_audio = os.path.join(work_dir, "dubbed_final.mp3")
    cmd = ["ffmpeg"] + inputs + ["-filter_complex", filter_chain, "-map", "[aout]", "-ac", "2", "-ar", "24000", out_audio, "-y"]
    await run_cmd(cmd)

    if not os.path.exists(out_audio) or os.path.getsize(out_audio) < 1000:
        print("最终配音文件无效（文件过小）", flush=True)
        return None
    dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", out_audio]
    stdout, _ = await run_cmd(dur_cmd)
    total_dur = float(stdout.decode().strip()) if stdout else 0.0
    if total_dur < 0.5:
        print(f"最终配音文件时长过短 ({total_dur:.2f}s)", flush=True)
        return None
    print(f"最终配音文件有效，时长 {total_dur:.2f}s", flush=True)
    return out_audio

# ==================== 混合背景 ====================
async def mix_with_background(video_path, dubbed_audio, out_path, keep_bg):
    print(f"混合模式: keep_bg={keep_bg}, DEMUCS={DEMUCS_AVAILABLE}", flush=True)
    if not dubbed_audio or not os.path.exists(dubbed_audio) or os.path.getsize(dubbed_audio) < 1000:
        print("配音无效，复制原视频", flush=True)
        shutil.copy(video_path, out_path)
        return

    total_duration = await get_video_duration(video_path)

    orig_audio = video_path.replace(".mp4", "_orig_audio.mp3")
    extract = ["ffmpeg", "-i", video_path, "-vn", "-acodec", "libmp3lame", "-q:a", "2", orig_audio, "-y"]
    await run_cmd(extract)

    bg_audio = None
    if keep_bg and DEMUCS_AVAILABLE:
        try:
            print("正在分离人声和背景...", flush=True)
            temp_dir = tempfile.mkdtemp(prefix="bg_extract_")
            bg_audio = await extract_background_stems(orig_audio, temp_dir)
            shutil.rmtree(temp_dir, ignore_errors=True)
            print(f"纯背景提取成功: {bg_audio}", flush=True)
        except Exception as e:
            print(f"纯背景提取失败: {e}，将使用原始音频作为背景", flush=True)
            bg_audio = None

    if bg_audio is None:
        bg_audio = orig_audio
        print("使用原始音频作为背景", flush=True)

    denoised_bg = bg_audio.replace(".mp3", "_denoised.mp3")
    denoise_cmd = ["ffmpeg", "-i", bg_audio, "-af", "afftdn=nf=-25", denoised_bg, "-y"]
    await run_cmd(denoise_cmd)
    if os.path.exists(denoised_bg) and os.path.getsize(denoised_bg) > 0:
        bg_audio = denoised_bg
        print("背景音已降噪", flush=True)

    dubbed_gained = dubbed_audio.replace(".mp3", "_gain.mp3")
    await apply_volume_gain(dubbed_audio, dubbed_gained, gain_db=6.0)

    mixed_audio = video_path.replace(".mp4", "_mixed.mp3")
    mix_cmd = [
        "ffmpeg", "-i", bg_audio, "-i", dubbed_gained,
        "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=longest:dropout_transition=2[aout]",
        "-map", "[aout]", "-ac", "2", "-ar", "44100", mixed_audio, "-y"
    ]
    await run_cmd(mix_cmd)

    replace = [
        "ffmpeg", "-i", video_path, "-i", mixed_audio,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-map", "0:v:0", "-map", "1:a:0", out_path, "-y"
    ]
    await run_cmd(replace)

    for tmp in [orig_audio, bg_audio, dubbed_gained, mixed_audio]:
        if tmp and os.path.exists(tmp) and tmp != orig_audio and tmp != bg_audio:
            os.unlink(tmp)
    if bg_audio and bg_audio != orig_audio and os.path.exists(bg_audio):
        os.unlink(bg_audio)

    print("✅ 混合完成：背景音完整保留，配音清晰", flush=True)

# ==================== 基础辅助 ====================
# 存储每个任务对应的子进程，用于取消时强制终止
_running_subprocesses = {}

async def run_cmd(cmd, task_id=None, timeout=600):
    """真正异步子进程执行，支持超时和取消，不会阻塞事件循环"""
    print(f"🔧 执行命令: {' '.join(cmd)}", flush=True)
    start_time = time.time()
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        if task_id:
            _running_subprocesses[task_id] = proc

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            print(f"⚠️ 命令执行超时 (>{timeout}s): {' '.join(cmd)}", flush=True)
            proc.kill()
            await proc.wait()
            raise subprocess.TimeoutExpired(cmd, timeout)

        elapsed = time.time() - start_time
        if proc.returncode != 0:
            error_msg = stderr.decode('utf-8', errors='replace')[:500]
            print(f"❌ 命令失败 (耗时 {elapsed:.1f}s): {' '.join(cmd)}\n错误: {error_msg}", flush=True)
            raise subprocess.CalledProcessError(proc.returncode, cmd, output=stdout, stderr=stderr)

        print(f"✅ 命令成功 (耗时 {elapsed:.1f}s)", flush=True)
        return stdout, stderr

    except asyncio.CancelledError:
        if task_id and task_id in _running_subprocesses:
            proc = _running_subprocesses[task_id]
            print(f"🛑 取消命令，终止子进程 PID {proc.pid}", flush=True)
            try:
                proc.kill()
                await proc.wait()
            except:
                pass
        raise
    finally:
        if task_id and task_id in _running_subprocesses:
            del _running_subprocesses[task_id]

async def get_video_duration(path, task_id=None):
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", path]
    stdout, _ = await run_cmd(cmd, task_id=task_id, timeout=30)
    return float(stdout.decode().strip())

async def split_video(video_path, seg_dur=120, task_id=None):
    print(f"📊 开始分片，视频路径: {video_path}, 分片时长: {seg_dur}s", flush=True)
    total = await get_video_duration(video_path, task_id=task_id)
    print(f"📹 视频总时长: {total:.2f}s", flush=True)
    segs = []
    num_segments = int((total + seg_dur - 1) // seg_dur)
    for idx, start in enumerate(range(0, int(total), seg_dur)):
        end = min(start + seg_dur, total)
        seg_path = f"/tmp/segment_{start}_{end}.mp4"
        cmd = ["ffmpeg", "-i", video_path, "-ss", str(start), "-t", str(seg_dur), "-c", "copy", seg_path, "-y"]
        await run_cmd(cmd, task_id=task_id, timeout=120)
        segs.append({"path": seg_path, "start": start, "end": end})
        print(f"  分片 {idx+1}/{num_segments}: {start:.1f}s - {end:.1f}s", flush=True)
    return segs, total

async def burn_subtitles(video_path, srt_path, out_path, task_id=None):
    style = "FontSize=24,PrimaryColour=&H00FFFFFF,BackColour=&H80000000,Outline=1,Shadow=1,Alignment=2,MarginV=20"
    cmd = [
        "ffmpeg", "-i", video_path,
        "-vf", f"subtitles={srt_path}:force_style='{style}'",
        "-c:v", "h264_nvenc", "-preset", "p4", "-b:v", "2M",
        "-maxrate", "4M", "-bufsize", "4M",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        out_path, "-y"
    ]
    await run_cmd(cmd, task_id=task_id, timeout=14400)
    print(f"字幕烧录完成: {out_path}", flush=True)

async def translate_text(text, target_lang):
    if not text.strip():
        return ""
    from deep_translator import GoogleTranslator
    lang_map = {"zh-CN": "zh-CN", "en": "en", "ja": "ja", "ko": "ko", "fr": "fr", "de": "de",
                "es": "es", "ru": "ru", "it": "it", "pt": "pt", "ar": "ar", "th": "th", "vi": "vi"}
    lang = lang_map.get(target_lang, target_lang)
    async with TRANSLATE_SEMAPHORE:
        await asyncio.sleep(random.uniform(0.2, 1.0))
        for attempt in range(5):
            try:
                res = await asyncio.wait_for(
                    asyncio.to_thread(lambda: GoogleTranslator(source="auto", target=lang, timeout=30).translate(text[:4000])),
                    timeout=45
                )
                if res:
                    return res
            except Exception as e:
                print(f"翻译重试 {attempt+1}/5: {e}", flush=True)
                if attempt < 4:
                    await asyncio.sleep(2 ** attempt)
                continue
        print(f"翻译最终失败，返回原文: {text[:50]}...", flush=True)
        return text

# ==================== 取消任务辅助 ====================
async def is_cancelled(task_id: str) -> bool:
    return r.exists(f"{CANCEL_PREFIX}{task_id}") == 1

async def cancel_task(task_id: str) -> bool:
    if r.exists(f"{LONG_TASK_PREFIX}{task_id}"):
        r.setex(f"{CANCEL_PREFIX}{task_id}", 3600, "1")
        if task_id in _running_subprocesses:
            proc = _running_subprocesses[task_id]
            print(f"🛑 强制终止任务 {task_id} 的子进程 PID {proc.pid}", flush=True)
            try:
                proc.kill()
                await proc.wait()
            except:
                pass
        return True
    return False

# ==================== 主流程 ====================
async def process_video_task(
    task_id, file_content, filename, target_lang, seg_dur, max_seg,
    gen_sub, gen_dub, bilingual, keep_bg, subtitle_offset_ms=0
):
    video_path = f"/tmp/{task_id}_original.mp4"
    ref_paths_to_clean = []
    try:
        print(f"🚀 任务 {task_id} 开始处理", flush=True)
        with open(video_path, "wb") as f:
            f.write(file_content)
        print(f"📁 视频已保存: {video_path} ({len(file_content) / (1024**3):.2f} GB)", flush=True)

        def save_status(status):
            r.setex(f"{LONG_TASK_PREFIX}{task_id}", 86400, json.dumps(status))

        status = {"status": "processing", "progress": 0, "total_segments": 0, "processed_segments": 0,
                  "created_at": time.time(), "video_url": None, "final_video": None, "srt_url": None, "error": None}
        save_status(status)

        if await is_cancelled(task_id):
            raise asyncio.CancelledError("任务已被用户取消")

        print("📊 开始分片...", flush=True)
        segments, total_duration = await split_video(video_path, seg_dur, task_id=task_id)
        if await is_cancelled(task_id):
            raise asyncio.CancelledError("任务已被用户取消")

        if max_seg > 0:
            segments = segments[:max_seg]
        total_segments = len(segments)
        status["total_segments"] = total_segments
        status["total_duration"] = total_duration
        save_status(status)
        print(f"📊 分片完成，共 {total_segments} 个片段", flush=True)

        all_sentences = []
        seg_audio_files = []
        for idx, seg in enumerate(segments):
            if await is_cancelled(task_id):
                raise asyncio.CancelledError("任务已被用户取消")

            status["processed_segments"] = idx
            status["progress"] = int(idx / total_segments * 100) if total_segments else 0
            save_status(status)
            print(f"🎙️ 处理分段 {idx+1}/{total_segments}, 进度 {status['progress']}%", flush=True)

            audio_path = tempfile.NamedTemporaryFile(suffix=".wav").name
            cmd = ["ffmpeg", "-i", seg["path"], "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", audio_path, "-y"]
            await run_cmd(cmd, task_id=task_id, timeout=120)
            seg_audio_files.append(audio_path)

            sents = transcribe(audio_path, seg["start"])
            all_sentences.extend(sents)
            os.unlink(seg["path"])

        if await is_cancelled(task_id):
            raise asyncio.CancelledError("任务已被用户取消")

        print(f"🌐 并发翻译 {len(all_sentences)} 个句子...", flush=True)
        trans_tasks = [translate_text(s["text"], target_lang) for s in all_sentences]
        translated = await asyncio.gather(*trans_tasks)
        print("✅ 翻译完成", flush=True)

        if await is_cancelled(task_id):
            raise asyncio.CancelledError("任务已被用户取消")

        full_original_audio = f"/tmp/{task_id}_full_original.mp3"
        extract_full_audio = ["ffmpeg", "-i", video_path, "-vn", "-acodec", "libmp3lame", "-q:a", "2", full_original_audio, "-y"]
        await run_cmd(extract_full_audio, task_id=task_id, timeout=300)

        final_sentences = []
        speaker_ref_map = {}
        speaker_gender_map = {}
        speaker_labels = []

        if gen_dub:
            # 说话人分离（略，保持原有逻辑）
            diarization_success = False
            if PYANNOTE_AVAILABLE:
                full_audio = f"/tmp/{task_id}_full.wav"
                concat_list = f"/tmp/{task_id}_concat.txt"
                with open(concat_list, "w") as f:
                    for seg_audio in seg_audio_files:
                        f.write(f"file '{seg_audio}'\n")
                concat_cmd = ["ffmpeg", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", full_audio, "-y"]
                try:
                    await run_cmd(concat_cmd, task_id=task_id, timeout=120)
                    os.unlink(concat_list)
                    diar_segments = await diarize_audio(full_audio)
                    if diar_segments:
                        for sent in all_sentences:
                            mid = (sent["start"] + sent["end"]) / 2
                            found = None
                            for ds in diar_segments:
                                if ds["start"] <= mid <= ds["end"]:
                                    found = ds["speaker"]
                                    break
                            speaker_labels.append(found if found else f"SPEAKER_{len(speaker_labels)}")
                        diarization_success = True
                    else:
                        print("pyannote 未返回任何分段", flush=True)
                    os.unlink(full_audio)
                except Exception as e:
                    print(f"pyannote 说话人分离失败: {e}，将使用性别区分", flush=True)
                    if os.path.exists(full_audio):
                        os.unlink(full_audio)
                    if os.path.exists(concat_list):
                        os.unlink(concat_list)

            if not diarization_success:
                print("降级为性别区分", flush=True)
                gender_tasks = []
                for sent in all_sentences:
                    seg_idx = -1
                    for i, seg in enumerate(segments):
                        if seg["start"] <= sent["start"] < seg["end"]:
                            seg_idx = i
                            break
                    if seg_idx >= 0:
                        af = seg_audio_files[seg_idx]
                        offset = sent["start"] - segments[seg_idx]["start"]
                        duration = sent["end"] - sent["start"]
                        gender_tasks.append(predict_gender(af, offset, offset+duration))
                    else:
                        gender_tasks.append(asyncio.to_thread(lambda: 'male'))
                genders = await asyncio.gather(*gender_tasks)
                speaker_labels = genders

            for i, sent in enumerate(all_sentences):
                speaker = speaker_labels[i] if i < len(speaker_labels) else "unknown"
                if speaker not in speaker_ref_map:
                    seg_idx = -1
                    for j, seg in enumerate(segments):
                        if seg["start"] <= sent["start"] < seg["end"]:
                            seg_idx = j
                            break
                    if seg_idx >= 0:
                        af = seg_audio_files[seg_idx]
                        offset = sent["start"] - segments[seg_idx]["start"]
                        dur = sent["end"] - sent["start"]
                        ref_filename = f"{task_id}_ref_{speaker}.wav"
                        ref_path = str(REF_AUDIO_DIR / ref_filename)
                        cmd = ["ffmpeg", "-i", af, "-ss", str(offset), "-t", str(dur), "-c", "copy", ref_path, "-y"]
                        try:
                            await run_cmd(cmd, task_id=task_id, timeout=60)
                            converted_path = ref_path.replace(".wav", "_22050.wav")
                            conv_cmd = ["ffmpeg", "-i", ref_path, "-ar", "22050", "-ac", "1", converted_path, "-y"]
                            await run_cmd(conv_cmd, task_id=task_id, timeout=60)
                            os.unlink(ref_path)
                            speaker_ref_map[speaker] = converted_path
                            ref_paths_to_clean.append(converted_path)
                            print(f"为说话人 {speaker} 提取参考音频: {converted_path}", flush=True)
                        except Exception as e:
                            print(f"提取参考音频失败: {e}", flush=True)
                    if speaker not in speaker_gender_map and seg_idx >= 0:
                        gender = await predict_gender(af, offset, offset+dur) if seg_idx >=0 else 'male'
                        speaker_gender_map[speaker] = gender
                        print(f"说话人 {speaker} 性别识别为: {gender}", flush=True)

            for i, sent in enumerate(all_sentences):
                trans_text = translated[i] if translated[i] else ""
                filtered = filter_meaningless_text(trans_text)
                if not filtered:
                    print(f"句子 {i} 过滤后为空，跳过", flush=True)
                    continue
                speaker = speaker_labels[i] if i < len(speaker_labels) else "unknown"
                final_sentences.append({
                    "start": sent["start"],
                    "end": sent["end"],
                    "original": sent["text"],
                    "translated": filtered,
                    "speaker": speaker
                })
        else:
            for i, sent in enumerate(all_sentences):
                trans_text = translated[i] if translated[i] else ""
                filtered = filter_meaningless_text(trans_text)
                if gen_sub and not filtered:
                    if not trans_text:
                        filtered = sent["text"]
                elif not gen_sub:
                    if not filtered:
                        continue
                final_sentences.append({
                    "start": sent["start"],
                    "end": sent["end"],
                    "original": sent["text"],
                    "translated": filtered if filtered else sent["text"],
                    "speaker": "unknown"
                })

        if await is_cancelled(task_id):
            raise asyncio.CancelledError("任务已被用户取消")

        results = []
        for seg in segments:
            orig = " ".join([s["original"] for s in final_sentences if seg["start"] <= s["start"] < seg["end"]])
            trans = " ".join([t["translated"] for t in final_sentences if seg["start"] <= t["start"] < seg["end"]])
            results.append({"segment": len(results)+1, "start": seg["start"], "end": seg["end"], "original": orig, "translated": trans})

        final_video = None
        final_srt = None
        work_dir = tempfile.mkdtemp()
        dubbed_audio = None

        if gen_sub and final_sentences:
            srt_path = os.path.join(work_dir, "sub.srt")
            generate_srt(final_sentences, srt_path, bilingual, subtitle_offset_ms)
            video_with_sub = os.path.join(work_dir, "with_sub.mp4")
            await burn_subtitles(video_path, srt_path, video_with_sub, task_id=task_id)
            final_video = video_with_sub
            final_srt = srt_path
        elif not gen_dub:
            final_video = video_path

        if gen_dub and final_sentences and speaker_ref_map:
            print("生成多说话人配音...", flush=True)
            try:
                dubbed_audio = await generate_full_dubbing(
                    final_sentences, work_dir, target_lang, total_duration,
                    speaker_ref_map, full_original_audio, speaker_gender_map
                )
            except Exception as e:
                print(f"配音生成失败: {e}", flush=True)
                traceback.print_exc()

            out_file = OUTPUT_DIR / f"{Path(filename).stem}_dubbed.mp4"
            if dubbed_audio and os.path.exists(dubbed_audio) and os.path.getsize(dubbed_audio) >= 1000:
                if final_video is None:
                    await mix_with_background(video_path, dubbed_audio, str(out_file), keep_bg)
                else:
                    await mix_with_background(final_video, dubbed_audio, str(out_file), keep_bg)
                final_video = str(out_file)
            else:
                print("配音无效，保留原视频无配音", flush=True)
                if final_video is None:
                    final_video = video_path

        if final_video and not str(final_video).startswith(str(OUTPUT_DIR)):
            out_name = f"{Path(filename).stem}_output.mp4"
            dest = OUTPUT_DIR / out_name
            shutil.move(final_video, dest)
            final_video = str(dest)

        for af in seg_audio_files:
            if os.path.exists(af):
                os.unlink(af)
        for ref_path in ref_paths_to_clean:
            if os.path.exists(ref_path):
                os.unlink(ref_path)
        if os.path.exists(full_original_audio):
            os.unlink(full_original_audio)
        shutil.rmtree(work_dir, ignore_errors=True)

        full_original = " ".join([s["original"] for s in final_sentences])
        full_translated = " ".join([s["translated"] for s in final_sentences])

        final_status = {
            "status": "completed" if final_video else "failed",
            "progress": 100 if final_video else 0,
            "total_segments": total_segments,
            "processed_segments": total_segments,
            "total_duration": total_duration,
            "created_at": time.time(),
            "video_url": f"/static/ai_video/{Path(final_video).name}" if final_video else None,
            "final_video": final_video,
            "srt_url": f"/download_srt/{task_id}" if final_srt else None,
            "results": results,
            "error": None if final_video else "最终视频文件不存在"
        }
        save_status(final_status)

        if final_video:
            latest = {"video_url": final_status["video_url"], "final_video": final_video,
                      "original_text": full_original, "translated_text": full_translated, "timestamp": time.time()}
            r.setex("voice:latest_completed", 86400, json.dumps(latest))
            print("📌 已保存最新结果", flush=True)

        print(f"✅ 任务完成: {task_id}", flush=True)
    except asyncio.CancelledError as ce:
        print(f"🛑 任务 {task_id} 被用户取消: {ce}", flush=True)
        cancel_status = {"status": "cancelled", "progress": 0, "error": "任务已被用户取消", "created_at": time.time()}
        r.setex(f"{LONG_TASK_PREFIX}{task_id}", 86400, json.dumps(cancel_status))
    except Exception as e:
        error_msg = str(e)
        print(f"❌ 任务失败: {task_id} - {error_msg}", flush=True)
        traceback.print_exc()
        error_status = {"status": "failed", "progress": 0, "error": error_msg, "created_at": time.time()}
        r.setex(f"{LONG_TASK_PREFIX}{task_id}", 86400, json.dumps(error_status))
    finally:
        r.delete(f"{CANCEL_PREFIX}{task_id}")
        for ref_path in ref_paths_to_clean:
            if os.path.exists(ref_path):
                try:
                    os.unlink(ref_path)
                except:
                    pass
        if os.path.exists(video_path):
            os.unlink(video_path)
        print(f"🧹 任务 {task_id} 临时文件已清理", flush=True)

# ==================== API ====================
@app.post("/api/transcribe")
async def api_transcribe(file: UploadFile = File(...)):
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        tmp.write(await file.read())
        audio_path = tmp.name
        sents = transcribe(audio_path)
        return {"success": True, "text": " ".join([s["text"] for s in sents])}

@app.post("/api/translate")
async def api_translate(text: str = Form(...), target_lang: str = Form("zh-CN")):
    result = await translate_text(text, target_lang)
    return {"success": True, "original": text, "translated": result}

@app.post("/api/process_long_video")
async def process_long_video(
    file: UploadFile = File(...),
    target_lang: str = Form("zh-CN"),
    segment_duration: int = Form(120),
    max_segments: int = Form(0),
    generate_subtitle: str = Form("true"),
    generate_dubbing: str = Form("false"),
    subtitle_type: str = Form("translated"),
    keep_background: str = Form("true"),
    subtitle_offset_ms: int = Form(0)
):
    gen_sub = generate_subtitle.lower() == "true"
    gen_dub = generate_dubbing.lower() == "true"
    bilingual = (subtitle_type.lower() == "bilingual")
    keep_bg = keep_background.lower() == "true"

    task_id = str(uuid.uuid4())
    print(f"\n📹 提交任务: {task_id} (字幕={gen_sub}, 配音={gen_dub}, 目标语言={target_lang}, 字幕偏移={subtitle_offset_ms}ms)", flush=True)
    file_content = await file.read()
    filename = file.filename

    initial = {"status": "queued", "progress": 0, "total_segments": 0, "processed_segments": 0,
               "created_at": time.time(), "video_url": None, "final_video": None, "srt_url": None, "error": None}
    r.setex(f"{LONG_TASK_PREFIX}{task_id}", 86400, json.dumps(initial))

    r.setex("voice:latest_task_id", 86400, task_id)

    r.delete("voice:latest_completed")
    print("🗑️ 清除缓存", flush=True)

    asyncio.create_task(process_video_task(
        task_id, file_content, filename, target_lang, segment_duration, max_segments,
        gen_sub, gen_dub, bilingual, keep_bg, subtitle_offset_ms
    ))

    return {"success": True, "task_id": task_id, "status": "queued", "message": "任务已提交"}

@app.post("/api/cancel_task/{task_id}")
async def cancel_task_endpoint(task_id: str):
    success = await cancel_task(task_id)
    if not success:
        raise HTTPException(404, "任务不存在")
    return {"success": True, "message": "任务取消请求已发送，任务将在下一个检查点停止"}

@app.get("/api/long_video_status/{task_id}")
async def get_status(task_id: str):
    data = r.get(f"{LONG_TASK_PREFIX}{task_id}")
    if data is None:
        raise HTTPException(404, "任务不存在")
    return json.loads(data)

@app.get("/api/latest_completed_task")
async def latest():
    data = r.get("voice:latest_completed")
    return json.loads(data) if data else {"success": False}

@app.get("/api/current_task")
async def get_current_task():
    task_id = r.get("voice:latest_task_id")
    if not task_id:
        return {"success": False, "has_task": False}
    data = r.get(f"{LONG_TASK_PREFIX}{task_id}")
    if not data:
        r.delete("voice:latest_task_id")
        return {"success": False, "has_task": False}
    task = json.loads(data)
    if task["status"] in ["completed", "failed", "cancelled"]:
        created_at = task.get("created_at", 0)
        if time.time() - created_at > 600:
            r.delete("voice:latest_task_id")
            return {"success": False, "has_task": False}
    return {"success": True, "has_task": True, "task_id": task_id, "status": task}

@app.get("/download_srt/{task_id}")
async def download_srt(task_id: str):
    data = r.get(f"{LONG_TASK_PREFIX}{task_id}")
    if not data:
        raise HTTPException(404)
    task = json.loads(data)
    srt_file = OUTPUT_DIR / f"{task_id}.srt"
    if not srt_file.exists():
        raise HTTPException(404)
    return FileResponse(srt_file, filename=f"{task_id}.srt", media_type="text/plain")

@app.get("/static/ai_video/{filename}")
async def serve_video(filename: str):
    path = OUTPUT_DIR / filename
    if path.exists():
        return FileResponse(path)
    raise HTTPException(404)

@app.get("/health")
async def health():
    return {"status": "ok", "service": "voice-pro-api", "redis": "connected",
            "demucs": DEMUCS_AVAILABLE, "vad": VAD_AVAILABLE,
            "pyannote": PYANNOTE_AVAILABLE}

# ==================== 辅助函数 ====================
def transcribe(audio_path, offset=0.0):
    try:
        segs, info = whisper_model.transcribe(audio_path, beam_size=5)
        result = [{"start": s.start+offset, "end": s.end+offset, "text": s.text} for s in segs]
        print(f"转写完成: {info.language}, 句子数={len(result)}", flush=True)
        return result
    except Exception as e:
        print(f"转写失败: {e}", flush=True)
        return []

def format_srt_time(sec):
    h = int(sec//3600)
    m = int((sec%3600)//60)
    s = int(sec%60)
    ms = int((sec%1)*1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def generate_srt(sentences, out_path, bilingual=False, offset_ms=0):
    with open(out_path, "w", encoding="utf-8") as f:
        for i, seg in enumerate(sentences, 1):
            # 应用全局偏移（毫秒转秒）
            start = seg["start"] + offset_ms / 1000.0
            end = seg["end"] + offset_ms / 1000.0
            # 确保时间不为负
            start = max(start, 0)
            end = max(end, 0)
            start_str = format_srt_time(start)
            end_str = format_srt_time(end)
            if bilingual:
                orig = seg.get("original", "")
                trans = seg.get("translated", "")
                text = f"{orig}\n{trans}" if orig.strip() else trans
            else:
                text = seg.get("translated", "")
            if text:
                f.write(f"{i}\n{start_str} --> {end_str}\n{text}\n\n")
    print(f"SRT生成: {out_path} (偏移 {offset_ms}ms)", flush=True)

# ==================== 清理任务 ====================
async def disk_cleanup():
    while True:
        try:
            now = datetime.now()
            total = 0
            for f in OUTPUT_DIR.glob("*.mp4"):
                if f.stat().st_mtime < (now - timedelta(hours=3)).timestamp():
                    f.unlink()
                else:
                    total += f.stat().st_size
            if total > 30*1024**3:
                for f in sorted(OUTPUT_DIR.glob("*.mp4"), key=lambda x: x.stat().st_mtime):
                    if total <= 30*1024**3:
                        break
                    total -= f.stat().st_size
                    f.unlink()
            for f in REF_AUDIO_DIR.glob("*.wav"):
                if f.stat().st_mtime < (now - timedelta(hours=24)).timestamp():
                    f.unlink()
        except Exception as e:
            print(f"磁盘清理错误: {e}", flush=True)
        await asyncio.sleep(40*60)

async def task_cleanup():
    while True:
        try:
            now = time.time()
            for key in r.scan_iter(f"{LONG_TASK_PREFIX}*"):
                data = r.get(key)
                if data and now - json.loads(data).get("created_at", 0) > 86400:
                    r.delete(key)
            for key in r.scan_iter(f"{CANCEL_PREFIX}*"):
                if not r.exists(key.replace(CANCEL_PREFIX, LONG_TASK_PREFIX)):
                    r.delete(key)
        except Exception as e:
            print(f"任务清理错误: {e}", flush=True)
        await asyncio.sleep(3600)

@app.on_event("startup")
async def startup():
    asyncio.create_task(disk_cleanup())
    asyncio.create_task(task_cleanup())
    asyncio.create_task(check_xtts())

if __name__ == "__main__":
    import uvicorn
    print("\n🚀 启动 Voice-Pro API (电影级混音，背景完整保留)")
    uvicorn.run(app, host="0.0.0.0", port=8006)
