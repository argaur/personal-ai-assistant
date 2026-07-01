import asyncio
import html
from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from pipelines import link_summarizer
from integrations import notion, youtube


class LinkHandler(BaseHandler):
    trigger = "http"
    description = "Log a link to Saved Links DB — e.g. `https://...` or `https://... #PM-Cohort #tag2`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        parts = message.text.strip().split()

        url = parts[0]
        custom_tags = [p.lstrip("#") for p in parts[1:] if p.startswith("#")]

        await message.reply_text("Fetching and analysing link...")

        # YouTube-specific path: enrich with API metadata, then skip generic Claude analysis
        if youtube.is_youtube_url(url):
            video_id = youtube.extract_video_id(url)
            meta = await asyncio.to_thread(youtube.get_video_metadata, video_id) if video_id else None
            if meta:
                data = {
                    "title": meta["title"],
                    "category": "Video",
                    "source": meta["channel"],
                    "summary": meta["description"] or f"YouTube video by {meta['channel']}.",
                    "key_takeaways": f"• {meta['title']}\n• Channel: {meta['channel']}\n• Duration: {meta['duration']}",
                    "tags": ["AI"] if "ai" in meta["title"].lower() else [],
                    "url": url,
                }
                if custom_tags:
                    for tag in custom_tags:
                        if tag.lower() not in [t.lower() for t in data["tags"]]:
                            data["tags"].append(tag)
            else:
                # No API key or fetch failed — fall through to generic analysis
                data = None
        else:
            data = None

        if data is None:
            try:
                data = await link_summarizer.analyze(url, custom_tags=custom_tags)
            except Exception as e:
                await message.reply_text(f"Failed to analyse link: {e}")
                return

        try:
            await asyncio.to_thread(notion.save_link, data)
        except Exception as e:
            await message.reply_text(f"Analysis done but failed to save to Notion: {e}")
            return

        tags_display = " ".join(f"#{html.escape(t)}" for t in data.get("tags", []))
        reply = (
            f"<b>{html.escape(data['title'])}</b>\n"
            f"<i>{html.escape(data['category'])} · {html.escape(data['source'])}</i>\n\n"
            f"<b>Summary:</b>\n{html.escape(data['summary'])}\n\n"
            f"<b>Key Takeaways:</b>\n{html.escape(data['key_takeaways'])}\n\n"
            f"<b>Tags:</b> {tags_display}"
        )
        await message.reply_text(reply, parse_mode="HTML")
