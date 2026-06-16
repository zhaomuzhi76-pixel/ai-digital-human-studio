#!/usr/bin/env python3
"""
批量生成数字人视频
"""

import os
import subprocess
import time
from pathlib import Path

# 配置
SADTALKER_DIR = Path("/home/computer01/xiangmu02/ai_system/SadTalker")
CONDA_ENV = "sadtalker_py310"
PYTHON_PATH = f"/home/computer01/miniconda3/envs/{CONDA_ENV}/bin/python"

# 数字人配置
DIGITAL_HUMANS = [
    {"id": "xiaozhi", "name": "小智", "image": "xiaozhi.png", "audio": "xiaozhi.wav"},
    {"id": "xiaomei", "name": "小美", "image": "xiaomei.png", "audio": "xiaomei.wav"},
    {"id": "xiaoya", "name": "小雅", "image": "xiaoya.png", "audio": "xiaoya.wav"},
    {"id": "xiaolong", "name": "小龙", "image": "xiaolong.png", "audio": "xiaolong.wav"},
]

# 路径
BASE_DIR = Path("/home/computer01/xiangmu02/ai_system")
IMAGE_DIR = BASE_DIR / "backend/storage/png"
AUDIO_DIR = BASE_DIR / "backend/storage/voices"
VIDEO_DIR = BASE_DIR / "backend/storage/video"

def generate_video(image_path, audio_path, output_path):
    """生成单个视频"""
    cmd = [
        PYTHON_PATH,
        str(SADTALKER_DIR / "inference.py"),
        "--source_image", str(image_path),
        "--driven_audio", str(audio_path),
        "--result_dir", str(VIDEO_DIR),
        "--preprocess", "crop",
        "--size", "256",
        "--expression_scale", "1.0",
        "--still"
    ]
    
    print(f"   执行: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(
            cmd,
            cwd=str(SADTALKER_DIR),
            capture_output=True,
            text=True,
            timeout=300
        )
        
        if result.returncode == 0:
            # 查找生成的视频文件
            import glob
            pattern = f"{VIDEO_DIR}/{image_path.stem}##{audio_path.stem}.mp4"
            matches = glob.glob(str(VIDEO_DIR / f"{image_path.stem}##*.mp4"))
            
            if matches:
                import shutil
                shutil.move(matches[0], str(output_path))
                return True
        
        print(f"   错误: {result.stderr[:200]}")
        return False
        
    except subprocess.TimeoutExpired:
        print(f"   超时")
        return False
    except Exception as e:
        print(f"   异常: {e}")
        return False

def main():
    print("=" * 60)
    print("🎬 批量生成数字人视频")
    print("=" * 60)
    
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    
    success_count = 0
    for dh in DIGITAL_HUMANS:
        print(f"\n📹 生成 {dh['name']}...")
        
        image_path = IMAGE_DIR / dh["image"]
        audio_path = AUDIO_DIR / dh["audio"]
        output_path = VIDEO_DIR / f"{dh['id']}.mp4"
        
        if not image_path.exists():
            print(f"   ❌ 图片不存在: {image_path}")
            continue
        if not audio_path.exists():
            print(f"   ❌ 音频不存在: {audio_path}")
            continue
        if output_path.exists():
            print(f"   ⚠️ 视频已存在，跳过: {output_path}")
            success_count += 1
            continue
        
        if generate_video(image_path, audio_path, output_path):
            print(f"   ✅ 成功: {output_path}")
            success_count += 1
        else:
            print(f"   ❌ 失败")
        
        time.sleep(2)
    
    print("\n" + "=" * 60)
    print(f"📊 完成: 成功 {success_count}/{len(DIGITAL_HUMANS)}")
    print(f"📁 视频保存在: {VIDEO_DIR}")
    
    # 列出生成的视频
    print("\n📁 视频文件:")
    for f in VIDEO_DIR.glob("*.mp4"):
        size = f.stat().st_size / 1024 / 1024
        print(f"   📹 {f.name} ({size:.2f} MB)")

if __name__ == "__main__":
    main()
