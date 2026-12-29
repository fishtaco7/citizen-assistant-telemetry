import QtQuick
import "fmt.js" as F
// One flight instrument: a compass ribbon on top, speed and boost as arcs,
// height on the left, climb on the right and G-force along the bottom.
Panel {
    id: panel
    readonly property var v: Bridge.vehicle
    readonly property var d: v.flight?.instruments || ({})
    readonly property bool fast: (d.speed || 0) > 1200
    readonly property real climb: d.vertical_speed_indicator || 0
    readonly property real g: Math.abs(d.g_meter?.current || 0)
    readonly property bool sinking: climb < -40 && d.radar_altitude < 800 && d.altitude !== undefined
    title: "FLIGHT"; note: F.word(v.master_mode?.mode, "VEHICLE_MASTER_MODE_") + (v.master_mode && !v.master_mode.spooled ? " · SPOOLING" : "")
    Item {
        id: ribbon
        width: parent.width; height: 58; clip: true; visible: panel.d.heading !== undefined
        readonly property real step: 5          // pixels for one degree
        Item {
            x: ribbon.width / 2 - (panel.d.heading || 0) * ribbon.step
            Repeater {
                model: 49                       // -180 to 540 degrees, so it never runs out
                Item {
                    required property int index
                    readonly property int angle: ((index * 15 - 180) % 360 + 360) % 360
                    readonly property bool major: angle % 45 === 0
                    x: (index * 15 - 180) * ribbon.step
                    Rectangle { x: -1; width: 2; height: major ? 14 : 8; color: major ? "#4fd1e0" : "#35505d" }
                    Label { x: -width / 2; y: 16; size: major ? 20 : 15; color: major ? "#e8f0f8" : "#6d7f91"; font.weight: major ? Font.Bold : Font.Normal
                        text: major ? ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][angle / 45] : angle }
                }
            }
        }
        Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: 3; height: 44; color: "#ffb020" }
    }
    Label { anchors { horizontalCenter: parent.horizontalCenter; top: ribbon.top; topMargin: 60 } text: F.num(panel.d.heading) + "°"; size: 24; font.weight: Font.Bold; color: "#ffb020" }
    Item {
        id: middle
        anchors { left: parent.left; right: parent.right; top: ribbon.bottom; topMargin: 34; bottom: force.top; bottomMargin: 8 }
        Canvas {
            id: arcs
            anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; bottom: parent.bottom } width: height * 1.1
            // Rounded, so it is drawn again only when it looks different.
            readonly property int pace: Math.round(Math.min(1, (panel.d.speed || 0) / 1200) * 90)
            readonly property int boost: Math.round((panel.d.boost?.reserves ?? 0) * 60)
            readonly property color paceTone: panel.fast ? "#c77dff" : "#4fd1e0"
            readonly property color boostTone: panel.d.boost?.critical ? "#e86a6a" : "#3fcfae"
            onPaceChanged: requestPaint()
            onBoostChanged: requestPaint()
            onPaceToneChanged: requestPaint()
            onBoostToneChanged: requestPaint()
            onPaint: {
                var c = getContext("2d"), r = height * 0.54, half = Math.PI * 0.36
                c.reset(); c.translate(width / 2, height / 2); c.lineCap = "round"
                // Speed climbs up the left side, boost up the right.
                function side(sign, part, tone, wide) {
                    var from = sign < 0 ? Math.PI - half : half
                    c.lineWidth = wide; c.strokeStyle = "#13212c"; c.beginPath(); c.arc(0, 0, r - 20, from, from - sign * 2 * half, sign > 0); c.stroke()
                    if (part <= 0) return
                    c.strokeStyle = tone; c.beginPath(); c.arc(0, 0, r - 20, from, from - sign * 2 * half * part, sign > 0); c.stroke()
                }
                side(-1, pace / 90, paceTone, 14); side(1, boost / 60, boostTone, 14)
            }
        }
        Column {
            anchors.centerIn: parent; spacing: -4
            Label { anchors.horizontalCenter: parent.horizontalCenter; text: "SPEED"; size: 16; color: "#8294a6"; font.letterSpacing: 2 }
            Label { anchors.horizontalCenter: parent.horizontalCenter; text: F.speed(panel.d.speed)[0]; size: 84; font.weight: Font.Bold }
            Label { anchors.horizontalCenter: parent.horizontalCenter; text: F.speed(panel.d.speed)[1]; size: 24; color: "#8294a6" }
            Item { width: 1; height: 14 }
            Label { anchors.horizontalCenter: parent.horizontalCenter; text: panel.d.boost?.critical ? "RECHARGING" : "BOOST " + F.pct(panel.d.boost?.reserves); size: 18; color: arcs.boostTone; font.weight: Font.DemiBold }
        }
        Column {
            anchors { left: parent.left; verticalCenter: parent.verticalCenter } width: 160; spacing: 4
            Label { text: "HEIGHT"; size: 16; color: "#8294a6"; font.letterSpacing: 2 }
            Label { width: parent.width; text: panel.d.altitude === undefined ? "SPACE" : F.distance(panel.d.altitude); size: 32; font.weight: Font.Bold }
            Label { width: parent.width; visible: panel.d.altitude !== undefined; text: F.distance(panel.d.radar_altitude); size: 22; color: "#4fd1e0" }
            Label { visible: panel.d.altitude !== undefined; text: "above ground"; size: 15; color: "#8294a6" }
        }
        // Up from the middle line is climbing, down is sinking.
        Item {
            id: rise
            anchors { right: parent.right; top: parent.top; bottom: parent.bottom } width: 150
            readonly property color tone: panel.sinking ? "#e86a6a" : "#e8f0f8"
            Column {
                anchors { right: scale_.left; rightMargin: 14; verticalCenter: parent.verticalCenter } spacing: 4
                Label { anchors.right: parent.right; text: "CLIMB"; size: 16; color: "#8294a6"; font.letterSpacing: 2 }
                Label { anchors.right: parent.right; text: panel.d.vertical_speed_indicator === undefined ? "—" : (panel.climb > 0 ? "+" : "") + F.num(panel.climb, Math.abs(panel.climb) < 100 ? 1 : 0); size: 32; font.weight: Font.Bold; color: rise.tone }
                Label { anchors.right: parent.right; text: "m/s"; size: 15; color: "#8294a6" }
            }
            Rectangle {
                id: scale_
                anchors { right: parent.right; top: parent.top; bottom: parent.bottom; margins: 6 } width: 12; radius: 6; color: "#13212c"
                readonly property real reach: Math.min(1, Math.abs(panel.climb) / 150) * height / 2
                Rectangle { width: parent.width; radius: 6; height: parent.reach; y: panel.climb > 0 ? parent.height / 2 - height : parent.height / 2; color: panel.sinking ? "#e86a6a" : "#4fd1e0" }
                Rectangle { x: -5; width: 22; height: 2; y: parent.height / 2 - 1; color: "#8294a6" }
            }
        }
    }
    Item {
        id: force
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 40
        Label { anchors.verticalCenter: parent.verticalCenter; text: "G-FORCE"; size: 16; color: "#8294a6"; font.letterSpacing: 2 }
        Label { x: 96; anchors.verticalCenter: parent.verticalCenter; text: F.num(panel.d.g_meter?.current, 1); size: 28; font.weight: Font.Bold; color: panel.g > 6 ? "#e86a6a" : "#e8f0f8" }
        Item {
            anchors { left: parent.left; leftMargin: 170; right: most.left; rightMargin: 16; verticalCenter: parent.verticalCenter } height: 10
            Bar { anchors.fill: parent; value: panel.g / 10; fill: panel.g > 6 ? "#e86a6a" : "#4fd1e0" }
            Rectangle { width: 3; height: 20; y: -5; color: "#ffb020"; visible: panel.d.g_meter?.max > 0; x: (parent.width - 3) * Math.min(1, (panel.d.g_meter?.max || 0) / 10) }
        }
        Label { id: most; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: "most " + F.num(panel.d.g_meter?.max, 1); size: 17; color: "#ffb020" }
    }
}
