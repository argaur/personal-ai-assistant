import asyncio
import html
from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations import notion
from pipelines.rss_fetcher import discover_feed_url, is_feed_url


_VALID_TYPES = {"rss", "reddit", "twitter"}


class RssHandler(BaseHandler):
    trigger = "#rss"
    description = "Manage RSS sources — `#rss add <url> <type> [#tags]` · `#rss list` (website URLs auto-discover feed)"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        text = message.text.strip()[len(self.trigger):].strip()

        if not text or text.lower().startswith("list"):
            await self._handle_list(message)
        elif text.lower().startswith("add"):
            await self._handle_add(message, text[len("add"):].strip())
        else:
            await message.reply_text(
                "Usage:\n"
                "<code>#rss add &lt;url&gt; &lt;type&gt; [#tag1 #tag2]</code>\n"
                "<code>#rss list</code>\n\n"
                "Types: <code>rss</code> · <code>reddit</code> · <code>twitter</code>\n"
                "Tip: for <code>rss</code> type you can share the website URL — feed is auto-discovered.",
                parse_mode="HTML",
            )

    async def _handle_add(self, message, args: str) -> None:
        tokens = args.split()
        if len(tokens) < 2:
            await message.reply_text(
                "Usage: <code>#rss add &lt;url&gt; &lt;type&gt; [#tag1 #tag2]</code>\n"
                "Example: <code>#rss add https://techcrunch.com rss #tech</code>\n"
                "Tip: for <code>rss</code> type you can share the website URL — feed is auto-discovered.",
                parse_mode="HTML",
            )
            return

        url = tokens[0]
        source_type = tokens[1].lower()
        tags = [t.lstrip("#") for t in tokens[2:] if t.startswith("#")]

        if source_type not in _VALID_TYPES:
            await message.reply_text(
                f"Invalid type <code>{html.escape(source_type)}</code>. Must be one of: rss, reddit, twitter.",
                parse_mode="HTML",
            )
            return

        feed_url = url
        discovered_note = ""

        if source_type == "rss":
            already_feed = await asyncio.to_thread(is_feed_url, url)
            if not already_feed:
                await message.reply_text("Searching for RSS feed...")
                feed_url = await asyncio.to_thread(discover_feed_url, url)
                if feed_url is None:
                    await message.reply_text(
                        f"Could not find an RSS feed at <code>{html.escape(url)}</code>.\n"
                        "Please provide the direct feed URL instead.",
                        parse_mode="HTML",
                    )
                    return
                discovered_note = f"\nFeed: <code>{html.escape(feed_url)}</code>"
            else:
                await message.reply_text("Adding source...")
        else:
            await message.reply_text("Adding source...")

        name = feed_url.rstrip("/").split("/")[-1] or feed_url

        try:
            await asyncio.to_thread(notion.add_rss_source, name, feed_url, source_type, tags)
        except Exception as e:
            await message.reply_text(f"Failed to add source: {html.escape(str(e))}", parse_mode="HTML")
            return

        tag_str = " ".join(f"#{t}" for t in tags)
        await message.reply_text(
            f"Source added ✓\n"
            f"<b>{html.escape(name)}</b> [{source_type}]"
            + discovered_note
            + (f"\nTags: {html.escape(tag_str)}" if tag_str else ""),
            parse_mode="HTML",
        )

    async def _handle_list(self, message) -> None:
        sources = await asyncio.to_thread(notion.get_rss_sources, False)

        if not sources:
            await message.reply_text(
                "No RSS sources configured. Add one with <code>#rss add</code>.",
                parse_mode="HTML",
            )
            return

        lines = [f"<b>RSS Sources ({len(sources)}):</b>\n"]
        for s in sources:
            tags_str = " ".join(f"#{html.escape(t)}" for t in s["tags"])
            lines.append(
                f"• <b>{html.escape(s['name'])}</b> [{html.escape(s['type'])}]\n"
                f"  {html.escape(s['url'])}"
                + (f"\n  {tags_str}" if tags_str else "")
            )

        await message.reply_text("\n\n".join(lines), parse_mode="HTML")
