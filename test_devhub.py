"""Offline checks for the feed and installer. Run with python3 test_devhub.py."""

import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import devhub
import installer


def week(*counts):
    # 1 January 2026 was a Thursday. A short first week exercises the leading blanks.
    return {
        "contributionDays": [
            {"date": f"2026-01-0{day}", "contributionCount": count}
            for day, count in enumerate(counts, 1)
        ]
    }


def response():
    return {
        "data": {
            "viewer": {
                "login": "demo",
                "contributionsCollection": {"contributionCalendar": {"weeks": [week(0, 2, 1)]}},
                "repositories": {"nodes": []},
                "issues": {"nodes": []},
                "pullRequests": {"nodes": []},
            }
        }
    }


class CalendarTests(unittest.TestCase):
    def test_partial_week(self):
        stats = devhub.calendar([week(0, 2, 1)])
        recent, earlier = stats["pages"]
        self.assertEqual(len(recent["cells"]), 182)
        self.assertEqual(recent["cells"][-7:-3], [None] * 4)
        self.assertEqual(recent["cells"][-3]["date"], "2026-01-01")
        self.assertEqual(recent["total"], 3)
        self.assertEqual(earlier["total"], 0)
        self.assertEqual(stats["week"], 3)
        self.assertEqual(stats["active"], 2)

    def test_streak_can_end_yesterday(self):
        for counts, expected in [((0, 2, 1), 2), ((1, 2, 0), 2), ((1, 0, 0), 0)]:
            with self.subTest(counts=counts):
                self.assertEqual(devhub.calendar([week(*counts)])["streak"], expected)

    def test_recent_limits_use_dates_across_weeks(self):
        start = date(2026, 1, 4)
        weeks = []
        for index in range(53):
            days = [
                {"date": (start + timedelta(days=index * 7 + i)).isoformat(), "contributionCount": 1}
                for i in range(7)
            ]
            weeks.append({"contributionDays": days})
        stats = devhub.calendar(weeks)
        self.assertEqual(stats["active"], 30)
        self.assertEqual(stats["week"], 7)
        self.assertEqual([page["total"] for page in stats["pages"]], [182, 182])
        self.assertEqual(stats["pages"][1]["start"], "2026-01-11")


class FeedTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name) / "snapshot.json"
        cache_patch = patch.object(devhub, "CACHE", self.cache)
        cache_patch.start()
        self.addCleanup(cache_patch.stop)

    def test_rows_keep_public_items_and_draft_state(self):
        data = response()
        user = data["data"]["viewer"]
        repo = {"nameWithOwner": "demo/code", "visibility": "PUBLIC"}
        item = {
            "repository": repo,
            "title": "Try   the new layout",
            "state": "OPEN",
            "number": 9,
            "updatedAt": "2026-01-01T00:00:00Z",
        }
        user["repositories"]["nodes"] = [
            dict(repo, primaryLanguage=None, stargazerCount=0, updatedAt=item["updatedAt"])
        ]
        user["issues"]["nodes"] = [
            dict(item, title="private title", repository=dict(repo, visibility="PRIVATE")),
            item,
        ]
        user["pullRequests"]["nodes"] = [dict(item, isDraft=True)]
        repos, issues, pulls = devhub.view(data)["groups"]
        self.assertEqual(repos[0]["subtitle"], "Repository")
        self.assertEqual([row["title"] for row in issues], ["Try the new layout"])
        self.assertEqual(issues[0]["path"], "demo/code/issues/9")
        self.assertEqual(pulls[0]["path"], "demo/code/pull/9")
        self.assertEqual(pulls[0]["state"], "DRAFT")

    def test_cache_and_offline_refresh(self):
        reply = subprocess.CompletedProcess([], 0, json.dumps(response()), "")
        with patch("subprocess.run", return_value=reply) as cli:
            first = devhub.load()
            self.assertEqual(first["status"], "ok")
            self.assertEqual(devhub.load(), first)
            cli.assert_called_once()
        self.assertEqual(self.cache.stat().st_mode & 0o777, 0o600)
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("gh", 1)):
            result = devhub.load(force=True)
        self.assertEqual(result, {"status": "offline", "data": first["data"]})

    def test_cli_errors(self):
        with patch("subprocess.run", side_effect=FileNotFoundError):
            self.assertEqual(devhub.load(), {"status": "missing", "data": None})
        for message, status in [
            ("gh auth login", "auth"),
            ("rate limit", "limited"),
            ("dial tcp", "offline"),
            ("", "error"),
        ]:
            reply = subprocess.CompletedProcess([], 1, "", message)
            with self.subTest(message=message), patch("subprocess.run", return_value=reply):
                self.assertEqual(devhub.load()["status"], status)

    def test_bad_cache_and_incomplete_response(self):
        self.cache.write_text("broken")
        self.assertIsNone(devhub.read_cache())
        reply = subprocess.CompletedProcess([], 0, '{"data": null}', "")
        with patch("subprocess.run", return_value=reply):
            self.assertEqual(devhub.load(), {"status": "error", "data": None})


# Independent of the installer's insertion strings so a wrong anchor fails the test.
DASHBOARD = """import qs.components
Item {
    id: root
    required property ScreenState screenState
    readonly property var dashboardTabs: {
        const allTabs = [
            { component: notesComponent },
            {
                component: performanceComponent,
                enabled: true
            }
        ];
        return allTabs;
    }
    Item {
        Item {
            Component {
                id: performanceComponent
                Item {}
            }
        }
    }
}
"""


class InstallerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        config = root / "config"
        env = patch.dict(os.environ, {
            "XDG_CONFIG_HOME": str(config),
            "XDG_CACHE_HOME": str(root / "cache"),
            "XDG_STATE_HOME": str(root / "state"),
        })
        env.start()
        self.addCleanup(env.stop)
        shell = config / "quickshell/caelestia"
        self.dashboard = shell / "modules/dashboard/Content.qml"
        self.dashboard.parent.mkdir(parents=True)
        self.module = self.dashboard.parent / "devhub"
        (shell / "shell.qml").touch()
        self.dashboard.write_text(DASHBOARD)

    def run_installer(self, action, restart=False):
        with redirect_stdout(StringIO()):
            installer.run(action, restart)

    def test_repeat_install_and_uninstall_keep_other_edits(self):
        self.run_installer("install")
        self.run_installer("install")
        content = self.dashboard.read_text()
        self.assertEqual(content.count('text: "DevHub"'), 1)
        self.assertIn("notesComponent", content)
        self.assertTrue((self.module / "GitHubFeed.qml").exists())
        self.dashboard.write_text(content + "// added later\n")
        self.run_installer("uninstall")
        self.assertEqual(self.dashboard.read_text(), DASHBOARD + "// added later\n")
        self.assertFalse(self.module.exists())

    def test_unrecognized_layout_and_edited_markers(self):
        with self.assertRaises(ValueError):
            installer.transform("unknown layout")
        modified = installer.transform(DASHBOARD).replace('"code"', '"other"')
        with self.assertRaises(ValueError):
            installer.transform(modified, remove=True)

    def test_edited_component_is_preserved(self):
        self.run_installer("install")
        card = self.module / "MetricCard.qml"
        card.write_text("// my changes")
        with self.assertRaises(ValueError):
            self.run_installer("uninstall")
        self.assertEqual(card.read_text(), "// my changes")

    def test_failed_restart_rolls_back_all_files(self):
        with patch.object(installer, "restart", side_effect=[RuntimeError("failed"), None]):
            with self.assertRaises(RuntimeError):
                self.run_installer("install", restart=True)
        self.assertEqual(self.dashboard.read_text(), DASHBOARD)
        self.assertEqual(list(self.module.glob("*")), [])


if __name__ == "__main__":
    unittest.main()
