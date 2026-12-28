pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Caelestia.Config
import qs.components
import qs.services
import "."

Item {
    implicitWidth: 884
    implicitHeight: 414

    GitHubFeed {
        id: github
    }

    Item {
        anchors.fill: parent
        visible: !!github.snapshot

        ContributionCalendar {
            id: chart
            feed: github
        }

        RowLayout {
            anchors.top: chart.bottom
            anchors.topMargin: 10
            anchors.bottom: parent.bottom
            width: chart.width
            spacing: 10
            MetricCard {
                icon: "show_chart"
                title: "Last 7 days"
                value: github.snapshot?.week ?? "0"
                tint: Colours.palette.m3primary
            }
            MetricCard {
                icon: "local_fire_department"
                title: "Streak"
                value: github.snapshot?.streak ?? "0"
                unit: github.snapshot?.streak === 1 ? "day" : "days"
                tint: Colours.palette.m3tertiary
            }
            MetricCard {
                icon: "event_available"
                title: "Active days"
                value: github.snapshot?.active ?? "0"
                unit: "of 30"
                tint: Colours.palette.m3secondary
            }
        }

        ActivityList {
            feed: github
            anchors.left: chart.right
            anchors.leftMargin: 10
            anchors.right: parent.right
            height: parent.height
        }
    }

    HubUi.Tile {
        anchors.fill: parent
        visible: !github.snapshot
        Column {
            anchors.centerIn: parent
            spacing: 12
            HubUi.Glyph {
                anchors.horizontalCenter: parent.horizontalCenter
                text: github.busy ? "sync" : github.status === "offline" ? "cloud_off" : "account_tree"
                fontStyle: Tokens.font.icon.large
            }
            StyledText {
                anchors.horizontalCenter: parent.horizontalCenter
                font: Tokens.font.title.large
                text: github.busy ? "Loading GitHub activity…" : github.statusText
            }
            HubUi.Caption {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: !github.busy
                text: {
                    switch (github.status) {
                    case "auth":
                        return "Run gh auth login in a terminal, then retry.";
                    case "missing":
                        return "Install GitHub CLI and run gh auth login in a terminal.";
                    case "limited":
                        return "GitHub is limiting requests. Try again later.";
                    case "offline":
                        return "Reconnect to load your first activity snapshot.";
                    default:
                        return "Check gh auth status in a terminal, then retry.";
                    }
                }
            }
            Rectangle {
                visible: !github.busy
                anchors.horizontalCenter: parent.horizontalCenter
                width: 112
                height: 40
                radius: 20
                color: Colours.palette.m3primary
                opacity: retry.containsMouse ? 0.86 : 1
                StyledText {
                    anchors.centerIn: parent
                    text: "Retry"
                    font: Tokens.font.label.builders.large.scale(0.86).build()
                    color: Colours.palette.m3onPrimary
                }
                HubUi.Hit {
                    id: retry
                    onClicked: github.fetch(true)
                }
            }
        }
    }
}
