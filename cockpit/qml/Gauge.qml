import QtQuick
// One reading that flashes red while it is critical, until it is better.
Rectangle {
    id: gauge
    property string title: ""
    property string value: "—"
    property string sub: ""
    property color tone: "#e8f0f8"
    property bool critical: false
    property bool lit: false
    onCriticalChanged: lit = critical
    // Two steps a second instead of a smooth fade: far less drawing.
    Timer { interval: 500; repeat: true; running: gauge.critical && gauge.visible; onTriggered: gauge.lit = !gauge.lit }
    objectName: "stat-" + title
    radius: 5; color: critical ? (lit ? "#5a1219" : "#1d0a10") : "#07101a"
    border { width: critical ? 2 : 1; color: critical ? (lit ? "#ff5a62" : "#7d2a31") : "#17303b" }
}
