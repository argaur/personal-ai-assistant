import asyncio
import html
import logging

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations import github
from config import GITHUB_TOKEN, GITHUB_USERNAME

logger = logging.getLogger(__name__)


class GithubHandler(BaseHandler):
    trigger = "#gh"
    description = "GitHub status — open PRs and recent commits"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message

        if not GITHUB_TOKEN:
            await message.reply_text(
                "GitHub token not configured.\n"
                "Add <code>GITHUB_TOKEN</code> and <code>GITHUB_USERNAME</code> to .env.",
                parse_mode="HTML",
            )
            return

        try:
            prs, commits = await asyncio.gather(
                asyncio.to_thread(github.get_open_prs),
                asyncio.to_thread(github.get_recent_commits),
            )
        except Exception as e:
            logger.exception("GitHub fetch failed")
            await message.reply_text(f"GitHub fetch failed: {e}")
            return

        lines = [f"<b>GitHub — {html.escape(GITHUB_USERNAME)}</b>"]

        lines.append("\n<b>OPEN PRs</b>")
        if prs:
            for pr in prs:
                repo = html.escape(pr.get("repo", ""))
                title = html.escape(pr.get("title", ""))
                url = pr.get("url", "")
                created = pr.get("created_at", "")
                lines.append(f'• <a href="{url}">{title}</a> <i>({repo}, {created})</i>')
        else:
            lines.append("No open PRs.")

        lines.append("\n<b>RECENT COMMITS (24h)</b>")
        if commits:
            for c in commits:
                repo = html.escape(c.get("repo", ""))
                msg = html.escape(c.get("message", ""))
                url = c.get("url", "")
                lines.append(f'• <a href="{url}">{msg}</a> <i>({repo})</i>')
        else:
            lines.append("No commits today.")

        await message.reply_text("\n".join(lines), parse_mode="HTML")
