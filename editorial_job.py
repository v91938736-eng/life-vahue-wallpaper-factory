import html
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL_ID = os.getenv("CHANNEL_ID", "@LifeVahue")
SLOT = os.getenv("EDITORIAL_SLOT", "morning")
UA = "LifeVahueEditorialBot/1.0 (+https://github.com/v91938736-eng/life-vahue-wallpaper-factory)"

FEEDS = {
    "BBC News": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "NASA": "https://www.nasa.gov/feed/",
    "ScienceDaily": "https://www.sciencedaily.com/rss/all.xml",
    "The Verge": "https://www.theverge.com/rss/index.xml",
}

FACTS = [
    "У осьминога три сердца. Два прокачивают кровь через жабры, а третье снабжает остальные органы. И да, кровь у него голубая.",
    "На Венере сутки длиннее года: планета вращается вокруг своей оси медленнее, чем совершает оборот вокруг Солнца.",
    "У вомбатов кубическая форма экскрементов. Такая геометрия помогает им не скатываться с камней и помечать территорию.",
    "Молния может нагревать воздух вокруг себя примерно до 30 000 °C. Это в несколько раз горячее поверхности Солнца.",
    "Акулы появились раньше деревьев. Их эволюционная история насчитывает сотни миллионов лет.",
    "Банан с ботанической точки зрения является ягодой, а клубника настоящей ягодой не считается.",
    "На Международной космической станции можно наблюдать около 16 восходов и закатов за земные сутки.",
    "У медоносных пчёл есть танец, с помощью которого они сообщают сородичам направление и расстояние до еды.",
    "Некоторые тихоходки способны переживать экстремальные условия, переходя в состояние почти полной остановки обмена веществ.",
    "Свет от Солнца добирается до Земли примерно за восемь минут и двадцать секунд.",
]

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    return re.sub(r"\\s+", " ", value).strip()

def get_items(source, url, limit=8):
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=20) as response:
        root = ET.fromstring(response.read())
    found = []
    for node in root.findall(".//item"):
        title = clean_text(node.findtext("title"))
        link = (node.findtext("link") or "").strip()
        desc = clean_text(node.findtext("description"))
        pub = node.findtext("pubDate") or ""
        if not title or not link.startswith("http"):
            continue
        try:
            date = parsedate_to_datetime(pub)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
        except Exception:
            date = datetime.min.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - date.astimezone(timezone.utc)).total_seconds() / 3600
        if age_hours > 72 or age_hours < -2:
            continue
        found.append({"source": source, "title": title, "link": link, "description": desc, "date": date})
    return sorted(found, key=lambda x: x["date"], reverse=True)[:limit]

def telegram_send(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHANNEL_ID,
        "text": text,
        "disable_web_page_preview": "false",
        "parse_mode": "HTML",
    }).encode()
    request = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=30) as response:
        result = response.read().decode()
    if '"ok":true' not in result:
        raise RuntimeError("Telegram API rejected the post: " + result[:500])

def publish_news():
    items = []
    for source, url in FEEDS.items():
        try:
            items.extend(get_items(source, url))
        except Exception as exc:
            print(f"Feed unavailable: {source}: {exc}")
    items.sort(key=lambda x: x["date"], reverse=True)
    # Keep one item per source and publish up to three distinct stories.
    selected, used = [], set()
    for item in items:
        if item["source"] not in used:
            selected.append(item)
            used.add(item["source"])
        if len(selected) == 3:
            break
    if not selected:
        telegram_send("🌍 <b>Новости дня</b>\nСегодня новостные ленты временно не ответили. Не будем выдумывать события. Загляни чуть позже!\n\nЖизнь Вахуе")
        return
    lines = ["🌍 <b>МИР ЗА ПАРУ МИНУТ</b>", "Коротко о том, что попало в новостные ленты:"]
    for item in selected:
        lines.append("")
        lines.append(f"• <b>{html.escape(item['title'])}</b>")
        if item["description"]:
            lines.append(html.escape(item["description"][:420]))
        lines.append(f"<a href=\"{html.escape(item['link'], quote=True)}\">Источник: {html.escape(item['source'])}</a>")
    lines.append("")
    lines.append("Важное уточнение: это краткий пересказ материалов источников, а не независимая проверка редакции.")
    lines.append("🤖 Вася | Жизнь Вахуе")
    telegram_send("\n".join(lines))

def publish_fact():
    day = datetime.now(timezone.utc).timetuple().tm_yday
    fact = FACTS[(day - 1) % len(FACTS)]
    telegram_send(f"🧠 <b>ФАКТ ДНЯ</b>\n\n{fact}\n\nСохрани, чтобы блеснуть знаниями в самый неподходящий момент.\n\n🤖 Вася | Жизнь Вахуе")

def publish_evening():
    day = datetime.now(timezone.utc).timetuple().tm_yday
    if day % 3 == 0:
        text = ("🌙 <b>ВЕЧЕРНИЙ ВАХУЙ</b>\n\n"
                "Человечество изобрело будильник, чтобы вставать раньше. "
                "Потом изобрело кнопку «отложить», чтобы не вставать. "
                "Технологический прогресс иногда ходит кругами.\n\n"
                "🤖 Вася | Жизнь Вахуе")
    else:
        text = ("🚀 <b>ТЕХНОЛОГИИ И БУДУЩЕЕ</b>\n\n"
                "Сегодняшняя мысль: технологии полезны не потому, что они модные, "
                "а потому, что освобождают время для чего-то человеческого. "
                "Завтра Вася снова принесёт свежие новости из мира науки и техники.\n\n"
                "🤖 Вася | Жизнь Вахуе")
    telegram_send(text)

def main():
    if SLOT == "morning":
        publish_news()
    elif SLOT == "fact":
        publish_fact()
    elif SLOT == "evening":
        publish_evening()
    else:
        raise ValueError(f"Unknown EDITORIAL_SLOT: {SLOT}")

if __name__ == "__main__":
    main()
