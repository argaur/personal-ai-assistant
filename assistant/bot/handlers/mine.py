import asyncio
import subprocess
import sys
from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations.gws import GWS_AUTH_EXPIRED
from pipelines import newsletter_to_obsidian

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class MineHandler(BaseHandler):
    trigger = "#mine"
    description = "Mine newsletters from the last 7 days → Obsidian → Notion ideas"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        await message.reply_text("Mining newsletters from the last 7 days...")

        try:
            count = await asyncio.to_thread(newsletter_to_obsidian.run, 7)
        except RuntimeError as e:
            if GWS_AUTH_EXPIRED in str(e):
                await message.reply_text(
                    "GWS token expired. Send #reauth for SSH re-auth instructions."
                )
                return
            await message.reply_text(f"Newsletter pipeline failed: {e}")
            return
        except Exception as e:
            await message.reply_text(f"Newsletter pipeline failed: {e}")
            return

        if count == 0:
            await message.reply_text(
                "No new newsletters found (all already in Obsidian or below relevance threshold)."
            )
            return

        await message.reply_text(
            f"Wrote {count} newsletter(s) to Obsidian. Running idea miner..."
        )

        # Run obsidian_idea_miner.py to push new Obsidian insights → Notion Post Ideas DB
        try:
            miner_path = _PROJECT_ROOT / "obsidian_idea_miner.py"
            result = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, str(miner_path)],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode == 0:
                output = result.stdout.strip()
                await message.reply_text(
                    f"Idea miner done.\n{output}" if output else "Idea miner done. Check Notion Post Ideas DB."
                )
            else:
                await message.reply_text(
                    f"Idea miner finished with errors:\n{result.stderr[:500]}"
                )
        except subprocess.TimeoutExpired:
            await message.reply_text("Idea miner timed out. Check Notion manually.")
        except Exception as e:
            await message.reply_text(f"Idea miner failed: {e}")
