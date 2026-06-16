#!/home/computer01/miniconda3/envs/sadtalker_py310/bin/python
import os
import sys
import json
import time
import uuid
import subprocess
import redis
import traceback
import shutil

# 切换到项目根目录
PROJECT_ROOT = "/home/computer01/xiangmu02/ai_system"
os.chdir(PROJECT_ROOT)
sys.path.insert(0, PROJECT_ROOT)

print(f"Working directory: {os.getcwd()}")
print(f"Checkpoints exist: {os.path.exists('checkpoints/epoch_20.pth')}")

PYTHON_BIN = "/home/computer01/miniconda3/envs/sadtalker_py310/bin/python"

r = redis.Redis(host="localhost", port=6379, db=0, decode_responses=True)
QUEUE_KEY = "sadtalker:queue"

class SadTalkerWorker:
    def __init__(self):
        self.running = True
        self.sadtalker_root = os.path.join(PROJECT_ROOT, "SadTalker")
        self.output_root = os.path.join(PROJECT_ROOT, "backend/storage/sadtalker")
        self.video_storage = os.path.join(PROJECT_ROOT, "backend/storage/video")
        os.makedirs(self.output_root, exist_ok=True)
        os.makedirs(self.video_storage, exist_ok=True)
        print("🎬 SadTalker Worker READY")

    def run(self):
        print(f"🔥 Worker started, queue: {QUEUE_KEY}")
        while self.running:
            try:
                result = r.blpop(QUEUE_KEY, timeout=1)
                if result:
                    _, raw = result
                    task = json.loads(raw)
                    self.process(task)
            except Exception as e:
                if "KeyboardInterrupt" not in str(type(e)):
                    print(f"Error: {e}")
                time.sleep(1)

    def process(self, task):
        task_id = task.get("task_id")
        payload = task.get("payload", task)
        audio_path = payload.get("audio_path")
        image_path = payload.get("image_path")
        
        print(f"Processing: {task_id}")
        print(f"  audio: {audio_path}")
        print(f"  image: {image_path}")

        task_key = f"sadtalker:task:{task_id}"
        task_data = r.get(task_key)
        if task_data:
            task_info = json.loads(task_data)
            task_info['status'] = 'processing'
            r.set(task_key, json.dumps(task_info))

        out_dir = os.path.join(self.output_root, task_id)
        os.makedirs(out_dir, exist_ok=True)

        cmd = [
            PYTHON_BIN, os.path.join(self.sadtalker_root, "inference.py"),
            "--source_image", image_path,
            "--driven_audio", audio_path,
            "--result_dir", out_dir,
            "--preprocess", "crop",
            "--batch_size", "1",
            "--size", "256",
            "--expression_scale", "1.0"
        ]
        
        print("Executing:", " ".join(cmd))
        
        try:
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=PROJECT_ROOT)
            
            for line in process.stdout:
                print(f"  [sadtalker] {line.strip()}")
            
            process.wait(timeout=1800)
            
            if process.returncode == 0:
                video_file = None
                for root, dirs, files in os.walk(out_dir):
                    for f in files:
                        if f.endswith('.mp4') and not f.startswith('temp_'):
                            video_file = os.path.join(root, f)
                            break
                    if video_file:
                        break
                
                if video_file and os.path.exists(video_file):
                    dest = os.path.join(self.video_storage, f"{task_id}.mp4")
                    shutil.copy2(video_file, dest)
                    
                    if task_data:
                        task_info = json.loads(task_data)
                        task_info['status'] = 'completed'
                        task_info['video_url'] = f"/static/videos/{task_id}.mp4"
                        r.set(task_key, json.dumps(task_info))
                    print(f"✅ Success: {dest}")
                else:
                    raise Exception("No video file found")
            else:
                stderr = process.stderr.read()
                print(f"STDERR: {stderr}")
                raise Exception(f"Process failed: {process.returncode}")
                
        except subprocess.TimeoutExpired:
            process.kill()
            print("❌ Timeout after 30 minutes")
            if task_data:
                task_info = json.loads(task_data)
                task_info['status'] = 'failed'
                task_info['error'] = "Timeout"
                r.set(task_key, json.dumps(task_info))
        except Exception as e:
            print(f"❌ Failed: {e}")
            if task_data:
                task_info = json.loads(task_data)
                task_info['status'] = 'failed'
                task_info['error'] = str(e)
                r.set(task_key, json.dumps(task_info))

if __name__ == "__main__":
    worker = SadTalkerWorker()
    worker.run()
