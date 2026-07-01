import os
import re
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")


def _vault_path() -> Path:
    vault = os.getenv("OBSIDIAN_VAULT_PATH")
    if not vault:
        raise EnvironmentError("OBSIDIAN_VAULT_PATH not set in .env")
    return Path(vault)


def save_newsletter_insights(results: list[dict], date: str = None) -> Path:
    """
    Write analyzed newsletter results to Obsidian Knowledge Bank.
    Saves to: Knowledge/Newsletter Insights/YYYY-MM.md (monthly file)
    Each run appends a dated section (### YYYY-MM-DD) to the monthly file.
    Returns the path of the file written.
    """
    now = datetime.now()
    if not date:
        date = now.strftime("%Y-%m-%d")

    month_key = date[:7]  # e.g. "2026-03"
    output_dir = _vault_path() / "Knowledge" / "Newsletter Insights"
    output_dir.mkdir(parents=True, exist_ok=True)

    file_path = output_dir / f"{month_key}.md"

    # Build content blocks for each newsletter, grouped under a date header
    blocks = []
    for r in results:
        sender = r.get("from", "")
        source_email = re.search(r'<(.+?)>', sender)
        source_email = source_email.group(1) if source_email else sender

        lines = [
            f"#### {r.get('subject', '(no subject)')}",
            f"**Source:** {source_email}",
            f"**Relevance:** {r.get('relevance_score', '?')}/10 — {r.get('relevance_reason', '')}",
            f"**Summary:** {r.get('summary', '')}",
            "",
        ]

        if r.get("insights"):
            lines.append("**Insights**")
            for insight in r["insights"]:
                lines.append(f"- {insight}")
            lines.append("")

        if r.get("data_points"):
            dp = [d for d in r["data_points"] if d.strip()]
            if dp:
                lines.append("**Data Points**")
                for dp_item in dp:
                    lines.append(f"- {dp_item}")
                lines.append("")

        if r.get("tags"):
            lines.append(f"**Tags:** {', '.join(r['tags'])}")
            lines.append("")

        blocks.append("\n".join(lines))

    day_section = f"### {date}\n\n" + "\n---\n\n".join(blocks)

    if file_path.exists():
        with open(file_path, "a", encoding="utf-8") as f:
            f.write(f"\n---\n\n{day_section}")
    else:
        month_label = now.strftime("%B %Y")
        header = f"# Newsletter Insights — {month_label}\n\n"
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(header)
            f.write(day_section)

    return file_path
