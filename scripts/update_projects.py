#!/usr/bin/env python3
"""Refresh profile README project cards from the owner's public repositories."""

from __future__ import annotations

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
        selected.append(repo)

    selected = [repo for repo in selected if str(repo.get("name", "")).casefold() in FEATURED_PROJECTS]
    selected.sort(key=lambda repo: FEATURED_PROJECTS.index(str(repo.get("name", "")).casefold()))
    return selected


def project_cards(repos: list[dict[str, object]]) -> str:
    names = {str(repo.get("name", "")).casefold() for repo in repos}
    if not set(FEATURED_PROJECTS).issubset(names):
        return '<p align="center"><sub>The featured projects will appear here when both repositories are public.</sub></p>'

    projects = {
        "dino-browser": '''<td width="50%" valign="top">
      <h3><a href="https://github.com/shubh26000/dino-browser">Dino Browser</a></h3>
      <p>A Windows desktop browser built with Electron and Chromium, featuring tabbed browsing, privacy controls, and a custom browser interface.</p>
      <p><img src="https://img.shields.io/badge/JavaScript-08A6DE?style=flat-square&logo=javascript&logoColor=white" alt="JavaScript"> <img src="https://img.shields.io/badge/Electron-08A6DE?style=flat-square&logo=electron&logoColor=white" alt="Electron"> <img src="https://img.shields.io/badge/Chromium-08A6DE?style=flat-square&logo=googlechrome&logoColor=white" alt="Chromium"> <img src="https://img.shields.io/badge/Node.js-8250DF?style=flat-square&logo=nodedotjs&logoColor=white" alt="Node.js"></p>
    </td>''',
        "fall-detection-system-aegis-ai-": '''<td width="50%" valign="top">
      <h3><a href="https://github.com/shubh26000/fall-detection-system-aegis-ai-">Aegis Care</a></h3>
      <p>A fall detection and emergency alert system combining an ESP8266 and MPU6050 wearable with an Android companion app and a Gemini-powered assistant.</p>
      <p><img src="https://img.shields.io/badge/ESP8266-08A6DE?style=flat-square&logo=espressif&logoColor=white" alt="ESP8266"> <img src="https://img.shields.io/badge/MPU6050-08A6DE?style=flat-square&logo=arduino&logoColor=white" alt="MPU6050"> <img src="https://img.shields.io/badge/Android-08A6DE?style=flat-square&logo=android&logoColor=white" alt="Android"> <img src="https://img.shields.io/badge/Java-8250DF?style=flat-square&logo=openjdk&logoColor=white" alt="Java"> <img src="https://img.shields.io/badge/Gemini_API-8250DF?style=flat-square&logo=googlegemini&logoColor=white" alt="Gemini API"></p>
    </td>''',
    }
    selected = [projects[name] for name in FEATURED_PROJECTS]
    return '<table>\n  <tr>\n    ' + "\n    ".join(selected) + '\n  </tr>\n</table>'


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
