import QtQuick
import Cockpit.Solid 1.0
// You, in what the log says you wear. It turns slowly all the way round.
Solid {
    id: view
    property var injuries: []
    property alias look: body.look
    property alias hand: body.hand
    property alias slung: body.slung
    property alias hip: body.hip
    property bool motion: true
    tilt: 14; distance: 600; seam: 0.7; upright: 1; panel: Qt.size(7, 9); low: -110; high: 100
    unit: Math.min(width / 1.35, height / 2.35); middle: 0.505
    pulse: motion && injuries.length ? 0.5 + 0.5 * Math.sin(now * 4) : 0.6
    spin: Qt.vector3d(0, 154 + (motion ? now * 21.8 % 360 : 0), 0)
    geometry: BodySolid { id: body; injuries: view.injuries }
    Timer { interval: 40; repeat: true; running: view.visible && view.motion; onTriggered: view.now = Date.now() / 1000 % 100000 }
}
