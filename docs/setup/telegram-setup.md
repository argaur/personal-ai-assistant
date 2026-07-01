# Telegram — Setup

The bot uses [`python-telegram-bot`](https://python-telegram-bot.org/) and long-polls for
messages. You need two values: a **bot token** and your own **chat id** (the bot only responds
to you).

## 1. Create the bot

1. Open [@BotFather](https://t.me/BotFather) in Telegram.
2. Send `/newbot`, pick a name and a username.
3. BotFather returns a token like `123456:ABC-DEF...`. Put it in `.env` as `TELEGRAM_BOT_TOKEN`.

## 2. Get your chat id

Message your new bot once (say "hi"), then either:

- Visit `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` in a browser and read
  `message.chat.id` from the JSON, **or**
- Message [@userinfobot](https://t.me/userinfobot), which replies with your id.

Put it in `.env` as `TELEGRAM_CHAT_ID`. The bot checks this so it only answers you.

## 3. Run

```bash
cd assistant
pip install -r requirements.txt
python main.py
```

Send `/help` to the bot to see the full command catalog (it's generated from the handler
registry, so it always matches the code).

## Running as a daemon

In production the bot runs under systemd on a VM. A minimal unit:

```ini
[Unit]
Description=Personal AI Assistant (Telegram)
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/personal-ai-assistant/assistant
ExecStart=/usr/bin/python3 main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```
