pragma ComponentBehavior: Bound

import QtQuick
import Caelestia.Config
import qs.components
import qs.services
import "."

HubUi.Tile {
    id: root
    required property GitHubFeed feed
    property int period: 0
    property int selectedDay: -1
    readonly property var page: feed.snapshot?.pages[period] ?? null
    readonly property var picked: page?.cells[selectedDay] ?? null

    implicitWidth: 494
    implicitHeight: 300

    function label(day: string): string {
        return day ? Qt.formatDate(new Date(day + "T12:00:00"), "d MMM yyyy") : "";
    }

    function heat(level: int): color {
        if (level === 0)
            return Qt.alpha(Colours.palette.m3onSurface, 0.085);
        return Qt.alpha(Colours.palette.m3primary, [0, 0.29, 0.51, 0.74, 1][level]);
    }

    Rectangle {
        x: 18
        y: 16
        width: 42
        height: 42
        radius: 21
        color: Colours.palette.m3primary
        HubUi.Glyph {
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
            text: "@" + root.feed.login
            font: Tokens.font.title.medium
            color: profileHit.containsMouse ? Colours.palette.m3primary : Colours.palette.m3onSurface
            width: Math.min(implicitWidth, 150)
            elide: Text.ElideRight
        }
        HubUi.Glyph {
            anchors.verticalCenter: name.verticalCenter
            text: "north_east"
            fontStyle: Tokens.font.icon.small
        }
    }
    HubUi.Caption {
        x: 72
        y: 40
        text: root.feed.status === "ok" ? "GitHub" : "Saved " + root.feed.savedAgo
    }
    HubUi.Hit {
        id: profileHit
        anchors.fill: undefined
        x: 15
        y: 12
        width: profile.width + 66
        height: 50
        onClicked: root.feed.open(root.feed.login)
    }
    HubUi.Caption {
        anchors.right: sync.left
        anchors.rightMargin: 10
        anchors.verticalCenter: sync.verticalCenter
        width: Math.min(implicitWidth, 168)
        text: root.feed.busy ? "Updating…" : root.feed.statusText
        color: root.feed.status === "ok" ? Colours.palette.m3onSurfaceVariant : Colours.palette.m3tertiary
    }
    HubUi.IconButton {
        id: sync
        anchors.right: parent.right
        anchors.rightMargin: 19
        y: 21
        glyph: "refresh"
        hint: "Refresh GitHub"
        enabled: !root.feed.busy
        spin: root.feed.busy
        onActivated: root.feed.fetch(true)
    }
    Row {
        x: 21
        y: 69
        spacing: 7
        StyledText {
            id: contributions
            color: Colours.palette.m3primary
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
        HubUi.IconButton {
            glyph: "chevron_left"
            hint: "Previous 26 weeks"
            enabled: root.period === 0
            onActivated: root.period = 1
        }
        HubUi.IconButton {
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
        readonly property int pitch: 16
        readonly property int cell: 13
        readonly property int weeks: 26
        width: weeks * pitch
        height: 7 * pitch
        Repeater {
            model: ["Mon", "Wed", "Fri"]
            delegate: HubUi.Caption {
                required property int index
                required property string modelData
                x: -39
                y: (index * 2 + 1) * grid.pitch + grid.cell / 2 - height / 2
                text: modelData
            }
        }
        Repeater {
            model: root.page ? grid.weeks : 0
            delegate: HubUi.Caption {
                required property int index
                readonly property string day: root.page?.cells[index * 7]?.date ?? ""
                x: index * grid.pitch
                y: -22
                // Skip labels that would collide with the first month or the right edge.
                readonly property bool firstSunday: Number(day.slice(8)) <= 7
                visible: !!day && index < grid.weeks - 1 && (index === 0 || (index > 1 && firstSunday))
                text: day ? Qt.formatDate(new Date(day + "T12:00:00"), "MMM") : ""
            }
        }
        Repeater {
            model: root.page?.cells ?? []
            delegate: Rectangle {
                required property int index
                required property var modelData
                width: grid.cell
                height: grid.cell
                radius: 3.5
                x: Math.floor(index / 7) * grid.pitch
                y: (index % 7) * grid.pitch
                color: modelData ? root.heat(modelData.level) : "transparent"
                border.width: index === root.selectedDay && modelData ? 1.5 : 0
                border.color: Colours.palette.m3onSurface
            }
        }
        MouseArea {
            id: hoverDay
            anchors.fill: parent
            acceptedButtons: Qt.NoButton
            hoverEnabled: true
            onPositionChanged: mouse => {
                const week = Math.floor(mouse.x / grid.pitch);
                const day = Math.floor(mouse.y / grid.pitch);
                root.selectedDay = week * 7 + day;
            }
            onExited: root.selectedDay = -1
        }
    }
    HubUi.Caption {
        x: 20
        y: 263
        width: 284
        text: {
            if (root.picked) {
                const count = root.picked.n;
                const unit = count === 1 ? " contribution" : " contributions";
                return root.label(root.picked.date) + "   ·   " + count + unit;
            }
            return root.page ? root.label(root.page.start) + "  –  " + root.label(root.page.end) : "";
        }
    }
    Row {
        y: 263
        spacing: 4
        anchors.right: parent.right
        anchors.rightMargin: 23
        HubUi.Caption {
            id: less
            text: "Less"
        }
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
        HubUi.Caption {
            text: "More"
        }
    }
}
