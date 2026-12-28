pragma ComponentBehavior: Bound

import QtQuick
import Caelestia.Config
import qs.components
import qs.services
import "."

HubUi.Tile {
    id: root
    required property GitHubFeed feed
    property int section: 0
    readonly property var records: feed.snapshot?.groups[section] ?? []
    readonly property var sections: [
        {
            title: "Repos",
            icon: "book_2",
            empty: "No public repositories",
            link: "All repositories",
            path: feed.login + "?tab=repositories"
        },
        {
            title: "Issues",
            icon: "adjust",
            empty: "No recent public issues",
            link: "All issues",
            path: "issues?q=is%3Aissue+author%3A" + feed.login
        },
        {
            title: "Pull requests",
            icon: "fork_right",
            empty: "No recent public pull requests",
            link: "All pull requests",
            path: "pulls?q=is%3Apr+author%3A" + feed.login
        }
    ]
    readonly property var current: sections[section]

    Rectangle {
        id: tabs
        readonly property real shortWidth: (width - 8) * 0.29
        function tabWidth(index: int): real {
            return index === 2 ? width - 8 - 2 * shortWidth : shortWidth;
        }
        x: 14
        y: 14
        width: parent.width - 28
        height: 42
        radius: 21
        color: Colours.tPalette.m3surfaceContainerHigh
        Rectangle {
            x: 4 + root.section * tabs.shortWidth
            y: 4
            width: tabs.tabWidth(root.section)
            height: 34
            radius: 17
            color: Colours.palette.m3primary
            Behavior on width {
                NumberAnimation {
                    duration: 180
                    easing.type: Easing.OutCubic
                }
            }
            Behavior on x {
                NumberAnimation {
                    duration: 180
                    easing.type: Easing.OutCubic
                }
            }
        }
        Repeater {
            model: root.sections
            delegate: Item {
                id: switchTab
                required property int index
                required property var modelData
                width: tabs.tabWidth(index)
                height: tabs.height
                x: 4 + tabs.shortWidth * index
                Accessible.role: Accessible.PageTab
                Accessible.name: modelData.title
                Accessible.onPressAction: root.section = index
                StyledText {
                    anchors.centerIn: parent
                    text: switchTab.modelData.title
                    font: Tokens.font.label.builders.large.scale(0.86).build()
                    color: {
                        if (root.section === switchTab.index)
                            return Colours.palette.m3onPrimary;
                        return tabHover.containsMouse ? Colours.palette.m3primary : Colours.palette.m3onSurfaceVariant;
                    }
                }
                HubUi.Hit {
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

        delegate: ActivityRow {
            width: projects.width
            pullRequest: root.section === 2
            age: root.feed.age(Date.parse(modelData.updated))
            onActivated: path => root.feed.open(path)
        }
        Rectangle {
            anchors.right: parent.right
            width: 3
            height: projects.height * projects.visibleArea.heightRatio
            y: projects.height * projects.visibleArea.yPosition
            radius: 2
            color: Qt.alpha(Colours.palette.m3primary, 0.4)
            visible: projects.contentHeight > projects.height
        }
        Column {
            visible: !root.records.length
            anchors.centerIn: parent
            spacing: 10
            HubUi.Glyph {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.current.icon
                fontStyle: Tokens.font.icon.large
            }
            HubUi.Caption {
                text: root.current.empty
            }
        }
    }
    Rectangle {
        x: 18
        y: 362
        width: parent.width - 36
        height: 1
        color: Qt.alpha(Colours.palette.m3onSurface, 0.1)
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
                text: root.current.link
                font: Tokens.font.label.builders.large.scale(0.86).build()
                color: go.containsMouse ? Colours.palette.m3onSurface : Colours.palette.m3primary
            }
            HubUi.Glyph {
                anchors.verticalCenter: all.verticalCenter
                text: "arrow_outward"
                fontStyle: Tokens.font.icon.small
            }
        }
        HubUi.Hit {
            id: go
            onClicked: root.feed.open(root.current.path)
        }
    }
}
