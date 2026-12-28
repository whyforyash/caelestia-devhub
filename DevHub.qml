pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Caelestia.Config
import qs.components
import qs.services

Item {
    id: root
    implicitWidth: 884
    implicitHeight: 414

    readonly property color ink: Colours.palette.m3onSurface
    readonly property color muted: Colours.palette.m3onSurfaceVariant
    readonly property color accent: Colours.palette.m3primary
    readonly property color rose: Colours.palette.m3tertiary
    readonly property color surface: Colours.tPalette.m3surfaceContainer
    readonly property color raised: Colours.tPalette.m3surfaceContainerHigh
    readonly property color divider: Qt.alpha(ink, 0.1)
    readonly property var titles: ["Repos", "Issues", "Pull requests"]
    property int section: 0
    property int period: 0
    property int selectedDay: -1
    property var snapshot: null
    property string status: "loading"
    property bool busy: false
    property double now: Date.now()
    readonly property var page: snapshot?.pages[period] ?? null
    readonly property var picked: page?.cells[selectedDay] ?? null
    readonly property var records: snapshot?.groups[section] ?? []
    readonly property string login: snapshot?.login ?? ""
    readonly property string statusText: ({
        "ok": "Updated " + age((snapshot?.saved ?? 0) * 1000),
        "auth": "GitHub sign-in needed",
        "offline": "GitHub offline",
        "missing": "GitHub CLI missing",
        "limited": "GitHub rate limit",
        "loading": "Connecting to GitHub",
        "error": "Sync failed"
    })[status] ?? "Sync failed"

    function open(path: string): void {
        Qt.openUrlExternally("https://github.com/" + path)
    }
    function age(then: real): string {
        const minutes = Math.floor((now - then) / 60000)
        if (!isFinite(minutes)) return ""
        if (minutes <= 0) return "just now"
        if (minutes < 60) return minutes + "m ago"
        if (minutes < 1440) return Math.floor(minutes/60) + "h ago"
        if (minutes < 43200) return Math.floor(minutes/1440) + "d ago"
        return Qt.formatDate(new Date(then), "d MMM yy")
    }
    function label(day: string): string {
        return day ? Qt.formatDate(new Date(day + "T12:00:00"), "d MMM yyyy") : ""
    }
    function heat(level: int): color {
        return level === 0 ? Qt.alpha(ink, 0.085) : Qt.alpha(accent, [0.08,0.29,0.51,0.74,1][level])
    }
    function fetch(force: bool): void {
        if (fetcher.running) return
        busy = true
        const path = Quickshell.shellPath("modules/dashboard/devhub/devhub.py")
        fetcher.command = force ? ["python3", path, "--refresh"] : ["python3", path]
        fetcher.running = true
    }
    function readResult(raw: string): void {
        try {
            const response = JSON.parse(raw)
            if (response.data) snapshot = response.data
            status = response.status || "error"
            now = Date.now()
        } catch (e) {
            status = "error"
        }
        busy = false
    }
    Component.onCompleted: fetch(false)
    Process {
        id: fetcher
        stdout: StdioCollector {
            onStreamFinished: root.readResult(text)
        }
        onExited: (code, exitStatus) => {
            if (code !== 0) {
                root.status = "error"
                root.busy = false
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

    component Hit: MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton
    }
    component Caption: StyledText {
        color: root.muted
        font: Tokens.font.body.builders.small.scale(0.86).build()
        elide: Text.ElideRight
        maximumLineCount: 1
    }
    component Glyph: MaterialIcon {
        color: root.accent
        fontStyle: Tokens.font.icon.medium
    }
    component IconButton: Rectangle {
        id: circle
        required property string glyph
        required property string hint
        property bool spin: false
        signal activated()
        width: 32
        height: 32
        radius: width/2
        opacity: enabled || spin ? 1 : 0.34
        color: Qt.alpha(root.accent, iconHit.containsMouse && enabled ? 0.21 : 0.09)
        Accessible.role: Accessible.Button
        Accessible.name: hint
        Accessible.onPressAction: if (enabled) activated()
        Glyph {
            anchors.centerIn: parent
            text: circle.glyph
            RotationAnimator on rotation {
                running: circle.spin
                from: 0
                to: 360
                duration: 1050
                loops: Animation.Infinite
            }
        }
        Hit {
            id: iconHit
            onClicked: circle.activated()
        }
    }
    component Tile: Rectangle {
        color: root.surface
        radius: 25
    }
    component Metric: Tile {
        id: metric
        required property string icon
        required property string title
        required property string value
        required property color tint
        property string unit: ""
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.fillHeight: true
        Row {
            x: 17
            y: 15
            spacing: 6
            Glyph {
                id: glyph
                text: metric.icon
                fill: 1
                color: metric.tint
                fontStyle: Tokens.font.icon.small
            }
            Caption {
                anchors.verticalCenter: glyph.verticalCenter
                text: metric.title
                color: root.ink
                font: Tokens.font.label.builders.large.scale(0.86).build()
            }
        }
        Row {
            spacing: 6
            x: 18
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 13
            StyledText {
                id: numeral
                text: metric.value
                color: metric.tint
                font: Tokens.font.headline.large
            }
            Caption {
                anchors.baseline: numeral.baseline
                text: metric.unit
            }
        }
    }

    Item {
        id: content
        anchors.fill: parent
        visible: !!root.snapshot
        Tile {
            id: chart
            width: 494
            height: 300
            Rectangle {
                id: monogram
                x: 18
                y: 16
                width: 42
                height: 42
                radius: 21
                color: root.accent
                Glyph {
                    anchors.centerIn: parent
                    color: Colours.palette.m3onPrimary
                    text: "account_tree"
                    fontStyle: Tokens.font.icon.large
                }
            }
            Row {
                id: profile
                x: 71
                y: 16
                spacing: 5
                StyledText {
                    id: name
                    text: "@" + root.login
                    font: Tokens.font.title.medium
                    color: profileHit.containsMouse ? root.accent : root.ink
                    width: Math.min(implicitWidth, 150)
                    elide: Text.ElideRight
                }
                Glyph {
                    anchors.verticalCenter: name.verticalCenter
                    text: "north_east"
                    fontStyle: Tokens.font.icon.small
                }
            }
            Caption {
                x: 72
                y: 40
                text: root.status === "ok" ? "GitHub" : "Saved " + root.age((root.snapshot?.saved ?? 0) * 1000)
            }
            Hit {
                id: profileHit
                anchors.fill: undefined
                x: 15
                y: 12
                width: profile.width + 66
                height: 50
                onClicked: root.open(root.login)
            }
            Caption {
                anchors.right: sync.left
                anchors.rightMargin: 10
                anchors.verticalCenter: sync.verticalCenter
                width: Math.min(implicitWidth, 168)
                text: root.busy ? "Updating…" : root.statusText
                color: root.status === "ok" ? root.muted : root.rose
            }
            IconButton {
                id: sync
                anchors.right: parent.right
                anchors.rightMargin: 19
                y: 21
                glyph: "refresh"
                hint: "Refresh GitHub"
                enabled: !root.busy
                spin: root.busy
                onActivated: root.fetch(true)
            }
            Row {
                x: 21
                y: 69
                spacing: 7
                StyledText {
                    id: contributions
                    color: root.accent
                    font: Tokens.font.headline.medium
                    text: root.page?.total ?? 0
                }
                StyledText {
                    anchors.baseline: contributions.baseline
                    text: root.page?.total === 1 ? "contribution" : "contributions"
                    font: Tokens.font.title.medium
                }
            }
            Row {
                y: 71
                anchors.right: parent.right
                anchors.rightMargin: 18
                spacing: 6
                IconButton {
                    glyph: "chevron_left"
                    hint: "Previous 26 weeks"
                    enabled: root.period === 0
                    onActivated: root.period = 1
                }
                IconButton {
                    glyph: "chevron_right"
                    hint: "Latest 26 weeks"
                    enabled: root.period === 1
                    onActivated: root.period = 0
                }
            }

            Item {
                id: grid
                x: 58
                y: 137
                width: 416
                height: 112
                Repeater {
                    model: ["Mon","Wed","Fri"]
                    delegate: Caption {
                        required property int index
                        required property string modelData
                        x: -39
                        y: (index*2+1)*16 + 6.5 - height/2
                        text: modelData
                    }
                }
                Repeater {
                    model: root.page ? 26 : 0
                    delegate: Caption {
                        required property int index
                        readonly property string day: root.page?.cells[index*7]?.date ?? ""
                        x: index * 16
                        y: -22
                        visible: !!day && index < 25 && (index === 0 || (index > 1 && Number(day.slice(8)) <= 7))
                        text: day ? Qt.formatDate(new Date(day+"T12:00:00"), "MMM") : ""
                    }
                }
                Repeater {
                    model: root.page?.cells ?? []
                    delegate: Rectangle {
                        required property int index
                        required property var modelData
                        width: 13
                        height: 13
                        radius: 3.5
                        x: Math.floor(index/7)*16
                        y: (index%7)*16
                        color: modelData ? root.heat(modelData.level) : "transparent"
                        border.width: index === root.selectedDay && modelData ? 1.5 : 0
                        border.color: root.ink
                    }
                }
                MouseArea {
                    id: hoverDay
                    anchors.fill: parent
                    acceptedButtons: Qt.NoButton
                    hoverEnabled: true
                    onPositionChanged: mouse => root.selectedDay = Math.floor(mouse.x/16)*7 + Math.floor(mouse.y/16)
                    onExited: root.selectedDay = -1
                }
            }
            Caption {
                x: 20
                y: 263
                width: 284
                text: root.picked
                    ? root.label(root.picked.date) + "   ·   " + root.picked.n + (root.picked.n === 1 ? " contribution" : " contributions")
                    : root.page ? root.label(root.page.start) + "  –  " + root.label(root.page.end) : ""
            }
            Row {
                y: 263
                spacing: 4
                anchors.right: parent.right
                anchors.rightMargin: 23
                Caption { id: less; text: "Less" }
                Repeater {
                    model: 5
                    delegate: Rectangle {
                        required property int index
                        anchors.verticalCenter: less.verticalCenter
                        width: 11
                        height: 11
                        radius: 3
                        color: root.heat(index)
                    }
                }
                Caption { text: "More" }
            }
        }
        RowLayout {
            anchors.top: chart.bottom
            anchors.topMargin: 10
            anchors.bottom: parent.bottom
            width: chart.width
            spacing: 10
            Metric {
                icon: "show_chart"
                title: "Last 7 days"
                value: root.snapshot?.week ?? "0"
                tint: root.accent
            }
            Metric {
                icon: "local_fire_department"
                title: "Streak"
                value: root.snapshot?.streak ?? "0"
                unit: root.snapshot?.streak === 1 ? "day" : "days"
                tint: root.rose
            }
            Metric {
                icon: "event_available"
                title: "Active days"
                value: root.snapshot?.active ?? "0"
                unit: "of 30"
                tint: Colours.palette.m3secondary
            }
        }

        Tile {
            id: workspace
            anchors.left: chart.right
            anchors.leftMargin: 10
            anchors.right: parent.right
            height: parent.height
            Rectangle {
                id: tabs
                x: 14
                y: 14
                width: parent.width - 28
                height: 42
                radius: 21
                color: root.raised
                Rectangle {
                    x: 4 + root.section * ((parent.width-8)*0.29)
                    y: 4
                    width: (parent.width - 8) * (root.section === 2 ? 0.42 : 0.29)
                    height: 34
                    radius: 17
                    color: root.accent
                    Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                    Behavior on x { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                }
                Repeater {
                    model: root.titles
                    delegate: Item {
                        id: switchTab
                        required property int index
                        required property string modelData
                        width: (tabs.width - 8) * (index === 2 ? 0.42 : 0.29)
                        height: tabs.height
                        x: 4 + (tabs.width - 8) * 0.29 * index
                        Accessible.role: Accessible.PageTab
                        Accessible.name: modelData
                        Accessible.onPressAction: root.section = index
                        StyledText {
                            anchors.centerIn: parent
                            text: switchTab.modelData
                            font: Tokens.font.label.builders.large.scale(0.86).build()
                            color: root.section === switchTab.index ? Colours.palette.m3onPrimary :
                                (tabHover.containsMouse ? root.accent : root.muted)
                        }
                        Hit {
                            id: tabHover
                            onClicked: root.section = switchTab.index
                        }
                    }
                }
            }
            ListView {
                id: projects
                x: 12
                y: 64
                width: parent.width - 24
                height: 290
                model: root.records
                boundsBehavior: Flickable.StopAtBounds
                clip: true
                onModelChanged: positionViewAtBeginning()
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    required property int index
                    readonly property bool repo: modelData.state === "REPO"
                    readonly property bool pr: root.section === 2
                    readonly property color tint: repo ? root.accent :
                        modelData.state === "MERGED" ? root.accent :
                        modelData.state === "OPEN" ? root.rose : root.muted
                    width: projects.width
                    height: 58
                    radius: 15
                    color: itemHit.containsMouse ? Qt.alpha(root.accent, 0.1) : "transparent"
                    Rectangle {
                        x: 6
                        anchors.verticalCenter: parent.verticalCenter
                        width: 36
                        height: 36
                        radius: 13
                        color: Qt.alpha(row.tint, 0.10)
                        Glyph {
                            anchors.centerIn: parent
                            color: row.tint
                            text: itemHit.containsMouse ? "north_east" :
                                row.repo ? "book_2" : row.modelData.state === "MERGED" ? "merge" :
                                row.modelData.state === "CLOSED" ? "check_circle" : row.pr ? "fork_right" : "adjust"
                        }
                    }
                    StyledText {
                        x: 52
                        y: 10
                        width: ageText.x - 61
                        elide: Text.ElideRight
                        maximumLineCount: 1
                        font: Tokens.font.label.builders.large.scale(0.86).build()
                        color: itemHit.containsMouse ? root.accent : root.ink
                        text: row.modelData.title
                    }
                    Caption {
                        id: ageText
                        y: 10
                        anchors.right: parent.right
                        anchors.rightMargin: 10
                        text: root.age(Date.parse(row.modelData.updated))
                    }
                    Row {
                        x: 52
                        y: 31
                        spacing: 6
                        Rectangle {
                            visible: row.repo && !!row.modelData.langColor
                            anchors.verticalCenter: detail.verticalCenter
                            width: 9
                            height: 9
                            radius: 5
                            color: row.modelData.langColor || root.accent
                        }
                        Caption {
                            id: detail
                            text: row.modelData.subtitle
                            width: Math.min(implicitWidth, row.width-137)
                        }
                    }
                    Row {
                        anchors.right: parent.right
                        anchors.rightMargin: 10
                        y: 31
                        spacing: 3
                        visible: !row.repo || row.modelData.stars > 0
                        Glyph {
                            anchors.verticalCenter: count.verticalCenter
                            visible: row.repo
                            text: "star"
                            color: root.rose
                            fontStyle: Tokens.font.icon.small
                        }
                        Caption {
                            id: count
                            text: row.repo ? row.modelData.stars :
                                row.modelData.state[0] + row.modelData.state.slice(1).toLowerCase()
                            color: row.tint
                        }
                    }
                    Hit {
                        id: itemHit
                        onClicked: root.open(row.modelData.path)
                    }
                }
                Rectangle {
                    anchors.right: parent.right
                    width: 3
                    height: projects.height * projects.visibleArea.heightRatio
                    y: projects.height * projects.visibleArea.yPosition
                    radius: 2
                    color: Qt.alpha(root.accent, 0.4)
                    visible: projects.contentHeight > projects.height
                }
                Column {
                    visible: !root.records.length
                    anchors.centerIn: parent
                    spacing: 10
                    Glyph {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: ["book_2","adjust","fork_right"][root.section]
                        fontStyle: Tokens.font.icon.large
                    }
                    Caption {
                        text: ["No public repositories", "No recent public issues", "No recent public pull requests"][root.section]
                    }
                }
            }
            Rectangle {
                x: 18
                y: 362
                width: parent.width - 36
                height: 1
                color: root.divider
            }
            Item {
                x: 14
                y: 364
                width: parent.width - 28
                height: 48
                Row {
                    anchors.centerIn: parent
                    spacing: 6
                    StyledText {
                        id: all
                        text: ["All repositories", "All issues", "All pull requests"][root.section]
                        font: Tokens.font.label.builders.large.scale(0.86).build()
                        color: go.containsMouse ? root.ink : root.accent
                    }
                    Glyph {
                        anchors.verticalCenter: all.verticalCenter
                        text: "arrow_outward"
                        fontStyle: Tokens.font.icon.small
                    }
                }
                Hit {
                    id: go
                    onClicked: root.open([root.login+"?tab=repositories", "issues?q=is%3Aissue+author%3A"+root.login,
                                               "pulls?q=is%3Apr+author%3A"+root.login][root.section])
                }
            }
        }
    }

    Tile {
        anchors.fill: parent
        visible: !root.snapshot
        Column {
            anchors.centerIn: parent
            spacing: 12
            Glyph {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.busy ? "sync" : root.status === "offline" ? "cloud_off" : "account_tree"
                fontStyle: Tokens.font.icon.large
            }
            StyledText {
                anchors.horizontalCenter: parent.horizontalCenter
                font: Tokens.font.title.large
                text: root.busy ? "Loading GitHub activity…" : root.statusText
            }
            Caption {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: !root.busy
                text: ({
                    auth: "Run gh auth login in a terminal, then retry.",
                    missing: "Install GitHub CLI and run gh auth login in a terminal.",
                    limited: "GitHub is limiting requests. Try again later.",
                    offline: "Reconnect to load your first activity snapshot."
                })[root.status] ?? "Check gh auth status in a terminal, then retry."
            }
            Rectangle {
                visible: !root.busy
                anchors.horizontalCenter: parent.horizontalCenter
                width: 112
                height: 40
                radius: 20
                color: root.accent
                opacity: retry.containsMouse ? 0.86 : 1
                StyledText {
                    anchors.centerIn: parent
                    text: "Retry"
                    font: Tokens.font.label.builders.large.scale(0.86).build()
                    color: Colours.palette.m3onPrimary
                }
                Hit {
                    id: retry
                    onClicked: root.fetch(true)
                }
            }
        }
    }
}
