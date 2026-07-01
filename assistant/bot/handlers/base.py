from abc import ABC, abstractmethod
from telegram import Update
from telegram.ext import ContextTypes


class BaseHandler(ABC):
    """
    Base class for all Telegram bot handlers.

    To add a new personal assistant flow:
    1. Create a new file in bot/handlers/ (e.g. remind.py)
    2. Subclass BaseHandler and implement `trigger` and `handle()`
    3. Register the instance in bot/router.py

    trigger: str
        The keyword or command that activates this handler.
        Keyword triggers (e.g. "#idea") match the start of a message.
        Command triggers (e.g. "/help") match Telegram slash commands.

    description: str
        Shown in /help output.
    """

    trigger: str = ""
    description: str = ""

    @abstractmethod
    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Process the incoming Telegram message."""
        ...
