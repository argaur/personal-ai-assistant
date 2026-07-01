import base64
from typing import Optional
from googleapiclient.discovery import build
from .auth import get_credentials


def _service():
    return build("gmail", "v1", credentials=get_credentials())


def list_messages(query: str = "", max_results: int = 10) -> list[dict]:
    """Search Gmail and return a list of message summaries."""
    svc = _service()
    result = svc.users().messages().list(
        userId="me", q=query, maxResults=max_results
    ).execute()
    messages = result.get("messages", [])
    return messages


def get_message(message_id: str) -> dict:
    """Fetch full message by ID and return parsed fields."""
    svc = _service()
    msg = svc.users().messages().get(
        userId="me", id=message_id, format="full"
    ).execute()

    headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}
    body = _extract_body(msg["payload"])

    return {
        "id": msg["id"],
        "subject": headers.get("Subject", "(no subject)"),
        "from": headers.get("From", ""),
        "date": headers.get("Date", ""),
        "snippet": msg.get("snippet", ""),
        "body": body,
        "labels": msg.get("labelIds", []),
        "list_unsubscribe": headers.get("List-Unsubscribe", ""),
        "list_id": headers.get("List-ID", ""),
        "precedence": headers.get("Precedence", ""),
    }


def scan_newsletters(days: int = 1, max_results: int = 20) -> list[dict]:
    """
    Scan recent emails and return those that look like newsletters.
    Uses header signals: List-Unsubscribe, known subject patterns.
    """
    query = f"newer_than:{days}d"
    messages = list_messages(query=query, max_results=max_results)

    newsletters = []
    for m in messages:
        full = get_message(m["id"])
        if _is_newsletter(full):
            newsletters.append(full)

    return newsletters


def _is_newsletter(msg: dict) -> bool:
    """
    Two-pass filter:
    1. Must have a positive newsletter signal (List-Unsubscribe header, known sender, or subject pattern)
    2. Must not match any negative/exclusion signals (job portals, transactional, OTP)
    """
    subject = msg.get("subject", "").lower()
    sender = msg.get("from", "").lower()
    has_unsubscribe = bool(msg.get("list_unsubscribe") or msg.get("list_id"))
    precedence = msg.get("precedence", "").lower()

    # ── Negative filters (exclude these even if they have unsubscribe headers) ──
    job_domains = [
        "naukri.com", "linkedin.com", "indeed.com", "shine.com",
        "monster.com", "foundit.in", "instahyre.com", "cutshort.io",
        "hirist.com", "iimjobs.com", "wellfound.com", "angellist.com",
    ]
    bank_domains = [
        "sbicard.com", "hdfcbank.com", "axisbank.com", "icicibank.com",
        "kotakbank.com", "yesbank.in", "paytm.com", "phonepe.com",
        "amazon.in", "flipkart.com",
    ]
    noise_domains = [
        "github.com", "notifications.github.com",  # github alerts
        "zerodha.com", "groww.in", "angelbroking.com", "upstox.com",  # trading
    ]
    job_keywords = [
        "job alert", "new job", "jobs for you", "apply now", "hiring",
        "recruiter", "vacancy", "opening", "job opening", "job opportunity",
    ]
    transactional_keywords = [
        "otp", "verification code", "order confirmed", "order placed",
        "payment", "invoice", "receipt", "transaction", "your booking",
        "your ticket", "flight", "hotel booking",
        "balance", "statement", "portfolio", "securities",
    ]
    noise_subject_keywords = [
        # sports
        "vs ", " v ", "match", "cricket", "ipl", "football", "premier league",
        "champions league", "team news", "fixture",
        # course/certification marketing
        "ready to scale", "lead the transformation", "enroll now", "certification",
        "get certified", "upskill", "bootcamp", "cohort starts",
        # github notifications
        "pushed to", "pull request", "api key", "exposed on", "dependabot",
        "security alert", "vulnerability",
    ]

    if any(d in sender for d in job_domains):
        return False
    if any(d in sender for d in bank_domains):
        return False
    if any(d in sender for d in noise_domains):
        return False
    if any(kw in subject for kw in noise_subject_keywords):
        return False
    if any(kw in subject for kw in job_keywords):
        return False
    if any(kw in subject for kw in transactional_keywords):
        return False

    # ── Positive filters ──
    newsletter_domains = [
        "substack.com", "beehiiv.com", "mailchimp.com", "convertkit.com",
        "campaign-archive.com", "sendgrid.net", "klaviyo.com", "constantcontact.com",
        "hubspot.com", "ghost.io", "buttondown.email",
    ]
    newsletter_subject_keywords = [
        "digest", "weekly", "roundup", "newsletter", "issue #", "edition",
        "daily brief", "morning brief", "what's new", "this week in",
        "reads", "dispatch", "bulletin",
    ]

    if any(d in sender for d in newsletter_domains):
        return True
    if any(kw in subject for kw in newsletter_subject_keywords):
        return True
    if has_unsubscribe:
        return True

    return False


def _extract_body(payload: dict) -> str:
    """Recursively extract plain text body from message payload."""
    if payload.get("mimeType") == "text/plain":
        data = payload.get("body", {}).get("data", "")
        if data:
            return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")

    for part in payload.get("parts", []):
        result = _extract_body(part)
        if result:
            return result

    return ""
