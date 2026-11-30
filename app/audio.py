import asyncio
from pathlib import Path

import imageio_ffmpeg


class AudioError(Exception):
    pass


class Audio:
    def __init__(self, max_seconds: int = 60):
        self.ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        self.max_seconds = max_seconds

    async def _run(self, *args: str) -> None:
        process = await asyncio.create_subprocess_exec(
            self.ffmpeg,
            *args,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()
        if process.returncode:
            raise AudioError("Не удалось обработать аудиофайл. Отправьте обычное голосовое сообщение.")

    async def normalize(self, source: Path, target: Path) -> Path:
        await self._run(
            "-y", "-i", str(source),
            "-t", str(self.max_seconds + 1),
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(target),
        )
        return target
