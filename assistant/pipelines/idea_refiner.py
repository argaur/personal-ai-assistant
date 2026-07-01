import json
import anthropic
from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
from prompts.idea_refiner import SYSTEM_PROMPT

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

_REQUIRED = ["Content_Type", "Context_Entity", "Hook", "Body", "Hashtags"]


def refine(raw_idea: str) -> dict:
    """Convert a raw idea string into a structured dict using Claude. New schema: Content_Type + minimal fields."""
    message = _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": raw_idea}],
    )
    content = message.content[0].text.strip()

    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()

    fields = json.loads(content)

    missing = [f for f in _REQUIRED if f not in fields]
    if missing:
        raise ValueError(f"Claude response missing fields: {missing}")

    return fields
