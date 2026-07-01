from unittest.mock import patch, MagicMock
from integrations import notion


def test_save_idea_writes_reference_url():
    captured = {}

    def fake_create(**kwargs):
        captured["props"] = kwargs.get("properties", {})
        return {"id": "page123"}

    with patch.object(notion._client.pages, "create", side_effect=fake_create):
        notion.save_idea({
            "Context_Entity": "Test idea",
            "Content_Type": "Humor",
            "Reference_URL": "https://reddit.com/r/test",
        })
    assert "Reference_URL" in captured["props"]
    assert captured["props"]["Reference_URL"] == {"url": "https://reddit.com/r/test"}


def test_save_idea_skips_reference_url_when_absent():
    captured = {}

    def fake_create(**kwargs):
        captured["props"] = kwargs.get("properties", {})
        return {"id": "page123"}

    with patch.object(notion._client.pages, "create", side_effect=fake_create):
        notion.save_idea({
            "Context_Entity": "Test idea",
            "Content_Type": "Humor",
        })
    assert "Reference_URL" not in captured["props"]


def test_parse_idea_page_reads_reference_url():
    page = {
        "id": "p1",
        "properties": {
            "Context_Entity": {"title": [{"text": {"content": "Test"}}]},
            "Content_Type": {"select": {"name": "Humor"}},
            "Status": {"select": None},
            "Hook": {"rich_text": []}, "Body": {"rich_text": []},
            "Closer": {"rich_text": []}, "What_Broke": {"rich_text": []},
            "What_Next": {"rich_text": []}, "Hashtags": {"rich_text": []},
            "Source": {"select": None},
            "Reference_URL": {"url": "https://reddit.com/r/test"},
        }
    }
    result = notion._parse_idea_page(page)
    assert result["Reference_URL"] == "https://reddit.com/r/test"


def test_parse_idea_page_handles_missing_reference_url():
    page = {
        "id": "p1",
        "properties": {
            "Context_Entity": {"title": [{"text": {"content": "Test"}}]},
            "Content_Type": {"select": None},
            "Status": {"select": None},
            "Hook": {"rich_text": []}, "Body": {"rich_text": []},
            "Closer": {"rich_text": []}, "What_Broke": {"rich_text": []},
            "What_Next": {"rich_text": []}, "Hashtags": {"rich_text": []},
            "Source": {"select": None},
        }
    }
    result = notion._parse_idea_page(page)
    assert result.get("Reference_URL") is None
