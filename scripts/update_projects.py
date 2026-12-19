#!/usr/bin/env python3
"""Refresh profile README project cards from the owner's public repositories."""

from __future__ import annotations

import html
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

START_MARKER = "<!-- PROJECTS:START -->"
END_MARKER = "<!-- PROJECTS:END -->"
README = Path("README.md")
FEATURED_PROJECTS = ["dino-browser", "fall-detection-system-aegis-ai-"]
API_BASE = "https://api.github.com"


def fetch_repositories(owner: str) -> list[dict[str, object]]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-readme-project-refresh",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN", "")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    repos: list[dict[str, object]] = []
    page = 1
    while True:
        query = urlencode(
            {"type": "owner", "sort": "updated", "direction": "desc", "per_page": 100, "page": page}
        )
        request = Request(f"{API_BASE}/users/{quote(owner, safe='')}/repos?{query}", headers=headers)
        try:
            with urlopen(request, timeout=20) as response:
                batch = json.load(response)
        except (HTTPError, URLError, TimeoutError) as exc:
            raise RuntimeError(f"Could not fetch GitHub repositories: {exc}") from exc
        if not isinstance(batch, list):
            raise RuntimeError("GitHub returned an unexpected repository response")
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def eligible_repositories(owner: str, repos: list[dict[str, object]]) -> list[dict[str, object]]:
    profile_repo = f"{owner}/{owner}".casefold()
    selected = []
    for repo in repos:
        repo_owner = repo.get("owner") or {}
        full_name = str(repo.get("full_name", ""))
        if not isinstance(repo_owner, dict):
            continue
        if str(repo_owner.get("login", "")).casefold() != owner.casefold():
            continue
        if full_name.casefold() == profile_repo:
            continue
        # Fail closed: only repos the API explicitly identifies as public can appear.
        if repo.get("private") is not False or repo.get("visibility") != "public":
            continue
        if repo.get("fork") is True or repo.get("archived") is True:
            continue
        if repo.get("disabled") is True:
            continue
        name = str(repo.get("name") or "")
        if not name or full_name.casefold() != f"{owner}/{name}".casefold():
            continue
        if name.casefold() in FEATURED_PROJECTS or "featured" in (repo.get("topics") or []):
            selected.append(repo)

    selected.sort(key=lambda repo: str(repo.get("created_at") or ""), reverse=True)
    return selected


def project_cards(repos: list[dict[str, object]]) -> str:
    names = {str(repo.get("name", "")).casefold() for repo in repos}
    projects = {
        "dino-browser": '''<td width="50%" valign="top">
      <a href="https://github.com/shubh26000/dino-browser"><img src="assets/browser.svg" width="100%" alt="Dino Browser"></a>
      <p>My browser for Windows, with previews for Android and Apple silicon Macs. Choose what to block on each site, swipe between pages and tune audio with a ten-band equalizer.</p>
      <p><code>Electron</code> <code>JavaScript</code> <code>Kotlin</code></p>
      <a href="https://github.com/shubh26000/dino-browser">Explore Dino Browser ↗</a> · <a href="https://github.com/shubh26000/dino-browser#readme">Watch demo</a>
    </td>''',
        "fall-detection-system-aegis-ai-": '''<td width="50%" valign="top">
      <a href="https://github.com/shubh26000/fall-detection-system-aegis-ai-"><img src="assets/aegis.svg" width="100%" alt="Aegis Care"></a>
      <p>A wearable that detects possible falls and sends emergency alerts. I paired a motion sensor with an Android companion app and a Gemini-powered assistant.</p>
      <p><code>ESP8266</code> <code>MPU6050</code> <code>Java</code></p>
      <a href="https://github.com/shubh26000/fall-detection-system-aegis-ai-">Explore Aegis Care ↗</a>
    </td>''',
    }
    selected = [projects[name] for name in FEATURED_PROJECTS if name in names]
    blocks = []
    if selected:
        blocks.append('<table>\n  <tr>\n    ' + "\n    ".join(selected) + '\n  </tr>\n</table>')
    rows = []
    for repo in repos:
        name = str(repo["name"])
        if name.casefold() in FEATURED_PROJECTS:
            continue
        url = "https://github.com/" + quote(str(repo["full_name"]), safe="/")
        description = html.escape(" ".join(str(repo.get("description") or "").split()))
        language = html.escape(str(repo.get("language") or ""))
        rows.append(f'  <tr><td><a href="{url}"><strong>{html.escape(name)}</strong></a></td>'
                    f'<td>{description}</td><td>{language}</td></tr>')
    if rows:
        blocks.append("### More featured projects\n\n<table>\n" + "\n".join(rows) + "\n</table>")
    return "\n\n".join(blocks)


def main() -> None:
    owner = os.environ.get("GITHUB_USERNAME", "shubh26000").strip()
    if not owner:
        raise RuntimeError("GITHUB_USERNAME is empty")

    readme = README.read_text(encoding="utf-8")
    if readme.count(START_MARKER) != 1 or readme.count(END_MARKER) != 1:
        raise RuntimeError("README must contain exactly one PROJECTS:START and PROJECTS:END marker")
    start = readme.index(START_MARKER) + len(START_MARKER)
    end = readme.index(END_MARKER)
    if end < start:
        raise RuntimeError("Project markers are out of order")

    repos = eligible_repositories(owner, fetch_repositories(owner))
    updated = readme[:start] + "\n" + project_cards(repos) + "\n" + readme[end:]
    if updated != readme:
        README.write_text(updated, encoding="utf-8", newline="\n")
        print(f"Updated featured projects with {len(repos)} public repositories.")
    else:
        print("Featured projects are already up to date.")


if __name__ == "__main__":
    main()
