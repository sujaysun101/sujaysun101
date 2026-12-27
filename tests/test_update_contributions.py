"""Unit tests for scripts/update_contributions.py."""
from unittest.mock import MagicMock, patch

import pytest

from scripts.update_contributions import fetch_year_stats, format_line, update_readme_text


def test_format_line_ytd_and_full_year():
    stats = {
        "year": 2026,
        "total_contributions": 100,
        "commits": 60,
        "prs": 20,
        "issues": 15,
        "reviews": 5,
        "repos": 2,
    }
    assert format_line(stats, ytd=True) == (
        "2026 (YTD): 100 total contributions (Commits: 60 | PRs: 20 | Issues: 15 | Reviews: 5)"
    )
    assert format_line(stats, ytd=False).startswith("2026 (Full Year): 100 total contributions")


def test_update_readme_text_replaces_block():
    readme = "Header\n<!-- YEARLY_CONTRIBUTIONS_START -->\nold\n<!-- YEARLY_CONTRIBUTIONS_END -->\nFooter"
    cur = {"year": 2026, "total_contributions": 10, "commits": 6, "prs": 2, "issues": 2, "reviews": 0, "repos": 1}
    prev = {"year": 2025, "total_contributions": 50, "commits": 40, "prs": 5, "issues": 5, "reviews": 0, "repos": 2}
    updated = update_readme_text(readme, cur, prev, "2026-12-27 12:00 UTC")
    assert "2026 (YTD): 10 total contributions" in updated
    assert "2025 (Full Year): 50 total contributions" in updated
    assert "old" not in updated
    assert "Footer" in updated


def test_update_readme_text_raises_when_markers_missing():
    cur = {"year": 2026, "total_contributions": 0, "commits": 0, "prs": 0, "issues": 0, "reviews": 0, "repos": 0}
    with pytest.raises(ValueError, match="Markers not found"):
        update_readme_text("No markers here", cur, cur, "2026-12-27 12:00 UTC")


def test_fetch_year_stats_uses_timeout_and_parses_response():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "data": {
            "user": {
                "contributionsCollection": {
                    "totalCommitContributions": 12,
                    "totalPullRequestContributions": 3,
                    "totalPullRequestReviewContributions": 1,
                    "totalIssueContributions": 4,
                    "totalRepositoryContributions": 1,
                    "contributionCalendar": {"totalContributions": 21},
                }
            }
        }
    }
    with patch("scripts.update_contributions.requests.post", return_value=mock_resp) as post:
        stats = fetch_year_stats(2026, "sujaysun101", "fake-token")
    assert post.call_args.kwargs["timeout"] == 15
    assert stats["total_contributions"] == 21
    assert stats["commits"] == 12


def test_fetch_year_stats_raises_on_null_user():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"data": {"user": None}}
    with patch("scripts.update_contributions.requests.post", return_value=mock_resp):
        with pytest.raises(RuntimeError, match="Missing contributionsCollection"):
            fetch_year_stats(2026, "missing-user", "fake-token")
