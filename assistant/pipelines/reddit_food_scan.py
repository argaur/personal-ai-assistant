"""One-time scanner: searches Reddit r/jaipur via Tavily, extracts named food places via Haiku, saves to Notion."""
import json
import time
import urllib.request

import anthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL, TAVILY_API_KEY
from integrations import notion

_SUBREDDIT = "jaipur"
_SEARCH_QUERIES = [
    # General best-of
    "site:reddit.com/r/jaipur best restaurant food to eat Jaipur",
    "site:reddit.com/r/jaipur hidden gems underrated local favourite places to eat",
    # Food occasions
    "site:reddit.com/r/jaipur best breakfast places Jaipur morning food",
    "site:reddit.com/r/jaipur late night food open after 10pm Jaipur",
    "site:reddit.com/r/jaipur date night dinner restaurant Jaipur couples",
    # Area-specific
    "site:reddit.com/r/jaipur food restaurants C-Scheme MI Road Johari Bazaar",
    "site:reddit.com/r/jaipur food eat Bapu Bazaar Sindhi Camp street food",
    "site:reddit.com/r/jaipur restaurants cafes Vaishali Nagar Malviya Nagar",
    # Rajasthani food types
    "site:reddit.com/r/jaipur pyaaz kachori kachori best Jaipur where to eat",
    "site:reddit.com/r/jaipur dal baati churma thali authentic Rajasthani food",
    "site:reddit.com/r/jaipur sweets mithai ghewar rabdi best shop Jaipur",
    # Place types
    "site:reddit.com/r/jaipur best cafe coffee Jaipur work study",
    "site:reddit.com/r/jaipur dhaba rooftop restaurant Jaipur must visit",
]
_CONFIDENCE_THRESHOLD = 0.65
_BATCH_SIZE = 5

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


def _tavily_search(query: str, max_results: int = 10) -> list[dict]:
    """Search via Tavily with advanced depth for richer content."""
    payload = json.dumps({
        "api_key": TAVILY_API_KEY,
        "query": query,
        "max_results": max_results,
        "search_depth": "advanced",
        "include_answer": False,
        "include_raw_content": False,
    }).encode()
    req = urllib.request.Request(
        "https://api.tavily.com/search",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode())
        return [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", "")[:1500],
            }
            for r in data.get("results", [])
            if "reddit.com/r/jaipur" in r.get("url", "")
        ]
    except Exception as e:
        print(f"  Tavily error: {e}")
        return []


def _extract_places(results_batch: list[dict]) -> list[dict]:
    """Send a batch of Tavily results to Haiku and extract named food place records as JSON."""
    sections = []
    for r in results_batch:
        block = f"SOURCE_URL: {r['url']}\n"
        block += f"TITLE: {r['title']}\n"
        if r.get("content"):
            block += f"CONTENT: {r['content']}\n"
        sections.append(block)

    prompt = (
        "Extract ALL named food place recommendations from these r/jaipur Reddit posts.\n\n"
        "Rules:\n"
        "- Only extract places with a PROPER NAME (e.g. 'LMB', 'Rawat Mishthan Bhandar')\n"
        "- Skip vague refs ('a dhaba near airport', 'some stall on MI Road')\n"
        "- type must be one of: Restaurant, Street Food, Cafe, Dhaba, Bakery, Bar\n"
        "- area: the locality/neighbourhood if mentioned, else empty string\n"
        "- famous_for: the 1-2 specific dishes or items this place is known for (e.g. 'kachori sabzi, rabdi', 'pyaaz kachori', 'kulfi falooda'). This is the most important field — be specific, not generic.\n"
        "- tags: pick 0-3 from [biryani, chaat, thali, sweets, must-try, breakfast, snacks]\n"
        "- confidence: 0.0-1.0 (how certain this is a real recommendable named place)\n\n"
        "Respond with ONLY a JSON array, no prose, no markdown fences:\n"
        '[{"name":"...","type":"...","area":"...","famous_for":"kachori sabzi, rabdi",'
        '"description":"1-2 sentences","tags":[],"source_url":"page URL","confidence":0.9}]\n\n'
        "If no named places found, return [].\n\n"
        "CONTENT:\n\n" + "\n\n---\n\n".join(sections)
    )

    message = _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        parts = raw.split("```")
        raw = parts[1].lstrip("json").strip() if len(parts) > 1 else "[]"
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return []


def run(dry_run: bool = False, city: str = "Jaipur") -> None:
    print(f"[food-scan] Scanning r/{_SUBREDDIT} via Tavily — city={city} dry_run={dry_run}")

    if not TAVILY_API_KEY:
        print("[food-scan] ERROR: TAVILY_API_KEY not set.")
        return

    all_results: dict[str, dict] = {}
    for query in _SEARCH_QUERIES:
        print(f"  Query: '{query}'")
        results = _tavily_search(query, max_results=15)
        print(f"  → {len(results)} Reddit results")
        for r in results:
            url = r.get("url", "")
            if url and url not in all_results:
                all_results[url] = r
        time.sleep(1)

    print(f"[food-scan] {len(all_results)} unique Reddit pages to process")

    results_list = list(all_results.values())
    all_places: list[dict] = []
    for i in range(0, len(results_list), _BATCH_SIZE):
        batch = results_list[i : i + _BATCH_SIZE]
        places = _extract_places(batch)
        all_places.extend(places)
        print(f"  Batch {i // _BATCH_SIZE + 1}: {len(places)} places extracted")
        time.sleep(0.5)

    seen: set[str] = set()
    filtered: list[dict] = []
    for place in all_places:
        if place.get("confidence", 0) < _CONFIDENCE_THRESHOLD:
            continue
        key = place.get("name", "").lower().strip()
        if not key or key in seen:
            continue
        seen.add(key)
        filtered.append(place)

    print(f"[food-scan] {len(filtered)} unique places (confidence ≥ {_CONFIDENCE_THRESHOLD})")

    if dry_run:
        for p in filtered:
            print(f"  [{p['type']}] {p['name']} ({p.get('area', '')}) — conf {p.get('confidence')}")
        return

    saved = 0
    for place in filtered:
        try:
            notion.save_food_place(
                name=place["name"],
                city=city,
                type_=place.get("type", "Restaurant"),
                area=place.get("area", ""),
                famous_for=place.get("famous_for", ""),
                description=place.get("description", ""),
                source_url=place.get("source_url", ""),
                tags=place.get("tags", []),
            )
            saved += 1
            print(f"  Saved: {place['name']}")
        except Exception as e:
            print(f"  ERROR saving {place['name']}: {e}")

    print(f"[food-scan] Done. {saved}/{len(filtered)} places saved to Notion.")
