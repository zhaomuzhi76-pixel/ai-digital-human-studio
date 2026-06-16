#!/usr/bin/env python
"""简化版 - 只加载 Edge-TTS 和 XTTS，跳过所有有问题的模块"""

import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)
sys.path.insert(0, os.path.dirname(current_dir))

# 设置环境变量跳过下载
os.environ["SKIP_MODEL_DOWNLOAD"] = "1"

from src.config import UserConfig
from app.abus_genuine import genuine_init
from app.abus_path import path_workspace_folder

print("初始化...")
genuine_init()
path_workspace_folder()

# 加载配置
user_config_path = os.path.join(current_dir, "app", "config-user.json5")
user_config = UserConfig(user_config_path)

# 直接使用 gradio 创建简单界面
import gradio as gr
import requests

XTTS_URL = "http://localhost:8003"

def tts_xtts(text, voice):
    """调用 XTTS Gateway"""
    try:
        resp = requests.post(
            f"{XTTS_URL}/tts",
            json={"text": text, "voice": voice},
            timeout=60
        )
        if resp.status_code == 200:
            return resp.content
    except Exception as e:
        print(f"XTTS error: {e}")
    return None

def tts_edge(text, voice):
    """调用 Edge-TTS"""
    import edge_tts
    import asyncio
    import tempfile
    
    async def _tts():
        output = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(output.name)
        with open(output.name, 'rb') as f:
            return f.read()
    
    return asyncio.run(_tts())

# 创建界面
with gr.Blocks(title="XTTS Voice", theme=gr.themes.Soft()) as demo:
    gr.Markdown("# 视频翻译配音工具")
    gr.Markdown("使用 XTTS 进行语音合成")
    
    with gr.Row():
        with gr.Column():
            text_input = gr.Textbox(label="输入文本", lines=5, placeholder="请输入要转换的文字...")
            voice_select = gr.Dropdown(
                label="选择语音",
                choices=["zh-CN-XiaoxiaoNeural", "zh-CN-YunxiNeural", "zh-CN-YunjianNeural", "en-US-JennyNeural"],
                value="zh-CN-XiaoxiaoNeural"
            )
            tts_button = gr.Button("生成语音", variant="primary")
        
        with gr.Column():
            audio_output = gr.Audio(label="生成的语音", type="numpy")
    
    def generate_audio(text, voice):
        if not text:
            return None
        # 优先使用 XTTS
        audio = tts_xtts(text, voice)
        if audio:
            return audio
        # 降级到 Edge-TTS
        return tts_edge(text, voice)
    
    tts_button.click(generate_audio, inputs=[text_input, voice_select], outputs=[audio_output])

print("启动服务: http://localhost:7861")
demo.launch(server_name="0.0.0.0", server_port=7861, share=False)
