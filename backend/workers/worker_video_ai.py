#!/usr/bin/env python
"""
AI视频生成Worker - 调用 ComfyUI API (Wan2.2 FP8)
"""

import os
import json
import time
import redis
import logging
import requests
import random
from typing import Dict, Optional

# 配置
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
REDIS_DB = int(os.getenv("REDIS_DB", 0))

QUEUE_NAME = "video_ai:queue"
TASK_PREFIX = "video_ai:task:"

STORAGE_DIR = "/home/computer01/xiangmu02/ai_system/backend/storage/ai_video"
STATIC_URL = "/static/ai_video"
COMFYUI_URL = "http://localhost:8188"

os.makedirs(STORAGE_DIR, exist_ok=True)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("worker_video_ai")

r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

# ============================================================
# Wan2.2 FP8 视频工作流模板
# ============================================================
WORKFLOW_TEMPLATE = {
    "1": {
        "class_type": "WanVideoEmptyEmbeds",
        "inputs": {
            "control_embeds": None,
            "extra_latents": None,
            "width": 512,
            "height": 512,
            "num_frames": 81
        }
    },
    "2": {
        "class_type": "LoadWanVideoT5TextEncoder",
        "inputs": {
            "model_name": "umt5_xxl.safetensors",
            "precision": "bf16",
            "load_device": "offload_device",
            "quantization": "disabled"
        }
    },
    "3": {
        "class_type": "WanVideoTextEncode",
        "inputs": {
            "t5": ["2", 0],
            "model_to_offload": None,
            "positive_prompt": "",
            "negative_prompt": "text, watermark, low quality, blurry, ugly, distorted",
            "force_offload": True,
            "use_disk_cache": False,
            "device": "gpu"
        }
    },
    "4": {
        "class_type": "WanVideoVAELoader",
        "inputs": {
            "model_name": "wan2.2_vae.safetensors",
            "precision": "bf16"
        }
    },
    "5": {
        "class_type": "WanVideoModelLoader",
        "inputs": {
            "compile_args": None,
            "block_swap_args": None,
            "lora": None,
            "vram_management_args": None,
            "vace_model": None,
            "fantasytalking_model": None,
            "multitalk_model": None,
            "model_name": "wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors",
            "base_precision": "fp16_fast",
            "quantization": "disabled",
            "load_device": "offload_device",
            "attention_mode": "sdpa"
        }
    },
    "6": {
        "class_type": "WanVideoSampler",
        "inputs": {
            "model": ["5", 0],
            "image_embeds": ["1", 0],
            "text_embeds": ["3", 0],
            "samples": None,
            "feta_args": None,
            "context_options": None,
            "cache_args": None,
            "flowedit_args": None,
            "slg_args": None,
            "loop_args": None,
            "experimental_args": None,
            "sigmas": None,
            "unianimate_poses": None,
            "fantasytalking_embeds": None,
            "uni3c_embeds": None,
            "multitalk_embeds": None,
            "freeinit_args": None,
            "steps": 20,
            "cfg": 7.0,
            "shift": 5.0,
            "seed": 42,
            "force_offload": True,
            "scheduler": "flowmatch_pusa",
            "riflex_freq_index": 0,
            "denoise_strength": 1.0,
            "batched_cfg": False,
            "rope_function": "comfy",
            "start_step": 0,
            "end_step": -1,
            "add_noise_to_samples": False
        }
    },
    "7": {
        "class_type": "WanVideoDecode",
        "inputs": {
            "vae": ["4", 0],
            "samples": ["6", 0],
            "enable_vae_tiling": False,
            "tile_x": 272,
            "tile_y": 272,
            "tile_stride_x": 144,
            "tile_stride_y": 128,
            "normalization": "default"
        }
    },
    "8": {
        "class_type": "VHS_VideoCombine",
        "inputs": {
            "images": ["7", 0],
            "frame_rate": 16,
            "loop_count": 0,
            "filename_prefix": "wan22_fp8",
            "format": "video/h264-mp4",
            "pingpong": False,
            "save_output": True,
            "pix_fmt": "yuv420p",
            "crf": 19,
            "save_metadata": True,
            "trim_to_audio": False
        }
    }
}


def submit_to_comfyui(prompt: str, negative_prompt: str = "",
                      width: int = 512, height: int = 512,
                      length: int = 81, seed: int = None) -> Optional[str]:
    """提交视频生成任务到 ComfyUI"""
    try:
        workflow = json.loads(json.dumps(WORKFLOW_TEMPLATE))

        # 设置提示词
        workflow["3"]["inputs"]["positive_prompt"] = prompt
        workflow["3"]["inputs"]["negative_prompt"] = negative_prompt or "text, watermark, low quality, blurry, ugly, distorted"

        # 设置尺寸和帧数
        workflow["1"]["inputs"]["width"] = width
        workflow["1"]["inputs"]["height"] = height
        workflow["1"]["inputs"]["num_frames"] = length

        # 设置种子
        if seed is None:
            seed = random.randint(1, 2**32)
        workflow["6"]["inputs"]["seed"] = seed

        payload = {"prompt": workflow}

        logger.info(f"提交视频任务: prompt={prompt[:60]}..., seed={seed}, size={width}x{height}, frames={length}")
        response = requests.post(f"{COMFYUI_URL}/prompt", json=payload, timeout=30)

        if response.status_code == 200:
            prompt_id = response.json().get("prompt_id")
            logger.info(f"任务提交成功, prompt_id={prompt_id}")
            return prompt_id
        else:
            logger.error(f"ComfyUI 错误: {response.status_code} - {response.text}")

    except Exception as e:
        logger.error(f"提交失败: {e}")
    return None


def wait_for_completion(prompt_id: str, timeout: int = 600) -> bool:
    """等待视频生成完成"""
    start = time.time()

    while time.time() - start < timeout:
        try:
            resp = requests.get(f"{COMFYUI_URL}/history/{prompt_id}", timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                if prompt_id in data:
                    logger.info(f"任务 {prompt_id} 完成")
                    return True
                else:
                    elapsed = int(time.time() - start)
                    if elapsed % 30 == 0 and elapsed > 0:
                        logger.info(f"任务 {prompt_id} 处理中... ({elapsed}s)")
        except Exception as e:
            logger.debug(f"查询状态失败: {e}")
        time.sleep(3)

    logger.error(f"任务 {prompt_id} 超时")
    return False


def get_output_video(prompt_id: str, task_id: str) -> Optional[str]:
    """获取生成的视频文件"""
    try:
        resp = requests.get(f"{COMFYUI_URL}/history/{prompt_id}", timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if prompt_id in data:
                outputs = data[prompt_id].get("outputs", {})
                for node_id, node_output in outputs.items():
                    if "videos" in node_output:
                        for video in node_output["videos"]:
                            filename = video["filename"]
                            subfolder = video.get("subfolder", "")

                            download_url = f"{COMFYUI_URL}/view?filename={filename}"
                            if subfolder:
                                download_url += f"&subfolder={subfolder}"

                            logger.info(f"下载视频: {filename}")
                            video_resp = requests.get(download_url, timeout=120)

                            if video_resp.status_code == 200:
                                local_path = os.path.join(STORAGE_DIR, f"{task_id}.mp4")
                                with open(local_path, "wb") as f:
                                    f.write(video_resp.content)

                                file_size = os.path.getsize(local_path) / (1024 * 1024)
                                logger.info(f"视频已保存: {local_path} ({file_size:.2f} MB)")
                                return f"{STATIC_URL}/{task_id}.mp4"
    except Exception as e:
        logger.error(f"获取视频失败: {e}")
    return None


def update_status(task_id: str, status: str, video_url: str = None, error: str = None):
    data = {"task_id": task_id, "status": status, "updated_at": time.time()}
    if video_url:
        data["video_url"] = video_url
    if error:
        data["error"] = error
    r.set(f"{TASK_PREFIX}{task_id}", json.dumps(data))


class VideoAIWorker:
    def run(self):
        logger.info("======= Wan2.2 FP8 视频生成 Worker 启动 =======")
        logger.info(f"ComfyUI: {COMFYUI_URL}")

        try:
            resp = requests.get(f"{COMFYUI_URL}/system_stats", timeout=5)
            if resp.status_code == 200:
                logger.info("ComfyUI 连接成功")
            else:
                logger.error(f"ComfyUI 连接失败: {resp.status_code}")
        except Exception as e:
            logger.error(f"无法连接 ComfyUI: {e}")

        while True:
            try:
                result = r.brpop(QUEUE_NAME, timeout=5)
                if result:
                    _, data = result
                    task = json.loads(data)
                    self.process(task)
            except KeyboardInterrupt:
                break
            except Exception as e:
                logger.error(f"异常: {e}")
                time.sleep(5)

    def process(self, task: Dict):
        task_id = task.get("task_id")
        prompt = task.get("prompt", "")
        mode = task.get("mode", "text")

        update_status(task_id, "processing")

        prompt_id = submit_to_comfyui(prompt)
        if not prompt_id:
            update_status(task_id, "failed", error="提交失败")
            return

        if not wait_for_completion(prompt_id):
            update_status(task_id, "failed", error="生成超时")
            return

        video_url = get_output_video(prompt_id, task_id)
        if video_url:
            update_status(task_id, "completed", video_url=video_url)
        else:
            update_status(task_id, "failed", error="获取结果失败")


if __name__ == "__main__":
    worker = VideoAIWorker()
    worker.run()
