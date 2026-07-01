from __future__ import annotations

import asyncio
import logging

try:
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
    from telegram.ext import ContextTypes
    from bot.handlers.base import BaseHandler
except ImportError:  # pragma: no cover — telegram not installed in test env
    InlineKeyboardButton = None  # type: ignore[assignment,misc]
    InlineKeyboardMarkup = None  # type: ignore[assignment,misc]
    Update = None  # type: ignore[assignment,misc]
    ContextTypes = None  # type: ignore[assignment,misc]
    BaseHandler = object  # type: ignore[assignment,misc]

from integrations import notion
from integrations.state import track_application
from pipelines import apply_pipeline

logger = logging.getLogger(__name__)

_DOC_LABELS = {
    "email": "Cold Email",
    "cover_letter": "Cover Letter",
    "bullets": "Resume Bullets",
    "salary_script": "Salary Script",
}

_CALLBACK_PREFIX = "apply:"


_MAX_CHUNK = 4000


def _split(text: str) -> list[str]:
    if len(text) <= _MAX_CHUNK:
        return [text]
    chunks = []
    current: list[str] = []
    current_len = 0
    for line in text.splitlines(keepends=True):
        if current_len + len(line) > _MAX_CHUNK and current:
            chunks.append("".join(current))
            current = []
            current_len = 0
        current.append(line)
        current_len += len(line)
    if current:
        chunks.append("".join(current))
    return chunks


def _format_fit_card(fit: dict) -> str:
    lines = ["Fit Assessment\n"]

    role = fit.get("role_title", "Unknown")
    company = fit.get("company_name", "Unknown")
    lines.append(f"Role: {role} at {company}")

    archetype = fit.get("archetype", "")
    if archetype:
        lines.append(f"Archetype: {archetype}")

    score = fit.get("score", "?")
    blocks = fit.get("blocks", {})
    if blocks:
        flags = blocks.get("red_flags", 0)
        flag_str = f"  Flags: {flags}" if flags else ""
        lines.append(
            f"Score: {score}/10  "
            f"CV: {blocks.get('cv_match', '?')}  "
            f"Dir: {blocks.get('north_star', '?')}  "
            f"Comp: {blocks.get('comp', '?')}  "
            f"Culture: {blocks.get('culture', '?')}"
            f"{flag_str}"
        )
    else:
        lines.append(f"Score: {score}/10")

    legitimacy = fit.get("legitimacy", "")
    if legitimacy:
        notes = fit.get("legitimacy_notes", "")
        suffix = f" — {notes}" if notes else ""
        lines.append(f"\nLegitimacy: {legitimacy}{suffix}")

    comp = fit.get("comp_estimate", "")
    if comp and comp != "Not disclosed":
        lines.append(f"Comp estimate: {comp}")

    strengths = fit.get("strengths", [])
    strengths_str = "\n".join(f"  + {s}" for s in strengths) or "  (none identified)"
    gaps = fit.get("gaps", [])
    gaps_str = "\n".join(f"  - {g}" for g in gaps) or "  (none identified)"
    lines.append(f"\nStrengths:\n{strengths_str}")
    lines.append(f"\nGaps:\n{gaps_str}")

    rec_key = fit.get("recommended_doc_type", "email")
    rec_label = _DOC_LABELS.get(rec_key, "Cold Email")

    outreach = fit.get("outreach")
    if outreach:
        lines.append(
            f"\nOutreach Strategy:\n"
            f"  → Message: {outreach.get('target_title', '—')}\n"
            f"  → Lead with: {outreach.get('lead_with', '—')}\n"
            f"  → Tone: {outreach.get('tone', '—')}\n"
            f"  → Hook: \"{outreach.get('hook', '—')}\""
        )

    lines.append(f"\nRecommended: {rec_label}")
    lines.append("Pick a document to generate:")
    return "\n".join(lines)


def _keyboard(used: str | None = None) -> InlineKeyboardMarkup:
    def _label(key: str) -> str:
        label = _DOC_LABELS[key]
        return f"✓ {label}" if key == used else label

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(_label("email"), callback_data=f"{_CALLBACK_PREFIX}email"),
            InlineKeyboardButton(_label("cover_letter"), callback_data=f"{_CALLBACK_PREFIX}cover_letter"),
        ],
        [
            InlineKeyboardButton(_label("bullets"), callback_data=f"{_CALLBACK_PREFIX}bullets"),
            InlineKeyboardButton(_label("salary_script"), callback_data=f"{_CALLBACK_PREFIX}salary_script"),
        ],
    ])


class ApplyHandler(BaseHandler):
    trigger = "#apply"
    description = "Generate a job application document — paste the JD text after #apply"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        context.user_data.pop("apply_jd", None)
        context.user_data.pop("apply_fit", None)
        jd_text = message.text.strip()[len(self.trigger):].strip()

        if not jd_text:
            await message.reply_text(
                "Paste the job description after #apply.\n\nExample:\n#apply Senior PM at Acme Corp..."
            )
            return

        await message.reply_text("Scoring fit...")

        try:
            fit = await asyncio.to_thread(apply_pipeline.score_fit, jd_text)
        except Exception as e:
            await message.reply_text(f"Fit scoring failed: {e}")
            return

        context.user_data["apply_jd"] = jd_text
        context.user_data["apply_fit"] = fit

        await message.reply_text(_format_fit_card(fit), reply_markup=_keyboard())


async def apply_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle inline keyboard button taps for #apply doc type selection."""
    query = update.callback_query
    await query.answer()

    if not query.data.startswith(_CALLBACK_PREFIX):
        return

    doc_type = query.data[len(_CALLBACK_PREFIX):]
    jd_text = context.user_data.get("apply_jd")
    fit = context.user_data.get("apply_fit", {})

    if not jd_text:
        await query.edit_message_text("Session expired. Send #apply again with the JD.")
        return

    doc_label = _DOC_LABELS.get(doc_type, doc_type)
    await query.edit_message_reply_markup(reply_markup=_keyboard(used=doc_type))
    await query.message.reply_text(f"Generating {doc_label}...")

    try:
        if doc_type == "salary_script":
            doc = await asyncio.to_thread(apply_pipeline.generate_salary_script, jd_text, fit)
        else:
            doc = await asyncio.to_thread(apply_pipeline.generate_doc, jd_text, doc_type)
    except Exception as e:
        await query.edit_message_text(f"Generation failed: {e}")
        return

    if doc_type != "salary_script":
        try:
            await asyncio.to_thread(
                apply_pipeline.save_application,
                fit.get("company_name", "unknown"),
                fit.get("role_title", "unknown"),
                doc_type,
                doc,
            )
            await asyncio.to_thread(
                notion.log_application,
                fit.get("company_name", "unknown"),
                fit.get("role_title", "unknown"),
                doc_type,
            )
            await asyncio.to_thread(
                track_application,
                fit.get("company_name", ""),
                fit.get("role_title", ""),
            )
        except Exception:
            logger.exception("Application save/log failed (non-fatal)")

    for chunk in _split(doc):
        await query.message.reply_text(chunk)
