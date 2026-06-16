from backend.services.base import Plugin
import os
import uuid
import subprocess
import time


class SadTalkerRealtimePlugin(Plugin):

    name = "sadtalker_realtime"

    def __init__(self):

        # SadTalker 根目录（你本地路径）
        self.sadtalker_root = "/home/computer01/xiangmu02/ai_system/SadTalker"

        # 输出目录
        self.output_dir = "backend/storage/video"
        os.makedirs(self.output_dir, exist_ok=True)

        # 默认头像（必须准备一张）
        self.default_image = "backend/storage/avatar/avatar.png"

        print("🎬 SadTalker Realtime Ready")

    # =====================================================
    # 🟢 主入口（给 engine 调用）
    # =====================================================
    def run(self, payload, context=None):

        """
        输入：
            audio_path
            image（可选）

        输出：
            video_path
        """

        audio_path = payload.get("audio_path")
        image_path = payload.get("image", self.default_image)

        if not audio_path or not os.path.exists(audio_path):
            raise ValueError(f"❌ audio_path不存在: {audio_path}")

        if not os.path.exists(image_path):
            raise ValueError(f"❌ image不存在: {image_path}")

        print(f"🎬 SadTalker input:")
        print(f"   audio: {audio_path}")
        print(f"   image: {image_path}")

        video_path = self._generate_video(audio_path, image_path)

        return video_path

    # =====================================================
    # 🎥 核心生成
    # =====================================================
    def _generate_video(self, audio_path, image_path):

        task_id = str(uuid.uuid4())

        output_path = f"{self.output_dir}/{task_id}.mp4"

        start = time.time()

        # 🔥 SadTalker 推理命令
        cmd = [
            "python",
            f"{self.sadtalker_root}/inference.py",

            "--driven_audio", audio_path,
            "--source_image", image_path,

            "--result_dir", self.output_dir,

            "--still",  # 稳定头像
            "--enhancer", "gfpgan",
            "--preprocess", "crop",

            "--size", "256"
        ]

        print("🚀 Running SadTalker...")

        subprocess.run(cmd, cwd=self.sadtalker_root)

        # =========================
        # 找最新生成的视频
        # =========================
        video_file = self._find_latest_video()

        cost = time.time() - start

        print(f"🎥 SadTalker done | {cost:.2f}s")

        return video_file

    # =====================================================
    # 📂 找最新视频
    # =====================================================
    def _find_latest_video(self):

        files = [
            os.path.join(self.output_dir, f)
            for f in os.listdir(self.output_dir)
            if f.endswith(".mp4")
        ]

        if not files:
            raise ValueError("❌ 没有生成视频")

        files.sort(key=lambda x: os.path.getmtime(x), reverse=True)

        return files[0]
