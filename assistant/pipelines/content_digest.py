from datetime import datetime, timezone

from integrations import gws, telegram
from pipelines import rss_feed


def run() -> None:
    today = datetime.now(timezone.utc).strftime("%a %d %b")
    sections: list[str] = []

    # Newsletters
    try:
        items = gws.gmail_digest(days=1)
        relevant = sorted(
            [i for i in items if i.get("relevance_score", 0) >= 6],
            key=lambda x: x.get("relevance_score", 0),
            reverse=True,
        )[:5]

        if relevant:
            lines = ["NEWSLETTERS"]
            for item in relevant:
                subject = item.get("subject", "").strip()
                score = item.get("relevance_score", 0)
                summary = item.get("summary", "").strip()
                insights = item.get("insights", [])

                lines.append(f"[{score}/10] {subject}")
                if summary:
                    lines.append(summary)
                if insights:
                    for insight in insights[:3]:
                        lines.append(f"  • {insight}")
            sections.append("\n".join(lines))
        else:
            sections.append("NEWSLETTERS\nNothing relevant today (score < 6).")
    except Exception as e:
        sections.append(f"NEWSLETTERS\nUnavailable ({e})")

    # RSS picks — fetch fresh, save to Notion, don't send standalone
    try:
        top_rss = rss_feed.run(send=False)
        if top_rss:
            lines = ["RSS PICKS"]
            for i, item in enumerate(top_rss, 1):
                raw_title = item.get("title", "")
                title = (raw_title[:77] + "...") if len(raw_title) > 80 else raw_title
                score = item.get("score", "?")
                source = item.get("source_name", "")
                url = item.get("url", "")
                lines.append(f"{i}. [{score}/10] {title}\n   {source} — {url}")
            sections.append("\n".join(lines))
        else:
            sections.append("RSS PICKS\nNothing above relevance threshold today.")
    except Exception as e:
        sections.append(f"RSS PICKS\nUnavailable ({e})")

    header = f"CONTENT DIGEST — {today}"
    message = header + "\n\n" + "\n\n".join(sections)
    try:
        telegram.send_long_sync(message)
        print("Content digest sent.")
    except Exception as e:
        print(f"Content digest: failed to send ({e})")
        raise
