# -*- coding: utf-8 -*-
import asyncio

from telegram import Update
from telegram.ext import ContextTypes

from integrations.state import track_command

from bot.handlers.base import BaseHandler
from bot.handlers.idea import IdeaHandler
from bot.handlers.jd import JdHandler
from bot.handlers.post import PostHandler
from bot.handlers.done import DoneHandler
from bot.handlers.link import LinkHandler
from bot.handlers.scan import ScanHandler
from bot.handlers.cal import CalHandler
from bot.handlers.capture import CaptureHandler
from bot.handlers.note import NoteHandler
from bot.handlers.journal import JournalHandler
from bot.handlers.think import ThinkHandler
from bot.handlers.status import StatusHandler
from bot.handlers.career import CareerHandler
from bot.handlers.links import LinksHandler
from bot.handlers.rss import RssHandler
from bot.handlers.task import TaskHandler
from bot.handlers.remind import RemindHandler
from bot.handlers.drive import DriveHandler
from bot.handlers.github import GithubHandler
from bot.handlers.freetext import FreetextHandler
from bot.handlers.reauth import ReauthHandler
from bot.handlers.apply import ApplyHandler
from bot.handlers.mine import MineHandler
from bot.handlers.skip import SkipHandler
from bot.handlers.hunt import HuntHandler
from bot.handlers.followup import FollowupHandler
from bot.handlers.food import FoodHandler
from bot.handlers.search import SearchHandler

# ─────────────────────────────────────────────────────────────────────────────
# Register all handlers here.
# To add a new flow: import the handler class, add an instance to this list.
# ─────────────────────────────────────────────────────────────────────────────
HANDLERS: list[BaseHandler] = [
    IdeaHandler(),
    JdHandler(),
    PostHandler(),
    DoneHandler(),
    LinkHandler(),
    ScanHandler(),
    CalHandler(),
    CaptureHandler(),
    NoteHandler(),
    JournalHandler(),
    ThinkHandler(),
    StatusHandler(),
    CareerHandler(),
    LinksHandler(),
    RssHandler(),
    TaskHandler(),
    RemindHandler(),
    DriveHandler(),
    GithubHandler(),
    ReauthHandler(),
    ApplyHandler(),
    MineHandler(),
    SkipHandler(),
    HuntHandler(),
    FollowupHandler(),
    SearchHandler(),
    FoodHandler(),
]

# Catch-all — instantiated after HANDLERS so it has the full command list
_freetext = FreetextHandler(HANDLERS)


def _build_help_text() -> str:
    return (
        "<b>Personal AI Assistant</b>\n"
        "\n"
        "✍️ <b>CONTENT</b>\n"
        "<code>#idea</code> &lt;text&gt; [url] — save post idea → Notion\n"
        "<code>#post</code> [keyword] — generate LinkedIn post (type picker)\n"
        "<code>#done</code> — mark latest draft published\n"
        "<code>#skip</code> — discard scheduled idea, unlock queue\n"
        "<code>#mine</code> — newsletters + Obsidian → Notion ideas\n"
        "\n"
        "📥 <b>CAPTURE</b>\n"
        "<code>#capture</code> &lt;text&gt; [#tags] — life log → Obsidian + Notion\n"
        "<code>#note</code> &lt;text&gt; — today's daily note (Obsidian)\n"
        "<code>#journal</code> &lt;text&gt; — dated journal entry (Obsidian)\n"
        "<code>#career</code> &lt;entry&gt; — career log → Obsidian\n"
        "<code>#think</code> &lt;question&gt; — structured decision + memory injection\n"
        "\n"
        "💼 <b>JOB HUNT</b>\n"
        "<code>#hunt</code> — weekly strategy + priorities\n"
        "<code>#apply</code> &lt;JD&gt; — fit score → doc generator (email/CV/salary)\n"
        "<code>#jd</code> &lt;JD or file&gt; — full interview prep + GO/NO-GO\n"
        "<code>#followup</code> — applications pending follow-up &gt;3 days\n"
        "\n"
        "🔍 <b>RESEARCH</b>\n"
        "<code>#scan</code> — Gmail newsletters → scored digest\n"
        "<code>https://…</code> [#tags] — summarize + save link (YouTube enriched)\n"
        "<code>#links</code> [N] [#tag] — browse saved links, tap More › to paginate\n"
        "<code>#rss add</code> &lt;url&gt; rss|reddit [#tags] · <code>#rss list</code>\n"
        "\n"
        "📅 <b>PRODUCTIVITY</b>\n"
        "<code>#task</code> &lt;project&gt; &lt;desc&gt; — triple-write: Notion + Obsidian + Google Tasks\n"
        "<code>#task done</code> &lt;partial&gt; · <code>#task list</code> [project]\n"
        "<code>#remind</code> &lt;task&gt; [at/on &lt;time&gt;] — natural language → Google Tasks\n"
        "<code>#cal</code> [week] — Calendar + Contacts enrichment\n"
        "<code>#drive</code> &lt;query&gt; · <code>#drive recent</code>\n"
        "\n"
        "🔎 <b>SEARCH &amp; FOOD</b>\n"
        "<code>#search</code> &lt;query&gt; — cross-DB intent detection + drill-down\n"
        "<code>#food</code> [city] [type] — random picks from 153+ Jaipur places\n"
        "\n"
        "⚙️ <b>SYSTEM</b>\n"
        "<code>#status</code> · <code>#gh</code> · <code>#reauth</code>\n"
        "\n"
        "💬 <b>FREETEXT</b> — Claude Haiku + Tavily, just type\n"
        "\n"
        "📖 Full reference: see the project README and docs/"
    )


async def route(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Route incoming messages to the correct handler based on trigger keyword."""
    if not update.message:
        return

    # For document uploads, match against the caption; for text messages, match text.
    if update.message.document:
        text = (update.message.caption or "").strip()
        if not text:
            return  # document with no caption — ignore
    elif update.message.text:
        text = update.message.text.strip()
    else:
        return

    # Built-in /help command
    if text.lower() in ("/help", "/start", "#help"):
        help_text = _build_help_text()
        chunk_size = 4000
        chunk = ""
        for line in help_text.split("\n"):
            candidate = chunk + ("\n" if chunk else "") + line
            if len(candidate) > chunk_size:
                await update.message.reply_text(chunk, parse_mode="HTML")
                chunk = line
            else:
                chunk = candidate
        if chunk:
            await update.message.reply_text(chunk, parse_mode="HTML")
        return

    # Match against registered handler triggers
    for handler in HANDLERS:
        if text.lower().startswith(handler.trigger.lower()):
            await handler.handle(update, context)
            try:
                await asyncio.to_thread(track_command, handler.trigger)
            except Exception:
                pass
            return

    # Fallback: natural language catch-all via Claude
    await _freetext.handle(update, context)
    try:
        await asyncio.to_thread(track_command, "_freetext")
    except Exception:
        pass
