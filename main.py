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
    ("01 / ЗЕМЛЯ 🌿", "Create one entirely fictional animal species that has never existed on Earth, guardian of the element EARTH. Invent a coherent, believable anatomy: powerful body, bark-like natural armor, stone and mineral plates, moss, tiny plants and subtle bioluminescent fungi growing naturally on its body. It stands in an ancient primeval forest with roots, ferns and soft rays of sunlight. The creature must be the unmistakable central subject, majestic, mysterious and beautiful, not a collage and not a known real animal. Premium photorealistic fantasy wildlife photography, extremely detailed natural textures, cinematic but physically believable light, vertical 9:16 smartphone wallpaper, 4K-level detail. No text, letters, logos, watermark, frame or border."),
    ("02 / ВОДА 🌊", "Create one entirely fictional animal species that has never existed on Earth, guardian of the element WATER. Invent a graceful aquatic anatomy unlike any known fish or sea animal: translucent flowing fins, delicate luminous organs, pearlescent scales, elegant tendrils and subtle bioluminescent markings. It swims through a vast crystal-clear deep ocean with sunbeams, drifting particles and mysterious underwater plants. The creature must be the unmistakable central subject, magical yet biologically believable, not a known real animal. Premium photorealistic fantasy wildlife photography, intricate wet translucent textures, cinematic underwater lighting, vertical 9:16 smartphone wallpaper, 4K-level detail. No text, letters, logos, watermark, frame or border."),
    ("03 / ВОЗДУХ 🪽", "Create one entirely fictional animal species that has never existed on Earth, guardian of the element AIR. Invent a spectacular flying creature with original anatomy: enormous elegant wings, feather-like structures mixed with soft cloudlike filaments, a streamlined body and delicate wind-shaped details. It soars freely above towering clouds and distant mountain peaks in the golden light of dawn. The creature must be the unmistakable central subject, majestic, graceful and believable in flight, not a known bird or real animal. Premium photorealistic fantasy wildlife photography, extremely detailed feathers and textures, cinematic atmospheric depth, vertical 9:16 smartphone wallpaper, 4K-level detail. No text, letters, logos, watermark, frame or border."),
]

def format_phone_wallpaper(image_bytes: bytes) -> bytes:
    """Crop and resize generated art to a true 9:16 phone wallpaper."""
    with Image.open(BytesIO(image_bytes)) as source:
        image = ImageOps.fit(
            source.convert("RGB"),
            (2160, 3840),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
        output = BytesIO()
        image.save(output, format="JPEG", quality=95, optimize=True)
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
                caption=f"Существо от ИИ Васи каждый день 🤖\n{caption}\nЖизнь Вахуе"))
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
        "🐒 Life Vahue Creature Factory работает.\n"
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
