import QtQuick
import "fmt.js" as F
// The game takes one step up or down at a time and doesn't say where the limit
// is. So the slider springs back: every notch it passes is one step.
Panel {
    id: panel
    readonly property var limiter: Bridge.vehicle.flight?.settings?.ifcs_speed_limiter
    readonly property bool on: !!limiter?.active
    title: "SPEED LIMITER"; note: !limiter?.enabled ? "NOT ON THIS SHIP" : on ? "ON" : "OFF"; noteColor: on ? "#5ed68a" : "#6d7f91"
    Column {
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter } spacing: 14
        opacity: panel.limiter?.enabled ? 1 : 0.45
        Row {
            width: parent.width; spacing: 14
            TouchButton { objectName: "limiterSwitch"; width: 150; height: 60; text: panel.on ? "TURN OFF" : "TURN ON"; size: 18; on: panel.on; action: "v_ifcs_speed_limiter_toggle" }
            Label { width: parent.width - 164; anchors.verticalCenter: parent.verticalCenter; size: 17; color: "#8294a6"; wrapMode: Text.WordWrap; maximumLineCount: 2
                text: jog.steps ? (jog.steps > 0 ? "Faster  +" : "Slower  −") + Math.abs(jog.steps) : panel.on ? "Slide to change the limit. Your ship's display shows the number." : "Turn it on, then slide to set the limit." }
        }
        Item {
            id: jog
            objectName: "limiterSlider"
            property real slid: steps
            Behavior on slid { NumberAnimation { duration: 70 } }
            property int steps: 0           // passed since the finger went down
            readonly property real notch: 24
            readonly property int most: Math.floor((width / 2 - 64) / notch)
            width: parent.width; height: 76
            Rectangle { anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter } height: 56; radius: 28; color: "#0f1a25"; border { width: 1; color: "#2a3a48" } }
            Repeater { model: 2 * jog.most + 1
                Rectangle { required property int index; readonly property int at: index - jog.most; x: jog.width / 2 + at * jog.notch - 1; anchors.verticalCenter: parent.verticalCenter; width: 2; height: at ? 16 : 30
                    color: at && at * jog.steps > 0 && Math.abs(at) <= Math.abs(jog.steps) ? "#4fd1e0" : "#33475a" } }
            Label { x: 20; anchors.verticalCenter: parent.verticalCenter; text: "−"; size: 32; font.weight: Font.Bold; color: "#8294a6" }
            Label { anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter } text: "+"; size: 32; font.weight: Font.Bold; color: "#8294a6" }
            Rectangle {
                id: thumb
                width: 58; height: 68; radius: 12; anchors.verticalCenter: parent.verticalCenter; x: jog.width / 2 - 29 + jog.slid * jog.notch
                color: drag.pressed ? "#4fd1e0" : "#dbe6f0"
                Row { anchors.centerIn: parent; spacing: 6; Repeater { model: 3; Rectangle { width: 3; height: 26; radius: 1; color: "#0b1219"; opacity: 0.55 } } }
            }
            MouseArea {
                id: drag
                anchors.fill: parent; preventStealing: true
                property real from: 0
                property bool ends: false
                function go(x) {
                    var wanted = Math.max(-jog.most, Math.min(jog.most, Math.round((x - from) / jog.notch)))
                    while (jog.steps !== wanted) { var up = wanted > jog.steps; Bridge.stepLimiter(up); jog.steps += up ? 1 : -1 }
                }
                onPressed: function(touch) { from = touch.x; ends = Math.abs(touch.x - jog.width / 2) > jog.width / 2 - 60 }
                onPositionChanged: function(touch) { go(touch.x) }
                onReleased: function(touch) { if (ends && !jog.steps) Bridge.stepLimiter(touch.x > jog.width / 2); jog.steps = 0 }     // a tap on − or +
                onCanceled: jog.steps = 0
            }
        }
    }
}
