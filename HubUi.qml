import QtQuick
import Caelestia.Config
import qs.components
import qs.services

QtObject {

    component Hit: MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton
    }

    component Caption: StyledText {
        color: Colours.palette.m3onSurfaceVariant
        font: Tokens.font.body.builders.small.scale(0.86).build()
        elide: Text.ElideRight
        maximumLineCount: 1
    }

    component Glyph: MaterialIcon {
        color: Colours.palette.m3primary
        fontStyle: Tokens.font.icon.medium
    }

    component IconButton: Rectangle {
        id: circle
        required property string glyph
        required property string hint
        property bool spin: false
        signal activated
        width: 32
        height: 32
        radius: width / 2
        opacity: enabled || spin ? 1 : 0.34
        color: Qt.alpha(Colours.palette.m3primary, iconHit.containsMouse && enabled ? 0.21 : 0.09)
        Accessible.role: Accessible.Button
        Accessible.name: hint
        Accessible.onPressAction: if (enabled)
            activated()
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
        color: Colours.tPalette.m3surfaceContainer
        radius: 25
    }
}
