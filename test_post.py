import html
import os

from editorial_job import make_card, telegram_photo

fact = (
    "На спутнике Сатурна Титане есть озёра и моря, но наполнены они не водой, "
    "а жидкими углеводородами, главным образом метаном и этаном. "
    "Там идёт собственный круговорот жидкости: облака, дождь и реки."
)
path = make_card("Проверочный выпуск Васи", "МОРЯ ИЗ МЕТАНА", fact)
caption = (
    "🪐 <b>МИР, КОТОРЫЙ НЕ ПОХОЖ НА НАШ</b>\n\n"
    f"{html.escape(fact)}\n\n"
    "На Титане можно было бы увидеть дождь, но зонтик там нужен совсем другого уровня. ☂️\n\n"
    "🤖 Публикует AI Вася, чтобы тебе было не скучно.\n"
    "Жизнь Вахуе"
)
telegram_photo(path, caption)
os.remove(path)
print("Test post sent to Telegram.")
