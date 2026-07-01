from datetime import datetime, timezone, timedelta
from googleapiclient.discovery import build
from .auth import get_credentials


def _service():
    return build("drive", "v3", credentials=get_credentials())


def search_files(query: str, max_results: int = 5) -> list[dict]:
    """Search Drive for files matching query, ordered by most recently modified."""
    svc = _service()
    q = f"name contains '{query}' and trashed = false" if query else "trashed = false"
    result = svc.files().list(
        q=q,
        pageSize=max_results,
        orderBy="modifiedTime desc",
        fields="files(name,webViewLink,mimeType,modifiedTime)",
    ).execute()
    return [_parse(f) for f in result.get("files", [])]


def recent_files(max_results: int = 5) -> list[dict]:
    """Return files modified in the last 24 hours."""
    svc = _service()
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    result = svc.files().list(
        q=f"modifiedTime > '{cutoff}' and trashed = false",
        pageSize=max_results,
        orderBy="modifiedTime desc",
        fields="files(name,webViewLink,mimeType,modifiedTime)",
    ).execute()
    return [_parse(f) for f in result.get("files", [])]


def _parse(f: dict) -> dict:
    return {
        "name": f.get("name", ""),
        "url": f.get("webViewLink", ""),
        "mimeType": f.get("mimeType", ""),
        "modifiedTime": f.get("modifiedTime", ""),
    }
