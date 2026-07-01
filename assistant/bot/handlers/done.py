from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations import notion


class DoneHandler(BaseHandler):
    trigger = "#done"
    description = "Mark the latest draft post as published on LinkedIn — e.g. `#done`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        await message.reply_text("Looking for your latest draft post...")

        draft = notion.get_latest_draft_post()
        if draft is None:
            await message.reply_text(
                "No draft posts found in the Posts DB.\n"
                "Generate one first with `#post`.",
                parse_mode="Markdown",
            )
            return

        # Mark post as Published
        try:
            notion.mark_post_published(draft["page_id"])
        except Exception as e:
            await message.reply_text(f"Failed to update Posts DB: {e}")
            return

        # Mark the linked Idea as Done
        idea_marked = True
        if draft["idea_id"]:
            try:
                notion.mark_done(draft["idea_id"])
            except Exception as e:
                idea_marked = False
                await message.reply_text(
                    f"Post marked as Published, but failed to update Idea status: {e}"
                )

        status_line = "Idea marked as Done in Notion." if idea_marked else "Could not update Idea status."
        await message.reply_text(
            f"✅ *{draft['name']}* marked as Published!\n{status_line}",
            parse_mode="Markdown",
        )
