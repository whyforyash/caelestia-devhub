pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

Item {
    id: root

    property var snapshot: null
    property string status: "loading"
    property bool busy: false
    property double now: Date.now()
    readonly property string login: snapshot?.login ?? ""
    readonly property string savedAgo: age((snapshot?.saved ?? 0) * 1000)
    readonly property string statusText: {
        switch (status) {
        case "ok":
            return "Updated " + savedAgo;
        case "auth":
            return "GitHub sign-in needed";
        case "offline":
            return "GitHub offline";
        case "missing":
            return "GitHub CLI missing";
        case "limited":
            return "GitHub rate limit";
        case "loading":
            return "Connecting to GitHub";
        default:
            return "Sync failed";
        }
    }

    function open(path: string): void {
        Qt.openUrlExternally("https://github.com/" + path);
    }

    function age(then: real): string {
        const minutes = Math.floor((now - then) / 60000);
        if (!isFinite(minutes))
            return "";
        if (minutes <= 0)
            return "just now";
        if (minutes < 60)
            return minutes + "m ago";
        if (minutes < 1440)
            return Math.floor(minutes / 60) + "h ago";
        if (minutes < 43200)
            return Math.floor(minutes / 1440) + "d ago";
        return Qt.formatDate(new Date(then), "d MMM yy");
    }

    function fetch(force: bool): void {
        if (fetcher.running)
            return;
        busy = true;
        const path = Quickshell.shellPath("modules/dashboard/devhub/devhub.py");
        fetcher.command = force ? ["python3", path, "--refresh"] : ["python3", path];
        fetcher.running = true;
    }

    function readResult(raw: string): void {
        try {
            const response = JSON.parse(raw);
            if (response.data)
                snapshot = response.data;
            status = response.status || "error";
            now = Date.now();
        } catch (e) {
            status = "error";
        }
        busy = false;
    }

    Component.onCompleted: fetch(false)
    Process {
        id: fetcher
        stdout: StdioCollector {
            onStreamFinished: root.readResult(text)
        }
        onExited: (code, exitStatus) => {
            if (code !== 0) {
                root.status = "error";
                root.busy = false;
            }
        }
    }
    Timer {
        running: true
        interval: 60000
        repeat: true
        onTriggered: root.now = Date.now()
    }
    Timer {
        running: true
        interval: 600000
        repeat: true
        onTriggered: root.fetch(false)
    }
}
