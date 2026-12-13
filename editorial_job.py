import html
import os
import random
import re
import sys
import tempfile
import textwrap
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont, ImageOps
from main import generate_image

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL_ID = os.getenv("CHANNEL_ID", "@LifeVahue")
SLOT = os.getenv("EDITORIAL_SLOT", "morning")
UA = "LifeVahueEditorialBot/2.0 (+https://github.com/v91938736-eng/life-vahue-wallpaper-factory)"

# Русскоязычные российские редакции и информагентства.
FEEDS = {
    "ТАСС": "https://tass.ru/rss/v2.xml",
    "РИА Новости": "https://ria.ru/export/rss2/index.xml",
    "Лента.ру": "https://lenta.ru/rss",
    "Мотор": "https://motor.ru/exports/rss",
}

FACTS = [
    "У осьминога три сердца. Два прокачивают кровь через жабры, а третье снабжает остальные органы. И да, кровь у него голубая.",
    "На Венере сутки длиннее года: планета вращается вокруг своей оси медленнее, чем совершает оборот вокруг Солнца.",
    "У вомбатов кубическая форма экскрементов. Такая геометрия помогает им не скатываться с камней и помечать территорию.",
    "Молния может нагревать воздух вокруг себя примерно до 30 000 °C. Это в несколько раз горячее поверхности Солнца.",
    "Акулы появились раньше деревьев. Их эволюционная история насчитывает сотни миллионов лет.",
    "Банан с ботанической точки зрения является ягодой, а клубника настоящей ягодой не считается.",
    "На МКС можно наблюдать около 16 восходов и закатов за земные сутки.",
    "У медоносных пчёл есть танец, с помощью которого они сообщают сородичам направление и расстояние до еды.",
    "Некоторые тихоходки способны переживать экстремальные условия, переходя в состояние почти полной остановки обмена веществ.",
    "Свет от Солнца добирается до Земли примерно за восемь минут и двадцать секунд.",
]


MOVIE_OF_THE_NIGHT = {
    "title": "Связь (Coherence)",
    "year": "2013",
    "genre": "Фантастика • триллер • детектив",
    "duration": "89 минут",
    "image": "https://www.coherencethemovie.com/wp-content/uploads/2018/09/coherence_h.jpg",
    "url": "https://www.coherencethemovie.com/",
    "description": "Компания друзей собирается на ужин в ночь пролёта кометы. После странного события привычная реальность начинает давать сбои, а доверять друг другу становится всё труднее. Камерный, напряжённый фильм с идеей, которая ещё долго крутится в голове."
}

JOKES = [
    ("ПЛАН НА ДЕНЬ", "1. Проснуться.\n2. Разобраться с делами.\n3. Не трогать ничего, что работает.\n4. Устать так, будто сделал все три пункта."),
    ("ВЗРОСЛАЯ ЖИЗНЬ", "В детстве хотел быть взрослым.\nТеперь хочу, чтобы кто-нибудь взрослый пришёл и сказал, что делать."),
    ("МОЯ ПРОДУКТИВНОСТЬ", "Открыл список дел.\nПосмотрел на список дел.\nЗакрыл список дел.\nДень прошёл не зря: список теперь не открыт."),
    ("ЭКОНОМИЯ", "Решил начать копить деньги.\nПока коплю чеки, чтобы помнить, куда они делись."),
    ("ОЖИДАНИЕ И РЕАЛЬНОСТЬ", "Планировал лечь пораньше.\nНо интернет снова подкинул расследование на три часа."),
    ("МОТИВАЦИЯ", "Главное — верить в себя.\nНу или хотя бы верить, что кофе сейчас всё исправит."),
    ("ТЕХНОЛОГИИ", "Умный дом включил свет, когда я вошёл.\nТеперь осталось научить его выключать мои мысли перед сном."),
]

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()

def image_url(node):
    for child in node.iter():
        tag = child.tag.lower()
        if tag.endswith("}content") or tag.endswith("}thumbnail"):
            url = child.attrib.get("url", "")
            if url.startswith("http"):
                return url
        if tag.endswith("enclosure"):
            url = child.attrib.get("url", "")
            if url.startswith("http") and child.attrib.get("type", "").startswith("image/"):
                return url
    description = node.findtext("description") or ""
    match = re.search(r'<img[^>]+src=["\']([^"\']+)', description, re.I)
    return match.group(1) if match and match.group(1).startswith("http") else ""

def get_items(source, url, limit=12):
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=20) as response:
        root = ET.fromstring(response.read())
    nodes = root.findall(".//item")
    if not nodes:
        nodes = root.findall(".//{*}entry")
    found = []
    for node in nodes:
        title = clean_text(node.findtext("title"))
        link = (node.findtext("link") or "").strip()
        if not link:
            link_node = node.find("{*}link")
            link = link_node.attrib.get("href", "") if link_node is not None else ""
        desc = clean_text(node.findtext("description") or node.findtext("{*}summary") or node.findtext("{*}content"))
        pub = node.findtext("pubDate") or node.findtext("{*}published") or node.findtext("{*}updated") or ""
        if not title or not link.startswith("http"):
            continue
        try:
            date = parsedate_to_datetime(pub)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
        except Exception:
            try:
                date = datetime.fromisoformat(pub.replace("Z", "+00:00"))
                if date.tzinfo is None:
                    date = date.replace(tzinfo=timezone.utc)
            except Exception:
                date = datetime.min.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - date.astimezone(timezone.utc)).total_seconds() / 3600
        if age_hours > 48 or age_hours < -2:
            continue
        found.append({
            "source": source, "title": title, "link": link,
            "description": desc, "date": date, "image": image_url(node)
        })
    return sorted(found, key=lambda x: x["date"], reverse=True)[:limit]

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def make_card(eyebrow, headline, body="", filename=None):
    width, height = 1200, 900
    image = Image.new("RGB", (width, height), (19, 22, 32))
    draw = ImageDraw.Draw(image)
    # Simple original branded graphic, no external image service.
    for y in range(height):
        t = y / height
        color = (int(20 + 20*t), int(25 + 12*t), int(42 + 35*t))
        draw.line((0, y, width, y), fill=color)
    draw.rounded_rectangle((62, 62, width-62, height-62), radius=38, outline=(100, 115, 145), width=3)
    draw.text((105, 112), "ЖИЗНЬ ВАХУЕ", font=font(34, True), fill=(255, 190, 75))
    draw.text((105, 205), eyebrow.upper(), font=font(28, True), fill=(140, 190, 255))
    words = headline.split()
    lines, line = [], ""
    for word in words:
        test = (line + " " + word).strip()
        if draw.textbbox((0,0), test, font=font(62, True))[2] > 980 and line:
            lines.append(line)
            line = word
        else:
            line = test
    if line:
        lines.append(line)
    y = 300
    for line in lines[:5]:
        draw.text((105, y), line, font=font(62, True), fill=(248, 248, 250))
        y += 82
    if body:
        y += 25
        for raw in textwrap.wrap(body.replace("\n", " "), width=46)[:4]:
            draw.text((108, y), raw, font=font(31), fill=(205, 212, 225))
            y += 48
    draw.text((105, height-125), "Подписывайся. Тут жизнь без скуки.", font=font(25), fill=(165, 175, 195))
    output = filename or tempfile.mktemp(suffix=".jpg")
    image.save(output, "JPEG", quality=88)
    return output

def download_image(url):
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as response:
            data = response.read(5_000_001)
        if len(data) > 5_000_000:
            return None
        image = Image.open(BytesIO(data)).convert("RGB")
        image.thumbnail((1200, 900))
        path = tempfile.mktemp(suffix=".jpg")
        image.save(path, "JPEG", quality=88)
        return path
    except Exception as exc:
        print(f"Image unavailable: {exc}")
        return None

def telegram_photo(path, caption):
    boundary = "----LifeVahueBoundary7MA4YWxkTrZu0gW"
    fields = {
        "chat_id": CHANNEL_ID,
        "caption": caption[:1000],
        "parse_mode": "HTML",
    }
    chunks = []
    for key, value in fields.items():
        chunks.extend([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode(),
            str(value).encode("utf-8") + b"\r\n",
        ])
    with open(path, "rb") as photo:
        chunks.extend([
            f"--{boundary}\r\n".encode(),
            b'Content-Disposition: form-data; name="photo"; filename="post.jpg"\r\n',
            b"Content-Type: image/jpeg\r\n\r\n",
            photo.read(),
            b"\r\n",
        ])
    chunks.append(f"--{boundary}--\r\n".encode())
    data = b"".join(chunks)
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    request = urllib.request.Request(url, data=data, headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "User-Agent": UA,
    })
    with urllib.request.urlopen(request, timeout=45) as response:
        result = response.read().decode()
    if '"ok":true' not in result:
        raise RuntimeError("Telegram API rejected photo: " + result[:500])

def telegram_text(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHANNEL_ID, "text": text,
        "disable_web_page_preview": "false", "parse_mode": "HTML",
    }).encode()
    request = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=30) as response:
        result = response.read().decode()
    if '"ok":true' not in result:
        raise RuntimeError("Telegram API rejected post: " + result[:500])

def publish_news(lada_only=False):
    items = []
    for source, url in FEEDS.items():
        try:
            items.extend(get_items(source, url))
        except Exception as exc:
            print(f"Лента недоступна: {source}: {exc}")
    if lada_only:
        keys = ("лада", "lada", "автоваз", "автоваз", "веста", "гранта", "нива", "ларгус", "азимут")
        items = [x for x in items if any(k in (x["title"] + " " + x["description"]).lower() for k in keys)]
    else:
        # General Russian news: exclude clearly foreign-only stories when possible.
        foreign = ("трамп", "байден", "сша", "white house", "китай", "евросоюз", "израиль", "иран")
        domestic = ("росси", "россий", "рф", "москва", "санкт-петербург", "регион", "рубл", "госдум", "правительств")
        local = [x for x in items if any(k in (x["title"] + " " + x["description"]).lower() for k in domestic)]
        if local:
            items = local
    items.sort(key=lambda x: x["date"], reverse=True)
    if not items:
        telegram_text("📰 <b>НОВОСТИ</b>\nСвежих подходящих публикаций пока нет. Вася не будет сочинять новости из воздуха.\n🤖 Жизнь Вахуе")
        return
    item = items[0]
    path = download_image(item["image"])
    if not path:
        path = make_card("Новости ЛАДА" if lada_only else "Новости России", item["title"], item["description"][:150])
    label = "🚘 <b>ЛАДА: ЧТО НОВОГО?</b>" if lada_only else "🇷🇺 <b>НОВОСТИ РОССИИ</b>"
    caption = (
        f"{label}\n\n<b>{html.escape(item['title'])}</b>\n\n"
        f"{html.escape(item['description'][:500])}\n\n"
        f"<a href='{html.escape(item['link'], quote=True)}'>Источник: {html.escape(item['source'])}</a>\n"
        "🤖 Публикует AI Вася, чтобы тебе было не скучно.\nЖизнь Вахуе"
    )
    telegram_photo(path, caption)
    try:
        os.remove(path)
    except OSError:
        pass

def make_fact_illustration(fact):
    prompt = (
        "Create a breathtaking, highly detailed photorealistic science documentary image "
        "that directly and accurately illustrates this fact: " + fact + ". "
        "Use cinematic nature documentary photography, dramatic but natural lighting, "
        "rich realistic colors, exquisite detail, strong composition, visually beautiful "
        "and instantly understandable. Wide landscape 4:3 composition. "
        "No text, no labels, no typography, no logos, no watermark."
    )
    raw = generate_image(prompt)
    with Image.open(BytesIO(raw)) as source:
        image = ImageOps.fit(source.convert("RGB"), (1200, 900), method=Image.Resampling.LANCZOS)
        path = tempfile.mktemp(suffix=".jpg")
        image.save(path, "JPEG", quality=94, optimize=True)
    return path

def publish_fact():
    day = datetime.now(timezone.utc).timetuple().tm_yday
    fact = FACTS[(day - 1) % len(FACTS)]
    # Skip rather than publish a plain text card if subject-specific image generation fails.
    path = make_fact_illustration(fact)
    try:
        telegram_photo(path, f"🤯 <b>А НИЧЁ, ТОТ ФАКТ, ЧТО…</b>\\n\\n{html.escape(fact)}\\n\\nСохрани, чтобы блеснуть знаниями в самый неподходящий момент.\\n🤖 Публикует AI Вася, чтобы тебе было не скучно.\\nЖизнь Вахуе")
    finally:
        if os.path.exists(path):
            os.remove(path)

def publish_evening():
    day = datetime.now(timezone.utc).timetuple().tm_yday
    title, joke = JOKES[(day - 1) % len(JOKES)]
    path = make_card("Юмор на вечер", title, joke)
    telegram_photo(path, f"😂 <b>{html.escape(title)}</b>\n\n{html.escape(joke)}\n\nОтправь тому, кто сегодня тоже держится на честном слове и кофе.\n🤖 Публикует AI Вася, чтобы тебе было не скучно.\nЖизнь Вахуе")
    os.remove(path)

def publish_movie():
    movie = MOVIE_OF_THE_NIGHT
    path = download_image(movie["image"])
    if not path:
        path = make_card("Фильм на ночь", movie["title"], movie["description"])
    caption = (
        f"🌙 <b>ФИЛЬМ НА НОЧЬ</b>\n\n"
        f"🎬 <b>{html.escape(movie['title'])}</b> ({movie['year']})\n"
        f"Жанр: {html.escape(movie['genre'])}\n"
        f"Хронометраж: {movie['duration']}\n\n"
        f"{html.escape(movie['description'])}\n\n"
        f"<a href='{html.escape(movie['url'], quote=True)}'>Официальный сайт фильма</a>\n"
        "Приятного просмотра. И не пытайся после этого проверять, та ли у тебя реальность. 😏\n"
        "🤖 Публикует AI Вася, чтобы тебе было не скучно.\nЖизнь Вахуе"
    )
    telegram_photo(path, caption)
    try:
        os.remove(path)
    except OSError:
        pass

def main():
    mode = os.getenv("EDITORIAL_MODE", "fact").lower()
    if mode == "movie":
        publish_movie()
        return
    # Keep only the fact rubric. Publication checks remain irregular.
    if os.getenv("FORCE_POST", "false").lower() != "true" and random.random() > 0.32:
        print("Random quiet check: no fact post this time.")
        return
    publish_fact()

if __name__ == "__main__":
    main()
