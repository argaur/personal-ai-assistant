import asyncio
from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from bot.handlers.more import _PAGE, format_food_places, more_button
from integrations import notion

_CITY_KEYWORDS = {"jaipur", "delhi", "mumbai", "bangalore", "bengaluru", "other"}
_TYPE_KEYWORDS = {
    "street food": "Street Food",
    "streetfood": "Street Food",
    "restaurant": "Restaurant",
    "restaurants": "Restaurant",
    "cafe": "Cafe",
    "cafes": "Cafe",
    "dhaba": "Dhaba",
    "dhabas": "Dhaba",
    "bakery": "Bakery",
    "bar": "Bar",
    "bars": "Bar",
}


class FoodHandler(BaseHandler):
    trigger = "#food"
    description = "Food & restaurant picks — `#food`, `#food jaipur`, `#food jaipur street food`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        raw = message.text.strip()[len(self.trigger):].strip().lower()

        city = None
        type_ = None

        # Multi-word type keywords checked longest-first to avoid partial matches
        for keyword, mapped in sorted(_TYPE_KEYWORDS.items(), key=lambda x: -len(x[0])):
            if keyword in raw:
                type_ = mapped
                raw = raw.replace(keyword, "").strip()
                break

        for word in raw.split():
            clean = word.strip(",.")
            if clean in _CITY_KEYWORDS:
                city = "Bangalore" if clean == "bengaluru" else clean.title()
                break

        places = await asyncio.to_thread(notion.get_food_places, city, type_, limit=_PAGE + 1)
        has_more = len(places) > _PAGE
        places = places[:_PAGE]

        if not places:
            qualifier = ""
            if city:
                qualifier += f" in {city}"
            if type_:
                qualifier += f" ({type_})"
            await message.reply_text(
                f"No food places found{qualifier}.\n"
                "Add some via Notion or run <code>python main.py --mode food-scan</code>.",
                parse_mode="HTML",
            )
            return

        markup = more_button("food", city or "-", type_ or "-") if has_more else None
        await message.reply_text(
            format_food_places(places), parse_mode="HTML", reply_markup=markup
        )
