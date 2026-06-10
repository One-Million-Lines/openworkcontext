"""GitHub Issues connector.

Pulls issues (and optionally their comments) from one or more GitHub
repositories using the public REST API. Uses only the standard library
(``urllib``) so no extra dependency is required.

Authentication is optional but strongly recommended to avoid the very
low unauthenticated rate limit. Pass a personal access token, fine-grained
token, or GitHub App installation token via the ``token`` parameter.

Example
-------
::

    from owce.connectors.github import GitHubIssuesConnector

    gh = GitHubIssuesConnector(
        tenant_id="t1",
        source_account_id="acme",
        repos=["acme/api", "acme/web"],
        token=os.environ["GITHUB_TOKEN"],
        state="all",
    )
    engine.add_connector(gh)
    engine.run()

The connector persists ``cursor`` as an ISO-8601 timestamp; subsequent
runs only fetch issues updated after the cursor (using the GitHub
``since`` query parameter).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Iterable, Iterator
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from owce.connectors.base import Connector
from owce.envelope import RawEvent

_API = "https://api.github.com"


class GitHubIssuesConnector(Connector):
    """Connector that pulls GitHub issues incrementally.

    Parameters
    ----------
    tenant_id, source_account_id:
        Standard connector identity.
    repos:
        Iterable of ``"owner/name"`` repository slugs.
    token:
        Optional bearer token. Without it you get the 60 req/h public
        limit.
    state:
        ``"open"``, ``"closed"`` or ``"all"`` (default ``"all"``).
    per_page:
        Page size for paginated fetches (max 100).
    include_comments:
        If ``True``, fetch each issue's comments and emit them as
        separate events with ``source_object_type="comment"``.
    user_agent:
        Custom UA header (GitHub requires one).
    transport:
        Override for testing. Callable ``(url, headers) -> dict|list``
        that performs the HTTP GET. If omitted, the stdlib ``urlopen``
        is used.
    """

    name = "github"

    def __init__(
        self,
        tenant_id: str,
        source_account_id: str,
        repos: Iterable[str],
        token: str | None = None,
        state: str = "all",
        per_page: int = 100,
        include_comments: bool = False,
        user_agent: str = "owce-github-connector",
        transport=None,
    ) -> None:
        super().__init__(tenant_id=tenant_id, source_account_id=source_account_id)
        self.repos = list(repos)
        self.token = token
        self.state = state
        self.per_page = max(1, min(int(per_page), 100))
        self.include_comments = include_comments
        self.user_agent = user_agent
        self._transport = transport or self._default_transport

    # ----------------------------------------------------------- fetch
    def fetch(self) -> Iterable[RawEvent]:
        """Yield issue (and optional comment) events for every configured repo."""
        new_cursor = self.cursor
        for repo in self.repos:
            for issue in self._iter_issues(repo):
                # Pull requests show up in the issues endpoint too; skip them.
                if "pull_request" in issue:
                    continue
                yield self.make_event(
                    source_object_type="issue",
                    source_object_id=f"{repo}#{issue['number']}",
                    raw_payload={**issue, "_repo": repo},
                    operation="upserted",
                    url=issue.get("html_url"),
                )
                updated = issue.get("updated_at")
                if updated and (new_cursor is None or updated > new_cursor):
                    new_cursor = updated
                if self.include_comments and issue.get("comments", 0) > 0:
                    for c in self._iter_comments(repo, issue["number"]):
                        yield self.make_event(
                            source_object_type="comment",
                            source_object_id=f"{repo}#{issue['number']}:{c['id']}",
                            raw_payload={**c, "_repo": repo, "_issue": issue["number"]},
                            operation="upserted",
                            url=c.get("html_url"),
                        )
        self.cursor = new_cursor

    # --------------------------------------------------------- iterators
    def _iter_issues(self, repo: str) -> Iterator[dict]:
        params = {
            "state": self.state,
            "per_page": str(self.per_page),
            "sort": "updated",
            "direction": "asc",
        }
        if self.cursor:
            params["since"] = self.cursor
        page = 1
        while True:
            params["page"] = str(page)
            url = f"{_API}/repos/{repo}/issues?{urlencode(params)}"
            batch = self._transport(url, self._headers())
            if not batch:
                return
            for item in batch:
                yield item
            if len(batch) < self.per_page:
                return
            page += 1

    def _iter_comments(self, repo: str, number: int) -> Iterator[dict]:
        page = 1
        while True:
            url = (
                f"{_API}/repos/{repo}/issues/{number}/comments"
                f"?per_page={self.per_page}&page={page}"
            )
            batch = self._transport(url, self._headers())
            if not batch:
                return
            for item in batch:
                yield item
            if len(batch) < self.per_page:
                return
            page += 1

    # --------------------------------------------------------- transport
    def _headers(self) -> dict[str, str]:
        h = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": self.user_agent,
        }
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    @staticmethod
    def _default_transport(url: str, headers: dict[str, str]):
        req = Request(url, headers=headers)
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    @staticmethod
    def utc_now_iso() -> str:
        """Return an RFC 3339 timestamp suitable for the ``since`` cursor."""
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
