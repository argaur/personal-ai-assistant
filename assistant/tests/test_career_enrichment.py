from prompts.apply import FIT_SYSTEM_PROMPT


def test_fit_prompt_includes_blocks():
    assert "cv_match" in FIT_SYSTEM_PROMPT
    assert "north_star" in FIT_SYSTEM_PROMPT
    assert "red_flags" in FIT_SYSTEM_PROMPT


def test_fit_prompt_includes_archetype():
    assert "archetype" in FIT_SYSTEM_PROMPT


def test_fit_prompt_includes_legitimacy():
    assert "legitimacy" in FIT_SYSTEM_PROMPT


def test_fit_prompt_includes_negotiation_levers():
    assert "negotiation_levers" in FIT_SYSTEM_PROMPT


from bot.handlers.apply import _format_fit_card

_FULL_FIT = {
    "score": 7,
    "company_name": "Acme Corp",
    "role_title": "Senior PM",
    "archetype": "Enterprise SaaS PM",
    "blocks": {"cv_match": 8, "north_star": 7, "comp": 5, "culture": 6, "red_flags": 1},
    "strengths": ["enterprise SaaS", "AI products"],
    "gaps": ["no WMS experience"],
    "recommended_doc_type": "email",
    "outreach": {
        "target_title": "Head of Product",
        "lead_with": "Telegram AI OS",
        "tone": "casual",
        "hook": "Built ops tooling daily",
    },
    "legitimacy": "High Confidence",
    "legitimacy_notes": "Specific JD with realistic requirements.",
    "comp_estimate": "₹25-35L (inferred)",
    "negotiation_levers": ["Market rate is higher", "Request equity clause"],
}


def test_format_fit_card_shows_archetype():
    card = _format_fit_card(_FULL_FIT)
    assert "Enterprise SaaS PM" in card


def test_format_fit_card_shows_blocks():
    card = _format_fit_card(_FULL_FIT)
    assert "CV:" in card
    assert "8" in card


def test_format_fit_card_shows_legitimacy():
    card = _format_fit_card(_FULL_FIT)
    assert "High Confidence" in card


def test_format_fit_card_shows_comp_estimate():
    card = _format_fit_card(_FULL_FIT)
    assert "25-35L" in card


def test_format_fit_card_backward_compat_minimal():
    minimal = {
        "score": 7, "company_name": "X", "role_title": "PM",
        "strengths": [], "gaps": [], "recommended_doc_type": "email",
    }
    card = _format_fit_card(minimal)
    assert "7/10" in card
    assert "(none identified)" in card


from prompts.apply import SALARY_SYSTEM_PROMPT, salary_user_prompt


def test_salary_system_prompt_exists():
    assert "negotiation" in SALARY_SYSTEM_PROMPT.lower()
    assert "EMAIL REPLY" in SALARY_SYSTEM_PROMPT


def test_salary_user_prompt_includes_role_and_levers():
    result = salary_user_prompt("Senior PM", "Acme", "₹25L", "- market rate is higher")
    assert "Senior PM" in result
    assert "Acme" in result
    assert "market rate is higher" in result


from unittest.mock import patch


def _mock_app_page(company, role, doc_type, status, date_str):
    return {
        "id": "page-abc",
        "properties": {
            "Company": {"title": [{"text": {"content": company}}]},
            "Role": {"rich_text": [{"text": {"content": role}}]},
            "Doc_Type": {"select": {"name": doc_type}},
            "Status": {"select": {"name": status}},
            "Applied_Date": {"date": {"start": date_str}},
        },
    }


def test_log_application_creates_page():
    with patch("integrations.notion._client") as mock_client, \
         patch("integrations.notion.NOTION_APPLICATIONS_DB_ID", "test-db-id"):
        mock_client.pages.create.return_value = {"id": "new-page-id"}
        from integrations.notion import log_application
        result = log_application("Acme Corp", "Senior PM", "email")
    assert result == "new-page-id"
    mock_client.pages.create.assert_called_once()


def test_log_application_returns_none_when_db_unconfigured():
    with patch("integrations.notion.NOTION_APPLICATIONS_DB_ID", ""):
        from integrations.notion import log_application
        result = log_application("Acme", "PM", "email")
    assert result is None


def test_get_pending_followups_returns_empty_when_db_unconfigured():
    with patch("integrations.notion.NOTION_APPLICATIONS_DB_ID", ""):
        from integrations.notion import get_pending_followups
        result = get_pending_followups()
    assert result == []


def test_get_pending_followups_parses_pages():
    page = _mock_app_page("Acme Corp", "Senior PM", "email", "Pending Follow-up", "2026-05-10")
    with patch("integrations.notion.NOTION_APPLICATIONS_DB_ID", "test-db-id"), \
         patch("integrations.notion._query_all", return_value=[page]):
        from integrations.notion import get_pending_followups
        result = get_pending_followups(days=3)
    assert len(result) == 1
    assert result[0]["company"] == "Acme Corp"
    assert result[0]["role"] == "Senior PM"
    assert result[0]["applied_date"] == "2026-05-10"


from bot.handlers.followup import _days_since


def test_days_since_five_days_ago():
    from datetime import date, timedelta
    past = (date.today() - timedelta(days=5)).isoformat()
    assert _days_since(past) == 5


def test_days_since_invalid_date_returns_zero():
    assert _days_since("not-a-date") == 0
