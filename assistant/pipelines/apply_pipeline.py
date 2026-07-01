import json
import re
from datetime import date
from pathlib import Path

import anthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL, CLAUDE_SONNET_MODEL
from prompts.apply import (
    FIT_SYSTEM_PROMPT,
    GEN_SYSTEM_PROMPT,
    fit_user_prompt,
    gen_user_prompt,
)

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

_CONTEXT_DIR = Path(__file__).parent.parent / "context"
_APPLICATIONS_DIR = Path(__file__).parent.parent / "applications"


def _load_context() -> tuple[str, str]:
    profile_path = _CONTEXT_DIR / "profile.md"
    style_path = _CONTEXT_DIR / "style.md"
    if not profile_path.exists():
        raise FileNotFoundError(f"Missing required context file: {profile_path}")
    if not style_path.exists():
        raise FileNotFoundError(f"Missing required context file: {style_path}")
    return profile_path.read_text(encoding="utf-8"), style_path.read_text(encoding="utf-8")


def _strip_markdown_fence(text: str) -> str:
    """Remove ```json ... ``` wrapper if the model adds one."""
    text = text.strip()
    # Closed fence
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if match:
        return match.group(1).strip()
    # Unclosed fence (response truncated before closing ```)
    match = re.search(r"```(?:json)?\s*([\s\S]+)", text)
    if match:
        return match.group(1).strip()
    return text


def score_fit(jd_text: str) -> dict:
    """Call Haiku to score JD fit. Returns parsed dict."""
    profile, _ = _load_context()
    response = _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1200,
        system=FIT_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": fit_user_prompt(jd_text, profile)}],
    )
    raw = _strip_markdown_fence(response.content[0].text)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Fit scoring returned invalid JSON: {raw[:200]}") from exc


def generate_doc(jd_text: str, doc_type: str) -> str:
    """Call Sonnet to generate the application document, injecting relevant STAR stories."""
    from integrations import story_bank as sb
    profile, style = _load_context()
    relevant_stories = sb.load_relevant(jd_text)
    enriched_profile = profile + ("\n\n" + relevant_stories if relevant_stories else "")
    response = _client.messages.create(
        model=CLAUDE_SONNET_MODEL,
        max_tokens=1024,
        system=GEN_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": gen_user_prompt(jd_text, enriched_profile, style, doc_type)}],
    )
    return response.content[0].text.strip()


def generate_salary_script(jd_text: str, fit: dict) -> str:
    """Generate salary negotiation scripts from fit analysis. Uses Haiku (cheap)."""
    from prompts.apply import SALARY_SYSTEM_PROMPT, salary_user_prompt

    levers = fit.get("negotiation_levers", [])
    levers_text = "\n".join(f"- {lev}" for lev in levers) if levers else "- No specific levers identified"
    response = _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=512,
        system=SALARY_SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": salary_user_prompt(
                fit.get("role_title", "the role"),
                fit.get("company_name", "the company"),
                fit.get("comp_estimate", "Not disclosed"),
                levers_text,
            ),
        }],
    )
    return response.content[0].text.strip()


def save_application(company: str, role: str, doc_type: str, content: str) -> Path:
    """Save generated document to applications/ directory."""
    _APPLICATIONS_DIR.mkdir(exist_ok=True)
    safe_company = re.sub(r"[^a-zA-Z0-9]+", "_", company).strip("_").lower()
    safe_role = re.sub(r"[^a-zA-Z0-9]+", "_", role).strip("_").lower()
    filename = f"{date.today().isoformat()}_{safe_company}_{safe_role}_{doc_type}.md"
    path = _APPLICATIONS_DIR / filename
    path.write_text(content, encoding="utf-8")
    return path
