import QtQuick
// A small choice in a row of choices.
Rectangle {
    id: chip
    property string text: ""
    property bool on: false
    property color tone: "#4fd1e0"
    signal tapped()
    implicitWidth: word.implicitWidth + 24; implicitHeight: 44; radius: 4
    color: area.pressed ? Qt.alpha(tone, 0.34) : on ? Qt.alpha(tone, 0.2) : "#0c1722"; border { width: 1; color: Qt.alpha(tone, on ? 0.9 : 0.25) }
    Label { id: word; anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 8); text: chip.text; size: 16; font.weight: Font.DemiBold; color: chip.on ? chip.tone : "#a8b8c8" }
    MouseArea { id: area; anchors.fill: parent; onClicked: chip.tapped() }
}
