import asyncio
import logging
import tempfile
import time
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import FSInputFile, Message

from .asr import SpeechRecognizer
from .audio import Audio, AudioError
from .config import Config
from .intent import IntentClassifier
from .responses import response_for
from .services import CalendarService, WeatherService
from .tts import SpeechSynthesizer


class VoiceIntentBot:
    def __init__(self, config: Config):
        self.config = config
        self.bot = Bot(config.telegram_token)
        self.dp = Dispatcher()
        self.audio = Audio(config.max_audio_seconds)
        # Check the user's classifier before downloading the Whisper model.
        self.classifier = IntentClassifier(config.model_dir)
        self.asr = SpeechRecognizer(
            config.whisper_model,
            config.whisper_device,
            config.whisper_compute_type,
        )
        self.tts = SpeechSynthesizer(config.tts_voice_ru, config.tts_voice_en)
        self.weather = WeatherService(config.default_city)
        self.calendar = CalendarService(Path(__file__).resolve().parent.parent / "data" / "calendar.db")
        self.user_locks: dict[int, asyncio.Lock] = {}
        self.dp.message.register(self.start, Command("start"))
        self.dp.message.register(self.show_id, Command("id"))
        self.dp.message.register(self.handle_voice, F.voice | F.audio)
        self.dp.message.register(self.handle_text, F.text)

    async def build_answer(self, intent: str, text: str, language: str, user_id: int, confident: bool) -> str:
        if not confident:
            return response_for(intent, language, False)
        try:
            if intent == "weather_query":
                return await self.weather.weather(text, language)
            if intent in {"calendar_set", "calendar_query", "calendar_remove"}:
                return await self.calendar.handle(intent, user_id, text, language)
        except Exception:
            logging.exception("Real service failed for intent %s", intent)
            return response_for(intent, language, True)
        return response_for(intent, language, True)

    def authorized(self, message: Message) -> bool:
        return not self.config.allowed_user_ids or message.from_user.id in self.config.allowed_user_ids

    async def start(self, message: Message):
        if not self.authorized(message):
            return await message.answer("Доступ закрыт. Отправьте владельцу ваш ID через команду /id.")
        await message.answer(
            "Shensheishi Intent Bot 🎙\n\n"
            "Отправьте голосовое сообщение на русском или английском. "
            "Я распознаю текст, определю намерение с помощью XLM-RoBERTa "
            "и отвечу текстом и голосом.\n\n"
            "Рабочие функции:\n"
            "• реальная погода: «Какая погода в Алматы?»\n"
            "• календарь: «Добавь встречу завтра в 15:00»\n"
            "• просмотр: «Какие события у меня завтра?»\n"
            "• удаление: «Удали событие 3»\n\n"
            "Для быстрой проверки можно отправить обычный текст."
        )

    async def show_id(self, message: Message):
        await message.answer(f"Ваш Telegram ID: {message.from_user.id}")

    async def handle_voice(self, message: Message):
        if not self.authorized(message):
            return await message.answer("Доступ закрыт. Узнайте свой ID командой /id.")
        lock = self.user_locks.setdefault(message.from_user.id, asyncio.Lock())
        if lock.locked():
            return await message.answer("Предыдущее сообщение ещё обрабатывается.")
        async with lock:
            status = await message.answer("Распознаю голос…")
            try:
                total_start = time.perf_counter()
                with tempfile.TemporaryDirectory(prefix="shensheishi_") as folder:
                    temp = Path(folder)
                    source = temp / "input.ogg"
                    wav = temp / "input.wav"
                    reply = temp / "reply.mp3"
                    item = message.voice or message.audio
                    download_start = time.perf_counter()
                    await self.bot.download(item, destination=source)
                    await self.audio.normalize(source, wav)
                    download_seconds = time.perf_counter() - download_start
                    asr_start = time.perf_counter()
                    transcript = await self.asr.transcribe(wav)
                    asr_seconds = time.perf_counter() - asr_start
                    if not transcript.text:
                        return await status.edit_text("Речь не распознана. Запишите сообщение ещё раз.")
                    intent_start = time.perf_counter()
                    prediction = await self.classifier.predict(transcript.text)
                    intent_seconds = time.perf_counter() - intent_start
                    confident = prediction.confidence >= self.config.min_confidence
                    service_start = time.perf_counter()
                    answer = await self.build_answer(
                        prediction.label, transcript.text, transcript.language,
                        message.from_user.id, confident,
                    )
                    service_seconds = time.perf_counter() - service_start
                    latency = ""
                    if self.config.show_latency:
                        latency = (
                            f"\n\nLatency: audio {download_seconds:.2f}s | ASR {asr_seconds:.2f}s | "
                            f"intent {intent_seconds:.2f}s | service {service_seconds:.2f}s"
                        )
                    await status.edit_text(
                        f"Текст: {transcript.text}\n"
                        f"Intent: {prediction.label}\n"
                        f"Уверенность: {prediction.confidence:.1%}\n\n"
                        f"Ответ: {answer}{latency}"
                    )
                    try:
                        tts_start = time.perf_counter()
                        await self.tts.synthesize(answer, transcript.language, reply)
                        tts_seconds = time.perf_counter() - tts_start
                        total_seconds = time.perf_counter() - total_start
                        caption = "Голосовой ответ"
                        if self.config.show_latency:
                            caption += f" | TTS {tts_seconds:.2f}s | total {total_seconds:.2f}s"
                        await message.answer_voice(FSInputFile(reply), caption=caption)
                    except Exception:
                        logging.exception("Speech synthesis failed")
                        await message.answer(
                            "Текстовый результат готов, но голосовой ответ создать не удалось. "
                            "Проверьте подключение к интернету."
                        )
            except AudioError as exc:
                await status.edit_text(str(exc))
            except Exception:
                logging.exception("Voice processing failed")
                await status.edit_text("Не удалось обработать сообщение. Подробности записаны в консоли.")

    async def handle_text(self, message: Message):
        if not self.authorized(message) or (message.text or "").startswith("/"):
            return
        total_start = time.perf_counter()
        prediction = await self.classifier.predict(message.text)
        confident = prediction.confidence >= self.config.min_confidence
        language = "ru" if any("а" <= char.lower() <= "я" or char.lower() == "ё" for char in message.text) else "en"
        answer = await self.build_answer(
            prediction.label, message.text, language, message.from_user.id, confident
        )
        latency = time.perf_counter() - total_start
        latency_text = f"\n\nLatency: {latency:.2f}s" if self.config.show_latency else ""
        await message.answer(
            f"Intent: {prediction.label}\n"
            f"Уверенность: {prediction.confidence:.1%}\n\n{answer}{latency_text}"
        )

    async def run(self):
        await self.dp.start_polling(self.bot)
