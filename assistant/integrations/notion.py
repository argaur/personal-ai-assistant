import random
import time
import logging
from datetime import date, datetime, timedelta, timezone
from notion_client import Client
from notion_client.errors import APIResponseError
from config import (
    NOTION_API_KEY, NOTION_DB_ID, NOTION_POSTS_DB_ID,
    NOTION_LINKS_DB_ID, NOTION_CAPTURES_DB_ID,
    NOTION_RSS_SOURCES_DB_ID, NOTION_RSS_SUGGESTIONS_DB_ID,
    NOTION_TASKS_DB_ID, NOTION_APPLICATIONS_DB_ID,
    NOTION_FOOD_DB_ID, NOTION_JOB_COMPANIES_DB_ID,
)

_client = Client(auth=NOTION_API_KEY, timeout_ms=15000)

_RETRY_DELAYS = [1, 2]


def _notion_call(fn, *args, **kwargs):
    """Invoke a Notion SDK call with up to 3 attempts and exponential back-off.
    Retries on 5xx errors and network exceptions; re-raises everything else immediately."""
    for attempt in range(3):
        if attempt:
            time.sleep(_RETRY_DELAYS[attempt - 1])
        try:
            return fn(*args, **kwargs)
        except APIResponseError as exc:
            if exc.status not in (500, 502, 503, 504) or attempt == 2:
                raise
            logging.warning("Notion %s (attempt %d/3) — retrying", exc.status, attempt + 1)
        except Exception as exc:
            if attempt == 2:
                raise
            logging.warning("Notion call failed (%s, attempt %d/3) — retrying", type(exc).__name__, attempt + 1)


def _split_rich_text(content: str, limit: int = 2000) -> list:
    """Chunk long text into Notion rich_text objects (max 2000 chars each)."""
    chunks = []
    while content:
        chunks.append({"text": {"content": content[:limit]}})
        content = content[limit:]
    return chunks


def get_all_idea_titles() -> set[str]:
    """Fetch all existing Context_Entity titles from the Post Ideas DB (handles pagination)."""
    titles = set()
    cursor = None
    while True:
        kwargs = {"data_source_id": NOTION_DB_ID, "page_size": 100}
        if cursor:
            kwargs["start_cursor"] = cursor
        response = _notion_call(_client.data_sources.query, **kwargs)
        for page in response.get("results", []):
            title_list = page["properties"].get("Context_Entity", {}).get("title", [])
            if title_list:
                titles.add(title_list[0]["text"]["content"])
        if not response.get("has_more"):
            break
        cursor = response.get("next_cursor")
    return titles


def _query_all(db_id: str, *, filter=None, sorts=None) -> list:
    """Paginate through all results in a Notion DB query."""
    results = []
    cursor = None
    while True:
        kwargs: dict = {"data_source_id": db_id, "page_size": 100}
        if filter:
            kwargs["filter"] = filter
        if sorts:
            kwargs["sorts"] = sorts
        if cursor:
            kwargs["start_cursor"] = cursor
        response = _notion_call(_client.data_sources.query, **kwargs)
        results.extend(response.get("results", []))
        if not response.get("has_more"):
            break
        cursor = response.get("next_cursor")
    return results


def save_idea(fields: dict, source: str | None = None) -> str:
    """Create a new page in the Post Ideas DB. Returns the new page ID.

    Supports both new schema (Content_Type + Hook/Body/Closer) and legacy 11-field schema.
    Source: 'Newsletter', 'Obsidian', or None for manual.
    """
    content_type = fields.get("Content_Type", "")

    # New schema fields
    properties: dict = {
        "Context_Entity": {"title": [{"text": {"content": fields.get("Context_Entity", "")}}]},
        "Hashtags": {"rich_text": [{"text": {"content": fields.get("Hashtags", "")}}]},
    }

    if content_type:
        properties["Content_Type"] = {"select": {"name": content_type}}
    if fields.get("Hook"):
        properties["Hook"] = {"rich_text": [{"text": {"content": fields["Hook"][:2000]}}]}
    if fields.get("Body"):
        properties["Body"] = {"rich_text": _split_rich_text(fields["Body"])}
    if fields.get("Closer"):
        properties["Closer"] = {"rich_text": [{"text": {"content": fields["Closer"][:2000]}}]}
    if fields.get("What_Broke"):
        properties["What_Broke"] = {"rich_text": [{"text": {"content": fields["What_Broke"][:2000]}}]}
    if fields.get("What_Next"):
        properties["What_Next"] = {"rich_text": [{"text": {"content": fields["What_Next"][:2000]}}]}

    # Legacy fields — save if present (backward compat for old ideas)
    for legacy_field in (
        "Theme", "Opening_Insight", "Systems_Insight", "Product_Lens",
        "Tradeoff", "Execution_Lesson", "Second_Order_Effect", "Post_Frame", "Closing_Reframe",
    ):
        val = fields.get(legacy_field, "")
        if not val:
            continue
        if legacy_field == "Theme":
            properties["Theme"] = {"select": {"name": val.split(",")[0].strip()}}
        else:
            properties[legacy_field] = {"rich_text": [{"text": {"content": val[:2000]}}]}

    if fields.get("Reference_URL"):
        properties["Reference_URL"] = {"url": fields["Reference_URL"]}

    if source:
        properties["Source"] = {"select": {"name": source}}

    response = _notion_call(
        _client.pages.create,
        parent={"data_source_id": NOTION_DB_ID},
        properties=properties,
    )
    return response["id"]


def update_idea(page_id: str, fields: dict) -> None:
    """Update an existing Post Ideas page with new refiner output fields."""
    def _text_prop(val):
        return {"rich_text": [{"text": {"content": val[:2000]}}]} if val else {"rich_text": []}

    props: dict = {}
    if fields.get("Content_Type"):
        props["Content_Type"] = {"select": {"name": fields["Content_Type"]}}
    if fields.get("Context_Entity"):
        props["Context_Entity"] = {"title": [{"text": {"content": fields["Context_Entity"][:2000]}}]}
    for field in ("Hook", "Closer", "What_Broke", "What_Next", "Hashtags"):
        if field in fields:
            props[field] = _text_prop(fields.get(field, ""))
    if fields.get("Body"):
        props["Body"] = {"rich_text": _split_rich_text(fields["Body"])}
    _notion_call(_client.pages.update, page_id, properties=props)


_CONTENT_TYPE_TARGETS = {"Learning": 0.25, "Building": 0.30, "Engagement": 0.20, "Humor": 0.15, "Career Signal": 0.10}


def _get_recent_content_type_counts(days: int = 14) -> dict[str, int]:
    """Count Content_Type distribution of ideas generated in the last N days."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    results = _query_all(
        NOTION_DB_ID,
        filter={"timestamp": "last_edited_time", "last_edited_time": {"on_or_after": cutoff}},
    )
    counts: dict[str, int] = {"Building": 0, "Engagement": 0, "Learning": 0, "Humor": 0, "Career Signal": 0}
    for page in results:
        props = page["properties"]
        # Only count ideas that have been generated (Status = Scheduled or Done)
        status = props.get("Status", {}).get("select")
        if not status or status.get("name") not in ("Scheduled", "Done"):
            continue
        ct_prop = props.get("Content_Type", {}).get("select")
        ct = ct_prop["name"] if ct_prop else "Learning"
        if ct in counts:
            counts[ct] += 1
    return counts


def _pick_target_content_type() -> str | None:
    """Return the most under-served content type based on 14-day history vs targets.
    Returns None if no typed ideas have been generated recently (skip variety logic)."""
    counts = _get_recent_content_type_counts()
    total = sum(counts.values())
    if total == 0:
        return "Building"  # Default first pick: Building

    deficits = {
        ct: _CONTENT_TYPE_TARGETS[ct] - (counts[ct] / total)
        for ct in _CONTENT_TYPE_TARGETS
    }
    return max(deficits, key=lambda ct: deficits[ct])


def _parse_idea_page(page: dict) -> dict:
    """Extract all relevant fields from a Notion Post Ideas DB page."""
    props = page["properties"]

    def text(prop_name: str) -> str:
        prop = props.get(prop_name, {})
        rich = prop.get("rich_text", [])
        return "".join(chunk["text"]["content"] for chunk in rich) if rich else ""

    def title_val(prop_name: str) -> str:
        prop = props.get(prop_name, {})
        titles = prop.get("title", [])
        return titles[0]["text"]["content"] if titles else ""

    def select_val(prop_name: str) -> str:
        prop = props.get(prop_name, {})
        sel = prop.get("select")
        return sel["name"] if sel else ""

    return {
        "page_id": page["id"],
        "Context_Entity": title_val("Context_Entity"),
        # New schema fields
        "Content_Type": select_val("Content_Type"),
        "Hook": text("Hook"),
        "Body": text("Body"),
        "Closer": text("Closer"),
        "What_Broke": text("What_Broke"),
        "What_Next": text("What_Next"),
        # Legacy fields (populated on old ideas)
        "Theme": select_val("Theme"),
        "Opening_Insight": text("Opening_Insight"),
        "Systems_Insight": text("Systems_Insight"),
        "Product_Lens": text("Product_Lens"),
        "Tradeoff": text("Tradeoff"),
        "Execution_Lesson": text("Execution_Lesson"),
        "Second_Order_Effect": text("Second_Order_Effect"),
        "Post_Frame": text("Post_Frame"),
        "Closing_Reframe": text("Closing_Reframe"),
        "Hashtags": text("Hashtags"),
        "Reference_URL": (props.get("Reference_URL") or {}).get("url"),
    }


def get_random_blank_idea(force_type: str | None = None) -> dict | None:
    """Return a blank idea. If force_type is set, skip variety logic and return only
    that type (no fallback to Pass 2). If force_type is None, use variety logic.

    Pass 1: ideas matching the most under-served content type (blank, Newsletter source preferred).
    Pass 2: any blank idea regardless of content type.
    Returns None if no eligible ideas exist.
    """
    blank_filter = {"property": "Status", "select": {"is_empty": True}}

    if force_type:
        try:
            results = _query_all(
                NOTION_DB_ID,
                filter={"and": [
                    blank_filter,
                    {"property": "Content_Type", "select": {"equals": force_type}},
                ]},
            )
        except Exception:
            # force_type not in Notion schema, or API error — return None so caller handles gracefully
            return None
        if not results:
            return None
        return _parse_idea_page(random.choice(results))

    target_type = _pick_target_content_type()

    # Pass 1 — preferred content type (skip if Notion doesn't know the option yet)
    if target_type:
        try:
            results = _query_all(
                NOTION_DB_ID,
                filter={
                    "and": [
                        blank_filter,
                        {"property": "Content_Type", "select": {"equals": target_type}},
                    ]
                },
            )
            # Sub-preference: newsletter-sourced first
            newsletter_first = [r for r in results if
                                ((r["properties"].get("Source") or {}).get("select") or {}).get("name") == "Newsletter"]
            pool = newsletter_first or results
            if pool:
                return _parse_idea_page(random.choice(pool))
        except Exception:
            pass  # target type not yet in Notion schema — fall through to Pass 2

    # Pass 2 — any blank idea (newsletter-sourced first)
    all_blank = _query_all(NOTION_DB_ID, filter=blank_filter)
    if not all_blank:
        return None
    newsletter_first = [r for r in all_blank if
                        ((r["properties"].get("Source") or {}).get("select") or {}).get("name") == "Newsletter"]
    pool = newsletter_first or all_blank
    return _parse_idea_page(random.choice(pool))


def get_blank_ideas_by_type(content_type: str, limit: int = 5) -> list[dict]:
    """Return up to `limit` blank ideas of a specific content type."""
    blank_filter = {"property": "Status", "select": {"is_empty": True}}
    try:
        results = _query_all(
            NOTION_DB_ID,
            filter={"and": [
                blank_filter,
                {"property": "Content_Type", "select": {"equals": content_type}},
            ]},
        )
    except Exception:
        return []
    sample = random.sample(results, min(limit, len(results)))
    return [_parse_idea_page(p) for p in sample]


def get_idea_by_keyword(keyword: str) -> dict | None:
    """Search Post Ideas DB for ideas whose Context_Entity contains the keyword.
    Returns one match at random if multiple found, or None if no match."""
    results = _query_all(
        NOTION_DB_ID,
        filter={"property": "Context_Entity", "title": {"contains": keyword}},
    )
    if not results:
        return None
    return _parse_idea_page(random.choice(results))


def get_ideas_count_since(days: int = 7) -> int:
    """Count ideas created in the last N days across all sources."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    count = 0
    cursor = None
    while True:
        kwargs = {
            "data_source_id": NOTION_DB_ID,
            "page_size": 100,
            "filter": {"timestamp": "created_time", "created_time": {"on_or_after": cutoff}},
        }
        if cursor:
            kwargs["start_cursor"] = cursor
        response = _notion_call(_client.data_sources.query, **kwargs)
        count += len(response.get("results", []))
        if not response.get("has_more"):
            break
        cursor = response.get("next_cursor")
    return count


def mark_scheduled(page_id: str) -> None:
    """Update the Status of a page to 'Scheduled' and stamp Generated_At."""
    _notion_call(
        _client.pages.update,
        page_id=page_id,
        properties={
            "Status": {"select": {"name": "Scheduled"}},
            "Generated_At": {"date": {"start": date.today().isoformat()}},
        },
    )


def mark_done(page_id: str) -> None:
    """Update the Status of a page to 'Done'."""
    _notion_call(
        _client.pages.update,
        page_id=page_id,
        properties={"Status": {"select": {"name": "Done"}}},
    )


def get_latest_scheduled_idea() -> dict | None:
    """Return the most recently generated idea still in Scheduled state, or None."""
    results = _query_all(
        NOTION_DB_ID,
        filter={"property": "Status", "select": {"equals": "Scheduled"}},
    )
    if not results:
        return None
    # Sort by Generated_At descending; ideas without a date go last
    def gen_at(page):
        d = page["properties"].get("Generated_At", {}).get("date")
        return d["start"] if d else ""
    results.sort(key=gen_at, reverse=True)
    return _parse_idea_page(results[0])


# ─────────────────────────────────────────────────────────────────────────────
# LinkedIn Posts DB
# ─────────────────────────────────────────────────────────────────────────────

def save_post(idea: dict, post_text: str) -> str:
    """Create a Draft entry in the LinkedIn Posts DB. Returns the new page ID."""
    response = _notion_call(
        _client.pages.create,
        parent={"data_source_id": NOTION_POSTS_DB_ID},
        properties={
            "Name": {"title": [{"text": {"content": idea["Context_Entity"]}}]},
            "Post Content": {"rich_text": _split_rich_text(post_text)},
            "Status": {"select": {"name": "Draft"}},
            "Generated On": {"date": {"start": date.today().isoformat()}},
            "Idea ID": {"rich_text": [{"text": {"content": idea["page_id"]}}]},
        },
    )
    return response["id"]


def get_latest_draft_post() -> dict | None:
    """Return the most recently generated Draft post, or None if none exist."""
    results = _query_all(
        NOTION_POSTS_DB_ID,
        filter={"property": "Status", "select": {"equals": "Draft"}},
        sorts=[{"property": "Generated On", "direction": "descending"}],
    )
    if not results:
        return None

    page = results[0]
    props = page["properties"]

    def title(prop_name: str) -> str:
        prop = props.get(prop_name, {})
        titles = prop.get("title", [])
        return titles[0]["text"]["content"] if titles else ""

    def text(prop_name: str) -> str:
        prop = props.get(prop_name, {})
        rich = prop.get("rich_text", [])
        return "".join(chunk["text"]["content"] for chunk in rich) if rich else ""

    return {
        "page_id": page["id"],
        "name": title("Name"),
        "post_content": text("Post Content"),
        "idea_id": text("Idea ID"),
    }


def mark_post_published(page_id: str) -> None:
    """Mark a Posts DB entry as Published with today's date."""
    _notion_call(
        _client.pages.update,
        page_id=page_id,
        properties={
            "Status": {"select": {"name": "Published"}},
            "Published On": {"date": {"start": date.today().isoformat()}},
        },
    )


# ─────────────────────────────────────────────────────────────────────────────
# Captures DB


def save_capture(text: str, capture_type: str, tags: list[str]) -> None:
    """Create a page in the Captures DB for #capture / #note / #journal entries."""
    _notion_call(
        _client.pages.create,
        parent={"data_source_id": NOTION_CAPTURES_DB_ID},
        properties={
            "Name": {"title": [{"text": {"content": text[:60]}}]},
            "Content": {"rich_text": _split_rich_text(text)},
            "Type": {"select": {"name": capture_type}},
            "Date": {"date": {"start": date.today().isoformat()}},
            "Tags": {"multi_select": [{"name": t} for t in tags]},
        },
    )


# ─────────────────────────────────────────────────────────────────────────────
# Saved Links DB
# ─────────────────────────────────────────────────────────────────────────────

def get_saved_links(limit: int = 10, tag_filter: str | None = None, offset: int = 0) -> list[dict]:
    """Return saved links from the Saved Links DB, sorted by date descending.

    Args:
        limit: Max number of links to return (default 10).
        tag_filter: If set, only return links whose Tags include this value.
        offset: Skip the first N results (for pagination).
    """
    filter_obj = None
    if tag_filter:
        filter_obj = {"property": "Tags", "multi_select": {"contains": tag_filter}}
    results = _query_all(
        NOTION_LINKS_DB_ID,
        filter=filter_obj,
        sorts=[{"property": "Saved On", "direction": "descending"}],
    )
    links = []
    for page in results[offset:offset + limit]:
        props = page["properties"]

        def title(p: str) -> str:
            t = props.get(p, {}).get("title", [])
            return t[0]["text"]["content"] if t else ""

        def text(p: str) -> str:
            r = props.get(p, {}).get("rich_text", [])
            return "".join(c["text"]["content"] for c in r) if r else ""

        def sel(p: str) -> str:
            s = props.get(p, {}).get("select")
            return s["name"] if s else ""

        def url(p: str) -> str:
            return props.get(p, {}).get("url") or ""

        def tags(p: str) -> list[str]:
            return [t["name"] for t in props.get(p, {}).get("multi_select", [])]

        def date_str(p: str) -> str:
            d = props.get(p, {}).get("date")
            return d["start"] if d else ""

        links.append({
            "title": title("Title"),
            "url": url("URL"),
            "category": sel("Category"),
            "summary": text("Summary"),
            "tags": tags("Tags"),
            "saved_on": date_str("Saved On"),
        })
    return links


def save_link(data: dict) -> str:
    """Save an analysed link to the Saved Links DB. Returns the new page ID."""
    response = _notion_call(
        _client.pages.create,
        parent={"data_source_id": NOTION_LINKS_DB_ID},
        properties={
            "Title": {"title": [{"text": {"content": data.get("title", "Untitled")}}]},
            "URL": {"url": data.get("url", "")},
            "Category": {"select": {"name": data.get("category", "Other")}},
            "Summary": {"rich_text": [{"text": {"content": data.get("summary", "")}}]},
            "Key Takeaways": {"rich_text": [{"text": {"content": data.get("key_takeaways", "")}}]},
            "Source": {"rich_text": [{"text": {"content": data.get("source", "")}}]},
            "Tags": {"multi_select": [{"name": tag} for tag in data.get("tags", [])]},
            "Saved On": {"date": {"start": date.today().isoformat()}},
        },
    )
    return response["id"]


# ─────────────────────────────────────────────────────────────────────────────
# RSS Sources DB
# ─────────────────────────────────────────────────────────────────────────────

def get_rss_sources(active_only: bool = True) -> list[dict]:
    """Return all RSS sources, optionally filtered to active only."""
    filter_obj = {"property": "Active", "checkbox": {"equals": True}} if active_only else None
    results = _query_all(NOTION_RSS_SOURCES_DB_ID, filter=filter_obj)
    sources = []
    for page in results:
        props = page["properties"]

        def title(p: str, props: dict = props) -> str:
            t = props.get(p, {}).get("title", [])
            return t[0]["text"]["content"] if t else ""

        def url(p: str, props: dict = props) -> str:
            return props.get(p, {}).get("url") or ""

        def sel(p: str, props: dict = props) -> str:
            s = props.get(p, {}).get("select")
            return s["name"] if s else ""

        def tags(p: str, props: dict = props) -> list[str]:
            return [t["name"] for t in props.get(p, {}).get("multi_select", [])]

        sources.append({
            "page_id": page["id"],
            "name": title("Name"),
            "url": url("URL"),
            "type": sel("Type"),
            "tags": tags("Tags"),
        })
    return sources


def add_rss_source(name: str, url: str, source_type: str, tags: list[str]) -> str:
    """Add a new source to the RSS Sources DB. Returns the new page ID."""
    response = _notion_call(
        _client.pages.create,
        parent={"data_source_id": NOTION_RSS_SOURCES_DB_ID},
        properties={
            "Name": {"title": [{"text": {"content": name}}]},
            "URL": {"url": url},
            "Type": {"select": {"name": source_type}},
            "Active": {"checkbox": True},
            "Tags": {"multi_select": [{"name": t} for t in tags]},
        },
    )
    return response["id"]


def update_rss_source_last_fetched(page_id: str) -> None:
    """Stamp the Last Fetched date on a source page to today."""
    _notion_call(
        _client.pages.update,
        page_id=page_id,
        properties={"Last Fetched": {"date": {"start": date.today().isoformat()}}},
    )


# ─────────────────────────────────────────────────────────────────────────────
# RSS Suggestions DB
# ─────────────────────────────────────────────────────────────────────────────

def get_suggestion_urls() -> set[str]:
    """Return the set of all URLs already saved in the Suggestions DB (for dedup)."""
    results = _query_all(NOTION_RSS_SUGGESTIONS_DB_ID)
    urls = set()
    for page in results:
        u = page["properties"].get("URL", {}).get("url")
        if u:
            urls.add(u)
    return urls


# ─────────────────────────────────────────────────────────────────────────────
# Tasks DB
# ─────────────────────────────────────────────────────────────────────────────

def add_task(task: str, project: str, notes: str = "", due: str | None = None) -> str:
    """Create a task in the Tasks DB with Status=To Do. Returns the new page ID."""
    today = date.today().isoformat()
    props: dict = {
        "Task": {"title": [{"text": {"content": task}}]},
        "Project": {"select": {"name": project}},
        "Status": {"select": {"name": "To Do"}},
        "Created": {"date": {"start": today}},
    }
    if notes:
        props["Notes"] = {"rich_text": [{"text": {"content": notes[:2000]}}]}
    if due:
        props["Due"] = {"date": {"start": due}}
    response = _notion_call(
        _client.pages.create,
        parent={"data_source_id": NOTION_TASKS_DB_ID},
        properties=props,
    )
    return response["id"]


def get_open_tasks(project: str | None = None, offset: int = 0, limit: int | None = None) -> list[dict]:
    """Return all To Do + In Progress tasks, optionally filtered by project."""
    filter_obj: dict = {
        "or": [
            {"property": "Status", "select": {"equals": "To Do"}},
            {"property": "Status", "select": {"equals": "In Progress"}},
        ]
    }
    if project:
        filter_obj = {
            "and": [
                filter_obj,
                {"property": "Project", "select": {"equals": project}},
            ]
        }
    results = _query_all(
        NOTION_TASKS_DB_ID,
        filter=filter_obj,
        sorts=[{"property": "Created", "direction": "ascending"}],
    )
    tasks = []
    for page in results:
        props = page["properties"]

        def title(p: str, props: dict = props) -> str:
            t = props.get(p, {}).get("title", [])
            return t[0]["text"]["content"] if t else ""

        def sel(p: str, props: dict = props) -> str:
            s = props.get(p, {}).get("select")
            return s["name"] if s else ""

        def date_str(p: str, props: dict = props) -> str:
            d = props.get(p, {}).get("date")
            return d["start"] if d else ""

        tasks.append({
            "page_id": page["id"],
            "task": title("Task"),
            "project": sel("Project"),
            "status": sel("Status"),
            "created": date_str("Created"),
            "due": date_str("Due"),
        })
    if offset or limit:
        end = (offset + limit) if limit else None
        tasks = tasks[offset:end]
    return tasks


def complete_task_by_match(match: str) -> dict | None:
    """Find the first open task whose title contains match (case-insensitive) and mark it Done.
    Returns the task dict if found, None otherwise."""
    tasks = get_open_tasks()
    match_lower = match.lower()
    for task in tasks:
        if match_lower in task["task"].lower():
            _notion_call(
                _client.pages.update,
                page_id=task["page_id"],
                properties={"Status": {"select": {"name": "Done"}}},
            )
            return task
    return None


def save_rss_suggestion(
    title: str,
    url: str,
    source_page_id: str,
    summary: str,
    score: int,
) -> str:
    """Save a scored item to the RSS Suggestions DB. Returns the new page ID."""
    response = _notion_call(
        _client.pages.create,
        parent={"data_source_id": NOTION_RSS_SUGGESTIONS_DB_ID},
        properties={
            "Title": {"title": [{"text": {"content": title[:255]}}]},
            "URL": {"url": url},
            "Source": {"relation": [{"id": source_page_id}]},
            "Summary": {"rich_text": [{"text": {"content": summary[:2000]}}]},
            "Relevance Score": {"number": score},
            "Date": {"date": {"start": date.today().isoformat()}},
            "Read": {"checkbox": False},
        },
    )
    return response["id"]


def log_application(company: str, role: str, doc_type: str) -> str | None:
    """Create a row in the Applications DB. Returns page_id, or None if DB not configured."""
    if not NOTION_APPLICATIONS_DB_ID:
        return None
    response = _notion_call(
        _client.pages.create,
        parent={"data_source_id": NOTION_APPLICATIONS_DB_ID},
        properties={
            "Company": {"title": [{"text": {"content": company}}]},
            "Role": {"rich_text": [{"text": {"content": role}}]},
            "Doc_Type": {"select": {"name": doc_type}},
            "Status": {"select": {"name": "Pending Follow-up"}},
            "Applied_Date": {"date": {"start": date.today().isoformat()}},
        },
    )
    return response["id"]


def get_pending_followups(days: int = 3) -> list[dict]:
    """Return applications with Status=Pending Follow-up applied more than `days` days ago."""
    if not NOTION_APPLICATIONS_DB_ID:
        return []
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    results = _query_all(
        NOTION_APPLICATIONS_DB_ID,
        filter={
            "and": [
                {"property": "Status", "select": {"equals": "Pending Follow-up"}},
                {"property": "Applied_Date", "date": {"on_or_before": cutoff}},
            ]
        },
        sorts=[{"property": "Applied_Date", "direction": "ascending"}],
    )
    apps = []
    for page in results:
        props = page["properties"]
        title_list = props.get("Company", {}).get("title") or []
        company = title_list[0]["text"]["content"] if title_list else "Unknown"
        rt = props.get("Role", {}).get("rich_text") or []
        role = rt[0]["text"]["content"] if rt else "Unknown"
        date_obj = props.get("Applied_Date", {}).get("date") or {}
        applied_date = date_obj.get("start", "")
        doc_select = props.get("Doc_Type", {}).get("select") or {}
        doc_type = doc_select.get("name", "")
        apps.append({
            "company": company,
            "role": role,
            "doc_type": doc_type,
            "applied_date": applied_date,
            "page_id": page["id"],
        })
    return apps


_VALID_FOOD_TAGS = {"biryani", "chaat", "thali", "sweets", "must-try", "breakfast", "snacks"}


def save_food_place(
    name: str,
    city: str,
    type_: str,
    area: str,
    famous_for: str,
    description: str,
    source_url: str,
    tags: list[str],
) -> str:
    """Create a new page in the Food Places DB. Returns the new page ID."""
    properties: dict = {
        "Name": {"title": [{"text": {"content": name[:255]}}]},
        "City": {"select": {"name": city}},
        "Type": {"select": {"name": type_}},
        "Date Added": {"date": {"start": date.today().isoformat()}},
    }
    if area:
        properties["Area"] = {"rich_text": [{"text": {"content": area[:500]}}]}
    if famous_for:
        properties["Famous For"] = {"rich_text": [{"text": {"content": famous_for[:500]}}]}
    if description:
        properties["Description"] = {"rich_text": _split_rich_text(description[:2000])}
    if source_url:
        properties["Source URL"] = {"url": source_url}
    safe_tags = [t for t in tags if t in _VALID_FOOD_TAGS]
    if safe_tags:
        properties["Tags"] = {"multi_select": [{"name": t} for t in safe_tags]}

    response = _notion_call(
        _client.pages.create,
        parent={"data_source_id": NOTION_FOOD_DB_ID},
        properties=properties,
    )
    return response["id"]


def get_food_places(city: str | None = None, type_: str | None = None, area: str | None = None, limit: int = 5) -> list[dict]:
    """Query Food Places DB with optional city/type/area filters. Returns randomly shuffled results."""
    filters = []
    if city:
        filters.append({"property": "City", "select": {"equals": city}})
    if type_:
        filters.append({"property": "Type", "select": {"equals": type_}})
    if area:
        filters.append({"property": "Area", "rich_text": {"contains": area}})

    query_filter = None
    if len(filters) == 1:
        query_filter = filters[0]
    elif len(filters) > 1:
        query_filter = {"and": filters}

    results = _query_all(NOTION_FOOD_DB_ID, filter=query_filter)

    places = []
    for page in results:
        props = page["properties"]
        title_list = props.get("Name", {}).get("title") or []
        name = title_list[0]["text"]["content"] if title_list else ""
        if not name:
            continue
        city_val = (props.get("City", {}).get("select") or {}).get("name", "")
        type_val = (props.get("Type", {}).get("select") or {}).get("name", "")
        area_rt = props.get("Area", {}).get("rich_text") or []
        area = area_rt[0]["text"]["content"] if area_rt else ""
        famous_rt = props.get("Famous For", {}).get("rich_text") or []
        famous_for = famous_rt[0]["text"]["content"] if famous_rt else ""
        desc_rt = props.get("Description", {}).get("rich_text") or []
        description = " ".join(c["text"]["content"] for c in desc_rt)
        source_url = props.get("Source URL", {}).get("url") or ""
        tags = [t["name"] for t in (props.get("Tags", {}).get("multi_select") or [])]
        places.append({
            "name": name,
            "city": city_val,
            "type": type_val,
            "area": area,
            "famous_for": famous_for,
            "description": description,
            "source_url": source_url,
            "tags": tags,
        })

    random.shuffle(places)
    return places[:limit]


def get_job_companies(level: str | None = None, status: str | None = None, limit: int = 10) -> list[dict]:
    """Query Job Search Companies DB. Returns up to limit results."""
    if not NOTION_JOB_COMPANIES_DB_ID:
        return []

    filters = []
    if level:
        filters.append({"property": "Level", "select": {"equals": level}})
    if status:
        filters.append({"property": "Status", "select": {"equals": status}})

    query_filter = None
    if len(filters) == 1:
        query_filter = filters[0]
    elif len(filters) > 1:
        query_filter = {"and": filters}

    results = _query_all(NOTION_JOB_COMPANIES_DB_ID, filter=query_filter)

    companies = []
    for page in results:
        props = page["properties"]
        title_list = props.get("Company", {}).get("title") or []
        name = title_list[0]["text"]["content"] if title_list else ""
        if not name:
            continue
        level_val = (props.get("Level", {}).get("select") or {}).get("name", "")
        status_val = (props.get("Status", {}).get("select") or {}).get("name", "Not Started")
        stage_rt = props.get("Stage", {}).get("rich_text") or []
        stage = stage_rt[0]["text"]["content"] if stage_rt else ""
        hq_rt = props.get("HQ", {}).get("rich_text") or []
        hq = hq_rt[0]["text"]["content"] if hq_rt else ""
        why_rt = props.get("Why It Fits", {}).get("rich_text") or []
        why = why_rt[0]["text"]["content"] if why_rt else ""
        companies.append({
            "name": name,
            "level": level_val,
            "status": status_val,
            "stage": stage,
            "hq": hq,
            "why": why,
        })
        if len(companies) >= limit:
            break

    return companies


def get_active_applications() -> list[dict]:
    """Return companies in the pipeline (not Not Started, not Rejected)."""
    if not NOTION_JOB_COMPANIES_DB_ID:
        return []
    inactive = {"Not Started", "Rejected"}
    results = _query_all(NOTION_JOB_COMPANIES_DB_ID)
    active = []
    for page in results:
        props = page["properties"]
        title_list = props.get("Company", {}).get("title") or []
        name = title_list[0]["text"]["content"] if title_list else ""
        if not name:
            continue
        status = (props.get("Status", {}).get("select") or {}).get("name", "Not Started")
        if status in inactive:
            continue
        active.append({"name": name, "status": status})
    return active
