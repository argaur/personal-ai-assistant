import json
import re
from pathlib import Path

import anthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
from prompts.jd_prep import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

_CONTEXT_DIR = Path(__file__).parent.parent / "context"
_PROFILE_PATH = _CONTEXT_DIR / "profile.md"
_STRATEGY_PATH = _CONTEXT_DIR / "job_hunt_strategy.md"


def _load_profile() -> str:
    return _PROFILE_PATH.read_text(encoding="utf-8")


def _load_goal_card() -> str:
    """Return the Goal Card block (lines up to first '---' separator after the header)."""
    if not _STRATEGY_PATH.exists():
        return ""
    text = _STRATEGY_PATH.read_text(encoding="utf-8")
    lines = text.splitlines()
    goal_lines = []
    in_card = False
    for line in lines:
        if line.startswith("## Goal Card"):
            in_card = True
        if in_card:
            if line.strip() == "---" and goal_lines:
                break
            goal_lines.append(line)
    return "\n".join(goal_lines).strip()


def analyze(jd_text: str) -> str:
    """Return a structured interview prep guide for the given JD text."""
    profile = _load_profile()
    goal_card = _load_goal_card()
    user_message = USER_PROMPT_TEMPLATE.format(
        profile=profile,
        goal_card=goal_card if goal_card else "(no goal card found)",
        jd_text=jd_text,
    )

    message = _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )
    return message.content[0].text.strip()


def _strip_markdown_fence(text: str) -> str:
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    return match.group(1).strip() if match else text.strip()


def extract_stories(guide: str) -> list[dict]:
    """Extract STAR stories from a prep guide text. Returns list of story dicts ([] if none)."""
    from prompts.jd_prep import STORY_EXTRACTION_PROMPT, story_extraction_user_prompt
    response = _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1024,
        system=STORY_EXTRACTION_PROMPT,
        messages=[{"role": "user", "content": story_extraction_user_prompt(guide)}],
    )
    raw = _strip_markdown_fence(response.content[0].text)
    try:
        result = json.loads(raw)
        return result if isinstance(result, list) else []
    except (json.JSONDecodeError, ValueError):
        return []
