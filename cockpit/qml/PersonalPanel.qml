import QtQuick
import QtQuick.Layouts
import Cockpit 1.0
import "fmt.js" as F
// You: what you carry, how you are, and a hologram that shows both.
Panel {
    id: panel
    readonly property var me: Bridge.personal
    readonly property var vit: Bridge.actor.vitals || ({})
    readonly property var st: Bridge.actor.state || ({})
    readonly property real health: F.share(vit.health)
    title: "PERSONAL SYSTEMS"; note: st.player_name || ""; accent: health > 0 ? F.level(health) : "#4fd1e0"
    Label { id: where; width: parent.width; size: 18; color: "#a8b8c8"; text: (panel.st.location?.hierarchy || []).map(p => p.display_name).join("  ›  ") || "Location unknown" }
    ColumnLayout {
        anchors { left: parent.left; top: where.bottom; topMargin: 10; bottom: vitals.top; bottomMargin: 10 } width: 292; spacing: 8
        Repeater { model: [{ slot: "IN HAND", name: panel.me.hand, drawn: panel.me.hand !== "" }].concat(panel.me.slots)
            Rectangle {
                required property var modelData
                required property int index
                Layout.fillWidth: true; Layout.fillHeight: true; radius: 6; color: modelData.drawn ? Qt.alpha("#4fd1e0", 0.14) : "#0f171f"
                border { width: index === 0 ? 1 : 0; color: Qt.alpha("#4fd1e0", 0.5) }
                Column { x: 14; width: parent.width - 24; anchors.verticalCenter: parent.verticalCenter
                    Label { text: parent.parent.modelData.slot + (parent.parent.index && parent.parent.modelData.drawn ? "  ·  IN HAND" : ""); size: 14; color: "#6d7f91"; font.letterSpacing: 1 }
                    Label { width: parent.width; text: parent.parent.modelData.name || (parent.parent.index ? "—" : "Nothing"); size: 19; font.weight: Font.DemiBold; color: parent.parent.modelData.drawn ? "#4fd1e0" : parent.parent.modelData.name ? "#e8f0f8" : "#4b5b6a" } }
            } }
    }
    BodyView {
        id: hologram
        objectName: "body"
        anchors { left: parent.left; leftMargin: 300; right: parent.right; top: where.bottom; bottom: vitals.top; bottomMargin: 4 }
        injuries: panel.me.injuries; motion: Bridge.settings.ship_motion; solid: solidModels
        look: panel.me.body.look; hand: panel.me.body.hand; slung: panel.me.body.slung; hip: panel.me.body.hip
        Loader {
            anchors.fill: parent; active: solidModels; source: "BodyModel.qml"
            onLoaded: { for (let key of ["injuries", "motion", "look", "hand", "slung", "hip"]) item[key] = Qt.binding(() => hologram[key]) }
        }
    }
    Column {
        anchors { right: parent.right; bottom: vitals.top; bottomMargin: 10 } spacing: 6
        Repeater { model: panel.me.injuries
            Rectangle {
                required property var modelData
                readonly property color tone: ["#f0404a", "#ff8a2a", "#ffc83a"][modelData.tier - 1] || "#ffc83a"
                anchors.right: parent.right; width: tag.implicitWidth + 24; height: 40; radius: 6; color: Qt.alpha(tone, 0.16); border { width: 1; color: tone }
                Label { id: tag; anchors.centerIn: parent; text: parent.modelData.part + "  T" + parent.modelData.tier + "  ×"; size: 17; color: parent.tone; font.weight: Font.DemiBold }
                MouseArea { anchors.fill: parent; onClicked: Bridge.clearInjury(parent.modelData.part) }
            } }
    }
    Item {
        id: vitals
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 92
        Canvas {
            id: ring
            width: 92; height: 92
            property real value: panel.health
            onValueChanged: requestPaint()
            onPaint: {
                var c = getContext("2d"); c.reset(); c.lineWidth = 7; c.lineCap = "round"
                c.strokeStyle = "#18222d"; c.beginPath(); c.arc(46, 46, 41, 0, 7); c.stroke()
                if (value <= 0) return
                c.strokeStyle = F.level(value); c.beginPath(); c.arc(46, 46, 41, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * Math.min(1, value)); c.stroke()
            }
            Column { anchors.centerIn: parent
                Label { anchors.horizontalCenter: parent.horizontalCenter; text: ring.value > 0 ? Math.round(ring.value * 100) : "—"; size: 32; font.weight: Font.Bold }
                Label { anchors.horizontalCenter: parent.horizontalCenter; text: "HEALTH"; size: 12; color: "#8294a6" } }
        }
        Label { x: 116; y: 12; text: "HEART RATE"; size: 15; color: "#8294a6"; font.letterSpacing: 1 }
        Row { x: 116; y: 32; spacing: 8
            Label { id: bpm; text: F.num(panel.vit.heart_rate); size: 40; font.weight: Font.DemiBold }
            Label { anchors.baseline: bpm.baseline; text: "BPM"; size: 17; color: "#8294a6" } }
        // One beat drawn over and over, lit by a spot that runs at your pulse.
        Item {
            id: pulse
            anchors { left: parent.left; leftMargin: 280; right: parent.right; top: parent.top; bottom: parent.bottom } clip: true
            readonly property color tone: panel.vit.heart_rate > 140 ? "#e86a6a" : "#4fd1e0"
            Canvas {
                anchors.fill: parent; opacity: 0.75
                property color tone: pulse.tone
                onToneChanged: requestPaint()
                onPaint: {
                    var c = getContext("2d"), m = height / 2, w = 92; c.reset(); c.lineWidth = 2; c.strokeStyle = tone; c.beginPath(); c.moveTo(0, m)
                    for (var x = 0; x < width; x += w) [[24, 0], [30, -7], [37, 0], [43, 5], [49, -34], [56, 24], [61, 0], [70, -9], [78, 0], [92, 0]].forEach(p => c.lineTo(x + p[0], m + p[1]))
                    c.stroke()
                }
            }
            Rectangle {
                id: cover
                width: parent.width * 0.6; height: parent.height
                gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "#000b1219" } GradientStop { position: 0.5; color: "#e60b1219" } GradientStop { position: 1; color: "#000b1219" } }
                x: -width
                Timer { interval: 100; repeat: true; running: pulse.visible && panel.vit.heart_rate > 0 && Bridge.settings.ship_motion; onTriggered: cover.x = cover.x > pulse.width ? -cover.width : cover.x + 92 * panel.vit.heart_rate / 600 }
            }
        }
    }
}
