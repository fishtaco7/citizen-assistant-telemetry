import QtQuick
// The pips of one system, as counted on the ship's own power display.
Rectangle {
    id: pips
    property int count: -1              // -1: the display is not in view
    property bool online: true
    readonly property color tone: online ? "#ffb020" : "#6d7f91"
    radius: 8; color: "#0f171f"; border { width: 1; color: "#1d2935" }
    Label { id: number; x: 14; anchors.verticalCenter: parent.verticalCenter; visible: pips.count >= 0
        text: pips.count; size: Math.min(62, pips.height * 0.62); font.weight: Font.Bold; color: pips.count ? pips.tone : "#e86a6a" }
    Flow {
        id: blocks
        readonly property int half: Math.max(5, Math.ceil(pips.count / 2))
        visible: pips.count >= 0; spacing: 5
        anchors { left: number.right; leftMargin: 14; right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
        Repeater { model: Math.max(0, pips.count)
            Rectangle { width: Math.floor((blocks.width - blocks.half * 5) / blocks.half); height: Math.min(30, pips.height * 0.3); radius: 3; color: pips.tone } }
    }
    Label { anchors.centerIn: parent; width: parent.width - 16; visible: pips.count < 0; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; maximumLineCount: 3; size: 15; color: "#8294a6"
        text: Bridge.settings.areas.pips ? "Open Power Management on a ship display" : "TAP TO SHOW PIPS" }
    MouseArea { anchors.fill: parent; enabled: !Bridge.settings.areas.pips && !Bridge.isDemo; onClicked: Bridge.pickRegion("pips") }
}
