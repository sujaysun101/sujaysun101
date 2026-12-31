"""Cloud portfolio health monitor for sujaysun101.

Runs on GitHub Actions (zero local laptop dependency) to check:
- Active / archived / empty repo counts
- Live homepage URL HTTP status codes
- Open PR and issue counts per repo
- Writes a Markdown summary to stdout (and GITHUB_STEP_SUMMARY if set).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

OWNER = os.environ.get("PORTFOLIO_OWNER", "sujaysun101")
API_BASE = "https://api.github.com"
EXCLUDED = {
    "Zergware",
    "Copani",
    "GHUB",
    "AcceleroMasterLock",
    "PartSeven",
}


def github_get_json(url: str, token: str | None = None):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "sujaysun101-cloud-monitor",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def check_url_status(url: str, timeout: float = 8.0) -> str:
    if not url or not url.startswith(("http://", "https://")):
        return "invalid"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "sujaysun101-cloud-monitor"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return str(resp.status)
    except urllib.error.HTTPError as exc:
        return str(exc.code)
    except Exception as exc:  # noqa: BLE001
        return f"ERR:{type(exc).__name__}"


def classify_status(status: str) -> str:
    if status.isdigit():
        code = int(status)
        if 200 <= code < 400:
            return "ok"
        return "broken"
    return "broken"


def format_report(rows: list[dict], generated_at: str) -> str:
    active = [r for r in rows if not r["archived"]]
    archived = [r for r in rows if r["archived"]]
    with_url = [r for r in active if r.get("homepage")]
    broken = [r for r in with_url if classify_status(r["http_status"]) == "broken"]
    missing_desc = [r for r in active if not (r.get("description") or "").strip()]
    total_open_issues = sum(int(r.get("open_issues_count", 0)) for r in active)

    lines = [
        f"# Portfolio Cloud Monitor Report ({generated_at})",
        "",
        f"- **Owner**: `{OWNER}`",
        f"- **Accessible repos scanned**: **{len(rows)}** (**{len(active)}** active, **{len(archived)}** archived)",
        f"- **Active with homepage URL**: **{len(with_url)}** (**{len(broken)}** broken/unreachable)",
        f"- **Active missing About description**: **{len(missing_desc)}**",
        f"- **Open issues + PRs total (GitHub counter)**: **{total_open_issues}**",
        "",
    ]
    if broken:
        lines.extend(
            [
                "## Broken / Unreachable Live URLs",
                "| Repo | URL | Status |",
                "| --- | --- | --- |",
            ]
        )
        for r in broken:
            lines.append(f"| `{r['name']}` | {r['homepage']} | `{r['http_status']}` |")
        lines.append("")

    if with_url:
        lines.extend(
            [
                "## Live URLs Checked",
                "| Repo | URL | Status | Open Issues+PRs |",
                "| --- | --- | --- | ---: |",
            ]
        )
        for r in sorted(with_url, key=lambda x: x["name"].lower()):
            lines.append(
                f"| `{r['name']}` | {r['homepage']} | `{r['http_status']}` | {r.get('open_issues_count', 0)} |"
            )
        lines.append("")

    return "\n".join(lines)


def fetch_repos(token: str | None) -> list[dict]:
    repos: list[dict] = []
    page = 1
    while True:
        url = (
            f"{API_BASE}/user/repos?per_page=100&page={page}&type=owner"
            if token
            else f"{API_BASE}/users/{OWNER}/repos?per_page=100&page={page}&type=owner"
        )
        try:
            batch = github_get_json(url, token)
        except urllib.error.HTTPError:
            if token and page == 1:
                url = f"{API_BASE}/users/{OWNER}/repos?per_page=100&page={page}&type=owner"
                batch = github_get_json(url, token)
            else:
                raise
        if not batch:
            break
        repos.extend(r for r in batch if r.get("name") not in EXCLUDED)
        if len(batch) < 100:
            break
        page += 1
    return repos


def main() -> int:
    token = os.environ.get("PORTFOLIO_TOKEN") or os.environ.get("GITHUB_TOKEN") or None
    repos = fetch_repos(token)
    rows = []
    for r in repos:
        homepage = (r.get("homepage") or "").strip()
        status = check_url_status(homepage) if homepage and not r.get("archived") else ""
        rows.append(
            {
                "name": r["name"],
                "archived": bool(r.get("archived")),
                "homepage": homepage,
                "http_status": status,
                "description": r.get("description") or "",
                "open_issues_count": r.get("open_issues_count", 0),
            }
        )

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    report = format_report(rows, generated_at)
    print(report)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(report + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
