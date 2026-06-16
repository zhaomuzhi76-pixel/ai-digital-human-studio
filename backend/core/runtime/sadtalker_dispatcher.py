import os
import uuid
import subprocess
from backend.core.runtime.event_bus import publish_event


SADTALKER_ROOT = "SadTalker"
OUTPUT_DIR = "backend/storage/sadtalker"

os.makedirs(OUTPUT_DIR, exist_ok=True)


class SadTalkerDispatcher:

    def __init__(self):

        print("🎬 SadTalkerDispatcher READY")

    # =====================================================
    # 🚀 主入口：生成视频
    # =====================================================
    def generate(self, audio_path: str, image_path: str, client_id: str, workflow_id: str):

        video_id = str(uuid.uuid4())
        output_path = f"{OUTPUT_DIR}/{video_id}.mp4"

        # =========================
        # 1️⃣ 发送开始事件
        # =========================
        self._emit(client_id, {
            "type": "video_start",
            "workflow_id": workflow_id,
            "audio": audio_path
        })

        try:

            cmd = [
                "python",
                f"{SADTALKER_ROOT}/inference.py",

                "--source_image", image_path,
                "--driven_audio", audio_path,
                "--result_dir", OUTPUT_DIR,
                "--enhancer", "gfpgan"
            ]

            print("🎬 Running SadTalker:", " ".join(cmd))

            subprocess.run(cmd, check=True)

            # SadTalker默认输出文件（简单处理）
            generated_files = sorted(os.listdir(OUTPUT_DIR))

            video_file = None

            for f in generated_files:
                if f.endswith(".mp4"):
                    video_file = os.path.join(OUTPUT_DIR, f)

            # =========================
            # 2️⃣ 完成事件
            # =========================
            self._emit(client_id, {
                "type": "video_done",
                "workflow_id": workflow_id,
                "video": video_file
            })

            return video_file

        except Exception as e:

            self._emit(client_id, {
                "type": "video_error",
                "workflow_id": workflow_id,
                "error": str(e)
            })

            return None

    # =====================================================
    def _emit(self, client_id, data):

        if not client_id:
            return

        publish_event(client_id, data)
