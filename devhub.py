"""Print a single GitHub activity snapshot for GitHubFeed.qml."""

import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CACHE_HOME = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
CACHE = CACHE_HOME / "caelestia-devhub" / "snapshot.json"
TTL = 10 * 60
WEEKS_PER_PAGE = 26
MAX_ROWS = 20
LOGIN = re.compile(r"[A-Za-z0-9_-]{1,100}")
REPO = re.compile(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+")
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]

QUERY = """
query CaelestiaDevHub {
  viewer {
    login
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
    repositories(first: 20, ownerAffiliations: [OWNER], privacy: PUBLIC,
                 orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes { nameWithOwner updatedAt stargazerCount primaryLanguage { name color } }
    }
    issues(first: 30, orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes { title state number updatedAt repository { nameWithOwner visibility } }
    }
    pullRequests(first: 30, orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes { title state number updatedAt isDraft repository { nameWithOwner visibility } }
    }
  }
}
"""


def week_cells(week):
    """Place each date in its weekday slot, even in a partial week."""
    cells = [None] * 7
    for day in week["contributionDays"]:
        date = dt.date.fromisoformat(day["date"])
        count = max(0, int(day["contributionCount"]))
        level = day.get("contributionLevel")
        shade = LEVELS.index(level) if level in LEVELS else min(4, count)
        sunday_first = date.isoweekday() % 7
        cells[sunday_first] = {"date": date.isoformat(), "n": count, "level": shade}
    return cells


def calendar_page(weeks):
    cells = [day for week in weeks for day in week]
    days = [day for day in cells if day]
    return {
        "cells": cells,
        "total": sum(day["n"] for day in days),
        "start": days[0]["date"] if days else "",
        "end": days[-1]["date"] if days else "",
    }


def current_streak(days):
    # An unfinished day shouldn't break yesterday's streak.
    if not days[-1]["n"]:
        days = days[:-1]
    streak = 0
    for day in reversed(days):
        if not day["n"]:
            break
        streak += 1
    return streak


def calendar(weeks):
    rows = [week_cells(week) for week in weeks if week["contributionDays"]]
    if not rows:
        raise ValueError("Missing contribution calendar")

    days = [day for row in rows for day in row if day]
    size = WEEKS_PER_PAGE
    padding = [[None] * 7 for _ in range(2 * size - len(rows))]
    grid = (padding + rows)[-2 * size:]
    return {
        "pages": [calendar_page(grid[size:]), calendar_page(grid[:size])],
        "week": sum(day["n"] for day in days[-7:]),
        "streak": current_streak(days),
        "active": sum(day["n"] > 0 for day in days[-30:]),
    }


def clean(text):
    return " ".join(str(text).split())[:240]


def repository_row(repo):
    path = repo["nameWithOwner"]
    if not REPO.fullmatch(path):
        return None

    language = repo.get("primaryLanguage") or {}
    color = language.get("color") or ""
    return {
        "title": path.split("/", 1)[1],
        "path": path,
        "subtitle": clean(language.get("name") or "Repository"),
        "state": "REPO",
        "langColor": color if re.fullmatch(r"#[0-9a-fA-F]{6}", color) else "",
        "stars": int(repo["stargazerCount"]),
        "updated": repo["updatedAt"],
    }


def discussion_row(item, kind):
    # The issue and PR connections can also return private or internal items.
    repo = item.get("repository") or {}
    path = repo.get("nameWithOwner", "")
    if repo.get("visibility") != "PUBLIC" or not REPO.fullmatch(path):
        return None

    number = int(item["number"])
    state = item["state"]
    if item.get("isDraft") and state == "OPEN":
        state = "DRAFT"
    return {
        "title": clean(item["title"]),
        "path": f"{path}/{kind}/{number}",
        "subtitle": f"{path} #{number}",
        "state": state,
        "updated": item["updatedAt"],
    }


def rows(connection, make_row, *args):
    result = []
    for node in connection["nodes"]:
        if node:
            row = make_row(node, *args)
            if row:
                result.append(row)
    return result[:MAX_ROWS]


def view(data):
    viewer = data["data"]["viewer"]
    login = viewer["login"]
    if not LOGIN.fullmatch(login):
        raise ValueError("Invalid GitHub login")

    weeks = viewer["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {
        **calendar(weeks),
        "login": login,
        "groups": [
            rows(viewer["repositories"], repository_row),
            rows(viewer["issues"], discussion_row, "issues"),
            rows(viewer["pullRequests"], discussion_row, "pull"),
        ],
        "saved": int(time.time()),
    }


class SyncError(Exception):
    """A short status code understood by the dashboard."""


def failure_status(message):
    message = message.lower()
    reasons = {
        "limited": ("rate limit", "rate_limit", "ratelimited"),
        "auth": ("auth login", "authentication", "bad credentials", "401", "gh_token"),
        "offline": ("connect", "timeout", "resolve", "network", "dial tcp", "no such host"),
    }
    for status, phrases in reasons.items():
        if any(phrase in message for phrase in phrases):
            return status
    return "error"


def query():
    command = ["gh", "api", "--hostname", "github.com", "graphql", "-f", "query=" + QUERY]
    env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", GH_PAGER="cat")
    try:
        result = subprocess.run(
            command,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=15,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError as error:
        raise SyncError("missing") from error
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SyncError("offline") from error

    if result.returncode:
        raise SyncError(failure_status(result.stderr + result.stdout))
    data = json.loads(result.stdout)
    if data.get("errors"):
        raise SyncError("error")
    return view(data)


def read_cache():
    try:
        data = json.loads(CACHE.read_text())
        if (
            data.get("v") == 1
            and LOGIN.fullmatch(data["login"])
            and len(data["groups"]) == 3
            and len(data["pages"]) == 2
            and all(len(page["cells"]) == WEEKS_PER_PAGE * 7 for page in data["pages"])
            and isinstance(data["saved"], int)
        ):
            return data
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None
    return None


def save(snapshot):
    CACHE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=CACHE.parent, delete=False) as file:
        temp = Path(file.name)
        try:
            json.dump(snapshot, file)
            file.flush()
            temp.replace(CACHE)
        finally:
            temp.unlink(missing_ok=True)


def load(force=False):
    cached = read_cache()
    if not force and cached and 0 <= time.time() - cached["saved"] < TTL:
        return {"status": "ok", "data": cached}

    try:
        fresh = dict(query(), v=1)
    except SyncError as error:
        return {"status": str(error), "data": cached}
    except (ValueError, TypeError, IndexError, KeyError, AttributeError):
        return {"status": "error", "data": cached}

    try:
        save(fresh)
    except OSError:
        pass  # A read-only cache shouldn't hide a successful refresh.
    return {"status": "ok", "data": fresh}


if __name__ == "__main__":
    print(json.dumps(load("--refresh" in sys.argv)))
