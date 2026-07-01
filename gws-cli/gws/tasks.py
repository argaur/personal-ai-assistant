from datetime import date
from googleapiclient.discovery import build
from .auth import get_credentials


def _service():
    return build("tasks", "v1", credentials=get_credentials())


def list_tasks(tasklist: str = "@default", max_results: int = 20) -> list[dict]:
    """Return incomplete tasks that are overdue or due today."""
    svc = _service()
    result = svc.tasks().list(
        tasklist=tasklist,
        maxResults=max_results,
        showCompleted=False,
        showHidden=False,
    ).execute()

    tasks = []
    for item in result.get("items", []):
        due = item.get("due", "")
        if due:
            due = due[:10]
        tasks.append({
            "id": item["id"],
            "title": item.get("title", ""),
            "status": item.get("status", "needsAction"),
            "due": due,
            "notes": item.get("notes", ""),
        })
    return tasks
