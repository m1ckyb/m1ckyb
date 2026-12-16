#!/usr/bin/env python3
"""Fetch public GitHub profile stats and update the STATS block in README.md."""

import json
import os
import re
import sys
import urllib.parse
import urllib.request

USERNAME = os.environ.get("GITHUB_USERNAME", "m1ckyb")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README_PATH = os.environ.get("README_PATH", "README.md")

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER, first: 100, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        url
        stargazerCount
      }
    }
    starredRepositories {
      totalCount
    }
    followers {
      totalCount
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
      }
    }
  }
}
"""


def fetch_stats() -> dict:
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN environment variable is required")

    payload = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-profile-updater",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(f"GraphQL errors: {data['errors']}")

    user = data["data"]["user"]
    repos = user["repositories"]["nodes"]
    public_repos = user["repositories"]["totalCount"]
    stars_earned = sum(r["stargazerCount"] for r in repos)
    starred_repos = user["starredRepositories"]["totalCount"]
    followers = user["followers"]["totalCount"]
    contributions = user["contributionsCollection"]["contributionCalendar"]["totalContributions"]

    recent_repo = next((r for r in repos if r["name"].lower() != USERNAME.lower()), None)

    return {
        "public_repos": public_repos,
        "starred_repos": starred_repos,
        "stars_earned": stars_earned,
        "followers": followers,
        "contributions": contributions,
        "recent_repo": recent_repo,
    }


def badge(label: str, value: str, color: str, logo: str = "github") -> str:
    enc_label = urllib.parse.quote(label, safe="")
    enc_value = urllib.parse.quote(str(value), safe="")
    return f"https://img.shields.io/badge/{enc_label}-{enc_value}-{color}?style=flat-square&logo={logo}&logoColor=white"


def render_block(stats: dict) -> str:
    badges = [
        f'  <img src="{badge("Public Repos", stats["public_repos"], "2ea44f")}" alt="Public Repos">',
        f'  <img src="{badge("Starred Repos", stats["starred_repos"], "f1c40f")}" alt="Starred Repos">',
        f'  <img src="{badge("Stars Earned", stats["stars_earned"], "e67e22")}" alt="Stars Earned">',
        f'  <img src="{badge("Followers", stats["followers"], "3498db")}" alt="Followers">',
        f'  <img src="{badge("Contributions (1y)", stats["contributions"], "8e44ad")}" alt="Yearly Contributions">',
    ]
    if stats["recent_repo"]:
        repo = stats["recent_repo"]
        badges.append(
            f'  <a href="{repo["url"]}"><img src="{badge("Last Tinkered", repo["name"], "1abc9c")}" alt="Last Tinkered"></a>'
        )
    return '<p align="center">\n' + "\n".join(badges) + "\n</p>"


def main() -> int:
    stats = fetch_stats()
    block = render_block(stats)

    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(r"<!-- STATS:START -->.*?<!-- STATS:END -->", re.DOTALL)
    replacement = f"<!-- STATS:START -->\n{block}\n<!-- STATS:END -->"
    if not pattern.search(content):
        raise RuntimeError("Could not find <!-- STATS:START --> ... <!-- STATS:END --> markers in README.md")

    updated = pattern.sub(replacement, content, count=1)
    if updated != content:
        with open(README_PATH, "w", encoding="utf-8") as f:
            f.write(updated)
        print("Updated README.md stats:", stats)
    else:
        print("README.md stats already up to date:", stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
