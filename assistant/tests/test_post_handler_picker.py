import asyncio
from unittest.mock import AsyncMock, patch, MagicMock


def _make_update(text):
    update = MagicMock()
    update.message.text = text
    update.message.reply_text = AsyncMock()
    update.message.chat_id = 123
    return update


def test_post_handler_sends_keyboard_when_no_keyword():
    from bot.handlers.post import PostHandler
    handler = PostHandler()
    update = _make_update("#post")
    context = MagicMock()
    asyncio.get_event_loop().run_until_complete(handler.handle(update, context))
    call_kwargs = update.message.reply_text.call_args
    assert call_kwargs is not None
    assert "reply_markup" in call_kwargs.kwargs
    assert call_kwargs.kwargs["reply_markup"] is not None
