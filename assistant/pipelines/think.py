import anthropic
from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
from integrations import obsidian
from prompts import think as think_prompts

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


def think(input_text: str) -> str:
    history = ""
    try:
        history = obsidian.think_context(input_text)
    except Exception:
        pass

    system = (
        think_prompts.SYSTEM_PROMPT_WITH_HISTORY.format(history=history)
        if history
        else think_prompts.SYSTEM_PROMPT
    )

    message = _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": input_text}],
    )
    result = message.content[0].text.strip()

    try:
        obsidian.think_log(input_text, result)
    except Exception:
        pass

    return result
