from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations import obsidian
from integrations.state import load_state, update_state


class CareerHandler(BaseHandler):
    trigger = "#career"
    description = "Career log entry → Obsidian — e.g. `#career Shipped search ranking v2, 15% CTR lift`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        text = message.text.strip()[len(self.trigger):].strip()

        if not text:
            await message.reply_text(
                "Provide text after #career.\n"
                "To initialise: <code>#career setup [Company] [Role] [StartDate]</code>",
                parse_mode="HTML",
            )
            return

        if text.lower().startswith("setup"):
            await self._handle_setup(message, text[len("setup"):].strip())
        else:
            await self._handle_log(message, text)

    async def _handle_setup(self, message, args: str) -> None:
        parts = args.split()
        if len(parts) < 3:
            await message.reply_text(
                "Usage: <code>#career setup [Company] [Role] [StartDate]</code>\n"
                "Example: <code>#career setup Flipkart \"Senior PM\" 2024-01</code>",
                parse_mode="HTML",
            )
            return

        # Last token is the date; everything before is company + role
        start_date = parts[-1]
        # Extract start year for the folder name
        start_year = start_date.split("-")[0]

        # Remaining tokens: first is company, rest is role
        company = parts[0]
        role = " ".join(parts[1:-1])
        folder_key = f"{company} — {role} — {start_year}"

        try:
            obsidian.career_setup(folder_key, company, role, start_date)
        except Exception as e:
            await message.reply_text(f"Setup failed: {e}")
            return

        update_state(active_career_path=f"Career/{folder_key}")

        await message.reply_text(
            f"Career log initialised.\nActive: <code>Career/{folder_key}</code>",
            parse_mode="HTML",
        )

    async def _handle_log(self, message, text: str) -> None:
        folder_key = load_state().get("active_career_path")

        if not folder_key:
            await message.reply_text(
                "No active career log. Run <code>#career setup [Company] [Role] [StartDate]</code> first.",
                parse_mode="HTML",
            )
            return

        # folder_key is stored as "Career/..." — strip the prefix for obsidian functions
        relative_key = folder_key.removeprefix("Career/")

        try:
            obsidian.career_log(relative_key, text)
        except Exception as e:
            await message.reply_text(f"Log failed: {e}")
            return

        await message.reply_text(f"Logged to <code>{folder_key}/log.md</code>", parse_mode="HTML")
