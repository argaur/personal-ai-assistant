import json
import logging

import anthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
from integrations import notion, suggestions_db, telegram
from pipelines.rss_fetcher import fetch_source

logger = logging.getLogger(__name__)

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
_SCORE_THRESHOLD = 7
_TOP_N = 5

_SCORE_SYSTEM = """\
You are a content relevance filter for a senior Product Manager.
Given a list of article titles and summaries, score each for relevance to a PM's work:
product strategy, AI tools, tech industry, startups, growth, career, mental models.

Return ONLY a JSON array — no other text — in this exact format:
[{"url": "...", "score": N}, ...]
where N is an integer from 1 (irrelevant) to 10 (highly relevant).
"""


def _score_items(items: list[dict]) -> list[dict]:
    """Score items via a single Claude Haiku call. Adds 'score' key to each item."""
    if not items:
        return []

    payload = [
        {"url": item["url"], "title": item["title"], "summary": item.get("summary", "")[:200]}
        for item in items
    ]
    prompt = json.dumps(payload, ensure_ascii=False)

    try:
        response = _client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=512,
            system=_SCORE_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
        scores_raw = response.content[0].text.strip()
        start = scores_raw.find("[")
        scores = json.loads(scores_raw[start:]) if start != -1 else []
        score_map = {s["url"]: int(s["score"]) for s in scores if "url" in s and "score" in s}
    except Exception:
        logger.exception("RSS scoring failed; all scores default to 0")
        score_map = {}

    for item in items:
        item["score"] = score_map.get(item["url"], 0)

    return items


def run(send: bool = True) -> list[dict]:
    """Fetch → score → dedup → save to Notion. Sends to Telegram only if send=True. Returns the top scored items regardless of send flag."""
    suggestions_db.init()
    pruned = suggestions_db.prune_old()
    if pruned:
        print(f"Pruned {pruned} old suggestions from SQLite.")

    sources = notion.get_rss_sources(active_only=True)
    if not sources:
        print("No active RSS sources. Add some with #rss add.")
        return []

    existing_urls = suggestions_db.get_suggestion_urls()
    for link in notion.get_saved_links(limit=500):
        existing_urls.add(link["url"])

    all_scored: list[dict] = []

    for source in sources:
        print(f"Fetching: {source['name']} ({source['type']})")
        try:
            items = fetch_source(source)
        except Exception as e:
            print(f"  Fetch failed: {e}")
            continue

        fresh = [i for i in items if i["url"] not in existing_urls]
        if not fresh:
            print(f"  No new items.")
            notion.update_rss_source_last_fetched(source["page_id"])
            continue

        scored = _score_items(fresh)
        print(f"  {len(scored)} items scored")

        for item in scored:
            try:
                suggestions_db.save_suggestion(
                    title=item["title"],
                    url=item["url"],
                    source_page_id=item["source_page_id"],
                    summary=item.get("summary", ""),
                    score=item["score"],
                )
                existing_urls.add(item["url"])
            except Exception as e:
                print(f"  Save failed for {item['url']}: {e}")

        notion.update_rss_source_last_fetched(source["page_id"])
        all_scored.extend(scored)

    top = sorted(
        [i for i in all_scored if i["score"] >= _SCORE_THRESHOLD],
        key=lambda x: x["score"],
        reverse=True,
    )[:_TOP_N]

    if not top:
        print("No high-relevance items today.")
        if send:
            telegram.send_message("RSS digest: nothing above relevance threshold today.")
        return top

    if send:
        lines = ["RSS PICKS"]
        for i, item in enumerate(top, 1):
            title = item["title"][:80]
            score = item["score"]
            source = item["source_name"]
            url = item["url"]
            lines.append(f"{i}. [{score}/10] {title}\n   {source} — {url}")
        telegram.send_message("\n\n".join(lines))
        print(f"Sent {len(top)} top picks to Telegram.")

    return top
