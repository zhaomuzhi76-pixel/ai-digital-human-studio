import asyncio
from collections import deque
from dataclasses import dataclass

@dataclass
class Task:
    task_id: str
    task_type: str   # image / video / llm
    payload: dict
    future: asyncio.Future = None


class GPUScheduler:
    def __init__(self, max_image=2, max_video=1):
        self.image_queue = deque()
        self.video_queue = deque()

        self.running_image = 0
        self.running_video = 0

        self.max_image = max_image
        self.max_video = max_video

        self.lock = asyncio.Lock()

    async def submit(self, task: Task):
        loop = asyncio.get_event_loop()
        task.future = loop.create_future()

        if task.task_type == "video":
            self.video_queue.append(task)
        else:
            self.image_queue.append(task)

        asyncio.create_task(self._dispatch())
        return await task.future

    async def _dispatch(self):
        async with self.lock:

            # IMAGE lane（高并发）
            while self.image_queue and self.running_image < self.max_image:
                task = self.image_queue.popleft()
                self.running_image += 1
                asyncio.create_task(self._run(task, "image"))

            # VIDEO lane（独占）
            while self.video_queue and self.running_video < self.max_video:
                task = self.video_queue.popleft()
                self.running_video += 1
                asyncio.create_task(self._run(task, "video"))

    async def _run(self, task: Task, lane: str):
        try:
            result = await self._execute(task)
            task.future.set_result(result)
        except Exception as e:
            task.future.set_exception(e)
        finally:
            async with self.lock:
                if lane == "image":
                    self.running_image -= 1
                else:
                    self.running_video -= 1

            asyncio.create_task(self._dispatch())

    async def _execute(self, task: Task):
        # 👉 这里对接你的 image / video / sadtalker
        return {"task_id": task.task_id, "status": "done"}
