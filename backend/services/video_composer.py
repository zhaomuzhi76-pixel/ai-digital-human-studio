# backend/services/video_composer.py
"""
视频合成服务 - 分段生成 + 视频拼接
支持生成长达数十分钟的短剧
"""

import os
import json
import time
import asyncio
import subprocess
from typing import List, Dict, Optional
from dataclasses import dataclass
from moviepy.editor import VideoFileClip, concatenate_videoclips

@dataclass
class VideoSegment:
    """视频片段"""
    index: int
    prompt: str
    duration: int  # 秒
    start_time: float  # 在脚本中的起始时间
    task_id: Optional[str] = None
    video_path: Optional[str] = None
    status: str = "pending"  # pending, generating, completed, failed


class VideoComposer:
    """视频合成器 - 分段生成并拼接长视频"""
    
    def __init__(self):
        self.base_storage = "/home/computer01/xiangmu02/ai_system/backend/storage"
        self.segments_dir = os.path.join(self.base_storage, "segments")
        self.output_dir = os.path.join(self.base_storage, "composed_videos")
        
        os.makedirs(self.segments_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 阿里云视频生成 API 地址
        self.video_api_url = "http://localhost:8005/api/video/text"
    
    def parse_script_to_segments(self, script: str, max_duration: int = 15) -> List[VideoSegment]:
        """
        将长脚本解析为多个视频片段
        
        Args:
            script: 完整的剧本/描述
            max_duration: 每个片段最大时长（秒）
        
        Returns:
            视频片段列表
        """
        segments = []
        
        # 方法1：根据时间戳解析（推荐）
        # 格式：[0-5秒] 描述... / [5-10秒] 描述...
        import re
        pattern = r'\[(\d+)-(\d+)秒\]\s*([^[]+)'
        matches = re.findall(pattern, script)
        
        if matches:
            for i, (start, end, prompt) in enumerate(matches):
                duration = int(end) - int(start)
                if duration > max_duration:
                    # 如果片段过长，进一步拆分
                    sub_segments = self._split_long_prompt(prompt, duration, max_duration)
                    for sub_idx, sub_prompt in enumerate(sub_segments):
                        segments.append(VideoSegment(
                            index=len(segments),
                            prompt=sub_prompt,
                            duration=min(max_duration, len(sub_prompt) // 10 + 5),
                            start_time=int(start) + sub_idx * max_duration
                        ))
                else:
                    segments.append(VideoSegment(
                        index=len(segments),
                        prompt=prompt.strip(),
                        duration=duration,
                        start_time=int(start)
                    ))
        else:
            # 方法2：按句子或段落拆分
            sentences = self._split_by_sentences(script)
            current_duration = 0
            current_prompt = ""
            
            for sentence in sentences:
                # 估算句子时长（约每字0.3秒）
                est_duration = max(3, min(max_duration, len(sentence) // 10 + 3))
                
                if current_duration + est_duration > max_duration and current_prompt:
                    segments.append(VideoSegment(
                        index=len(segments),
                        prompt=current_prompt.strip(),
                        duration=current_duration,
                        start_time=0
                    ))
                    current_prompt = sentence
                    current_duration = est_duration
                else:
                    current_prompt += " " + sentence
                    current_duration += est_duration
            
            if current_prompt:
                segments.append(VideoSegment(
                    index=len(segments),
                    prompt=current_prompt.strip(),
                    duration=min(max_duration, current_duration),
                    start_time=0
                ))
        
        return segments
    
    def _split_long_prompt(self, prompt: str, total_duration: int, max_duration: int) -> List[str]:
        """拆分过长的提示词"""
        parts = []
        sentences = self._split_by_sentences(prompt)
        current = ""
        
        for sent in sentences:
            if len(current) + len(sent) > 200:  # 按字符数拆分
                if current:
                    parts.append(current)
                current = sent
            else:
                current += " " + sent
        
        if current:
            parts.append(current)
        
        return parts if parts else [prompt]
    
    def _split_by_sentences(self, text: str) -> List[str]:
        """按句子拆分文本"""
        import re
        sentences = re.split(r'[。！？!?.\n]+', text)
        return [s.strip() for s in sentences if s.strip()]
    
    async def generate_segment(self, segment: VideoSegment) -> Optional[str]:
        """生成单个视频片段"""
        import aiohttp
        
        segment.status = "generating"
        
        payload = {
            "prompt": segment.prompt,
            "duration": segment.duration,
            "resolution": "720P",
            "ratio": "16:9"
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                # 提交任务
                async with session.post(self.video_api_url, json=payload) as resp:
                    data = await resp.json()
                    task_id = data.get("task_id")
                    
                    if not task_id:
                        return None
                    
                    segment.task_id = task_id
                    
                    # 轮询等待完成
                    for _ in range(120):  # 最多等待2分钟
                        await asyncio.sleep(3)
                        async with session.get(f"http://localhost:8005/api/video/task/{task_id}") as status_resp:
                            status_data = await status_resp.json()
                            
                            if status_data.get("status") == "completed":
                                video_url = status_data.get("video_url")
                                if video_url:
                                    # 下载视频到本地
                                    return await self._download_video(video_url, segment.index)
                            elif status_data.get("status") == "failed":
                                return None
                    
                    return None
        except Exception as e:
            print(f"生成片段 {segment.index} 失败: {e}")
            return None
    
    async def _download_video(self, video_url: str, index: int) -> Optional[str]:
        """下载视频片段"""
        import aiohttp
        
        local_path = os.path.join(self.segments_dir, f"segment_{index:03d}.mp4")
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"http://localhost:8005{video_url}") as resp:
                    if resp.status == 200:
                        with open(local_path, "wb") as f:
                            f.write(await resp.read())
                        return local_path
        except Exception as e:
            print(f"下载片段 {index} 失败: {e}")
        
        return None
    
    async def compose_video(self, script: str, output_name: str = "composed_video") -> Optional[str]:
        """
        合成完整视频
        
        Args:
            script: 完整剧本
            output_name: 输出文件名（不含扩展名）
        
        Returns:
            输出视频路径
        """
        print(f"🎬 开始处理剧本...")
        
        # 1. 解析剧本为片段
        segments = self.parse_script_to_segments(script)
        print(f"📝 剧本已解析为 {len(segments)} 个片段")
        
        # 2. 并行生成所有片段
        tasks = [self.generate_segment(seg) for seg in segments]
        results = await asyncio.gather(*tasks)
        
        # 3. 收集成功生成的视频
        video_paths = []
        for i, path in enumerate(results):
            if path:
                video_paths.append(path)
                print(f"✅ 片段 {i+1}/{len(segments)} 生成成功")
            else:
                print(f"❌ 片段 {i+1} 生成失败")
        
        if not video_paths:
            return None
        
        # 4. 使用 moviepy 拼接视频
        output_path = os.path.join(self.output_dir, f"{output_name}.mp4")
        
        try:
            clips = [VideoFileClip(path) for path in video_paths]
            final_clip = concatenate_videoclips(clips, method="compose")
            final_clip.write_videofile(output_path, codec="libx264", fps=30)
            
            # 清理临时文件
            for clip in clips:
                clip.close()
            for path in video_paths:
                if os.path.exists(path):
                    os.remove(path)
            
            print(f"🎉 视频合成完成: {output_path}")
            return output_path
        except Exception as e:
            print(f"视频拼接失败: {e}")
            return None


# FFmpeg 拼接方案（备用，更高效）
def compose_with_ffmpeg(video_paths: List[str], output_path: str) -> bool:
    """使用 FFmpeg 拼接视频"""
    if not video_paths:
        return False
    
    # 创建文件列表
    list_file = "/tmp/video_list.txt"
    with open(list_file, "w") as f:
        for path in video_paths:
            f.write(f"file '{path}'\n")
    
    # 执行拼接
    cmd = [
        "ffmpeg",
        "-f", "concat",
        "-safe", "0",
        "-i", list_file,
        "-c", "copy",
        output_path
    ]
    
    result = subprocess.run(cmd, capture_output=True)
    return result.returncode == 0


# 便捷函数
async def create_long_video(script: str, output_name: str = "my_video") -> Optional[str]:
    """
    创建长视频的便捷函数
    
    Args:
        script: 完整的剧本（支持时间戳格式）
        output_name: 输出文件名
    
    Returns:
        视频路径
    """
    composer = VideoComposer()
    return await composer.compose_video(script, output_name)


# 示例脚本
EXAMPLE_SCRIPT = """
[0-5秒] 远景：清晨的薄雾笼罩着宁静的湖面，一只白鹭静静地站在浅水中
[5-10秒] 中景：白鹭突然展开洁白的翅膀，轻轻拍打水面，激起涟漪
[10-15秒] 特写：水花溅起，阳光透过水珠折射出彩虹光芒
[15-20秒] 远景：白鹭展翅高飞，消失在晨光中
"""

if __name__ == "__main__":
    # 测试
    async def test():
        video_path = await create_long_video(EXAMPLE_SCRIPT, "test_video")
        print(f"视频已生成: {video_path}")
    
    asyncio.run(test())
