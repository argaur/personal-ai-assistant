import pytest

_SAMPLE_STORIES = [
    {
        "title": "ATS hiring automation at JindalX",
        "situation": "200+ hiring managers using a slow manual process.",
        "task": "Reduce hiring cycle time by 40%.",
        "action": "Shipped automated screening and IJP matching in 3 sprints.",
        "result": "50% hiring time reduction, 40% internal mobility increase.",
        "reflection": "Shows B2B SaaS + HR tech delivery.",
        "tags": ["B2B SaaS", "enterprise", "automation", "HR tech"],
    }
]


def test_append_creates_file(tmp_path, monkeypatch):
    import integrations.story_bank as sb
    monkeypatch.setattr(sb, "_STORY_BANK_PATH", tmp_path / "story_bank.md")
    sb.append_stories(_SAMPLE_STORIES)
    content = (tmp_path / "story_bank.md").read_text()
    assert "ATS hiring automation" in content
    assert "50% hiring time reduction" in content


def test_append_noop_on_empty(tmp_path, monkeypatch):
    import integrations.story_bank as sb
    monkeypatch.setattr(sb, "_STORY_BANK_PATH", tmp_path / "story_bank.md")
    sb.append_stories([])
    assert not (tmp_path / "story_bank.md").exists()


def test_load_relevant_returns_matching_stories(tmp_path, monkeypatch):
    import integrations.story_bank as sb
    monkeypatch.setattr(sb, "_STORY_BANK_PATH", tmp_path / "story_bank.md")
    sb.append_stories(_SAMPLE_STORIES)
    result = sb.load_relevant("B2B enterprise HR automation platform")
    assert "ATS hiring automation" in result


def test_load_relevant_empty_bank_returns_empty_string(tmp_path, monkeypatch):
    import integrations.story_bank as sb
    monkeypatch.setattr(sb, "_STORY_BANK_PATH", tmp_path / "story_bank.md")
    result = sb.load_relevant("anything")
    assert result == ""


def test_parse_stories_roundtrip():
    from integrations.story_bank import _parse_stories
    content = (
        "## ATS hiring automation\n"
        "**Tags:** B2B SaaS, enterprise\n"
        "**Situation:** 200 hiring managers.\n"
        "**Task:** Reduce cycle time.\n"
        "**Action:** Shipped in 3 sprints.\n"
        "**Result:** 50% reduction.\n"
        "**Reflection:** Shows delivery.\n"
    )
    stories = _parse_stories(content)
    assert len(stories) == 1
    assert stories[0]["title"] == "ATS hiring automation"
    assert "B2B SaaS" in stories[0]["tags"]
    assert stories[0]["result"] == "50% reduction."


def test_parse_stories_multiple_blocks():
    from integrations.story_bank import _parse_stories
    content = (
        "## Story One\n**Tags:** AI\n**Result:** outcome 1.\n"
        "## Story Two\n**Tags:** SaaS\n**Result:** outcome 2.\n"
    )
    stories = _parse_stories(content)
    assert len(stories) == 2
    assert stories[0]["title"] == "Story One"
    assert stories[1]["title"] == "Story Two"


def test_jd_prep_profile_path_points_to_context_dir():
    from pathlib import Path
    import pipelines.jd_prep as jd
    expected = Path(jd.__file__).parent.parent / "context" / "profile.md"
    assert jd._PROFILE_PATH == expected, f"Bug: profile path is {jd._PROFILE_PATH}, expected {expected}"
