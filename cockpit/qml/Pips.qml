import QtQuick
// The pips of one system, as counted on the ship's own power display.
Rectangle {
    id: pips
    property int count: -1              // -1: not seen on this ship yet
    property int slots: 0               // lit and empty ones, 0: not known
    property bool online: true
    readonly property int cells: count < 0 ? 0 : Math.max(count, slots)
    readonly property bool old: !!Bridge.pips.old && count >= 0     // out of view now
    readonly property color tone: online ? "#70fcff" : "#6d7f91"
    readonly property int lines: cells > 8 ? 2 : 1
    readonly property int across: Math.max(4, Math.ceil(cells / lines))
    radius: 8; color: count > 0 ? Qt.alpha(tone, 0.07) : "#0f171f"; border { width: count > 0 ? 2 : 1; color: count > 0 ? Qt.alpha(tone, 0.5) : "#1d2935" }
    opacity: old ? 0.55 : 1
    Label { id: number; x: 12; y: (pips.height - height) / 2 - (pips.old ? 8 : 0); visible: pips.count >= 0
        text: pips.count; size: Math.min(58, pips.height * 0.56); font.weight: Font.Bold; color: pips.count ? pips.tone : "#e86a6a" }
    Grid {
        id: blocks
        visible: pips.cells > 0; columns: pips.across; spacing: 5
        anchors { left: number.right; leftMargin: 12; right: parent.right; rightMargin: 12; verticalCenter: number.verticalCenter }
        Repeater { model: pips.cells
            Rectangle { required property int index; readonly property bool lit: index < pips.count
                width: Math.max(3, (blocks.width - (pips.across - 1) * 5) / pips.across); height: (pips.height * 0.58 - (pips.lines - 1) * 5) / pips.lines; radius: 3
                color: lit ? pips.tone : "#0a1118"; border { width: lit ? 0 : 2; color: Qt.alpha(pips.tone, 0.45) } } }
    }
    Label { visible: pips.old; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 4 } text: "LAST SEEN"; size: 13; color: "#a8b8c8"; font.letterSpacing: 1 }
    Label { anchors.centerIn: parent; width: parent.width - 16; visible: pips.count < 0; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; maximumLineCount: 3; size: 15; color: "#8294a6"
        text: Bridge.settings.auto_read ? "Open Power Management on a ship display" : "TAP TO SHOW PIPS" }
    MouseArea { anchors.fill: parent; enabled: !Bridge.settings.auto_read && !Bridge.isDemo; onClicked: Bridge.save("auto_read", true) }
}
