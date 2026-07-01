import asyncio
import io
import logging

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations import story_bank
from pipelines import jd_prep

logger = logging.getLogger(__name__)

_MAX_CHUNK = 4000
_SUPPORTED_EXTS = (".txt", ".pdf", ".docx")


def _split(text: str) -> list[str]:
    """Split text into ≤4000-char chunks on newline boundaries."""
    if len(text) <= _MAX_CHUNK:
        return [text]

    chunks = []
    current = []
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


def _extract_text(buf: io.BytesIO, filename: str) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(buf)
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    if name.endswith(".docx"):
        from docx import Document
        doc = Document(buf)
        return "\n".join(p.text for p in doc.paragraphs).strip()
    # .txt fallback
    return buf.getvalue().decode("utf-8", errors="replace").strip()


class JdHandler(BaseHandler):
    trigger = "#jd"
    description = "Interview prep guide for a job description — paste inline or upload a .txt / .pdf / .docx file with caption `#jd`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message

        # --- Extract JD text ---
        if message.document:
            doc = message.document
            fname = doc.file_name or ""
            if not any(fname.lower().endswith(ext) for ext in _SUPPORTED_EXTS):
                await message.reply_text(
                    f"Unsupported file type. Send a .txt, .pdf, or .docx file with caption #jd."
                )
                return
            await message.reply_text("Analyzing JD...")
            tg_file = await context.bot.get_file(doc.file_id)
            buf = io.BytesIO()
            await tg_file.download_to_memory(buf)
            buf.seek(0)
            jd_text = _extract_text(buf, fname)
        else:
            # Text message path
            jd_text = message.text.strip()[len(self.trigger):].strip()
            if not jd_text:
                await message.reply_text(
                    "Please paste a job description after #jd, or upload a .txt / .pdf / .docx file with caption #jd."
                )
                return
            await message.reply_text("Analyzing JD...")

        if not jd_text:
            await message.reply_text("Could not extract text from the file. Try pasting the JD directly.")
            return

        try:
            result = jd_prep.analyze(jd_text)
        except Exception as e:
            await message.reply_text(f"JD analysis failed: {e}")
            return

        # Extract and persist STAR stories — non-fatal if it fails
        try:
            stories = await asyncio.to_thread(jd_prep.extract_stories, result)
            await asyncio.to_thread(story_bank.append_stories, stories)
        except Exception:
            logger.exception("STAR story extraction failed (non-fatal)")

        for chunk in _split(result):
            await message.reply_text(chunk)
