from dataclasses import dataclass
from pathlib import Path
import os

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    telegram_token: str
    allowed_user_ids: frozenset[int]
    model_dir: Path
    whisper_model: str
    whisper_device: str
    whisper_compute_type: str
    tts_voice_ru: str
    tts_voice_en: str
    max_audio_seconds: int
    min_confidence: float
    default_city: str
    show_latency: bool

    @classmethod
    def load(cls) -> "Config":
        load_dotenv(ROOT / ".env")
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            raise RuntimeError("Добавьте TELEGRAM_BOT_TOKEN в файл .env")

        raw_ids = os.getenv("ALLOWED_USER_IDS", "").strip()
        try:
            allowed = frozenset(int(item.strip()) for item in raw_ids.split(",") if item.strip())
        except ValueError as exc:
            raise RuntimeError("ALLOWED_USER_IDS должен содержать числовые ID через запятую") from exc

        model_dir = Path(os.getenv("XLMR_MODEL_DIR", "models/xlmr_model"))
        if not model_dir.is_absolute():
            model_dir = ROOT / model_dir

        return cls(
            telegram_token=token,
            allowed_user_ids=allowed,
            model_dir=model_dir,
            whisper_model=os.getenv("WHISPER_MODEL", "small"),
            whisper_device=os.getenv("WHISPER_DEVICE", "cpu"),
            whisper_compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"),
            tts_voice_ru=os.getenv("TTS_VOICE_RU", "ru-RU-SvetlanaNeural"),
            tts_voice_en=os.getenv("TTS_VOICE_EN", "en-US-JennyNeural"),
            max_audio_seconds=int(os.getenv("MAX_AUDIO_SECONDS", "60")),
            min_confidence=float(os.getenv("MIN_INTENT_CONFIDENCE", "0.35")),
            default_city=os.getenv("DEFAULT_CITY", "Almaty").strip() or "Almaty",
            show_latency=os.getenv("SHOW_LATENCY", "true").lower() in {"1", "true", "yes"},
        )
