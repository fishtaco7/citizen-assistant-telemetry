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
    title: "YOU"; note: st.player_name || ""; accent: health > 0 ? F.level(health) : "#4fd1e0"
    Label { id: where; width: parent.width; size: 18; color: "#a8b8c8"; text: (panel.st.location?.hierarchy || []).map(p => p.display_name).join("  ›  ") || "Location unknown" }
    ColumnLayout {
        anchors { right: parent.right; top: where.bottom; topMargin: 10; bottom: vitals.top; bottomMargin: 12 } width: 292; spacing: 8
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
        anchors { left: parent.left; right: parent.right; rightMargin: 300; top: where.bottom; bottom: vitals.top; bottomMargin: 4 }
        injuries: panel.me.injuries; motion: Bridge.settings.ship_motion; solid: solidModels
        look: panel.me.body.look; hand: panel.me.body.hand; slung: panel.me.body.slung; hip: panel.me.body.hip
        Loader {
            anchors.fill: parent; active: solidModels; source: "BodyModel.qml"
            onLoaded: { for (let key of ["injuries", "motion", "look", "hand", "slung", "hip"]) item[key] = Qt.binding(() => hologram[key]) }
        }
    }
    Column {
        anchors { left: parent.left; bottom: vitals.top; bottomMargin: 10 } spacing: 6
        Repeater { model: panel.me.injuries
            Rectangle {
                required property var modelData
                readonly property color tone: ["#f0404a", "#ff8a2a", "#ffc83a"][modelData.tier - 1] || "#ffc83a"
                width: tag.implicitWidth + 24; height: 40; radius: 6; color: Qt.alpha(tone, 0.16); border { width: 1; color: tone }
                Label { id: tag; anchors.centerIn: parent; text: parent.modelData.part + "  T" + parent.modelData.tier + "  ×"; size: 17; color: parent.tone; font.weight: Font.DemiBold }
                MouseArea { anchors.fill: parent; onClicked: Bridge.clearInjury(parent.modelData.part) }
            } }
    }
    Item {
        id: vitals
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 66
        Label { id: word; y: 18; text: "HEALTH"; size: 17; color: "#8294a6"; font.letterSpacing: 1 }
        Label { anchors { left: word.right; leftMargin: 12; baseline: word.baseline } text: panel.health > 0 ? F.pct(panel.health) : "—"; size: 34; font.weight: Font.Bold }
        Row {
            anchors.right: parent.right; y: 15; spacing: 8
            readonly property color tone: panel.vit.heart_rate > 140 ? "#e86a6a" : "#e8f0f8"
            // A dot that blinks at your pulse.
            Rectangle { width: 10; height: 10; radius: 5; y: 8; color: parent.tone; opacity: beat.on ? 1 : 0.25
                Timer { id: beat; property bool on: true; interval: Math.max(150, 30000 / (panel.vit.heart_rate || 60)); repeat: true; running: panel.visible && panel.vit.heart_rate > 0 && Bridge.settings.ship_motion; onTriggered: on = !on; onRunningChanged: on = true } }
            Label { text: F.num(panel.vit.heart_rate) + " beats a minute"; size: 20; color: parent.tone }
        }
        Bar { anchors.bottom: parent.bottom; width: parent.width; height: 14; value: panel.health; fill: F.level(panel.health) }
    }
}
