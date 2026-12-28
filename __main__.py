"""Install the DevHub tab in the current user's Caelestia shell."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
SHELL = CONFIG / "quickshell" / "caelestia"
DASH = SHELL / "modules/dashboard"
TARGET = DASH / "Content.qml"
MODULE = DASH / "devhub"
STATE = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state") / "caelestia-devhub"
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache") / "caelestia-devhub" / "snapshot.json"
NAMES = ("DevHub.qml", "devhub.py")
# Insert at two unambiguous anchors, outside any Notes installer blocks.
TAB = '''            // >>> caelestia-devhub tab
            {
                component: devHubComponent,
                iconName: "code",
                text: "DevHub",
                enabled: true
            },
            // <<< caelestia-devhub tab
'''
PANE = '''            // >>> caelestia-devhub pane
            Component {
                id: devHubComponent

                Item {
                    implicitWidth: 884
                    implicitHeight: 414

                    Loader {
                        id: devHubLoader
                        anchors.fill: parent
                        active: root.dashboardTabs[root.screenState.dashboardTab]?.component === devHubComponent
                        source: Qt.resolvedUrl("devhub/DevHub.qml")
                    }

                    StyledText {
                        anchors.centerIn: parent
                        visible: devHubLoader.status === Loader.Error
                        text: "DevHub could not load. Reinstall the tab to repair it."
                    }
                }
            }

            // <<< caelestia-devhub pane
'''
ANCHORS = [('            {\n                component: performanceComponent,', TAB),
           ('            Component {\n                id: performanceComponent', PANE)]

def source(name):
    if zipfile.is_zipfile(sys.argv[0]):
        with zipfile.ZipFile(sys.argv[0]) as z:
            return z.read(name)
    return Path(__file__).with_name(name).read_bytes()

def transform(text, remove=False):
    if "caelestia-devhub" in text:
        if text.count(TAB) != 1 or text.count(PANE) != 1 or text.count("caelestia-devhub") != 4:
            raise ValueError("DevHub markers have been edited. No changes made.")
        return text.replace(TAB, "").replace(PANE, "") if remove else text
    if 'devHubComponent' in text or '"DevHub"' in text:
        raise ValueError("An unrecognized DevHub tab is already present.")
    if remove:
        return text
    if not all(s in text for s in ["id: root", "readonly property var dashboardTabs:",
                                   "required property ScreenState screenState", "import qs.components"]):
        raise ValueError("This shell uses another dashboard layout. No changes made.")
    for anchor, block in ANCHORS:
        if text.count(anchor) != 1:
            raise ValueError("Cannot locate a unique Performance tab. No changes made.")
        text = text.replace(anchor, block + anchor)
    return text

def write(path, content):
    mode = (path.stat().st_mode & 0o777) if path.exists() else 0o600
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)

def validate(content, files):
    compile(files["devhub.py"], "devhub.py", "exec")
    qt6 = Path("/usr/lib/qt6/bin/qmlformat")
    fmt = str(qt6) if qt6.is_file() else shutil.which("qmlformat")
    if not fmt:
        return
    with tempfile.TemporaryDirectory() as d:
        for name, raw in [("Content.qml",content),("DevHub.qml",files["DevHub.qml"])]:
            f = Path(d)/name
            f.write_bytes(raw)
            r = subprocess.run([fmt,str(f)],stdout=subprocess.DEVNULL,timeout=15)
            if r.returncode:
                raise ValueError("The Qt syntax check failed for "+name+". No changes made.")

def restart():
    subprocess.run(["caelestia","shell","-r","-d"], check=True, timeout=30)
    time.sleep(1.8)
    result = subprocess.run(["qs","-c","caelestia","list","-j"],capture_output=True,text=True,timeout=6)
    if result.returncode or not result.stdout.strip().startswith("[") or not json.loads(result.stdout):
        raise RuntimeError("Caelestia did not stay running.")

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("check","install","uninstall"), nargs="?",default="install")
    cli.add_argument("--restart",action="store_true", help="Restart Caelestia after the change.")
    args = cli.parse_args()
    remove = args.action == "uninstall"
    if os.geteuid() == 0:
        raise ValueError("Run this as your normal desktop user, without sudo.")
    if not TARGET.is_file() or not (SHELL/"shell.qml").is_file():
        raise ValueError(f"Expected a user shell at {SHELL}. No system files were changed.")
    if TARGET.is_symlink() or MODULE.is_symlink() or not TARGET.resolve().is_relative_to(CONFIG.resolve()):
        raise ValueError("Expected a regular dashboard under your user config. No changes made.")
    if args.restart and (not shutil.which("qs") or not shutil.which("caelestia")):
        raise ValueError("The --restart option needs the Caelestia and Quickshell commands.")
    raw = TARGET.read_bytes()
    files = {name:source(name) for name in NAMES}
    edited = transform(raw.decode(),remove).encode()
    if not remove:
        validate(edited,files)
    current = {}
    for name, expected in files.items():
        file = MODULE/name
        if file.is_symlink():
            raise ValueError(f"Refusing to change symbolic link {file}.")
        current[name] = file.read_bytes() if file.exists() else None
        if current[name] not in (None,expected):
            raise ValueError(f"Local edits or another version found at {file}. Keep a copy before replacing it.")
    if args.action == "check":
        print("Dashboard layout and Python checks passed.",TARGET)
        print("DevHub is already registered." if raw == edited else "Ready to insert DevHub before Performance.")
        if not shutil.which("gh"):
            print("Install GitHub CLI to load your activity.")
        return
    if remove and edited == raw and not any(current.values()):
        print("DevHub is already absent.")
        return
    if not remove and edited == raw and current == files:
        print("DevHub is already installed.")
        if args.restart:
            restart()
        return
    STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    backup = STATE/f"Content-{time.time_ns()}.qml.bak"
    write(backup,raw)
    print(f"Backed up dashboard to {backup}")
    if TARGET.read_bytes()!=raw:
        raise ValueError("Dashboard changed during installation. Run again.")
    restarted = False
    try:
        if remove:
            write(TARGET,edited)
            for name in files:
                (MODULE/name).unlink(missing_ok=True)
        else:
            MODULE.mkdir(exist_ok=True,mode=0o700)
            for name, payload in files.items():
                write(MODULE/name,payload)
            write(TARGET,edited)
        if args.restart:
            restarted = True
            restart()
    except (Exception, KeyboardInterrupt):
        if TARGET.read_bytes() in (raw,edited):
            for name, before in current.items():
                if before is not None:
                    write(MODULE/name,before)
                elif (MODULE/name).is_file() and (MODULE/name).read_bytes() == files[name]:
                    (MODULE/name).unlink()
            if TARGET.read_bytes()!=raw:
                write(TARGET,raw)
            print("Restored the previous dashboard.", file=sys.stderr)
            if restarted:
                restart()
        raise
    if remove:
        CACHE.unlink(missing_ok=True)
        if MODULE.is_dir() and not any(MODULE.iterdir()):
            MODULE.rmdir()
    print("Removed DevHub." if remove else "Installed DevHub before Performance.")
    if not args.restart:
        print("Reload with  caelestia shell -r -d  or sign in to your desktop again.")

if __name__ == "__main__":
    try:
        main()
    except (OSError,RuntimeError,ValueError,subprocess.SubprocessError) as e:
        sys.exit("DevHub: "+str(e))
