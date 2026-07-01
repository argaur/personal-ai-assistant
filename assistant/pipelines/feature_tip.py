"""Daily Feature of the Day tip for the morning brief.

Picks from the full handler registry, weighted toward least-used features
(using Memory OS usage counts), then asks Claude Haiku to write a short
contextual tutorial with examples and a today-specific nudge.
"""
import random
import anthropic
from config import ANTHROPIC_API_KEY

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

# ── Feature registry ──────────────────────────────────────────────────────────
# Each entry: trigger, desc (what it does), examples (2-3 concrete commands)

_REGISTRY: list[dict] = [
    {
        "trigger": "#think",
        "desc": "Structured decision-making: Problem → Options → Recommendation. Logs each session to Obsidian monthly file and injects top 3 relevant past decisions as context before each call.",
        "examples": ["#think Should I take this PM role or stay?", "#think How to prioritise between two product areas this quarter"],
    },
    {
        "trigger": "#capture",
        "desc": "Timestamped bullet saved to Obsidian Life Logs + Notion Captures DB. Tags extracted from #words in the text. Good for fleeting thoughts, meeting notes, sparks.",
        "examples": ["#capture Had insight about PLG and retention curves #pm", "#capture Ananya raised a good point about onboarding — follow up #work"],
    },
    {
        "trigger": "#note",
        "desc": "Appends text to today's daily note file in Obsidian. Different from #capture: no Notion sync, just a running daily log.",
        "examples": ["#note Realised the drop is at step 3 of onboarding", "#note Book rec: The Mom Test — from Priya"],
    },
    {
        "trigger": "#journal",
        "desc": "Saves a dated journal entry to Obsidian under Journals/YYYY-MM-DD. Best for end-of-day reflections or longer thoughts.",
        "examples": ["#journal Reflected on the Zomato interview — underestimated system design", "#journal Feeling energised after the product review session today"],
    },
    {
        "trigger": "#idea",
        "desc": "Saves a raw LinkedIn post idea to Notion Post Ideas DB. Auto-refined to Hook / Body / Closer schema. Supports reference URL — stripped from text, saved as Reference_URL field.",
        "examples": ["#idea Lessons from shipping to 5000 users with a 2-person team", "#idea Why most PM interview prep fails https://relevant-article.com"],
    },
    {
        "trigger": "#post",
        "desc": "Generates a LinkedIn post with a type picker (Humor / Building / Engagement / Learning / Career Signal / Auto). Or search by keyword to target a specific idea.",
        "examples": ["#post", "#post retention funnel", "#post building"],
    },
    {
        "trigger": "#mine",
        "desc": "Runs the newsletter pipeline for last 7 days, then mines Obsidian notes → pushes new refined ideas to Notion Post Ideas DB. One command to fill the content pipeline.",
        "examples": ["#mine"],
    },
    {
        "trigger": "#done",
        "desc": "Marks the latest Scheduled LinkedIn draft as Published. Use after you post manually on LinkedIn to keep the pipeline state clean.",
        "examples": ["#done"],
    },
    {
        "trigger": "#skip",
        "desc": "Discards the last Scheduled idea without posting, unlocking the queue for a fresh pick next time you run #post.",
        "examples": ["#skip"],
    },
    {
        "trigger": "#scan",
        "desc": "Pulls Gmail newsletters from last 7 days and produces a relevance-scored digest via Claude. Surfaces the best content from your inbox without reading everything.",
        "examples": ["#scan"],
    },
    {
        "trigger": "#links",
        "desc": "Reviews your saved web links from Notion. Filter by count or tag. Supports More › pagination to browse further back.",
        "examples": ["#links", "#links 5", "#links #pm", "#links #ai"],
    },
    {
        "trigger": "#rss",
        "desc": "Manage RSS/Reddit/Twitter sources for daily scoring. Auto-discovers feed URLs from website homepages. Daily cron scores and sends top 5 picks at 07:30 UTC.",
        "examples": ["#rss add https://lenny.substack.com rss #pm", "#rss add r/ProductManagement reddit", "#rss list"],
    },
    {
        "trigger": "#task",
        "desc": "Adds a task with triple-write: Notion Tasks DB + Obsidian project file + Google Tasks. Supports list (with More › pagination) and done subcommands.",
        "examples": ["#task work Prepare Q3 review deck", "#task done Q3", "#task list", "#task list telegram-bot"],
    },
    {
        "trigger": "#remind",
        "desc": "Sets a Google Tasks reminder with natural language time parsing. IST-aware, future-biased. Also triggered automatically when you type reminder intent in plain language.",
        "examples": ["#remind call Priya at 6pm", "#remind submit expense report tomorrow morning", "#remind review the PRD on Friday"],
    },
    {
        "trigger": "#cal",
        "desc": "Shows Google Calendar events for today or this week, enriched with contact names from Google Contacts.",
        "examples": ["#cal", "#cal today", "#cal week"],
    },
    {
        "trigger": "#drive",
        "desc": "Searches Google Drive files by name, or shows files modified in the last 24 hours. Useful for finding docs you were just working on.",
        "examples": ["#drive pitch deck", "#drive Q3 OKR", "#drive recent"],
    },
    {
        "trigger": "#search",
        "desc": "Drill-down search across all Notion DBs via Haiku intent detection and inline keyboard filters. DBs: Food, Links, Tasks, Applications, Post Ideas, Target Companies.",
        "examples": ["#search PM articles about retention", "#search Jaipur cafes", "#search tasks work"],
    },
    {
        "trigger": "#food",
        "desc": "Random food place recommendations from 153+ curated Jaipur places. Filter by city and type. Supports More › for fresh picks.",
        "examples": ["#food", "#food jaipur street food", "#food jaipur cafe", "#food jaipur bar"],
    },
    {
        "trigger": "#apply",
        "desc": "Paste a JD → 6-block fit score (with GO/NO-GO) → inline keyboard to generate Cold Email, Cover Letter, Resume Bullets, or Salary Script. Logs to Notion Applications DB.",
        "examples": ["#apply <paste full JD text>"],
    },
    {
        "trigger": "#jd",
        "desc": "Full interview prep from a JD: role breakdown, salary check against 24 LPA floor, likely questions, STAR stories, GO/NO-GO assessment. Works with text or file attachment.",
        "examples": ["#jd <paste JD text>", "Send a .txt/.pdf file with caption: #jd"],
    },
    {
        "trigger": "#hunt",
        "desc": "Job hunt strategy summary + 3 personalised priorities based on your active applications and company pipeline status.",
        "examples": ["#hunt"],
    },
    {
        "trigger": "#followup",
        "desc": "Lists job applications with Status = Pending Follow-up that were sent more than 3 days ago. Helps keep the pipeline moving.",
        "examples": ["#followup"],
    },
    {
        "trigger": "#career",
        "desc": "Appends a dated career log entry to Obsidian under Career/log.md. Use #career setup once to initialise the folder with your current role.",
        "examples": ["#career Shipped pagination for 3 bot handlers", "#career setup Acme 'Senior PM' 2026-06"],
    },
    {
        "trigger": "#gh",
        "desc": "Shows open GitHub PRs and commits pushed in the last 24 hours across your repos.",
        "examples": ["#gh"],
    },
    {
        "trigger": "#status",
        "desc": "Shows bot service health: uptime, last cron run times, systemd status for linkedin-bot and hermes-bot.",
        "examples": ["#status"],
    },
    {
        "trigger": "#reauth",
        "desc": "Sends pre-formatted GWS re-auth instructions to Telegram. Run when the auth-check alert fires (~weekly). The token powers Calendar, Tasks, Drive, Gmail, and Contacts.",
        "examples": ["#reauth"],
    },
]

_TIP_SYSTEM = """\
You are writing the "Feature of the Day" section for a personal Telegram bot morning brief.
The user is a senior PM who built this bot but often forgets features exist and uses only a few.
Be specific, practical, and brief. Reference real PM scenarios.
"""

_TIP_PROMPT = """\
Feature: {trigger}
What it does: {desc}
Example commands:
{examples}
{context_block}
Write a tip in exactly this format — no headers, no extra lines:

{trigger} — <what it does in ≤10 words>

How to use:
{examples_formatted}

Try today: <one concrete nudge — under 25 words, grounded in the context if available>
"""


def _pick(used_counts: dict) -> dict:
    """Pick a feature weighted toward least-used (weight = 1 / (count+1))."""
    weights = [1.0 / (used_counts.get(f["trigger"], 0) + 1) for f in _REGISTRY]
    return random.choices(_REGISTRY, weights=weights, k=1)[0]


def generate(used_counts: dict | None = None, recent_topics: list | None = None,
             last_application: dict | None = None) -> str:
    """Pick a feature and generate a contextual tip via Haiku. Returns plain text."""
    used_counts = used_counts or {}
    recent_topics = recent_topics or []
    feature = _pick(used_counts)

    context_parts = []
    if recent_topics:
        context_parts.append(f"User's recent topics: {', '.join(recent_topics[:3])}")
    if last_application:
        context_parts.append(
            f"Last job application: {last_application.get('company', '')} — {last_application.get('role', '')}"
        )
    context_block = ("Context:\n" + "\n".join(context_parts)) if context_parts else ""

    examples_formatted = "\n".join(f"  • {ex}" for ex in feature["examples"])

    prompt = _TIP_PROMPT.format(
        trigger=feature["trigger"],
        desc=feature["desc"],
        examples="\n".join(f"  {ex}" for ex in feature["examples"]),
        context_block=context_block,
        examples_formatted=examples_formatted,
    )

    try:
        response = _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=200,
            system=_TIP_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text.strip()
    except Exception as e:
        # Fallback: static tip without Haiku
        return (
            f"{feature['trigger']} — {feature['desc'][:80]}\n\n"
            f"How to use:\n{examples_formatted}"
        )
