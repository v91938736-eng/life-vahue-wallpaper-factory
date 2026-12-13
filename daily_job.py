import asyncio
import logging
import os
import random
from io import BytesIO

from telegram import Bot, InputMediaPhoto

from main import BOT_TOKEN, CHANNEL_ID, THEMES, format_phone_wallpaper, generate_image

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("life-vahue-daily-job")


async def main() -> None:
    # Hourly random check: approximately one wallpaper set per day, with no fixed posting hour.
    if random.random() > (1 / 24):
        log.info("Random quiet check; no wallpaper set at this check.")
        return
    media = []
    for caption, prompt in THEMES:
        log.info("Generating: %s", caption)
        image_bytes = await asyncio.to_thread(generate_image, prompt)
        image_bytes = await asyncio.to_thread(format_phone_wallpaper, image_bytes)
        photo = BytesIO(image_bytes)
        photo.name = "wallpaper.jpg"
        media.append(
            InputMediaPhoto(
                media=photo,
                caption=f"Обои от ИИ Васи 🤖\n{caption}\n\nПубликует AI Вася, чтобы тебе было не скучно.\nЖизнь Вахуе",
            )
        )

    if len(media) != 3:
        raise RuntimeError(f"Expected 3 creatures, generated {len(media)}")

    async with Bot(token=BOT_TOKEN) as bot:
        await bot.send_media_group(chat_id=CHANNEL_ID, media=media)

    log.info("Successfully published all 3 creatures to %s", CHANNEL_ID)


if __name__ == "__main__":
    asyncio.run(main())
