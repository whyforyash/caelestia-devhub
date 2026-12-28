"""Read-only GitHub data for Caelestia DevHub. JSON on stdout, no credentials."""
from __future__ import annotations
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

TTL = 600
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home()/".cache") / "caelestia-devhub" / "snapshot.json"
QUERY = """query CaelestiaDevHub {
  viewer {
    login
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
    repositories(first:20, ownerAffiliations:[OWNER], privacy:PUBLIC,
                 orderBy:{field:UPDATED_AT,direction:DESC}) {
      nodes { nameWithOwner updatedAt stargazerCount primaryLanguage {name color} }
    }
    issues(first:30, orderBy:{field:UPDATED_AT,direction:DESC}) {
      nodes { title state number updatedAt repository { nameWithOwner visibility } }
    }
    pullRequests(first:30, orderBy:{field:UPDATED_AT,direction:DESC}) {
      nodes { title state number updatedAt isDraft repository { nameWithOwner visibility } }
    }
  }
}"""
LEVELS = ["NONE","FIRST_QUARTILE","SECOND_QUARTILE","THIRD_QUARTILE","FOURTH_QUARTILE"]
REPO = re.compile(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+")
LOGIN = re.compile(r"[A-Za-z0-9_-]{1,100}")

def clean(value):
    return " ".join(str(value).split())[:240]

def calendar(weeks):
    # GitHub groups dates Sunday through Saturday. Preserve partial edge weeks.
    valid = []
    for week in weeks:
        row = [None] * 7
        for day in week["contributionDays"]:
            date = dt.date.fromisoformat(day["date"])
            count = max(0, int(day["contributionCount"]))
            level = day.get("contributionLevel")
            level = LEVELS.index(level) if level in LEVELS else min(4, count)
            row[date.isoweekday() % 7] = dict(date=date.isoformat(), n=count, level=level)
        if any(row):
            valid.append(row)
    if not valid:
        raise ValueError("Missing calendar")
    days = [d for row in valid for d in row if d]
    # Keep yesterday's streak alive until a full day passes without activity.
    streak = 0
    for day in reversed(days if days[-1]["n"] else days[:-1]):
        if day["n"] == 0:
            break
        streak += 1
    grid = ([[None] * 7] * 52 + valid)[-52:]
    pages = []
    for section in (grid[26:], grid[:26]):
        cells = [d for row in section for d in row]
        dates = [d for d in cells if d]
        pages.append(dict(cells=cells, total=sum(d["n"] for d in dates),
                          start=dates[0]["date"] if dates else "",
                          end=dates[-1]["date"] if dates else ""))
    return dict(pages=pages, week=sum(d["n"] for d in days[-7:]), streak=streak,
                active=sum(bool(d["n"]) for d in days[-30:]))

def view(data):
    viewer = data["data"]["viewer"]
    login = viewer["login"]
    if not LOGIN.fullmatch(login):
        raise ValueError("Bad login")
    result = calendar(viewer["contributionsCollection"]["contributionCalendar"]["weeks"])
    groups = []
    for section in ("repositories", "issues", "pullRequests"):
        rows = []
        for entry in viewer[section]["nodes"]:
            if not entry:
                continue
            if section == "repositories":
                repo = entry["nameWithOwner"]
                if not REPO.fullmatch(repo):
                    continue
                lang = entry.get("primaryLanguage") or {}
                color = lang.get("color") or ""
                item = dict(title=repo.split("/", 1)[1], path=repo,
                            subtitle=clean(lang.get("name") or "Repository"), state="REPO",
                            langColor=color if re.fullmatch(r"#[0-9a-fA-F]{6}", color) else "",
                            stars=int(entry["stargazerCount"]))
            else:
                project = entry.get("repository") or {}
                repo = project.get("nameWithOwner", "")
                if project.get("visibility") != "PUBLIC" or not REPO.fullmatch(repo):
                    continue
                number = int(entry["number"])
                kind = "issues" if section == "issues" else "pull"
                item = dict(title=clean(entry["title"]), path=f"{repo}/{kind}/{number}",
                            subtitle=f"{repo} #{number}",
                            state="DRAFT" if entry.get("isDraft") and entry["state"] == "OPEN" else entry["state"])
            item["updated"] = entry["updatedAt"]
            rows.append(item)
        groups.append(rows[:20])
    return dict(result, login=login, groups=groups, saved=int(time.time()))

class Problem(Exception):
    pass

def query():
    env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", GH_PAGER="cat")
    try:
        proc = subprocess.run(["gh", "api", "--hostname", "github.com", "graphql", "-f", "query="+QUERY],
                              env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=15, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise Problem("missing")
    except (OSError, subprocess.TimeoutExpired):
        raise Problem("offline")
    if proc.returncode:
        err = (proc.stderr + proc.stdout).lower()
        if any(word in err for word in ("rate limit", "rate_limit", "ratelimited")):
            raise Problem("limited")
        if any(word in err for word in ("auth login", "authentication", "bad credentials", "401", "gh_token")):
            raise Problem("auth")
        if any(word in err for word in ("connect", "timeout", "resolve", "network", "dial tcp", "no such host")):
            raise Problem("offline")
        raise Problem("error")
    raw = json.loads(proc.stdout)
    if raw.get("errors"):
        raise Problem("error")
    return view(raw)

def read_cache():
    try:
        obj = json.loads(CACHE.read_text())
        if (obj.get("v") == 1 and LOGIN.fullmatch(obj["login"]) and len(obj["groups"]) == 3
                and len(obj["pages"]) == 2 and all(len(p["cells"]) == 182 for p in obj["pages"])
                and isinstance(obj["saved"], int)):
            return obj
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return None

def save(snapshot):
    CACHE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=CACHE.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(snapshot, f)
            f.flush()
            os.replace(tmp, CACHE)
        finally:
            tmp.unlink(missing_ok=True)

def load(force=False):
    saved = read_cache()
    if saved and not force and 0 <= time.time()-saved["saved"] < TTL:
        return {"status":"ok", "data":saved}
    try:
        data = dict(query(), v=1)
    except Problem as e:
        return {"status":str(e), "data":saved}
    except (ValueError, TypeError, IndexError, KeyError, AttributeError):
        return {"status":"error", "data":saved}
    try:
        save(data)
    except OSError:
        pass  # A read-only cache must not prevent live use.
    return {"status":"ok", "data":data}

if __name__ == "__main__":
    print(json.dumps(load("--refresh" in sys.argv)))
