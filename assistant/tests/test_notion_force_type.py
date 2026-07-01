from unittest.mock import patch, MagicMock
from integrations import notion

def test_get_random_blank_idea_force_type_returns_matching_idea():
    mock_page = {
        "id": "abc123",
        "properties": {
            "Context_Entity": {"title": [{"text": {"content": "Test Humor Idea"}}]},
            "Content_Type": {"select": {"name": "Humor"}},
            "Status": {"select": None},
            "Hook": {"rich_text": []},
            "Body": {"rich_text": []},
            "Closer": {"rich_text": []},
            "What_Broke": {"rich_text": []},
            "What_Next": {"rich_text": []},
            "Hashtags": {"rich_text": []},
            "Source": {"select": None},
            "Reference_URL": {"url": None},
        }
    }
    with patch.object(notion, "_query_all", return_value=[mock_page]):
        result = notion.get_random_blank_idea(force_type="Humor")
    assert result is not None
    assert result["Content_Type"] == "Humor"

def test_get_random_blank_idea_force_type_returns_none_when_no_match():
    with patch.object(notion, "_query_all", return_value=[]):
        result = notion.get_random_blank_idea(force_type="Humor")
    assert result is None

def test_get_random_blank_idea_force_type_exception_returns_none():
    with patch.object(notion, "_query_all", side_effect=Exception("API error")):
        result = notion.get_random_blank_idea(force_type="Humor")
    assert result is None
