#!/usr/bin/env python3
"""Generate self-hosted GitHub stats cards from public profile data."""

from __future__ import annotations

import html
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

API = "https://api.github.com"
ASSETS = Path("assets")
LANGUAGE_COLORS = {
    "C": "#8b949e",
    "C++": "#8b9cba",
    "CSS": "#82b4b8",
    "HTML": "#e34c26",
    "Java": "#cf8996",
    "JavaScript": "#deb18b",
    "Kotlin": "#a49bc5",
    "Python": "#3572a5",
    "Shell": "#89e051",
    "TypeScript": "#3178c6",
}


def get_json(url: str) -> object:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-stats-svg-generator",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=25) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not read public GitHub data: {exc}") from exc


def fetch_profile(username: str) -> dict[str, object]:
    result = get_json(f"{API}/users/{quote(username, safe='')}")
    if not isinstance(result, dict):
        raise RuntimeError("GitHub returned an unexpected profile response")
    return result


def fetch_repositories(username: str) -> list[dict[str, object]]:
    repositories: list[dict[str, object]] = []
    page = 1
    while True:
        query = urlencode({"type": "owner", "per_page": 100, "page": page})
        result = get_json(f"{API}/users/{quote(username, safe='')}/repos?{query}")
        if not isinstance(result, list):
            raise RuntimeError("GitHub returned an unexpected repository response")
        repositories.extend(repo for repo in result if isinstance(repo, dict))
        if len(result) < 100:
            return repositories
        page += 1


def fetch_language_totals(username: str, repositories: list[dict[str, object]]) -> dict[str, int]:
    totals: dict[str, int] = {}
    for repo in repositories:
        if repo.get("private") is not False or repo.get("visibility") != "public" or repo.get("fork") is True:
            continue
        name = repo.get("name")
        if not isinstance(name, str):
            continue
        result = get_json(
            f"{API}/repos/{quote(username, safe='')}/{quote(name, safe='')}/languages"
        )
        if not isinstance(result, dict):
            continue
        for language, byte_count in result.items():
            if isinstance(language, str) and isinstance(byte_count, int):
                totals[language] = totals.get(language, 0) + byte_count
    return totals


def profile_stats_svg(repositories: int, stars: int, followers: int) -> str:
    panels = (
        ("REPOSITORIES", repositories, "#8abbbd"),
        ("STARS", stars, "#deb18b"),
        ("FOLLOWERS", followers, "#d08c98"),
    )
    items = []
    for index, (label, value, accent) in enumerate(panels):
        x = 20 + index * 164
        items.append(
            f''' <g transform="translate({x} 80)">
  <rect width="154" height="116" rx="0" fill="#1c2030" stroke="#344052"/>
  <text x="77" y="40" text-anchor="middle" fill="#b3bbcc" font-family="monospace" font-size="11" letter-spacing=".5">{label}</text>
  <text x="77" y="90" text-anchor="middle" fill="{accent}" font-family="Segoe UI,Arial,sans-serif" font-size="40" font-weight="700">{value:,}</text>
 </g>'''
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="520" height="266" viewBox="0 0 520 266" role="img" aria-labelledby="title desc">
 <title id="title">GitHub public profile stats</title>
 <desc id="desc">{repositories} public repositories, {stars} stars earned, and {followers} followers. Refreshed daily from GitHub's public API.</desc>
 <defs><linearGradient id="edge"><stop stop-color="#8abbbd"/><stop offset="1" stop-color="#d08c98"/></linearGradient></defs>
 <rect x="2" y="2" width="516" height="262" rx="0" fill="#11131e" stroke="#344052" stroke-width="2"/>
 <path d="M20 3h180" stroke="url(#edge)" stroke-width="3"/>
 <text x="20" y="38" fill="#8abbbd" font-family="monospace" font-size="13" letter-spacing="1.4">GITHUB  /  PUBLIC ACTIVITY</text>
{''.join(items)}
 <text x="493" y="248" text-anchor="end" fill="#b3bbcc" font-family="monospace" font-size="11" letter-spacing="1">DAILY SYNC</text>
</svg>
'''


def top_languages_svg(language_totals: dict[str, int]) -> str:
    total = sum(language_totals.values())
    languages = sorted(language_totals.items(), key=lambda item: item[1], reverse=True)[:5]
    rows = []
    for index, (language, byte_count) in enumerate(languages):
        y = 77 + index * 26
        safe_language = html.escape(language)
        percentage = byte_count / total * 100 if total else 0
        width = max(2, round(235 * percentage / 100))
        color = LANGUAGE_COLORS.get(language, "#8abbbd")
        rows.append(
            f''' <g transform="translate(20 {y})">
  <text x="0" y="12" fill="#cfd6e4" font-family="Segoe UI,Arial,sans-serif" font-size="12">{safe_language}</text>
  <rect x="126" y="2" width="235" height="10" rx="0" fill="#253346"/>
  <rect x="126" y="2" width="{width}" height="10" rx="0" fill="{color}"/>
  <text x="385" y="12" text-anchor="end" fill="#b3bbcc" font-family="monospace" font-size="11">{percentage:.1f}%</text>
 </g>'''
        )
    if not rows:
        rows.append(' <text x="260" y="125" text-anchor="middle" fill="#b3bbcc" font-family="Segoe UI,Arial,sans-serif" font-size="14">No public language data yet</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="430" height="220" viewBox="0 0 430 220" role="img" aria-labelledby="title desc">
 <title id="title">Most used languages</title>
 <desc id="desc">Top programming languages by bytes across public, non-fork repositories, refreshed daily.</desc>
 <defs><linearGradient id="edge"><stop stop-color="#8abbbd"/><stop offset="1" stop-color="#d08c98"/></linearGradient></defs>
 <rect x="2" y="2" width="426" height="216" rx="0" fill="#11131e" stroke="#344052" stroke-width="2"/>
 <path d="M20 3h180" stroke="url(#edge)" stroke-width="3"/>
 <text x="20" y="39" fill="#8abbbd" font-family="monospace" font-size="13" letter-spacing="1.2">LANGUAGES  /  BYTES</text>
{''.join(rows)}
 <text x="408" y="205" text-anchor="end" fill="#b3bbcc" font-family="monospace" font-size="9" letter-spacing=".8">DAILY SYNC</text>
</svg>
'''


def main() -> None:
    username = os.environ.get("GITHUB_USERNAME", "shubh26000").strip()
    if not username:
        raise RuntimeError("GITHUB_USERNAME is empty")

    profile = fetch_profile(username)
    repositories = fetch_repositories(username)
    public_repositories = [
        repo for repo in repositories
        if repo.get("private") is False and repo.get("visibility") == "public"
    ]
    stars = sum(repo.get("stargazers_count", 0) for repo in public_repositories if isinstance(repo.get("stargazers_count", 0), int))
    followers = profile.get("followers", 0)
    if not isinstance(followers, int):
        raise RuntimeError("GitHub profile response did not include a follower count")

    language_totals = fetch_language_totals(username, public_repositories)
    ASSETS.mkdir(parents=True, exist_ok=True)
    (ASSETS / "profile-stats.svg").write_text(
        profile_stats_svg(len(public_repositories), stars, followers), encoding="utf-8", newline="\n"
    )
    (ASSETS / "top-languages.svg").write_text(
        top_languages_svg(language_totals), encoding="utf-8", newline="\n"
    )
    print("Generated self-hosted profile stats and language cards.")


if __name__ == "__main__":
    main()
