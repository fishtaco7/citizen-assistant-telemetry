import QtQuick
import Cockpit.Solid 1.0
// The ship as a solid model, over the ring that ShipView draws.
Solid {
    id: view
    property string name: ""
    property real health: 1
    property real thrust: 0
    property bool motion: true
    property real now: 0.9              // one still pose
    unit: Math.min(width / 3.05, height / 2.55); middle: 0.51
    worn: 1 - Math.max(0, Math.min(1, health))
    power: thrust * (0.8 + 0.2 * Math.sin(now * 9))
    spin: Qt.vector3d(0, -16 * Math.sin(now * 0.45), -9 * Math.sin(now * 0.45 + 0.9))
    lift: 5 + 2.5 * Math.sin(now * 1.3)
    geometry: ShipSolid { name: view.name }
    Timer { interval: 40; repeat: true; running: view.visible && view.motion; onTriggered: view.now = Date.now() / 1000 % 100000 }
}
