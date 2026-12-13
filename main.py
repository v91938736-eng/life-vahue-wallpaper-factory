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
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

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
FASHION_IMAGE_MODEL = os.getenv("FASHION_IMAGE_MODEL", "openai/gpt-image-2")
OWNER_TELEGRAM_ID = os.getenv("OWNER_TELEGRAM_ID", "")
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


def is_fashion_owner(update: Update) -> bool:
    """Fail closed: fashion tools stay private until the owner ID is configured."""
    user = update.effective_user
    return bool(OWNER_TELEGRAM_ID and user and str(user.id) == OWNER_TELEGRAM_ID)


async def fashion_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_fashion_owner(update):
        await update.message.reply_text("🔒 Режим Vasya Fashion AI доступен только владельцу.")
        return
    await update.message.reply_text(
        "👗 Vasya Fashion AI\n\n"
        "Пришли своё фото с подписью-описанием желаемого образа.\n"
        "Например: «Премиальный чёрный streetwear, длинное пальто, "
        "минималистичная съёмка для модного журнала».\n\n"
        "Используй только фото совершеннолетнего человека, который дал согласие "
        "на такую обработку. Режим создаёт fashion-образы в рамках неоткровенной "
        "эстетики, без раздевания и интимных дипфейков."
    )


def edit_fashion_image(image_bytes: bytes, prompt: str) -> bytes:
    """Edit a user-provided reference photo through Cloudflare Workers AI."""
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}"
        f"/ai/run/{FASHION_IMAGE_MODEL}"
    )
    image_data = "data:image/jpeg;base64," + base64.b64encode(image_bytes).decode("ascii")
    payload = json.dumps({
        "prompt": (
            "Create a polished, photorealistic fashion editorial image based on the "
            "provided reference photo. Preserve the person's recognizable identity, "
            "face, age, body proportions and pose. Apply this wardrobe, styling and "
            "art direction: " + prompt + ". Keep the result tasteful and non-explicit. "
            "Do not remove clothing, expose intimate areas, or sexualize the person."
        ),
        "images": [image_data],
        "quality": "high",
        "size": "1024x1536",
        "output_format": "jpeg",
    }).encode("utf-8")
    request = Request(
        url, data=payload,
        headers={
            "Authorization": f"Bearer {CLOUDFLARE_API_TOKEN}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=240) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Fashion model HTTP {exc.code}: {details}") from exc
    except URLError as exc:
        raise RuntimeError(f"Fashion model connection failed: {exc}") from exc

    if not data.get("success", False):
        raise RuntimeError(f"Fashion model error: {data.get('errors', data)}")
    result = data.get("result", {})
    image_value = result.get("image") or result.get("image_base64")
    if not image_value:
        raise RuntimeError("Fashion model response did not contain an output image")
    if image_value.startswith("data:"):
        image_value = image_value.split(",", 1)[1]
    if image_value.startswith("http://") or image_value.startswith("https://"):
        download = Request(image_value, headers={"User-Agent": "LifeVahueBot/1.0"})
        with urlopen(download, timeout=120) as response:
            return response.read()
    return base64.b64decode(image_value)


async def fashion_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_fashion_owner(update):
        await update.message.reply_text("🔒 Режим Vasya Fashion AI доступен только владельцу.")
        return
    if not update.message.caption or not update.message.caption.strip():
        await update.message.reply_text(
            "Добавь к фото подпись с описанием одежды, стиля и атмосферы съёмки."
        )
        return
    description = update.message.caption.strip()
    if len(description) > 1200:
        await update.message.reply_text("Описание слишком длинное. Сократи его до 1200 символов.")
        return

    status_message = await update.message.reply_text("🎨 Создаю fashion-образ. Это может занять пару минут…")
    try:
        photo = update.message.photo[-1]
        telegram_file = await context.bot.get_file(photo.file_id)
        source = bytes(await telegram_file.download_as_bytearray())
        edited = await asyncio.to_thread(edit_fashion_image, source, description)
        output = BytesIO(edited)
        output.name = "vasya-fashion.jpg"
        await update.message.reply_photo(
            photo=output,
            caption="Vasya Fashion AI 👗\nЖизнь Вахуе"
        )
        await status_message.edit_text("Готово ✨")
    except Exception:
        log.exception("Fashion image generation failed")
        await status_message.edit_text(
            "Не получилось обработать фото. Проверь доступность модели и лимиты Cloudflare AI."
        )

def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("fashion", fashion_help))
    app.add_handler(MessageHandler(filters.PHOTO, fashion_photo))
    app.job_queue.run_daily(
        publish_daily_set,
        time=time(hour=POST_HOUR, minute=POST_MINUTE, tzinfo=tz),
        name="daily-wallpapers")
    log.info("Bot started; schedule %02d:%02d %s", POST_HOUR, POST_MINUTE, TIMEZONE)
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
