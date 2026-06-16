import re

with open('voice_api.py', 'r') as f:
    content = f.read()

# 替换 transcribe_audio_direct 函数
new_func = '''def transcribe_audio_direct(audio_path: str) -> str:
    """使用 whisper_obj.transcribe_file 获取文本"""
    try:
        # 调用 transcribe_file 生成字幕文件
        files = whisper_obj.transcribe_file(audio_path, WhisperParameters(), False)
        # 读取 .txt 文件内容
        for f in files:
            if f.endswith('.txt'):
                with open(f, 'r', encoding='utf-8') as txt_f:
                    text = txt_f.read().strip()
                print(f"转写成功: 文本长度={len(text)}")
                return text
        return ""
    except Exception as e:
        print(f"转写失败: {e}")
        return ""'''

content = re.sub(r'def transcribe_audio_direct\(.*?return ""', new_func, content, flags=re.DOTALL)

with open('voice_api.py', 'w') as f:
    f.write(content)
print("修复完成")
