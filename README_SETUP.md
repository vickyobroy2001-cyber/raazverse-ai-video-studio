# RAAZVERSE AI Video Studio — Free-first Telegram bot

This is a starter MVP controlled from Telegram on Android. Rendering runs on temporary GitHub Actions runners.

## What works in this free MVP
- `/voice male text` and `/voice female text`: Hindi neural male/female speech via the unofficial `edge-tts` client.
- `/animate script`: narrated portrait storyboard video with Hindi text cards.
- `/realvideo script`: same free storyboard renderer. It is NOT generative cinematic footage.
- `/anime` with an attached video: OpenCV cartoon/anime-inspired filter, up to 45 seconds and 20 MB input.

## What is not included
- No free unlimited generative text-to-video model.
- No true voice cloning. The bot offers two different neural voices, not a clone of a person's voice.
- The `/anime` filter is a cartoon effect, not frame-consistent anime character regeneration.
- Standard Telegram Bot API downloads are limited to 20 MB; outgoing videos are limited to 50 MB.
- GitHub Actions has usage limits and jobs may queue. Keep the repository private if you don't want your source code public, but private Actions usage consumes your monthly allowance.

## Setup from an Android phone

### A. Create the Telegram bot
1. Open Telegram and message `@BotFather`.
2. Send `/newbot`, choose a display name and a unique username.
3. Copy the bot token. Treat it like a password; never paste it in chat or commit it to GitHub.
4. In BotFather use `/setdescription` if desired.

### B. Create a GitHub repository
1. Open https://github.com/new in Chrome.
2. Create a repository named `raazverse-ai-video-studio`.
3. Choose **Private** for privacy (public repositories can expose source code; never put secrets in files).
4. Add the files in this package using GitHub's mobile website:
   - `studio.py`
   - `.github/workflows/studio.yml`
   - `worker.js`
   - `wrangler.toml`
5. Commit the files.

### C. Create Cloudflare Worker + KV
1. Sign in at https://dash.cloudflare.com/
2. Open Workers & Pages → KV → Create namespace. Name it `RAAZVERSE_JOBS`.
3. Copy the namespace ID.
4. Open Workers & Pages → Create → Worker. Name it `raazverse-studio`.
5. Open Edit code, replace the starter code with `worker.js`, and deploy.
6. In the Worker's Settings → Variables and Secrets, add these secrets:
   - `TELEGRAM_BOT_TOKEN` = your BotFather token
   - `TELEGRAM_WEBHOOK_SECRET` = a random string of 20+ letters/numbers
   - `WEBHOOK_PATH_SECRET` = another random string (different from above)
   - `GITHUB_OWNER` = your GitHub username
   - `GITHUB_REPO` = `raazverse-ai-video-studio`
   - `GITHUB_TOKEN` = a fine-grained GitHub token with **Contents: Read and write** access for this repository (GitHub's repository-dispatch API requires Contents write permission)
   - `WORKER_SHARED_SECRET` = another random long string
7. Bind the KV namespace in Worker Settings → Bindings → KV Namespace:
   - Variable name: `JOBS`
   - Namespace: `RAAZVERSE_JOBS`
8. Save and deploy.

### D. Configure GitHub Actions secrets
In your repository open Settings → Secrets and variables → Actions → New repository secret.
Add:
- `WORKER_URL` = your Worker URL, e.g. `https://raazverse-studio.YOUR-SUBDOMAIN.workers.dev`
- `WORKER_SHARED_SECRET` = exactly the same value as Cloudflare's secret
- `TELEGRAM_BOT_TOKEN` = your BotFather token

Enable Actions in the repository if prompted.

### E. Set Telegram webhook
Open this URL in your browser after replacing all placeholders (do not share the completed URL):
`https://api.telegram.org/botYOUR_BOT_TOKEN/setWebhook?url=https://YOUR-WORKER.workers.dev/telegram/YOUR_WEBHOOK_PATH_SECRET&secret_token=YOUR_TELEGRAM_WEBHOOK_SECRET`

Telegram should return `{"ok":true,"result":true,...}`.

### F. Test
Open your bot in Telegram and send:
- `/start`
- `/voice female नमस्कार! आपका स्वागत है।`
- `/voice male आज हम एक नई कहानी सुनेंगे।`
- `/animate एक छोटे से गाँव में एक बहादुर लड़का रहता था।`
- `/realvideo रात के अंधेरे में एक रहस्यमयी ट्रेन जंगल से गुजर रही थी।`

For anime conversion, attach a short MP4 as a video and add caption `/anime`.

## Important safety and cost notes
- Do not put API tokens in code, screenshots, public issues, or chat.
- Use a private GitHub repository if you want your code private.
- The Edge TTS client uses an unofficial online endpoint; availability and terms can change. Do not assume it is a guaranteed commercial voice licence.
- Use videos and music you own or have permission to process.
- GitHub Actions free allowances vary by account/repository visibility and can change. Check current billing before large renders.
- This project does not auto-publish to YouTube. Add that only after the rendering pipeline is tested.
