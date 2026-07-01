import hashlib
from datetime import datetime, timezone, date
from unittest.mock import MagicMock, patch, call

import pytest


# ── _check_raw_freshness ──────────────────────────────────────────────────────

def test_check_raw_freshness_logs_warning_when_file_missing(caplog):
    with patch("pipelines.memory_digest.obsidian") as mock_obs:
        mock_obs.read.return_value = ""
        import logging
        with caplog.at_level(logging.WARNING, logger="pipelines.memory_digest"):
            from pipelines.memory_digest import _check_raw_freshness
            _check_raw_freshness()
    assert "Windows hook may not be running" in caplog.text


def test_check_raw_freshness_logs_warning_when_stale(caplog):
    # Timestamp 48 hours ago
    from datetime import timedelta
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat()
    with patch("pipelines.memory_digest.obsidian") as mock_obs:
        mock_obs.read.return_value = old_ts
        import logging
        with caplog.at_level(logging.WARNING, logger="pipelines.memory_digest"):
            from pipelines.memory_digest import _check_raw_freshness
            _check_raw_freshness()
    assert "stale" in caplog.text


def test_check_raw_freshness_no_warning_when_fresh(caplog):
    fresh_ts = datetime.now(timezone.utc).isoformat()
    with patch("pipelines.memory_digest.obsidian") as mock_obs:
        mock_obs.read.return_value = fresh_ts
        import logging
        with caplog.at_level(logging.WARNING, logger="pipelines.memory_digest"):
            from pipelines.memory_digest import _check_raw_freshness
            _check_raw_freshness()
    assert "stale" not in caplog.text
    assert "Windows hook may not be running" not in caplog.text


# ── _write_state_snapshot ─────────────────────────────────────────────────────

def test_write_state_snapshot_calls_obsidian_write():
    mock_state_data = {
        "last_newsletter_read": "2026-06-04T02:30:00+00:00",
        "last_rss_run": "2026-06-04T07:30:00+00:00",
        "last_memory_digest": "2026-06-03T05:00:00+00:00",
    }
    mock_mem_ctx = {
        "top_commands": [("#post", 5), ("#think", 3)],
        "recent_topics": ["job hunt", "unified memory"],
        "last_application": None,
        "active_projects": ["telegram-bot"],
    }
    with patch("pipelines.memory_digest.state") as mock_state, \
         patch("pipelines.memory_digest.notion") as mock_notion, \
         patch("pipelines.memory_digest.obsidian") as mock_obs:
        mock_state.load_state.return_value = mock_state_data
        mock_state.get_memory_context.return_value = mock_mem_ctx
        mock_notion.get_active_applications.return_value = [
            {"name": "Stripe", "status": "Applied"}
        ]
        mock_notion.get_open_tasks.return_value = [{"task": "t1"}, {"task": "t2"}]

        from pipelines.memory_digest import _write_state_snapshot
        _write_state_snapshot()

    mock_obs.write.assert_called_once()
    path, content = mock_obs.write.call_args[0]
    assert path == "AI Memory/state-snapshot.md"
    assert "Stripe" in content
    assert "telegram-bot" in content
    assert "Count: 2" in content


# ── _maybe_refresh_profile ────────────────────────────────────────────────────

def test_maybe_refresh_profile_skips_when_hash_matches():
    raw = "some content"
    source_hash = hashlib.md5((raw + "" + "").encode()).hexdigest()
    with patch("pipelines.memory_digest.obsidian") as mock_obs, \
         patch("pipelines.memory_digest.state") as mock_state:
        mock_obs.read.side_effect = lambda p: raw if "global-CLAUDE" in p else ""
        mock_state.load_state.return_value = {"profile_source_hash": source_hash}

        from pipelines.memory_digest import _maybe_refresh_profile
        _maybe_refresh_profile()

    mock_obs.write.assert_not_called()


def test_maybe_refresh_profile_synthesizes_when_hash_differs():
    with patch("pipelines.memory_digest.obsidian") as mock_obs, \
         patch("pipelines.memory_digest.state") as mock_state, \
         patch("pipelines.memory_digest._get_client") as mock_get_client:
        mock_obs.read.side_effect = lambda p: "raw content" if "global-CLAUDE" in p else ""
        mock_state.load_state.return_value = {"profile_source_hash": "old-hash"}
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        mock_resp = MagicMock()
        mock_resp.content = [MagicMock(text="# AI Profile\n_Last synthesized: 2026-06-04_")]
        mock_client.messages.create.return_value = mock_resp

        from pipelines.memory_digest import _maybe_refresh_profile
        _maybe_refresh_profile()

    mock_obs.write.assert_called_once()
    path, content = mock_obs.write.call_args[0]
    assert path == "AI Memory/profile.md"
    assert "AI Profile" in content


# ── run() skip guard ──────────────────────────────────────────────────────────

def test_run_skips_if_already_ran_today():
    today = date.today().isoformat()
    with patch("pipelines.memory_digest.state") as mock_state, \
         patch("pipelines.memory_digest._check_raw_freshness") as mock_check, \
         patch("pipelines.memory_digest._write_episodic_entry") as mock_ep, \
         patch("pipelines.memory_digest._write_state_snapshot") as mock_ss, \
         patch("pipelines.memory_digest._maybe_refresh_profile") as mock_pr:
        mock_state.load_state.return_value = {"last_memory_digest": f"{today}T05:00:00+00:00"}

        from pipelines.memory_digest import run
        run()

    mock_ep.assert_not_called()
    mock_ss.assert_not_called()
    mock_pr.assert_not_called()


def test_run_executes_all_steps_when_not_run_today():
    with patch("pipelines.memory_digest.state") as mock_state, \
         patch("pipelines.memory_digest._check_raw_freshness") as mock_check, \
         patch("pipelines.memory_digest._write_episodic_entry") as mock_ep, \
         patch("pipelines.memory_digest._write_state_snapshot") as mock_ss, \
         patch("pipelines.memory_digest._maybe_refresh_profile") as mock_pr:
        mock_state.load_state.return_value = {"last_memory_digest": "2026-06-03T05:00:00+00:00"}

        from pipelines.memory_digest import run
        run()

    mock_check.assert_called_once()
    mock_ep.assert_called_once()
    mock_ss.assert_called_once()
    mock_pr.assert_called_once()
    mock_state.update_state.assert_called_once()


# ── _write_episodic_entry ─────────────────────────────────────────────────────

def test_write_episodic_entry_appends_to_existing():
    with patch("pipelines.memory_digest.state") as mock_state, \
         patch("pipelines.memory_digest.notion") as mock_notion, \
         patch("pipelines.memory_digest.obsidian") as mock_obs, \
         patch("pipelines.memory_digest._get_client") as mock_get_client:
        mock_state.get_memory_context.return_value = {
            "top_commands": [("#post", 3)],
            "recent_topics": ["memory"],
            "last_application": None,
            "active_projects": ["telegram-bot"],
        }
        mock_notion.get_open_tasks.return_value = []
        mock_notion.get_active_applications.return_value = []
        mock_obs.read.return_value = "# Episodic Memory\n\n---\n"
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        mock_resp = MagicMock()
        mock_resp.content = [MagicMock(text="## 2026-06-04 (memory-digest)\n**Source:** telegram-bot")]
        mock_client.messages.create.return_value = mock_resp

        from pipelines.memory_digest import _write_episodic_entry
        _write_episodic_entry("2026-06-04")

    mock_obs.write.assert_called_once()
    path, content = mock_obs.write.call_args[0]
    assert path == "AI Memory/episodic.md"
    # New entry appended after existing content
    assert "# Episodic Memory" in content
    assert "## 2026-06-04 (memory-digest)" in content


def test_write_episodic_entry_handles_notion_failure():
    with patch("pipelines.memory_digest.state") as mock_state, \
         patch("pipelines.memory_digest.notion") as mock_notion, \
         patch("pipelines.memory_digest.obsidian") as mock_obs, \
         patch("pipelines.memory_digest._get_client") as mock_get_client:
        mock_state.get_memory_context.return_value = {
            "top_commands": [],
            "recent_topics": [],
            "last_application": None,
            "active_projects": [],
        }
        mock_notion.get_open_tasks.side_effect = Exception("Notion down")
        mock_notion.get_active_applications.side_effect = Exception("Notion down")
        mock_obs.read.return_value = ""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        mock_resp = MagicMock()
        mock_resp.content = [MagicMock(text="## 2026-06-04 (memory-digest)\n**Source:** telegram-bot")]
        mock_client.messages.create.return_value = mock_resp

        from pipelines.memory_digest import _write_episodic_entry
        # Should not raise
        _write_episodic_entry("2026-06-04")

    # Still wrote despite Notion failure
    mock_obs.write.assert_called_once()
