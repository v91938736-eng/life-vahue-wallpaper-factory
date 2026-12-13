import asyncio
import base64
import json
import logging
import os
from datetime import time
from io import BytesIO
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo

from PIL import Image, ImageOps
from telegram import InputMediaPhoto, Update
from telegram.ext import Application, CommandHandler, ContextTypes

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("life-vahue-factory")

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CLOUDFLARE_ACCOUNT_ID = os.environ["CLOUDFLARE_ACCOUNT_ID"]
CLOUDFLARE_API_TOKEN = os.environ["CLOUDFLARE_API_TOKEN"]
CHANNEL_ID = os.getenv("CHANNEL_ID", "@LifeVahue")
TIMEZONE = os.getenv("TIMEZONE", "Europe/Moscow")
POST_HOUR = int(os.getenv("POST_HOUR", "12"))
POST_MINUTE = int(os.getenv("POST_MINUTE", "0"))
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")
tz = ZoneInfo(TIMEZONE)

THEMES = [
    ("01 / КИБЕРПАНК", "Premium cinematic smartphone wallpaper, vertical 9:16 composition. Original cyberpunk city at night, rain-soaked streets, neon reflections, intricate futuristic architecture, atmospheric depth, sophisticated color grading, photorealistic concept art. No text, logos or watermark. Leave calm negative space near the top."),
    ("02 / АВТОМОБИЛИ", "Premium automotive smartphone wallpaper, vertical 2:3 composition. A striking modern performance car in a cinematic real-world location, dramatic lighting, realistic materials, editorial automotive photography, crisp details. Choose a fresh car and setting. No visible brand badges, text or watermark."),
    ("03 / АТМОСФЕРА", "Atmospheric smartphone wallpaper, vertical 2:3 composition. An evocative landscape, city street, coastline or architectural scene at a memorable hour, cinematic light, subtle weather, rich sense of place, photorealistic detail. Invent a fresh scene. No text, logos or watermark."),
    ("04 / АБСТРАКЦИЯ", "High-end abstract smartphone wallpaper, vertical 2:3 composition. Distinctive sculptural forms, elegant geometry, beautiful material textures, refined gradients and dramatic studio lighting. Bold, modern and balanced. Invent a new palette. No text, logos or watermark."),
    ("05 / СВОБОДНАЯ ТЕМА", "Exceptional original smartphone wallpaper, vertical 2:3 composition. Choose a surprising, visually powerful subject that would make an excellent premium phone wallpaper. Artistic, cinematic, detailed, emotionally evocative, beautiful lighting. Avoid generic cyberpunk, cars, landscapes or abstract motifs. No text, logos or watermark."),
]

def format_phone_wallpaper(image_bytes: bytes) -> bytes:
    """Crop and resize generated art to a true 9:16 phone wallpaper."""
    with Image.open(BytesIO(image_bytes)) as source:
        image = ImageOps.fit(
            source.convert("RGB"),
            (1080, 1920),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
        output = BytesIO()
        image.save(output, format="JPEG", quality=92, optimize=True)
        return output.getvalue()


def generate_image(prompt: str) -> bytes:
    url = (f"https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}"
           f"/ai/run/{IMAGE_MODEL}")
    payload = json.dumps({"prompt": prompt, "steps": 4}).encode("utf-8")
    request = Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {CLOUDFLARE_API_TOKEN}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=180) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Cloudflare AI HTTP {exc.code}: {details}") from exc
    except URLError as exc:
        raise RuntimeError(f"Cloudflare AI connection failed: {exc}") from exc

    if not data.get("success", False):
        raise RuntimeError(f"Cloudflare AI error: {data.get('errors', data)}")
    image_b64 = data.get("result", {}).get("image")
    if not image_b64:
        raise RuntimeError("Cloudflare AI response did not contain result.image")
    return base64.b64decode(image_b64)

async def publish_daily_set(context: ContextTypes.DEFAULT_TYPE) -> None:
    log.info("Generating daily wallpaper set for %s", CHANNEL_ID)
    media = []
    for caption, prompt in THEMES:
        try:
            image_bytes = await asyncio.to_thread(generate_image, prompt)
            image_bytes = await asyncio.to_thread(format_phone_wallpaper, image_bytes)
            photo = BytesIO(image_bytes)
            photo.name = "wallpaper.jpg"
            media.append(InputMediaPhoto(
                media=photo,
                caption=f"Обои от ИИ Вася 🤖\n{caption}\nЖизнь Вахуе"))
        except Exception:
            log.exception("Image generation failed: %s", caption)
    if not media:
        log.error("No images generated; nothing to publish")
        return
    try:
        await context.bot.send_media_group(chat_id=CHANNEL_ID, media=media)
        log.info("Published %d wallpapers", len(media))
    except Exception:
        log.exception("Telegram publication failed")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🐒 Life Vahue Wallpaper Factory работает.\n"
        f"Ежедневная публикация: {POST_HOUR:02d}:{POST_MINUTE:02d} ({TIMEZONE}).")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Статус: бот запущен.\n"
        f"Канал: {CHANNEL_ID}\n"
        f"Расписание: ежедневно в {POST_HOUR:02d}:{POST_MINUTE:02d} ({TIMEZONE})\n"
        f"Модель изображений: {IMAGE_MODEL}")

def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.job_queue.run_daily(
        publish_daily_set,
        time=time(hour=POST_HOUR, minute=POST_MINUTE, tzinfo=tz),
        name="daily-wallpapers")
    log.info("Bot started; schedule %02d:%02d %s", POST_HOUR, POST_MINUTE, TIMEZONE)
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
