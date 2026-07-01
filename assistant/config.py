import os
import sys
from dotenv import load_dotenv

load_dotenv(override=True)

NOTION_API_KEY = os.environ["NOTION_API_KEY"]
NOTION_DB_ID = os.environ["NOTION_DB_ID"]
NOTION_POSTS_DB_ID = os.environ["NOTION_POSTS_DB_ID"]
NOTION_LINKS_DB_ID = os.environ["NOTION_LINKS_DB_ID"]
NOTION_CAPTURES_DB_ID = os.environ["NOTION_CAPTURES_DB_ID"]
NOTION_RSS_SOURCES_DB_ID = os.environ["NOTION_RSS_SOURCES_DB_ID"]
NOTION_RSS_SUGGESTIONS_DB_ID = os.environ["NOTION_RSS_SUGGESTIONS_DB_ID"]
NOTION_TASKS_DB_ID = os.environ["NOTION_TASKS_DB_ID"]
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

CLAUDE_MODEL = "claude-haiku-4-5-20251001"
CLAUDE_SONNET_MODEL = "claude-sonnet-4-6"

# Optional integrations — gracefully skipped if not set
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY", "")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_USERNAME = os.environ.get("GITHUB_USERNAME", "")
TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY", "")
NOTION_APPLICATIONS_DB_ID = os.environ.get("NOTION_APPLICATIONS_DB_ID", "")
NOTION_FOOD_DB_ID = os.environ.get("NOTION_FOOD_DB_ID", "")
NOTION_JOB_COMPANIES_DB_ID = os.environ.get("NOTION_JOB_COMPANIES_DB_ID", "")

# VM paths — these defaults match the Oracle VM layout
GWS_CLI_PATH = os.environ.get("GWS_CLI_PATH", "/home/ubuntu/gws-cli")
GWS_PYTHON = os.environ.get("GWS_PYTHON", "/usr/bin/python3")
OBSIDIAN_RCLONE_REMOTE = os.environ.get("OBSIDIAN_RCLONE_REMOTE", "gdrive:Obsidian Vault")
OBSIDIAN_VAULT_PATH = os.environ.get("OBSIDIAN_VAULT_PATH", "")

_PLACEHOLDERS = {"PASTE_YOUR_TOKEN_HERE", "YOUR_KEY_HERE", "your-key-here", ""}


def validate() -> None:
    required = {
        "NOTION_API_KEY": NOTION_API_KEY,
        "NOTION_DB_ID": NOTION_DB_ID,
        "NOTION_POSTS_DB_ID": NOTION_POSTS_DB_ID,
        "NOTION_LINKS_DB_ID": NOTION_LINKS_DB_ID,
        "NOTION_CAPTURES_DB_ID": NOTION_CAPTURES_DB_ID,
        "NOTION_RSS_SOURCES_DB_ID": NOTION_RSS_SOURCES_DB_ID,
        "NOTION_RSS_SUGGESTIONS_DB_ID": NOTION_RSS_SUGGESTIONS_DB_ID,
        "NOTION_TASKS_DB_ID": NOTION_TASKS_DB_ID,
        "ANTHROPIC_API_KEY": ANTHROPIC_API_KEY,
        "TELEGRAM_BOT_TOKEN": TELEGRAM_BOT_TOKEN,
        "TELEGRAM_CHAT_ID": TELEGRAM_CHAT_ID,
    }
    bad = [k for k, v in required.items() if not v or v in _PLACEHOLDERS]
    if bad:
        sys.exit(f"[config] Missing or placeholder env vars: {bad}")
