import json
from datetime import datetime
from pathlib import Path

_STATE_FILE = Path(__file__).parent.parent / "state.json"


def get_last_newsletter_run() -> datetime | None:
    if not _STATE_FILE.exists():
        return None
    data = json.loads(_STATE_FILE.read_text())
    ts = data.get("last_newsletter_run")
    return datetime.fromisoformat(ts) if ts else None


def set_last_newsletter_run(dt: datetime = None) -> None:
    data = {}
    if _STATE_FILE.exists():
        data = json.loads(_STATE_FILE.read_text())
    data["last_newsletter_run"] = (dt or datetime.now()).isoformat()
    _STATE_FILE.write_text(json.dumps(data, indent=2))
