"""Install the dashboard files and keep unrelated Caelestia changes intact."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

# The initial release had two files and no manifest. Only replace those exact versions.
FIRST_RELEASE = {
    "DevHub.qml": "4dc983f76dee8c2c09cea41ddde1558ef9e5b29a5102ed484cc9a51469245e1e",
    "devhub.py": "b58dc5fec9a44dfe358f55f483f977062c865df4e407765824036deb9d76ada9",
}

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
INSERTIONS = {
    "            {\n                component: performanceComponent,": TAB,
    "            Component {\n                id: performanceComponent": PANE,
}


def transform(text, remove=False):
    """Add or remove our blocks without rewriting the user's QML."""
    if "caelestia-devhub" in text:
        if text.count(TAB) != 1 or text.count(PANE) != 1 or text.count("caelestia-devhub") != 4:
            raise ValueError("DevHub markers have been edited. No changes made.")
        return text.replace(TAB, "").replace(PANE, "") if remove else text
    if "devHubComponent" in text or '"DevHub"' in text:
        raise ValueError("An unrecognized DevHub tab is already present.")
    if remove:
        return text

    required = (
        "id: root",
        "readonly property var dashboardTabs:",
        "required property ScreenState screenState",
        "import qs.components",
    )
    if not all(marker in text for marker in required):
        raise ValueError("This shell uses another dashboard layout. No changes made.")
    for anchor, block in INSERTIONS.items():
        if text.count(anchor) != 1:
            raise ValueError("Cannot locate a unique Performance tab. No changes made.")
        text = text.replace(anchor, block + anchor)
    return text


def package_files():
    """Read the same module from a checkout or a Python zip application."""
    folder = Path(__file__).parent
    if not folder.is_dir():
        folder = zipfile.Path(str(folder))

    files = {"devhub.py": (folder / "devhub.py").read_bytes()}
    files["qmldir"] = (folder / "qmldir").read_bytes()
    for line in files["qmldir"].decode().splitlines():
        name = line.split()[-1]
        if not name.endswith(".qml") or Path(name).name != name:
            raise ValueError("Unexpected filename in qmldir.")
        files[name] = (folder / name).read_bytes()
    return files


def validate(content, files):
    compile(files["devhub.py"], "devhub.py", "exec")
    qt6 = Path("/usr/lib/qt6/bin/qmlformat")
    formatter = qt6 if qt6.is_file() else shutil.which("qmlformat")
    if not formatter:
        return
    with tempfile.TemporaryDirectory() as folder:
        for name, raw in {"Content.qml": content, **files}.items():
            if name.endswith(".qml"):
                path = Path(folder) / name
                path.write_bytes(raw)
                subprocess.run([formatter, path], stdout=subprocess.DEVNULL, timeout=15, check=True)


def restart():
    subprocess.run(["caelestia", "shell", "-r", "-d"], check=True, timeout=30)
    time.sleep(1.8)
    result = subprocess.run(
        ["qs", "-c", "caelestia", "list", "-j"], capture_output=True, text=True, timeout=6
    )
    if result.returncode or not result.stdout.strip().startswith("[") or not json.loads(result.stdout):
        raise RuntimeError("Caelestia did not stay running.")


def read(path):
    if path.is_symlink():
        raise ValueError(f"Refusing to change symbolic link {path}.")
    return path.read_bytes() if path.exists() else None


def write(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temp = Path(file.name)
        try:
            file.write(data)
            file.flush()
            os.fchmod(file.fileno(), mode)
            os.fsync(file.fileno())
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def apply(changes, reload_shell):
    """Undo completed writes in reverse order if a write or restart fails."""
    applied = []
    restarting = False
    try:
        for path, before, after in changes:
            if read(path) != before:
                raise ValueError(f"{path} changed during installation. Run again.")
            write(path, after)
            applied.append((path, before, after))
        if reload_shell:
            restarting = True
            restart()
    except (Exception, KeyboardInterrupt):
        for path, before, after in reversed(applied):
            if read(path) == after:
                write(path, before)
        if restarting:
            restart()
        raise


def run(action, reload_shell=False):
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    shell = config / "quickshell" / "caelestia"
    target = shell / "modules/dashboard/Content.qml"
    module = target.parent / "devhub"
    if not target.is_file() or not (shell / "shell.qml").is_file():
        raise ValueError(f"Expected a user shell at {shell}. No system files were changed.")
    if module.is_symlink() or not target.resolve().is_relative_to(config.resolve()):
        raise ValueError("Expected a regular dashboard under your user config. No changes made.")

    remove = action == "uninstall"
    files = package_files()
    original = read(target)
    edited = transform(original.decode(), remove).encode()
    if not remove:
        validate(edited, files)

    changes = []
    for name, contents in files.items():
        path = module / name
        before = read(path)
        if before is not None and before != contents:
            if hashlib.sha256(before).hexdigest() != FIRST_RELEASE.get(name):
                raise ValueError(f"Local edits or another version found at {path}. No changes made.")
        after = None if remove else contents
        if before != after:
            changes.append((path, before, after))

    # Register last on install and unregister first on removal.
    if original != edited:
        changes.insert(0 if remove else len(changes), (target, original, edited))
    if action == "check":
        print("Dashboard layout and Python checks passed.", target)
        if not shutil.which("gh"):
            print("Install GitHub CLI to load your activity.")
        return
    if not changes:
        print("DevHub is already absent." if remove else "DevHub is already installed.")
        if reload_shell and not remove:
            restart()
        return

    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    backup = state / "caelestia-devhub" / f"Content-{time.time_ns()}.qml.bak"
    backup.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    write(backup, original)
    print(f"Backed up dashboard to {backup}")
    if not remove:
        module.mkdir(exist_ok=True, mode=0o700)
    apply(changes, reload_shell)
    if remove:
        cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
        (cache / "caelestia-devhub/snapshot.json").unlink(missing_ok=True)
        if module.is_dir() and not any(module.iterdir()):
            module.rmdir()
    print("Removed DevHub." if remove else "Installed DevHub before Performance.")
    if not reload_shell:
        print("Reload with  caelestia shell -r -d  or sign in to your desktop again.")
