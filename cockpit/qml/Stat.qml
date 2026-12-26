import QtQuick
Panel {
    id: stat
    property string value: "—"
    property string unit: ""
    property string sub: ""
    property real bar: -1
    property real mark: -1              // a pointer on a cold-to-hot scale
    property var ticks: []
    property bool critical: false       // red and flashing until it is better
    property bool lit: false
    onCriticalChanged: lit = critical
    // Two steps a second instead of a smooth fade: far less drawing.
    Timer { interval: 500; repeat: true; running: stat.critical && stat.visible; onTriggered: stat.lit = !stat.lit }
    color: critical ? (lit ? "#5a1219" : "#1d0a10") : "#07101a"
    border { width: critical ? 2 : 1; color: critical ? (lit ? "#ff5a62" : "#7d2a31") : Qt.alpha(accent, 0.24) }
    property color tone: "#e8f0f8"
    property color barColor: "#4fd1e0"
    Label { id: big; text: stat.value; size: Math.min(48, stat.height * 0.32); color: stat.tone; font.weight: Font.Bold; y: -7 }
    Label { text: stat.unit; size: 18; color: "#8294a6"; anchors { left: big.right; leftMargin: 7; baseline: big.baseline } }
    Label { text: stat.sub; size: 16; color: "#8294a6"; width: parent.width; visible: text; anchors { bottom: parent.bottom; bottomMargin: stat.bar >= 0 || stat.mark >= 0 ? 28 : 0 } }
    Bar { visible: stat.bar >= 0; value: stat.bar; fill: stat.barColor; width: parent.width; height: 8; anchors { bottom: parent.bottom; bottomMargin: 17 } }
    Rectangle { visible: stat.mark >= 0; width: parent.width; height: 6; radius: 2; anchors { bottom: parent.bottom; bottomMargin: 18 }
        gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "#2b63d9" } GradientStop { position: 0.5; color: "#1f4a4f" } GradientStop { position: 1; color: "#c2473a" } }
        Rectangle { width: 4; height: 18; y: -6; radius: 1; color: "#f2f8ff"; x: (parent.width - 4) * Math.max(0, Math.min(1, stat.mark)) } }
    Item { width: parent.width; height: 14; anchors { bottom: parent.bottom; bottomMargin: -3 }
        Repeater { model: stat.ticks
            Label { required property var modelData; required property int index; text: modelData; size: 12; color: "#5d6f80"; x: (parent.width - width) * index / (stat.ticks.length - 1) } } }
}
