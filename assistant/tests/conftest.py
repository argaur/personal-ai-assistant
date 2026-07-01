"""
Set required env vars before any test module is imported (collection time).
Tests mock all actual API calls, so dummy values are fine.
"""
import os

_REQUIRED = {
    "NOTION_API_KEY": "test",
    "NOTION_DB_ID": "test",
    "NOTION_POSTS_DB_ID": "test",
    "NOTION_LINKS_DB_ID": "test",
    "NOTION_CAPTURES_DB_ID": "test",
    "NOTION_RSS_SOURCES_DB_ID": "test",
    "NOTION_RSS_SUGGESTIONS_DB_ID": "test",
    "NOTION_TASKS_DB_ID": "test",
    "ANTHROPIC_API_KEY": "test",
    "TELEGRAM_BOT_TOKEN": "test",
    "TELEGRAM_CHAT_ID": "test",
}

for _k, _v in _REQUIRED.items():
    os.environ.setdefault(_k, _v)
