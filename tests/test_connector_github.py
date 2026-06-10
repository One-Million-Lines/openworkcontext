"""Unit tests for the GitHub Issues connector (no network)."""

from __future__ import annotations

from owce.connectors.github import GitHubIssuesConnector


def _make_transport(pages: dict[str, list]):
    """Return a transport function that serves predefined URL -> response pages."""
    calls: list[str] = []

    def transport(url: str, headers: dict):
        calls.append(url)
        # Match the most specific key first so /issues/3/comments
        # doesn't shadow /issues.
        for key in sorted(pages.keys(), key=len, reverse=True):
            if key in url:
                payload = pages[key]
                pages[key] = []
                return payload
        return []

    transport.calls = calls  # type: ignore[attr-defined]
    return transport


def test_emits_issue_events_and_skips_prs():
    pages = {
        "/repos/acme/api/issues": [
            {"number": 1, "title": "Bug", "updated_at": "2025-01-01T00:00:00Z",
             "html_url": "https://x/1", "comments": 0},
            {"number": 2, "title": "PR", "updated_at": "2025-01-02T00:00:00Z",
             "html_url": "https://x/2", "comments": 0,
             "pull_request": {"url": "x"}},
        ],
    }
    gh = GitHubIssuesConnector(
        tenant_id="t1", source_account_id="acme",
        repos=["acme/api"], transport=_make_transport(pages),
    )
    events = list(gh.fetch())
    assert len(events) == 1
    assert events[0].source == "github"
    assert events[0].source_object_type == "issue"
    assert events[0].source_object_id == "acme/api#1"
    assert events[0].url == "https://x/1"
    assert gh.cursor == "2025-01-01T00:00:00Z"


def test_includes_comments_when_enabled():
    pages = {
        "/repos/acme/api/issues": [
            {"number": 3, "title": "X", "updated_at": "2025-01-03T00:00:00Z",
             "html_url": "https://x/3", "comments": 1},
        ],
        "/repos/acme/api/issues/3/comments": [
            {"id": 99, "body": "hello", "html_url": "https://x/3#c99"},
        ],
    }
    gh = GitHubIssuesConnector(
        tenant_id="t1", source_account_id="acme",
        repos=["acme/api"], include_comments=True,
        transport=_make_transport(pages),
    )
    types = [e.source_object_type for e in gh.fetch()]
    assert types == ["issue", "comment"]


def test_auth_header_set_when_token_provided():
    gh = GitHubIssuesConnector(
        tenant_id="t1", source_account_id="acme",
        repos=[], token="ghp_secret",
    )
    assert gh._headers()["Authorization"] == "Bearer ghp_secret"


def test_no_auth_header_without_token():
    gh = GitHubIssuesConnector(
        tenant_id="t1", source_account_id="acme", repos=[],
    )
    assert "Authorization" not in gh._headers()
