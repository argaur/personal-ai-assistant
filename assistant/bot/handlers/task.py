import asyncio
import html
import logging

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from bot.handlers.more import _PAGE, format_tasks, more_button
from integrations import gws, notion, obsidian

logger = logging.getLogger(__name__)

_VALID_PROJECTS = {"telegram-bot", "work", "personal", "other"}


class TaskHandler(BaseHandler):
    trigger = "#task"
    description = (
        "`#task <project> <description>` add a task · "
        "`#task done <partial>` mark done · "
        "`#task list [project]` show open tasks"
    )

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        text = message.text.strip()[len(self.trigger):].strip()

        if not text or text.lower().startswith("list"):
            arg = text[len("list"):].strip() if text.lower().startswith("list") else ""
            await self._handle_list(message, arg or None)
        elif text.lower().startswith("done"):
            await self._handle_done(message, text[len("done"):].strip())
        else:
            await self._handle_add(message, text)

    async def _handle_add(self, message, args: str) -> None:
        tokens = args.split(None, 1)
        if len(tokens) < 2:
            await message.reply_text(
                "Usage: <code>#task &lt;project&gt; &lt;description&gt;</code>\n"
                f"Projects: {', '.join(sorted(_VALID_PROJECTS))}\n\n"
                "Example: <code>#task work Prepare Q3 review deck</code>",
                parse_mode="HTML",
            )
            return

        project = tokens[0].lower()
        task_text = tokens[1]

        if project not in _VALID_PROJECTS:
            await message.reply_text(
                f"Unknown project <code>{html.escape(project)}</code>.\n"
                f"Valid projects: {', '.join(sorted(_VALID_PROJECTS))}",
                parse_mode="HTML",
            )
            return

        try:
            await asyncio.to_thread(notion.add_task, task_text, project)
        except Exception as e:
            await message.reply_text(f"Failed to save task: {html.escape(str(e))}", parse_mode="HTML")
            return

        try:
            await asyncio.to_thread(obsidian.task_add, project, task_text)
        except Exception:
            logger.exception("Obsidian task_add failed (non-fatal)")

        try:
            await asyncio.to_thread(
                gws.google_tasks_create,
                task_text,
                None,
                f"Project: {project}",
            )
        except RuntimeError as e:
            if gws.GWS_AUTH_EXPIRED in str(e):
                await message.reply_text(
                    "Google auth expired — use <code>#reauth</code> to fix.", parse_mode="HTML"
                )
                return
            logger.exception("Google Tasks create failed (non-fatal)")
        except Exception:
            logger.exception("Google Tasks create failed (non-fatal)")

        await message.reply_text(
            f"Task added ✓\n"
            f"<b>{html.escape(task_text)}</b>\n"
            f"Project: <code>{html.escape(project)}</code>",
            parse_mode="HTML",
        )

    async def _handle_done(self, message, match: str) -> None:
        if not match:
            await message.reply_text(
                "Usage: <code>#task done &lt;partial task name&gt;</code>",
                parse_mode="HTML",
            )
            return

        task = await asyncio.to_thread(notion.complete_task_by_match, match)
        if task is None:
            await message.reply_text(
                f"No open task matching <code>{html.escape(match)}</code> found.",
                parse_mode="HTML",
            )
            return

        try:
            await asyncio.to_thread(obsidian.task_complete, task["project"], task["task"])
        except Exception:
            logger.exception("Obsidian task_complete failed (non-fatal)")

        await message.reply_text(
            f"Marked done ✓\n<b>{html.escape(task['task'])}</b>",
            parse_mode="HTML",
        )

    async def _handle_list(self, message, project: str | None) -> None:
        tasks = await asyncio.to_thread(notion.get_open_tasks, project, 0, _PAGE + 1)
        has_more = len(tasks) > _PAGE
        tasks = tasks[:_PAGE]

        if not tasks:
            scope = f" for <code>{html.escape(project)}</code>" if project else ""
            await message.reply_text(
                f"No open tasks{scope}. Add one with <code>#task &lt;project&gt; &lt;description&gt;</code>.",
                parse_mode="HTML",
            )
            return

        header = f"<b>Open Tasks (1–{len(tasks)}):</b>\n\n"
        markup = more_button("tasks", str(_PAGE), project or "-") if has_more else None
        await message.reply_text(
            header + format_tasks(tasks), parse_mode="HTML", reply_markup=markup
        )
