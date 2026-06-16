import os
os.environ["COQUI_TOS_AGREED"] = "1"

# backend/workers/worker_voice_clone.py
"""
Voice Clone Worker - 语音合成工作器
支持多种 TTS 提供商，包括 XTTS Gateway (端口 8003)
"""

import os
import time
import json
import traceback
import requests
import tempfile
from pathlib import Path

import torch
import base64

from backend.core.infra.redis_client import (
    pop_task,
    save_result
)

# =====================================================
# 🚀 切换到 Redis Event Bus
# =====================================================
from backend.core.runtime.redis_event_bus import redis_event_bus

from backend.voice.voice_registry import VoiceRegistry


# =====================================================
# 🎤 Voice Sync Worker (支持 XTTS Gateway)
# =====================================================
class VoiceCloneWorker:

    def __init__(self):

        print("\n🎤 ====================================")
        print("🎤 Voice Sync Worker (XTTS Gateway Mode)")
        print("🎤 ====================================\n")

        # 检测 GPU
        self.use_gpu = torch.cuda.is_available()
        print(f"🧠 GPU Available: {self.use_gpu}")

        # =====================================================
        # XTTS Gateway 配置
        # =====================================================
        self.xtts_gateway_url = os.getenv("XTTS_GATEWAY_URL", "http://localhost:8003")
        self.xtts_timeout = int(os.getenv("XTTS_TIMEOUT", 60))
        
        # 测试 XTTS Gateway 连接
        self._test_xtts_gateway()

        # 输出目录
        self.output_dir = Path("/home/computer01/xiangmu02/ai_system/storage/voice_outputs")
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 语音注册表
        self.registry = VoiceRegistry()
        self.default_wav = self.registry.default_voice_path

        # TTS 提供商映射
        self.providers = {
            "xtts_gateway": self._xtts_gateway,      # 新增：通过 Gateway
            "xtts_local": self._xtts_local,           # 保留本地模式（备用）
            "openai": self._openai_tts,
            "elevenlabs": self._elevenlabs_tts,
            "aliyun": self._aliyun_tts
        }

        print(f"📡 XTTS Gateway: {self.xtts_gateway_url}")
        print(f"💾 Output Dir: {self.output_dir}")
        print("✅ Voice Worker 初始化完成\n")

    # =====================================================
    # 🔍 测试 XTTS Gateway 连接
    # =====================================================
    def _test_xtts_gateway(self):
        """测试 XTTS Gateway 是否可用"""
        try:
            response = requests.get(
                f"{self.xtts_gateway_url}/health",
                timeout=5
            )
            if response.status_code == 200:
                health = response.json()
                print(f"✅ XTTS Gateway 连接成功")
                print(f"   Model: {health.get('model_name', 'unknown')}")
                print(f"   Model Loaded: {health.get('model_loaded', False)}")
                print(f"   GPU: {health.get('gpu_available', False)}")
                print(f"   Storage: {health.get('storage_dir', 'unknown')}")
                return True
            else:
                print(f"⚠️ XTTS Gateway 健康检查失败: {response.status_code}")
                return False
        except Exception as e:
            print(f"⚠️ XTTS Gateway 连接失败: {e}")
            print(f"   将使用本地 XTTS 模式（如果可用）")
            return False

    # =====================================================
    # 🚀 MAIN LOOP
    # =====================================================
    def run(self):

        print("🎤 Voice Worker running...\n")

        while True:

            task = None

            try:

                task = pop_task("voice_queue")

                if not task:
                    time.sleep(0.2)
                    continue

                task_id = task.get("task_id") or task.get("id")
                payload = task.get("payload", {})

                text = payload.get("text", "")
                speaker_id = payload.get("speaker_id", None)
                provider = payload.get("provider", "xtts_gateway")  # 默认使用 gateway
                
                # 兼容旧版本
                if provider == "xtts_local" and self._is_gateway_available():
                    provider = "xtts_gateway"

                print("\n🎤 ================================")
                print(f"🎤 TASK: {task_id}")
                print(f"🎤 PROVIDER: {provider}")
                print(f"🎤 TEXT: {text[:100]}...")
                print("🎤 ================================\n")

                if provider not in self.providers:
                    raise ValueError(f"Unknown provider: {provider}")

                sync_meta = {
                    "task_id": task_id,
                    "text": text,
                    "provider": provider,
                    "speaker_id": speaker_id,
                    "start_ts": time.time(),
                    "text_length": len(text)
                }

                synth_func = self.providers[provider]

                output_path = synth_func(
                    text=text,
                    speaker_id=speaker_id,
                    task_id=task_id,
                    sync_meta=sync_meta
                )

                sync_meta["end_ts"] = time.time()
                sync_meta["duration"] = sync_meta["end_ts"] - sync_meta["start_ts"]
                sync_meta["audio_path"] = output_path

                # =====================================================
                # 💾 SAVE RESULT
                # =====================================================
                save_result(task_id, {
                    "status": "done",
                    "type": "voice",
                    "provider": provider,
                    "audio_url": output_path,
                    "sync_meta": sync_meta,
                    "speaker_id": speaker_id
                })

                # =====================================================
                # 📡 EVENT BUS → Redis Pub/Sub
                # =====================================================
                try:
                    redis_event_bus.publish(task_id, {
                        "task_id": task_id,
                        "type": "voice_done",
                        "data": {
                            "audio_url": output_path,
                            "provider": provider,
                            "duration": sync_meta["duration"]
                        }
                    })
                except Exception as e:
                    print("⚠️ redis event publish failed:", e)

                print(f"✅ VOICE DONE: {output_path}")
                print(f"   Duration: {sync_meta['duration']:.2f}s")

            except Exception as e:

                print("❌ VOICE ERROR")
                print(traceback.format_exc())

                try:
                    if task:
                        task_id = task.get("task_id") or task.get("id")

                        save_result(task_id, {
                            "status": "error",
                            "error": str(e)
                        })

                        try:
                            redis_event_bus.publish(task_id, {
                                "task_id": task_id,
                                "type": "voice_error",
                                "data": {
                                    "error": str(e)
                                }
                            })
                        except:
                            pass

                except:
                    pass

                time.sleep(0.5)

    # =====================================================
    # 🟢 XTTS GATEWAY (主要方式 - 通过 HTTP API)
    # =====================================================
    def _xtts_gateway(self, text, speaker_id, task_id, sync_meta):
        """
        通过 XTTS Gateway HTTP API 合成语音
        端口: 8003
        """
        # 解析参考音频路径
        speaker_wav = self._resolve_speaker_wav(speaker_id)
        
        # 输出文件路径
        output_path = self.output_dir / f"{task_id}.wav"
        
        try:
            # 构建请求
            request_body = {
                "text": text,
                "language": "zh",
                "speed": 1.0,
                "return_audio_url": False,  # 直接返回二进制
                "task_id": task_id
            }
            
            # 如果有参考音频，添加到请求
            if speaker_wav and os.path.exists(speaker_wav):
                request_body["speaker_wav"] = speaker_wav
            
            print(f"   📡 调用 XTTS Gateway: {self.xtts_gateway_url}/tts/raw")
            
            # 调用 raw 接口（直接返回音频流，延迟更低）
            response = requests.post(
                f"{self.xtts_gateway_url}/tts/raw",
                json=request_body,
                timeout=self.xtts_timeout,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                # 保存音频文件
                with open(output_path, "wb") as f:
                    f.write(response.content)
                
                # 获取处理时间
                proc_time = response.headers.get("X-Processing-Time-Ms", "0")
                duration = response.headers.get("X-Duration-Seconds", "0")
                
                print(f"   ✅ Gateway 合成成功: {len(response.content)} bytes")
                print(f"   ⏱️  Gateway 处理: {proc_time}ms")
                print(f"   ⏱️  音频时长: {duration}s")
                
                return str(output_path)
            else:
                error_msg = f"Gateway 返回错误: {response.status_code}"
                try:
                    error_detail = response.json()
                    error_msg += f" - {error_detail.get('error', 'unknown')}"
                except:
                    pass
                raise Exception(error_msg)
                
        except requests.exceptions.Timeout:
            raise Exception(f"XTTS Gateway 超时 ({self.xtts_timeout}s)")
        except requests.exceptions.ConnectionError:
            raise Exception(f"XTTS Gateway 连接失败: {self.xtts_gateway_url}")
        except Exception as e:
            # 如果 Gateway 失败，回退到本地模式
            print(f"   ⚠️ Gateway 失败: {e}")
            print(f"   🔄 回退到本地 XTTS 模式...")
            return self._xtts_local(text, speaker_id, task_id, sync_meta)

    # =====================================================
    # 🟢 XTTS LOCAL (备用方式 - 直接加载模型)
    # =====================================================
    def _xtts_local(self, text, speaker_id, task_id, sync_meta):
        """
        本地直接加载 XTTS 模型（备用模式）
        如果 Gateway 不可用时使用
        """
        output_path = self.output_dir / f"{task_id}.wav"
        
        speaker_wav = self._resolve_speaker_wav(speaker_id)
        
        # 懒加载模型（首次调用时加载）
        if not hasattr(self, '_local_xtts'):
            print("   🚀 加载本地 XTTS 模型...")
            from TTS.api import TTS
            self._local_xtts = TTS(
                model_name="tts_models/multilingual/multi-dataset/xtts_v2",
                gpu=self.use_gpu
            )
            print("   ✅ 本地模型加载完成")
        
        # 合成语音
        self._local_xtts.tts_to_file(
            text=text,
            speaker_wav=speaker_wav,
            language="zh",
            file_path=str(output_path)
        )
        
        print(f"   ✅ 本地合成成功: {output_path}")
        
        return str(output_path)
    
    # =====================================================
    # 🟢 XTTS GATEWAY WITH CLONE (带音色克隆)
    # =====================================================
    def _xtts_gateway_with_clone(self, text, speaker_id, task_id, sync_meta, audio_file=None):
        """
        使用音色克隆功能（上传参考音频）
        """
        output_path = self.output_dir / f"{task_id}.wav"
        
        try:
            # 使用 multipart/form-data 上传音频
            files = {}
            data = {
                "text": text,
                "language": "zh",
                "speed": 1.0
            }
            
            # 如果有上传的音频文件
            if audio_file and os.path.exists(audio_file):
                files["speaker_audio"] = ("audio.wav", open(audio_file, "rb"), "audio/wav")
            
            # 调用克隆接口
            response = requests.post(
                f"{self.xtts_gateway_url}/tts/with_clone",
                data=data,
                files=files,
                timeout=self.xtts_timeout
            )
            
            if response.status_code == 200:
                result = response.json()
                audio_url = result.get("audio_url")
                
                # 如果返回的是 URL，下载音频
                if audio_url:
                    audio_response = requests.get(
                        f"{self.xtts_gateway_url}{audio_url}",
                        timeout=30
                    )
                    with open(output_path, "wb") as f:
                        f.write(audio_response.content)
                
                return str(output_path)
            else:
                raise Exception(f"Clone 失败: {response.status_code}")
                
        except Exception as e:
            print(f"   ⚠️ Clone 失败: {e}")
            raise

    # =====================================================
    # 🎯 SPEAKER RESOLVE
    # =====================================================
    def _resolve_speaker_wav(self, speaker_id):
        """
        解析 speaker_id 为参考音频路径
        
        支持:
        - None: 返回默认音频
        - 文件路径: 直接返回
        - 注册表 ID: 从 VoiceRegistry 获取
        """
        if not speaker_id:
            if self.default_wav and os.path.exists(self.default_wav):
                return self.default_wav
            return None
        
        # 如果是文件路径
        if isinstance(speaker_id, str) and os.path.exists(speaker_id):
            return speaker_id
        
        # 从注册表获取
        try:
            wav_path = self.registry.resolve_wav(speaker_id)
            if wav_path and os.path.exists(wav_path):
                return wav_path
        except Exception as e:
            print(f"   ⚠️ 从注册表解析失败: {e}")
        
        # 返回默认
        if self.default_wav and os.path.exists(self.default_wav):
            return self.default_wav
        
        return None
    
    # =====================================================
    # 🔍 检查 Gateway 可用性
    # =====================================================
    def _is_gateway_available(self):
        """检查 XTTS Gateway 是否可用"""
        try:
            response = requests.get(f"{self.xtts_gateway_url}/health", timeout=2)
            return response.status_code == 200
        except:
            return False

    # =====================================================
    # 🔵 STUB MODELS (占位)
    # =====================================================
    def _openai_tts(self, text, speaker_id, task_id, sync_meta):
        """OpenAI TTS (需要 API Key)"""
        output_path = self.output_dir / f"{task_id}_openai.wav"
        # TODO: 实现 OpenAI TTS
        with open(output_path, "wb") as f:
            f.write(b"openai placeholder")
        return str(output_path)

    def _elevenlabs_tts(self, text, speaker_id, task_id, sync_meta):
        """ElevenLabs TTS (需要 API Key)"""
        output_path = self.output_dir / f"{task_id}_eleven.wav"
        # TODO: 实现 ElevenLabs TTS
        with open(output_path, "wb") as f:
            f.write(b"eleven placeholder")
        return str(output_path)

    def _aliyun_tts(self, text, speaker_id, task_id, sync_meta):
        """阿里云 TTS (需要配置)"""
        output_path = self.output_dir / f"{task_id}_aliyun.wav"
        # TODO: 实现阿里云 TTS
        with open(output_path, "wb") as f:
            f.write(b"aliyun placeholder")
        return str(output_path)


# =====================================================
# 🚀 主入口
# =====================================================
if __name__ == "__main__":
    worker = VoiceCloneWorker()
    worker.run()
