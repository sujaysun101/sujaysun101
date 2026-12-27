import datetime
import os
import re
import sys

import requests

GRAPHQL_URL = "https://api.github.com/graphql"
REQUEST_TIMEOUT_SECONDS = 15

QUERY = """
query($login:String!, $from:DateTime!, $to:DateTime!) {
  user(login:$login) {
    contributionsCollection(from:$from, to:$to) {
      totalCommitContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalIssueContributions
      totalRepositoryContributions
      contributionCalendar { totalContributions }
    }
  }
}
"""


def fetch_year_stats(year: int, gh_user: str, gh_token: str, timeout: int = REQUEST_TIMEOUT_SECONDS) -> dict:
    """Fetch yearly GitHub contribution statistics via GraphQL."""
    start = datetime.datetime(year, 1, 1, 0, 0, 0, tzinfo=datetime.timezone.utc)
    end = datetime.datetime(year + 1, 1, 1, 0, 0, 0, tzinfo=datetime.timezone.utc) - datetime.timedelta(seconds=1)
    payload = {
        "query": QUERY,
        "variables": {
            "login": gh_user,
            "from": start.isoformat().replace("+00:00", "Z"),
            "to": end.isoformat().replace("+00:00", "Z"),
        },
    }
    response = requests.post(
        GRAPHQL_URL,
        json=payload,
        headers={"Authorization": f"Bearer {gh_token}"},
        timeout=timeout,
    )
    if response.status_code != 200:
        raise RuntimeError(f"GraphQL error {response.status_code}: {response.text}")
    data = response.json()
    if "errors" in data:
        raise RuntimeError(f"GraphQL returned errors: {data['errors']}")

    user_data = (data.get("data") or {}).get("user")
    if not user_data or not user_data.get("contributionsCollection"):
        raise RuntimeError(f"Missing contributionsCollection for user '{gh_user}' in year {year}")

    cc = user_data["contributionsCollection"]
    return {
        "year": year,
        "total_contributions": cc["contributionCalendar"]["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"],
        "reviews": cc["totalPullRequestReviewContributions"],
        "repos": cc["totalRepositoryContributions"],
    }


def format_line(stats: dict, ytd: bool = False) -> str:
    """Format a single yearly contribution summary line."""
    label = f"{stats['year']} ({'YTD' if ytd else 'Full Year'})"
    return (
        f"{label}: {stats['total_contributions']} total contributions "
        f"(Commits: {stats['commits']} | PRs: {stats['prs']} | Issues: {stats['issues']} | Reviews: {stats['reviews']})"
    )


def update_readme_text(readme: str, current_stats: dict, last_year_stats: dict, updated_at: str) -> str:
    """Replace the YEARLY_CONTRIBUTIONS marker block in README content."""
    block = [
        "### \U0001f5d3 Yearly Contribution Snapshot",
        format_line(current_stats, ytd=True),
        format_line(last_year_stats, ytd=False),
        f"Last updated: {updated_at}",
    ]
    replacement = "\n".join(block)

    pattern = r"(<!-- YEARLY_CONTRIBUTIONS_START -->)(.*?)(<!-- YEARLY_CONTRIBUTIONS_END -->)"
    if not re.search(pattern, readme, flags=re.DOTALL):
        raise ValueError("Markers not found in README.md")

    return re.sub(
        pattern,
        f"<!-- YEARLY_CONTRIBUTIONS_START -->\n{replacement}\n<!-- YEARLY_CONTRIBUTIONS_END -->",
        readme,
        flags=re.DOTALL,
    )


def main() -> None:
    gh_token = os.environ.get("GH_TOKEN")
    gh_user = os.environ.get("GH_USER")

    if not gh_token or not gh_user:
        print("Missing GH_TOKEN or GH_USER env vars.", file=sys.stderr)
        sys.exit(1)

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    current_year = now_utc.year
    current_stats = fetch_year_stats(current_year, gh_user, gh_token)
    last_year_stats = fetch_year_stats(current_year - 1, gh_user, gh_token)
    updated_at = now_utc.strftime("%Y-%m-%d %H:%M UTC")

    with open("README.md", "r", encoding="utf-8") as f:
        readme = f.read()

    try:
        new_readme = update_readme_text(readme, current_stats, last_year_stats, updated_at)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)

    if new_readme != readme:
        with open("README.md", "w", encoding="utf-8") as f:
            f.write(new_readme)
        print("README.md updated.")
    else:
        print("No change detected.")


if __name__ == "__main__":
    main()
