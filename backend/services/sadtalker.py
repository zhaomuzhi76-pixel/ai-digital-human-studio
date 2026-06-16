import os
import uuid
import subprocess
import torch


class SadTalkerPlugin:

    # 插件名称（供 registry 自动注册）
    name = "sadtalker"


    def __init__(self):
        self.max_vram_ratio = 0.82


    # =========================
    # 4060显存保护
    # =========================
    def gpu_safe(self):

        if not torch.cuda.is_available():
            return True

        total = torch.cuda.get_device_properties(
            0
        ).total_memory

        used = torch.cuda.memory_allocated(
            0
        )

        ratio = used / total

        print(
            f"[GPU] usage={ratio:.2f}"
        )

        return ratio < self.max_vram_ratio


    # =========================
    # SadTalker推理
    # =========================
    def run(self, payload, context=None):

        if not self.gpu_safe():

            return {
                "status":"queued",
                "error":"GPU busy"
            }


        image = payload.get("image")
        voice = payload.get("voice")


        if not image or not voice:
            return {
                "status":"error",
                "error":"missing image or voice"
            }


        # -------------------
        # 输出目录
        # -------------------
        task_id = str(
            uuid.uuid4()
        )

        out_dir = os.path.abspath(
            "runtime/outputs/video"
        )

        os.makedirs(
            out_dir,
            exist_ok=True
        )


        # -------------------
        # SadTalker路径
        # -------------------
        sadtalker_root = os.path.abspath(
            "SadTalker"
        )


        cmd = [
            "python",

            os.path.join(
                sadtalker_root,
                "inference.py"
            ),

            "--source_image",
            os.path.abspath(image),

            "--driven_audio",
            os.path.abspath(voice),

            "--checkpoint_dir",
            os.path.join(
                sadtalker_root,
                "checkpoints"
            ),

            "--result_dir",
            out_dir,

            "--preprocess",
            "full",

            "--enhancer",
            "gfpgan"
        ]


        print(
            "[SadTalker CMD]",
            " ".join(cmd)
        )


        try:

            subprocess.run(
                cmd,
                check=True
            )

        except Exception as e:

            return {
                "status":"error",
                "error":str(e)
            }

        finally:

            if torch.cuda.is_available():
                torch.cuda.empty_cache()


        # -------------------
        # 找最新视频
        # -------------------
        videos = [
            f for f in os.listdir(out_dir)
            if f.endswith(".mp4")
        ]

        if not videos:

            return {
                "status":"error",
                "error":"no output generated"
            }


        latest_video = max(
            videos,
            key=lambda x:
            os.path.getctime(
                os.path.join(
                    out_dir,
                    x
                )
            )
        )


        return {

            "status":"done",

            "type":"sadtalker",

            "task_id":task_id,

            "video_url":
            f"/static/video/{latest_video}"
        }
