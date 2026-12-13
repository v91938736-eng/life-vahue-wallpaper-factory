# Life Vahue Wallpaper Factory 🐒

Daily Telegram wallpaper generator for the Life Vahue channel.

## Features
- Generates up to five original vertical wallpapers each day.
- Themes: cyberpunk, cars, atmosphere, abstract art and a free theme.
- Publishes images as one Telegram album.
- Daily schedule: 12:00 Europe/Moscow.
- Bot commands: /start and /status.

## Deploy on Render
Create a Background Worker from this repository.
- Build command: `pip install -r requirements.txt`
- Start command: `python main.py`

Set environment variables in Render:
- TELEGRAM_BOT_TOKEN: token from BotFather (keep secret).
- OPENAI_API_KEY: API key from the OpenAI developer platform (separate API billing).
- CHANNEL_ID: @LifeVahue (change if your channel username differs).
- TIMEZONE: Europe/Moscow
- POST_HOUR: 12
- POST_MINUTE: 0
- IMAGE_MODEL: gpt-image-1

The Telegram bot must be a channel administrator with permission to post.
Never put API keys or bot tokens in GitHub files.
