from googleapiclient.discovery import build
from .auth import get_credentials


def _service():
    return build("people", "v1", credentials=get_credentials())


def lookup_contact(email: str) -> dict | None:
    """Look up a contact by email. Returns {name, org, title} or None if not found."""
    svc = _service()
    try:
        result = svc.people().searchContacts(
            query=email,
            readMask="names,organizations,emailAddresses",
        ).execute()
        for r in result.get("results", []):
            person = r.get("person", {})
            emails = [e.get("value", "").lower() for e in person.get("emailAddresses", [])]
            if email.lower() not in emails:
                continue
            names = person.get("names", [])
            name = names[0].get("displayName", "") if names else ""
            if not name:
                continue
            orgs = person.get("organizations", [])
            org = orgs[0].get("name", "") if orgs else ""
            title = orgs[0].get("title", "") if orgs else ""
            return {"name": name, "org": org, "title": title}
    except Exception:
        pass
    return None
