import asyncio
import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from pipelines import post_writer
from integrations import notion, image_gen
from integrations.telegram import send_long, escape_html

logger = logging.getLogger(__name__)

_POST_TYPES = ["Humor", "Building", "Engagement", "Learning", "Career Signal"]
_CALLBACK_PREFIX = "post_type:"


def _type_keyboard() -> InlineKeyboardMarkup:
    type_buttons = [InlineKeyboardButton(t, callback_data=f"{_CALLBACK_PREFIX}{t}") for t in _POST_TYPES]
    return InlineKeyboardMarkup([
        type_buttons[:2],
        type_buttons[2:4],
        [type_buttons[4]],
        [InlineKeyboardButton("Auto — let strategy decide", callback_data=f"{_CALLBACK_PREFIX}auto")],
    ])


async def _generate_and_reply(bot, chat_id, reply_to_message, idea: dict) -> None:
    """Generate post from idea and send result messages."""
    try:
        post = await asyncio.to_thread(post_writer.generate, idea)
    except Exception as e:
        await reply_to_message.reply_text(f"Post generation failed: {e}")
        return

    try:
        await asyncio.to_thread(notion.mark_scheduled, idea["page_id"])
    except Exception as e:
        await reply_to_message.reply_text(f"Post generated but failed to update Notion status: {e}")

    try:
        await asyncio.to_thread(notion.save_post, idea, post)
    except Exception as e:
        await reply_to_message.reply_text(f"Post generated but failed to save to Posts DB: {e}")

    if post_writer.needs_image(idea):
        image_url = await asyncio.to_thread(image_gen.generate_image, post)
        if image_url:
            try:
                await bot.send_photo(
                    chat_id=chat_id,
                    photo=image_url,
                    caption=escape_html(idea["Context_Entity"]),
                    parse_mode="HTML",
                )
            except Exception:
                logger.exception("Image send failed (non-fatal)")

    reply = f"<b>{escape_html(idea['Context_Entity'])}</b>\n\n{escape_html(post)}"
    await send_long(bot, chat_id, reply, parse_mode="HTML")

    ref_url = idea.get("Reference_URL")
    if ref_url:
        await reply_to_message.reply_text(f"Reference: {ref_url}")

    try:
        suggestions = await asyncio.to_thread(
            post_writer.suggest_image, post, idea.get("Content_Type", "")
        )
        await reply_to_message.reply_text(f"Image ideas:\n\n{suggestions}")
    except Exception:
        logger.exception("Image suggestion failed (non-fatal)")
        if not post_writer.needs_image(idea):
            await reply_to_message.reply_text(
                "Pair this with a real screenshot or photo when posting to LinkedIn."
            )


class PostHandler(BaseHandler):
    trigger = "#post"
    description = "Generate a LinkedIn post — choose type or use `#post <keyword>` to search by title"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        keyword = message.text.strip()[len("#post"):].strip()

        if keyword:
            await message.reply_text(f"Searching for idea matching '{keyword}'...")
            idea = await asyncio.to_thread(notion.get_idea_by_keyword, keyword)
            if idea is None:
                await message.reply_text(
                    f"No idea found matching '{keyword}'. Try a different keyword or use `#post` for a random one."
                )
                return
            await message.reply_text("Generating post...")
            await _generate_and_reply(context.bot, message.chat_id, message, idea)
        else:
            prompt = "Which type of post?"
            try:
                from datetime import datetime, timezone
                from integrations.state import get_memory_context
                mem = get_memory_context()
                last_app = mem.get("last_application")
                if last_app:
                    app_dt = datetime.fromisoformat(last_app["at"])
                    if app_dt.tzinfo is None:
                        app_dt = app_dt.replace(tzinfo=timezone.utc)
                    days_ago = (datetime.now(timezone.utc) - app_dt).days
                    if days_ago < 3:
                        prompt += f"\n<i>Applied to {last_app['company']} {days_ago}d ago — Career Signal?</i>"
            except Exception:
                pass
            await message.reply_text(prompt, reply_markup=_type_keyboard(), parse_mode="HTML")


async def post_type_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle inline keyboard tap for #post type selection."""
    query = update.callback_query
    await query.answer()

    if not query.data.startswith(_CALLBACK_PREFIX):
        return

    chosen = query.data[len(_CALLBACK_PREFIX):]
    force_type = None if chosen == "auto" else chosen

    type_label = force_type or "Auto"
    await query.edit_message_text(f"Fetching {type_label} idea and generating post...")

    try:
        idea = await asyncio.to_thread(notion.get_random_blank_idea, force_type)
    except Exception as e:
        await query.message.reply_text(f"Failed to fetch idea from Notion: {e}")
        return

    if idea is None:
        label = f"blank {force_type}" if force_type else "blank"
        await query.message.reply_text(
            f"No {label} ideas in Notion. Add some with #idea or pick Auto."
        )
        return

    await _generate_and_reply(context.bot, query.message.chat_id, query.message, idea)
