import asyncio
import logging

from app.bot import VoiceIntentBot
from app.config import Config


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    config = Config.load()
    service = VoiceIntentBot(config)
    await service.run()


if __name__ == "__main__":
    asyncio.run(main())
