pragma ComponentBehavior: Bound

import QtQuick
import Caelestia.Config
import qs.components
import qs.services
import "."

Rectangle {
    id: row
    required property var modelData
    required property bool pullRequest
    required property string age
    signal activated(string path)

    readonly property bool repo: modelData.state === "REPO"
    readonly property color tint: {
        if (repo || modelData.state === "MERGED")
            return Colours.palette.m3primary;
        return modelData.state === "OPEN" ? Colours.palette.m3tertiary : Colours.palette.m3onSurfaceVariant;
    }
    readonly property string icon: {
        switch (modelData.state) {
        case "REPO":
            return "book_2";
        case "MERGED":
            return "merge";
        case "CLOSED":
            return "check_circle";
        default:
            return pullRequest ? "fork_right" : "adjust";
        }
    }

    height: 58
    radius: 15
    color: itemHit.containsMouse ? Qt.alpha(Colours.palette.m3primary, 0.1) : "transparent"
    Rectangle {
        x: 6
        anchors.verticalCenter: parent.verticalCenter
        width: 36
        height: 36
        radius: 13
        color: Qt.alpha(row.tint, 0.10)
        HubUi.Glyph {
            anchors.centerIn: parent
            color: row.tint
            text: itemHit.containsMouse ? "north_east" : row.icon
        }
    }
    StyledText {
        x: 52
        y: 10
        width: ageText.x - 61
        elide: Text.ElideRight
        maximumLineCount: 1
        font: Tokens.font.label.builders.large.scale(0.86).build()
        color: itemHit.containsMouse ? Colours.palette.m3primary : Colours.palette.m3onSurface
        text: row.modelData.title
    }
    HubUi.Caption {
        id: ageText
        y: 10
        anchors.right: parent.right
        anchors.rightMargin: 10
        text: row.age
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
            color: row.modelData.langColor || Colours.palette.m3primary
        }
        HubUi.Caption {
            id: detail
            text: row.modelData.subtitle
            width: Math.min(implicitWidth, row.width - 137)
        }
    }
    Row {
        anchors.right: parent.right
        anchors.rightMargin: 10
        y: 31
        spacing: 3
        visible: !row.repo || row.modelData.stars > 0
        HubUi.Glyph {
            anchors.verticalCenter: count.verticalCenter
            visible: row.repo
            text: "star"
            color: Colours.palette.m3tertiary
            fontStyle: Tokens.font.icon.small
        }
        HubUi.Caption {
            id: count
            text: {
                if (row.repo)
                    return row.modelData.stars;
                const state = row.modelData.state;
                return state[0] + state.slice(1).toLowerCase();
            }
            color: row.tint
        }
    }
    HubUi.Hit {
        id: itemHit
        onClicked: row.activated(row.modelData.path)
    }
}
