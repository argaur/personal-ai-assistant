import anthropic
from openai import OpenAI

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL, OPENAI_API_KEY

_anthropic = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

_PROMPT_SYSTEM = """\
You write prompts for DALL-E 3 to generate explanatory LinkedIn cover graphics.

Given a LinkedIn post, identify its core concept and write a prompt for a visual metaphor \
or conceptual illustration that explains the idea at a glance — without showing any post content.

Rules:
- The graphic should make a viewer instantly understand the core concept, even without reading the post
- Use a concrete visual metaphor: systems, flows, contrasts, cause-effect, scale, tension
  Examples: a small seed becoming a structured tree for "compounding habits",
  two gears of different sizes for "leverage", a cracked foundation under a tall building for "tech debt"
- Style: clean flat illustration, minimal, professional — like a high-quality explainer graphic
- No text, letters, numbers, or words anywhere in the image
- No people's faces — silhouettes or abstract figures only
- Colors: muted professional palette (navy, slate, warm white, one subtle accent color)
- 1-2 sentences, highly specific and visual
- Output ONLY the prompt, nothing else
"""


def generate_image_prompt(post_text: str) -> str:
    """Use Claude to write a DALL-E prompt from a LinkedIn post."""
    response = _anthropic.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=150,
        system=_PROMPT_SYSTEM,
        messages=[{"role": "user", "content": f"Post:\n{post_text}"}],
    )
    return response.content[0].text.strip()


def generate_image(post_text: str) -> str | None:
    """Generate a LinkedIn cover image for a post. Returns image URL or None on failure.

    Returns None immediately if OPENAI_API_KEY is not set.
    """
    if not OPENAI_API_KEY:
        return None
    try:
        prompt = generate_image_prompt(post_text)
        client = OpenAI(api_key=OPENAI_API_KEY)
        response = client.images.generate(
            model="dall-e-3",
            prompt=prompt,
            size="1792x1024",
            quality="standard",
            n=1,
        )
        return response.data[0].url
    except Exception:
        return None
