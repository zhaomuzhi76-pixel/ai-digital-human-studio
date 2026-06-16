import os
import uuid
import traceback
import subprocess


class Plugin:
    """
    🎬 SadTalker Plugin（工业级版本）
    - 支持视频生成
    - 支持 GPU 调用
    - 支持临时文件管理
    - 支持 worker pipeline
    """

    name = "sadtalker"
    version = "1.0.0"

    # 🔥 标记 GPU 插件
    gpu = True
    async_mode = False

    def __init__(self):
        self.root = os.environ.get(
            "SADTALKER_ROOT",
            "/home/computer01/xiangmu02/ai_system/SadTalker"
        )

        print(f"[{self.name}] init at {self.root}")

    # =========================
    # 🚀 统一入口
    # =========================
    def run(self, data, context=None):
        try:
            return self._run(data, context)

        except Exception as e:
            traceback.print_exc()
            return {
                "status": "error",
                "plugin": self.name,
                "message": str(e)
            }

    # =========================
    # 🧠 核心逻辑
    # =========================
    def _run(self, data, context=None):

        image = data.get("image")
        audio = data.get("audio")
        pose = data.get("pose", "full")

        if not image or not audio:
            return {
                "status": "error",
                "message": "image and audio required"
            }

        task_id = str(uuid.uuid4())

        output_dir = os.path.join(self.root, "outputs", task_id)
        os.makedirs(output_dir, exist_ok=True)

        output_video = os.path.join(output_dir, "result.mp4")

        # =========================
        # 🎬 调用 SadTalker 推理脚本
        # =========================
        cmd = [
            "python",
            os.path.join(self.root, "inference.py"),
            "--source_image", image,
            "--audio", audio,
            "--result_dir", output_dir
        ]

        try:
            print(f"[{self.name}] running cmd: {' '.join(cmd)}")

            process = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            if process.returncode != 0:
                return {
                    "status": "error",
                    "message": process.stderr[-1000:]
                }

            return {
                "status": "success",
                "plugin": self.name,
                "task_id": task_id,
                "video_path": output_video
            }

        except Exception as e:
            traceback.print_exc()
            return {
                "status": "error",
                "message": str(e)
            }
