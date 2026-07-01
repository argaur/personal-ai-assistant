from unittest.mock import patch, MagicMock
from integrations import notion


def _mock_idea_page(name="Test", ct="Humor"):
    return {
        "id": "abc",
        "properties": {
            "Context_Entity": {"title": [{"text": {"content": name}}]},
            "Content_Type": {"select": {"name": ct}},
            "Status": {"select": None},
            "Hook": {"rich_text": []}, "Body": {"rich_text": []},
            "Closer": {"rich_text": []}, "What_Broke": {"rich_text": []},
            "What_Next": {"rich_text": []}, "Hashtags": {"rich_text": []},
            "Source": {"select": None}, "Reference_URL": {"url": None},
        }
    }


def test_get_blank_ideas_by_type_returns_list():
    with patch.object(notion, "_query_all", return_value=[_mock_idea_page()]):
        result = notion.get_blank_ideas_by_type("Humor", limit=3)
    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0]["Content_Type"] == "Humor"


def test_get_blank_ideas_by_type_returns_empty_on_exception():
    with patch.object(notion, "_query_all", side_effect=Exception("API error")):
        result = notion.get_blank_ideas_by_type("Humor")
    assert result == []


def test_get_food_places_area_filter():
    mock_food = {
        "id": "f1",
        "properties": {
            "Name": {"title": [{"text": {"content": "Laxmi Mishtan Bhandar"}}]},
            "City": {"select": {"name": "Jaipur"}},
            "Type": {"select": {"name": "Street Food"}},
            "Area": {"rich_text": [{"text": {"content": "Old City"}}]},
            "Famous For": {"rich_text": [{"text": {"content": "Ghewar"}}]},
            "Description": {"rich_text": []},
            "Source URL": {"url": None},
            "Tags": {"multi_select": []},
        }
    }
    with patch.object(notion, "_query_all", return_value=[mock_food]):
        result = notion.get_food_places(area="Old City")
    assert len(result) == 1
    assert result[0]["name"] == "Laxmi Mishtan Bhandar"
