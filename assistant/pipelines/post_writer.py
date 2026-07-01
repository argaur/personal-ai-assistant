import anthropic
from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
from prompts.post_writer import (
    SYSTEM_PROMPT,
    USER_PROMPT_LEARNING,
    USER_PROMPT_BUILDING,
    USER_PROMPT_ENGAGEMENT,
    USER_PROMPT_HUMOR,
    USER_PROMPT_LEGACY,
)

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


def generate(fields: dict) -> str:
    """Generate a LinkedIn post from idea fields. Handles new Content_Type schema and legacy 11-field schema."""
    content_type = fields.get("Content_Type", "")

    if content_type == "Building":
        user_prompt = USER_PROMPT_BUILDING.format(
            Hook=fields.get("Hook", ""),
            Body=fields.get("Body", ""),
            What_Broke=fields.get("What_Broke", ""),
            What_Next=fields.get("What_Next", ""),
            Hashtags=fields.get("Hashtags", ""),
        )
    elif content_type == "Engagement":
        user_prompt = USER_PROMPT_ENGAGEMENT.format(
            Hook=fields.get("Hook", ""),
            Body=fields.get("Body", ""),
            Closer=fields.get("Closer", ""),
            Hashtags=fields.get("Hashtags", ""),
        )
    elif content_type == "Learning":
        user_prompt = USER_PROMPT_LEARNING.format(
            Hook=fields.get("Hook", ""),
            Body=fields.get("Body", ""),
            Closer=fields.get("Closer", ""),
            Hashtags=fields.get("Hashtags", ""),
        )
    elif content_type == "Humor":
        user_prompt = USER_PROMPT_HUMOR.format(
            Hook=fields.get("Hook", ""),
            Body=fields.get("Body", ""),
            Closer=fields.get("Closer", ""),
            Hashtags=fields.get("Hashtags", ""),
        )
    else:
        # Legacy 11-field schema — treat as Learning
        user_prompt = USER_PROMPT_LEGACY.format(
            Opening_Insight=fields.get("Opening_Insight", ""),
            Context_Entity=fields.get("Context_Entity", ""),
            Systems_Insight=fields.get("Systems_Insight", ""),
            Product_Lens=fields.get("Product_Lens", ""),
            Tradeoff=fields.get("Tradeoff", ""),
            Execution_Lesson=fields.get("Execution_Lesson", ""),
            Second_Order_Effect=fields.get("Second_Order_Effect", ""),
            Closing_Reframe=fields.get("Closing_Reframe", ""),
            Hashtags=fields.get("Hashtags", ""),
        )

    message = _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return message.content[0].text.strip()


def needs_image(fields: dict) -> bool:
    """Return True if this idea should get a DALL-E image (Learning or legacy only)."""
    ct = fields.get("Content_Type", "")
    return ct in ("Learning", "")  # Humor, Building, Engagement, Career Signal skip DALL-E


_IMAGE_SUGGESTION_PROMPT = """\
You suggest LinkedIn post images. Given a post and its type, output exactly 3 numbered suggestions.
Each suggestion: bold title (5 words max) + one sentence describing what to capture/create.
Be specific to this post — no generic stock photo suggestions.
Prefer real screenshots and phone captures over designed graphics.
Format:
1. **Title** — description
2. **Title** — description
3. **Title** — description"""


def suggest_image(post_text: str, content_type: str) -> str:
    """Generate 3 image suggestions for a LinkedIn post."""
    user_msg = f"Post type: {content_type or 'Learning'}\n\n{post_text}"
    message = _client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=300,
        system=_IMAGE_SUGGESTION_PROMPT,
        messages=[{"role": "user", "content": user_msg}],
    )
    return message.content[0].text.strip()
