from telegram.ext import Application, CallbackQueryHandler, MessageHandler, filters

from bot.handlers.apply import apply_callback
from bot.handlers.more import more_callback
from bot.handlers.post import post_type_callback
from bot.handlers.search import search_callback
from bot.router import route
from config import TELEGRAM_BOT_TOKEN


def start() -> None:
    """Start the Telegram bot listener using long polling."""
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Text messages (commands and keyword triggers)
    app.add_handler(MessageHandler(filters.TEXT, route))
    # Document uploads — e.g. .txt file with caption #jd
    app.add_handler(MessageHandler(filters.Document.ALL, route))
    # Inline keyboard callbacks — #apply doc type selection
    app.add_handler(CallbackQueryHandler(apply_callback, pattern=r"^apply:"))
    # Inline keyboard callbacks — #post type selection
    app.add_handler(CallbackQueryHandler(post_type_callback, pattern=r"^post_type:"))
    # Inline keyboard callbacks — #search result selection
    app.add_handler(CallbackQueryHandler(search_callback, pattern=r"^srch:"))
    # Inline keyboard callbacks — 'More ›' pagination for #food, #links, #task list
    app.add_handler(CallbackQueryHandler(more_callback, pattern=r"^more:"))

    print("Bot listener started. Press Ctrl+C to stop.")
    app.run_polling()
