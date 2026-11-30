from pathlib import Path

import edge_tts


class SpeechSynthesizer:
    def __init__(self, voice_ru: str, voice_en: str):
        self.voice_ru = voice_ru
        self.voice_en = voice_en

    async def synthesize(self, text: str, language: str, target: Path) -> Path:
        voice = self.voice_en if language == "en" else self.voice_ru
        await edge_tts.Communicate(text=text, voice=voice).save(str(target))
        return target
