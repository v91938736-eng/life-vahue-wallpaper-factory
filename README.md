# Life Vahue Wallpaper Factory 🐒

Automated Telegram editorial and daily wallpaper publisher for the Life Vahue channel.

## Features
- Three automated editorial posts per day: RSS-based news digest, science fact, and an evening feature.
- RSS sources: BBC World, NASA, ScienceDaily, and The Verge. Posts include source links; stale items are skipped.
- Editorial workflow uses Python standard library only and needs no paid text-generation API.
- Generates five images per daily run with Cloudflare Workers AI (FLUX.1 Schnell).
- Themes: cyberpunk, cars, atmosphere, abstract art and a free theme.
- Publishes images as one Telegram album.
- GitHub Actions schedule: daily at 12:07 Europe/Moscow (09:07 UTC).
- Manual run available from the Actions tab.

## Free setup

This project uses the Cloudflare Workers AI Free allocation. Cloudflare currently documents 10,000 Neurons per day at no charge on the Workers Free plan. Usage above this allowance requires a paid Workers plan; keep the account on the Free plan and do not enable paid billing if you want to avoid charges.

Required GitHub repository secrets:
- `TELEGRAM_BOT_TOKEN`: Telegram bot token from BotFather.
- `CLOUDFLARE_ACCOUNT_ID`: Cloudflare account ID.
- `CLOUDFLARE_API_TOKEN`: Cloudflare API token with Workers AI permissions.

The Telegram bot must be a channel administrator with permission to post. The workflow uses `@LifeVahue` as the channel; change `CHANNEL_ID` in `.github/workflows/daily-wallpapers.yml` if your channel has a different username.

Never put API keys or bot tokens in repository files or chat messages.

## Run manually

Open the repository's Actions tab, select **Daily wallpaper publication**, then choose **Run workflow**.

GitHub scheduled workflows can start late during periods of high load. GitHub-hosted runner usage is subject to the account's included usage and current plan limits.
