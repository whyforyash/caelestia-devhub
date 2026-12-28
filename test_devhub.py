"""Offline tests. No GitHub authentication or live shell changes."""
import datetime as dt
import json, random, subprocess, tempfile, unittest, runpy, os
from pathlib import Path
from unittest.mock import patch
import devhub as dh

def example():
    today = dt.date(2026,12,28)
    start = today-dt.timedelta(days=364)
    rng = random.Random(65)
    weeks = []
    for index in range(365):
        day = start + dt.timedelta(days=index)
        if not weeks or day.weekday() == 6:
            weeks.append({"contributionDays":[]})
        value = rng.choice([0,0,0,0,0,1,1,1,2,3,5,7]) if index > 185 else int(index % 3 == 1)
        if index >= 359:
            value = [0,4,1,7,2,3][index-359]
        weeks[-1]["contributionDays"].append(dict(date=day.isoformat(),contributionCount=value,
                                                contributionLevel=dh.LEVELS[min(4,value)]))
    def timestamp(minutes):
        return (dt.datetime.now(dt.timezone.utc)-dt.timedelta(minutes=minutes)).isoformat(timespec="seconds")
    projects = [
        ("caelestia-devhub","QML","#44a51c",12,6),
        ("agent-privacy-lab","Python","#3572a5",137,4),
        ("packet-journal","Rust","#dea584",1520,3),
        ("dotfiles","Shell","#89e051",5200,2),
        ("field-notes","Markdown","#6489cb",12000,1),
        ("theme-tools","Python","#3572a5",16000,0)]
    repos = [dict(nameWithOwner="demo/"+n,updatedAt=timestamp(t),stargazerCount=stars,
                  primaryLanguage=dict(name=lang,color=color)) for n,lang,color,t,stars in projects]
    def item(title, i, state="OPEN", private=False):
        return dict(title=title, state=state, number=i, updatedAt=timestamp(i*120),
                    repository=dict(nameWithOwner="demo/caelestia-devhub",
                                    visibility="PRIVATE" if private else "PUBLIC"))
    issues = [item("Use the current theme in the calendar",21),
              item("Handle very long names and titles without overlapping timestamps",10,"CLOSED"),
              item("Private card",4,private=True)]
    pulls = [item("Add offline mode",36,"MERGED"),item("Make date ranges navigable",15)]
    return dict(data=dict(viewer=dict(login="demo",contributionsCollection=dict(contributionCalendar=dict(weeks=weeks)),
                                      repositories=dict(nodes=repos),issues=dict(nodes=issues),pullRequests=dict(nodes=pulls))))

class TestView(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        mock = patch.object(dh, 'CACHE', Path(temp.name)/'cache/snapshot.json')
        mock.start()
        self.addCleanup(mock.stop)

    def test_calendar(self):
        d=dh.view(example())
        self.assertEqual(d["streak"],5)
        self.assertEqual(d["pages"][0]["end"],"2026-12-28")
        self.assertEqual(d["pages"][0]["cells"][-6]["n"],3)
        for p in d["pages"]:
            self.assertEqual(len(p["cells"]),182)
            self.assertEqual(p["total"], sum(c["n"] for c in p["cells"] if c))
        self.assertNotIn("Private card",json.dumps(d))
        self.assertEqual(d["groups"][2][0]["path"],"demo/caelestia-devhub/pull/36")

    def test_empty_today(self):
        d=example()
        weeks=d["data"]["viewer"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        weeks[-1]["contributionDays"][-1]["contributionCount"]=0
        self.assertEqual(dh.view(d)["streak"],4)
        self.assertGreater(dh.view(d)["active"],0)

    def test_cache_and_offline(self):
        with patch("subprocess.run",return_value=subprocess.CompletedProcess([],0,json.dumps(example()),"")) as cli:
            self.assertEqual(dh.load()["status"],"ok")
            self.assertEqual(dh.load()["status"],"ok")
            cli.assert_called_once()
            self.assertEqual(dh.CACHE.stat().st_mode & 0o777,0o600)
        with patch("subprocess.run",side_effect=subprocess.TimeoutExpired("gh",1)):
            x=dh.load(True)
            self.assertEqual(x["status"],"offline")
            self.assertEqual(x["data"]["login"],"demo")

    def test_failure(self):
        with patch("subprocess.run",side_effect=FileNotFoundError()):
            self.assertEqual(dh.load(),dict(status="missing",data=None))
        for msg, expected in [("gh auth login","auth"),("rate limit","limited"),("dial tcp","offline"),("","error")]:
            with patch("subprocess.run",return_value=subprocess.CompletedProcess([],1,"",msg)):
                self.assertEqual(dh.load()["status"],expected)
        dh.CACHE.parent.mkdir()
        dh.CACHE.write_text("broken")
        self.assertIsNone(dh.read_cache())
        with patch("subprocess.run",return_value=subprocess.CompletedProcess([],0,'{"errors":[]}',"")):
            self.assertEqual(dh.load()["status"],"error")



class TestInstaller(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        choices = {"HOME":str(base), "XDG_CONFIG_HOME":str(base/"config"),
                   "XDG_CACHE_HOME":str(base/"cache"), "XDG_STATE_HOME":str(base/"state")}
        env = patch.dict(os.environ, choices)
        env.start()
        self.addCleanup(env.stop)
        self.runner=runpy.run_path(str(Path(__file__).with_name("__main__.py")))
        self.file=self.runner["TARGET"]
        self.file.parent.mkdir(parents=True)
        (self.runner["SHELL"]/"shell.qml").touch()
        a,b=self.runner["ANCHORS"]
        # Check edit boundaries separately from the host's Qt installation.
        self.original=("import qs.components\nid: root\nreadonly property var dashboardTabs:\n"
                       "required property ScreenState screenState\n// Notes\n"+a[0]+"\n"+b[0]+"\n")
        self.file.write_text(self.original)

    def test_transform(self):
        transform=self.runner["transform"]
        added=transform(self.original)
        self.assertEqual(added,transform(added))
        self.assertEqual(self.original,transform(added,True))
        self.assertIn("// Notes",added)
        self.assertEqual(transform(added+"// later edit",True),self.original+"// later edit")
        with self.assertRaises(ValueError):
            transform(added.replace("code","new-icon"))
        with self.assertRaises(ValueError):
            transform("unknown layout")

    def test_restore_on_failure(self):
        fn=self.runner["main"]
        fake={"validate":lambda *_:None, "restart":unittest.mock.Mock(side_effect=[RuntimeError("simulation"),None]),
              "source":lambda name:b"sample"}
        with patch.dict(fn.__globals__,fake), patch("sys.argv",["test","install","--restart"]), \
             patch("shutil.which",return_value="dummy"),patch("os.geteuid",return_value=1000), \
             patch("builtins.print"), self.assertRaises(RuntimeError):
            fn()
        self.assertEqual(self.file.read_text(),self.original)
        self.assertFalse((self.runner["MODULE"]/"DevHub.qml").exists())

if __name__ == "__main__":
    unittest.main()
