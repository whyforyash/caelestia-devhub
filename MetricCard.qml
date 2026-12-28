pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Caelestia.Config
import qs.components
import qs.services
import "."

HubUi.Tile {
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
        HubUi.Glyph {
            id: glyph
            text: metric.icon
            fill: 1
            color: metric.tint
            fontStyle: Tokens.font.icon.small
        }
        HubUi.Caption {
            anchors.verticalCenter: glyph.verticalCenter
            text: metric.title
            color: Colours.palette.m3onSurface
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
        HubUi.Caption {
            anchors.baseline: numeral.baseline
            text: metric.unit
        }
    }
}
