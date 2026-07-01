import json

import httpx
from anthropic import AsyncAnthropic
from bs4 import BeautifulSoup

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL

SYSTEM_PROMPT = """You are a content analyst. Given a URL and its page content, extract structured metadata.

Output ONLY valid JSON with these exact fields:
{
  "title": "page title or best inferred title",
  "category": "one of: Article, Research Paper, Tool, Video, Newsletter, Tweet, Podcast, Other",
  "summary": "3-4 sentence summary of the content",
  "key_takeaways": "3-5 bullet points as a single string, each point on a new line starting with •",
  "source": "publication or domain name (e.g. HBR, Wired, arxiv.org)",
  "tags": ["array of 1-4 relevant tags chosen from: AI, Product, Strategy, Design, Engineering, Psychology, Business, Gaming, Governance, Systems"]
}

Rules:
- Be concise but informative
- summary should capture the main argument/point
- key_takeaways should be actionable or insightful
- If content is unavailable, infer from URL and domain
- Output ONLY the JSON, no other text"""


async def _fetch_content(url: str) -> str:
    """Fetch and extract readable text from a URL. Returns empty string on failure."""
    try:
        async with httpx.AsyncClient(
            timeout=15,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        ) as client:
            response = await client.get(url)
            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header"]):
                tag.decompose()
            text = soup.get_text(separator=" ", strip=True)
            return text[:3000]
    except Exception:
        return ""


async def analyze(url: str, custom_tags: list[str] | None = None) -> dict:
    """Fetch URL content, use Claude to extract metadata, merge with custom tags."""
    content = await _fetch_content(url)

    user_message = (
        f"URL: {url}\n\n"
        f"Page content:\n{content if content else '[Could not fetch content — infer from URL and domain]'}"
    )

    aclient = AsyncAnthropic(api_key=ANTHROPIC_API_KEY)
    response = await aclient.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    data = json.loads(response.content[0].text.strip())

    # Merge AI-detected tags with custom tags (deduplicated, custom tags appended)
    if custom_tags:
        existing = [t.lower() for t in data.get("tags", [])]
        for tag in custom_tags:
            if tag.lower() not in existing:
                data["tags"].append(tag)
                existing.append(tag.lower())

    data["url"] = url
    return data
