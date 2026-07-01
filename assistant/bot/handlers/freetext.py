import asyncio
import anthropic
from telegram import Update
from telegram.ext import ContextTypes

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
from integrations import tavily
from integrations.state import get_memory_context
from integrations.telegram import escape_html

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

_FACTUAL_KEYWORDS = {
    "what", "who", "when", "where", "why", "how", "which",
    "latest", "news", "current", "today", "price", "rate",
    "update", "recent", "new", "best", "top", "is", "are",
}

_SYSTEM_TEMPLATE = """\
You are the user's personal Telegram assistant. When the user sends a message, decide:

1. If it clearly maps to one of the available commands below, respond with ONLY the exact
   command string (e.g. "#cal today"). Do not add any other text.
2. If the user wants to be reminded of something, create a task, or remember to do
   something, respond with ONLY this token (no other text):
   INTENT:REMIND::<clean task title>::<time phrase or NONE>
   Examples:
     "remind me to call Priya at 6pm"     → INTENT:REMIND::call Priya::at 6pm
     "add task: review the PRD tomorrow"  → INTENT:REMIND::review the PRD::tomorrow
     "remember to pay rent on Friday"     → INTENT:REMIND::pay rent::on Friday
     "set a reminder for standup at 9am"  → INTENT:REMIND::standup::at 9am
     "what should I focus on today"       → (answer normally — not a reminder)
3. Otherwise, answer directly and helpfully in 2-4 sentences.

Available commands:
{commands}
"""

_SEARCH_SUFFIX = """

Web search results (use these to ground your answer if relevant):
{results}
"""


def _is_factual_query(text: str) -> bool:
    """Return True if the message looks like a factual or news question worth searching."""
    lowered = text.lower()
    has_question = "?" in text
    has_keyword = any(word in lowered.split() for word in _FACTUAL_KEYWORDS)
    return has_question and has_keyword


class FreetextHandler:
    """Natural language catch-all — routes to a registered handler or answers via Claude."""

    def __init__(self, handlers: list) -> None:
        self._trigger_map = {h.trigger.lower(): h for h in handlers if h.trigger}
        self._system_prompt = _SYSTEM_TEMPLATE.format(
            commands="\n".join(
                f"  {h.trigger} — {h.description}" for h in handlers if h.trigger
            )
        )

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        try:
            user_text = message.text.strip()

            # Inject web search context for factual/news questions
            augmented_text = user_text
            web_sources: list[dict] = []
            if _is_factual_query(user_text):
                web_sources = await asyncio.to_thread(tavily.search, user_text, 3)
                if web_sources:
                    snippet = "\n".join(
                        f"- {r['title']}: {r['content']} ({r['url']})"
                        for r in web_sources
                    )
                    augmented_text = user_text + _SEARCH_SUFFIX.format(results=snippet)

            system = self._system_prompt
            try:
                mem = await asyncio.to_thread(get_memory_context)
                parts = []
                if mem.get("active_projects"):
                    parts.append("Active projects: " + ", ".join(mem["active_projects"][:3]))
                if mem.get("recent_topics"):
                    parts.append("Recent topics: " + ", ".join(mem["recent_topics"][:3]))
                if parts:
                    system = system + "\n\n" + "\n".join(parts)
            except Exception:
                pass

            response = await asyncio.to_thread(
                _client.messages.create,
                model=CLAUDE_MODEL,
                max_tokens=512,
                system=system,
                messages=[{"role": "user", "content": augmented_text}],
            )
            reply = response.content[0].text.strip()

            if reply.startswith("INTENT:REMIND::"):
                parts = reply.split("::", 2)
                title = parts[1].strip() if len(parts) > 1 else reply
                time_phrase = parts[2].strip() if len(parts) > 2 else ""
                orig_text = message.text
                message.text = "#remind " + title + (" " + time_phrase if time_phrase and time_phrase.upper() != "NONE" else "")
                try:
                    from bot.handlers.remind import RemindHandler
                    await RemindHandler().handle(update, context)
                finally:
                    message.text = orig_text
                return

            # Check if Claude returned a command
            for trigger, handler in self._trigger_map.items():
                if reply.lower().startswith(trigger):
                    orig_text = message.text
                    message.text = reply
                    try:
                        await handler.handle(update, context)
                    finally:
                        message.text = orig_text
                    return

            # Append source URLs if answer was grounded via Tavily
            if web_sources:
                sources_line = "  ".join(f'<a href="{r["url"]}">[{i+1}]</a>' for i, r in enumerate(web_sources))
                reply = f"{reply}\n\n<i>Sources: {sources_line}</i>"
                await message.reply_text(reply, parse_mode="HTML")
            else:
                await message.reply_text(reply)
        except Exception as e:
            await message.reply_text(
                f"Something went wrong: {escape_html(str(e))}", parse_mode="HTML"
            )
