# LinguaBot

A chat-only Telegram translation bot built with Python. It detects the language of incoming text, lets each user choose a source language manually and a target language from inline buttons, then replies with the translation.

## Features

- Automatic source-language detection
- Manual source-language selection with `/from`
- Target-language selection with `/to`
- Inline language picker with pages
- Translation replies directly in Telegram chat
- No translation history database
- Per-user preferences are kept only in the bot's in-memory session while it runs

## Requirements

- Python 3.10 or newer
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- Internet access for the Telegram Bot API and MyMemory translation API

## Setup

1. Create a bot with Telegram's [@BotFather](https://t.me/BotFather) and copy its token.
2. Download and extract this project.
3. Open a terminal in the project folder.
4. Create and activate a virtual environment:

   **Windows**
   ```bash
   py -m venv .venv
   .venv\\Scripts\\activate
   ```

   **macOS / Linux**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

5. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

6. Copy `.env.example` to `.env` and add your Telegram bot token.

   **Windows PowerShell**
   ```powershell
   Copy-Item .env.example .env
   ```

   **macOS / Linux**
   ```bash
   cp .env.example .env
   ```

7. Load the environment file and start the bot:

   **Windows PowerShell**
   ```powershell
   $env:TELEGRAM_BOT_TOKEN="YOUR_TOKEN"
   python bot.py
   ```

   **macOS / Linux**
   ```bash
   export TELEGRAM_BOT_TOKEN="YOUR_TOKEN"
   python bot.py
   ```

   Or use a local `.env` loader by adding `from dotenv import load_dotenv; load_dotenv()` near the imports in `bot.py`. The token is never meant to be committed to source control.

## Using LinguaBot

- `/start` — start or reset the bot session
- `/help` — usage instructions
- `/to` — choose the target language
- `/from` — manually choose the source language
- `/from auto` — return to automatic source detection
- `/languages` — list the languages in the current picker

Send a message after choosing a target language and LinguaBot will translate it. If no target is selected, the bot detects the source language, asks for a target, and translates the pending message once you choose one.

## Translation provider and limits

This starter uses the public MyMemory translation endpoint. It is free to try, but it has usage limits, availability can vary, and translation quality depends on the language pair. The code applies a conservative 500-character per-message limit for the unauthenticated free tier. Check MyMemory's current terms and limits before deploying the bot for many users.

Set `MYMEMORY_EMAIL` in `.env` only if you want to supply an email address for the provider's optional higher allowance. It is not required for basic testing.

## Privacy

LinguaBot does not write translation history to a database or file. Source/target preferences and a pending message are held temporarily in the Telegram library's in-memory user session. They are lost when the bot process restarts. The translation text is sent to MyMemory to perform the translation, so do not send passwords, private records, or other sensitive information.

## Deploying

For a small test, run `python bot.py` on your computer while it stays online. For continuous service, deploy it to a Python host that supports long-running processes. Set `TELEGRAM_BOT_TOKEN` as a secret environment variable on the host. Do not publish your `.env` file or share your bot token.

## Notes

- This is a chat bot, not a Telegram Mini App; the language picker appears as inline Telegram buttons.
- Language detection works best with a sentence rather than a very short phrase.
- The listed languages are the current set exposed in the bot's picker; provider support may vary by pair.


## GitHub + Railway deployment (recommended)

This project includes a `railway.json` start configuration.

1. Create a new empty repository on GitHub.
2. Upload all project files to the repository root. Include `bot.py`, `requirements.txt`, `railway.json`, and `Procfile`. Do **not** upload `.env` or your Telegram token.
3. Sign in to Railway and choose **New Project → Deploy from GitHub Repo**.
4. Connect GitHub if prompted, then select the LinguaBot repository.
5. In the Railway service, open **Variables** and add:
   - `TELEGRAM_BOT_TOKEN` = your token from `@BotFather`
   - `MYMEMORY_EMAIL` = optional; leave unset if you do not need it
6. Railway should install packages from `requirements.txt` and start `python bot.py` using `railway.json`.
7. Open **Deployments → View Logs**. A successful start should show `LinguaBot is starting…`.
8. Open your bot in Telegram and send `/start`.

Keep the Railway service running. This bot uses Telegram long polling, so it does not need a public domain or webhook.

### Important

- Never commit your Telegram token to GitHub. If a token is exposed, revoke it with `@BotFather` and create a new one.
- The Railway service must be a continuously running worker/service. Do not configure it as a one-time task or scheduled job.
- Railway usage and pricing depend on your plan and current resource usage. Check Railway's current pricing before deploying.
