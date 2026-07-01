import pytest
from prompts.apply import (
    FIT_SYSTEM_PROMPT,
    fit_user_prompt,
    GEN_SYSTEM_PROMPT,
    gen_user_prompt,
)


def test_fit_system_prompt_instructs_json():
    assert "JSON" in FIT_SYSTEM_PROMPT
    assert "score" in FIT_SYSTEM_PROMPT


def test_fit_user_prompt_contains_jd_and_profile():
    result = fit_user_prompt("some jd text", "some profile")
    assert "some jd text" in result
    assert "some profile" in result


def test_gen_system_prompt_no_em_dash_rule():
    assert "em-dash" in GEN_SYSTEM_PROMPT.lower()


def test_gen_user_prompt_contains_doc_type():
    result = gen_user_prompt("some jd", "some profile", "some style", "email")
    assert "email" in result.lower()
    assert "some jd" in result


def test_gen_user_prompt_fallback_for_invalid_doc_type():
    result = gen_user_prompt("jd", "profile", "style", "unknown_doc_type")
    assert "Write a cold outreach email" in result


import json
from unittest.mock import MagicMock, patch


def _mock_response(text: str):
    """Build a mock anthropic Message with one TextBlock."""
    block = MagicMock()
    block.text = text
    msg = MagicMock()
    msg.content = [block]
    return msg


FIT_JSON = json.dumps({
    "score": 7,
    "company_name": "Acme Corp",
    "role_title": "Senior Product Manager",
    "strengths": ["enterprise SaaS", "AI products"],
    "gaps": ["no WMS experience"],
    "recommended_doc_type": "email",
})


def test_score_fit_returns_dict():
    with patch("pipelines.apply_pipeline._client") as mock_client, \
         patch("pipelines.apply_pipeline._load_context", return_value=("test profile", "test style")):
        mock_client.messages.create.return_value = _mock_response(FIT_JSON)
        from pipelines.apply_pipeline import score_fit
        result = score_fit("some jd text")
    assert result["score"] == 7
    assert result["company_name"] == "Acme Corp"
    assert result["recommended_doc_type"] == "email"
    assert isinstance(result["strengths"], list)


def test_score_fit_handles_json_wrapped_in_markdown():
    wrapped = f"```json\n{FIT_JSON}\n```"
    with patch("pipelines.apply_pipeline._client") as mock_client, \
         patch("pipelines.apply_pipeline._load_context", return_value=("test profile", "test style")):
        mock_client.messages.create.return_value = _mock_response(wrapped)
        from pipelines.apply_pipeline import score_fit
        result = score_fit("some jd text")
    assert result["score"] == 7


def test_generate_doc_returns_string():
    with patch("pipelines.apply_pipeline._client") as mock_client, \
         patch("pipelines.apply_pipeline._load_context", return_value=("test profile", "test style")):
        mock_client.messages.create.return_value = _mock_response("Hi Swati,\n\nGreat role.")
        from pipelines.apply_pipeline import generate_doc
        result = generate_doc("some jd", "email")
    assert "Hi Swati" in result
    assert isinstance(result, str)


def test_score_fit_raises_on_invalid_json():
    with patch("pipelines.apply_pipeline._client") as mock_client, \
         patch("pipelines.apply_pipeline._load_context", return_value=("test profile", "test style")):
        mock_client.messages.create.return_value = _mock_response("not valid json at all")
        from pipelines.apply_pipeline import score_fit
        with pytest.raises(ValueError, match="invalid JSON"):
            score_fit("some jd")


def test_save_application_creates_file(tmp_path, monkeypatch):
    import pipelines.apply_pipeline as pipeline_mod
    monkeypatch.setattr(pipeline_mod, "_APPLICATIONS_DIR", tmp_path)
    path = pipeline_mod.save_application("Acme Corp", "Senior PM", "email", "test content")
    assert path.exists()
    assert path.read_text() == "test content"
    assert "acme_corp" in path.name
    assert "senior_pm" in path.name
    assert path.suffix == ".md"


def test_format_fit_card():
    from bot.handlers.apply import _format_fit_card
    fit = {
        "score": 7,
        "company_name": "Acme Corp",
        "role_title": "Senior PM",
        "strengths": ["enterprise SaaS", "AI products"],
        "gaps": ["no WMS experience"],
        "recommended_doc_type": "email",
    }
    card = _format_fit_card(fit)
    assert "Acme Corp" in card
    assert "7/10" in card
    assert "enterprise SaaS" in card
    assert "no WMS experience" in card
    assert "Cold Email" in card

    # verify graceful empty-list handling
    fit_empty = {**fit, "strengths": [], "gaps": []}
    card_empty = _format_fit_card(fit_empty)
    assert "(none identified)" in card_empty
