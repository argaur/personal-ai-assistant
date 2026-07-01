from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler

_INSTRUCTIONS = (
    "GWS re-auth steps:\n\n"
    "1. Run in terminal:\n"
    "<code>ssh -L 8080:localhost:8080 -i ~/path/to/ssh-key.key USER@YOUR_VM_HOST</code>\n\n"
    "2. On the VM:\n"
    "<code>cd ~/gws-cli &amp;&amp; rm token.json &amp;&amp; python3 cli.py cal today</code>\n\n"
    "3. Open the printed localhost:8080 URL in your local browser and authorize."
)


class ReauthHandler(BaseHandler):
    trigger = "#reauth"
    description = "GWS re-auth instructions — SSH + browser, takes ~2 min"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await update.message.reply_text(_INSTRUCTIONS, parse_mode="HTML")
