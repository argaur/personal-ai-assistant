import json
import os
from pathlib import Path
from dotenv import load_dotenv
import anthropic

load_dotenv(Path(__file__).parent.parent / ".env")

USER_PROFILE = """
Gaurav Gupta — Senior Product Manager and AI Strategist based in India.
Focus areas: Product Management, AI strategy, automation, B2B SaaS, developer tools,
Telegram bots, Python scripting, LLMs, India tech ecosystem, startup ecosystem.
Currently building: AI-powered Telegram bots, CLI tools, LinkedIn automation, knowledge management systems.
Also interested in: solopreneurship, one-person businesses, creator economy, building in public,
AI product launches and updates, Big Tech moves (Google, OpenAI, Anthropic, Meta, Apple),
future of work, personal productivity systems, bootstrapped SaaS.
Relevance threshold: Be inclusive — if a senior PM or indie builder could learn something actionable, it counts.
Ignore: generic motivational quotes, job listings, sales pitches, cricket/sports, celebrity gossip.
"""

RELEVANCE_THRESHOLD = 5  # out of 10


def _client():
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError("ANTHROPIC_API_KEY not set in .env")
    return anthropic.Anthropic(api_key=api_key)


def analyze_newsletter(msg: dict) -> dict | None:
    """
    Run a newsletter message through Claude.
    Returns dict with relevance_score, summary, insights, tags — or None if not relevant.
    """
    content = msg.get("body") or msg.get("snippet", "")
    content = content[:4000]  # cap to avoid token waste

    prompt = f"""You are a knowledge curator for a Senior PM and AI Strategist.

User profile:
{USER_PROFILE}

Analyze the following newsletter email and respond with ONLY valid JSON (no markdown, no explanation):

{{
  "relevance_score": <integer 1-10, how relevant is this to the user profile>,
  "relevance_reason": "<one sentence why>",
  "summary": "<2-3 sentence summary of the email>",
  "insights": ["<insight 1>", "<insight 2>", "<insight 3>"],
  "data_points": ["<any stats, numbers, or frameworks mentioned>"],
  "tags": ["<topic tag>", "<topic tag>"]
}}

Rules:
- relevance_score 1-5: not relevant, user won't benefit
- relevance_score 6-10: relevant, worth saving
- insights: extract only actionable or thought-provoking points, not summaries
- tags: from this list only: product, ai, automation, saas, india-tech, startup, tools, mental-model, data, design, marketing

Newsletter:
From: {msg.get('from', '')}
Subject: {msg.get('subject', '')}
Body:
{content}"""

    client = _client()
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text.strip()

    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        # fallback: try to extract JSON block if wrapped
        import re
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            result = json.loads(match.group())
        else:
            return None

    if result.get("relevance_score", 0) < RELEVANCE_THRESHOLD:
        return None

    result["id"] = msg["id"]
    result["subject"] = msg.get("subject", "")
    result["from"] = msg.get("from", "")
    result["date"] = msg.get("date", "")
    return result


def analyze_newsletters(msgs: list[dict], verbose: bool = False) -> list[dict]:
    """Analyze a list of newsletter messages. Returns only relevant ones."""
    results = []
    for msg in msgs:
        if verbose:
            subject = msg.get('subject', '')[:60].encode('ascii', errors='replace').decode('ascii')
            print(f"  Analyzing: {subject}...")
        result = analyze_newsletter(msg)
        if result:
            results.append(result)
    return results
