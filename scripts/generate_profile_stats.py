#!/usr/bin/env python3
"""Generate a small self-hosted SVG from public GitHub profile counts."""

from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://api.github.com"
OUTPUT = Path("assets/player-stats.svg")
README = Path("README.md")
START_MARKER = "<!-- PLAYER-STATS:START -->"
END_MARKER = "<!-- PLAYER-STATS:END -->"


def get_json(url: str) -> object:
    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "profile-player-stats",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urlopen(request, timeout=20) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not read public GitHub profile data: {exc}") from exc


def public_repo_count(username: str) -> int:
    count = 0
    page = 1
    while True:
        query = urlencode({"type": "owner", "per_page": 100, "page": page})
        repos = get_json(f"{API}/users/{username}/repos?{query}")
        if not isinstance(repos, list):
            raise RuntimeError("GitHub returned an unexpected repository response")
        count += sum(
            1
            for repo in repos
            if isinstance(repo, dict)
            and repo.get("private") is False
            and repo.get("visibility") == "public"
        )
        if len(repos) < 100:
            return count
        page += 1


def profile_stats_svg(repositories: int, followers: int, following: int) -> str:
    description = (
        f"Public GitHub profile statistics: {repositories} public repositories, "
        f"{followers} followers, and {following} following. Refreshed daily by GitHub Actions."
    )
    values = (repositories, followers, following)
    labels = ("PUBLIC REPOSITORIES", "FOLLOWERS", "FOLLOWING")
    accents = ("#5fd4d0", "#d46a9f", "#e8c468")
    panels = []
    for index, (label, value, accent) in enumerate(zip(labels, values, accents)):
        y = 64 + index * 87
        panels.append(
            f''' <g transform="translate(30 {y})">
  <rect width="540" height="78" rx="12" fill="#11162a" stroke="#344052"/>
  <text x="22" y="48" fill="#cfd6e4" font-family="monospace" font-size="15">{label}</text>
  <text x="505" y="51" text-anchor="end" fill="{accent}" font-family="Segoe UI,Arial,sans-serif" font-size="40" font-weight="700">{value}</text>
 </g>'''
        )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="600" height="360" viewBox="0 0 600 360" role="img" aria-labelledby="title desc">
 <title id="title">GitHub player statistics</title>
 <desc id="desc">{description}</desc>
 <defs><linearGradient id="edge"><stop stop-color="#5fd4d0"/><stop offset="1" stop-color="#d46a9f"/></linearGradient></defs>
 <rect x="2" y="2" width="596" height="356" rx="20" fill="#0b0f1a" stroke="#344052" stroke-width="2"/>
 <path d="M20 3h220" stroke="url(#edge)" stroke-width="3"/>
 <text x="30" y="42" fill="#5fd4d0" font-family="monospace" font-size="14" letter-spacing="2">PLAYER STATS // PUBLIC DATA</text>
{''.join(panels)}
 <text x="570" y="340" text-anchor="end" fill="#93a2b9" font-family="monospace" font-size="10" letter-spacing="1">DAILY SYNC</text>
</svg>
'''


def update_readme_metrics(repositories: int, followers: int, following: int) -> None:
    readme = README.read_text(encoding="utf-8")
    if readme.count(START_MARKER) != 1 or readme.count(END_MARKER) != 1:
        raise RuntimeError("README must contain exactly one PLAYER-STATS marker pair")
    start = readme.index(START_MARKER) + len(START_MARKER)
    end = readme.index(END_MARKER)
    if end < start:
        raise RuntimeError("PLAYER-STATS markers are out of order")
    summary = (
        f"\n<p align=\"center\"><code>PUBLIC REPOSITORIES: {repositories}</code> · "
        f"<code>FOLLOWERS: {followers}</code> · <code>FOLLOWING: {following}</code></p>\n"
    )
    updated = readme[:start] + summary + readme[end:]
    if updated != readme:
        README.write_text(updated, encoding="utf-8", newline="\n")


def main() -> None:
    username = os.environ.get("GITHUB_USERNAME", "shubh26000").strip()
    if not username:
        raise RuntimeError("GITHUB_USERNAME is empty")
    profile = get_json(f"{API}/users/{username}")
    if not isinstance(profile, dict):
        raise RuntimeError("GitHub returned an unexpected profile response")
    followers = profile.get("followers")
    following = profile.get("following")
    if not isinstance(followers, int) or not isinstance(following, int):
        raise RuntimeError("GitHub profile response did not include follower counts")

    repositories = public_repo_count(username)
    svg = profile_stats_svg(repositories, followers, following)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(svg, encoding="utf-8", newline="\n")
    update_readme_metrics(repositories, followers, following)
    print("Generated assets/player-stats.svg from public GitHub API data.")


if __name__ == "__main__":
    main()

