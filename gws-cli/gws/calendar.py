from datetime import datetime, timezone
from googleapiclient.discovery import build
from .auth import get_credentials


def _service():
    return build("calendar", "v3", credentials=get_credentials())


def list_events(days: int = 1, max_results: int = 20, calendar_id: str = "primary") -> list[dict]:
    """List upcoming events within the next N days."""
    svc = _service()
    now = datetime.now(timezone.utc)

    from datetime import timedelta
    time_min = now.isoformat()
    time_max = (now + timedelta(days=days)).isoformat()

    result = svc.events().list(
        calendarId=calendar_id,
        timeMin=time_min,
        timeMax=time_max,
        maxResults=max_results,
        singleEvents=True,
        orderBy="startTime",
    ).execute()

    events = result.get("items", [])
    return [_parse_event(e) for e in events]


def list_calendars() -> list[dict]:
    """List all calendars accessible by the user."""
    svc = _service()
    result = svc.calendarList().list().execute()
    return [
        {"id": c["id"], "name": c["summary"], "primary": c.get("primary", False)}
        for c in result.get("items", [])
    ]


def _parse_event(event: dict) -> dict:
    start = event.get("start", {})
    end = event.get("end", {})
    return {
        "id": event["id"],
        "title": event.get("summary", "(no title)"),
        "start": start.get("dateTime", start.get("date", "")),
        "end": end.get("dateTime", end.get("date", "")),
        "location": event.get("location", ""),
        "description": event.get("description", ""),
        "attendees": [a["email"] for a in event.get("attendees", [])],
        "link": event.get("htmlLink", ""),
    }
