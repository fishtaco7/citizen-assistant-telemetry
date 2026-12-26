import QtQuick
import QtQuick.Layouts
import "fmt.js" as F
// Shown on the ground: what the ship needs, and the way to the services.
Panel {
    id: service
    readonly property var v: Bridge.vehicle
    readonly property var d: v.flight?.instruments || ({})
    readonly property var pods: Bridge.weapons.countermeasures || []
    title: "LANDED"; note: "Repair, rearm and refuel at a hangar or pad"
    component Need: Rectangle {
        property string name: ""
        property string value: ""
        property string state_: ""
        property color tone: "#5ed68a"
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; radius: 8
        color: Qt.alpha(tone, 0.10); border { width: 1; color: Qt.alpha(tone, 0.6) }
        Column { anchors.centerIn: parent; width: parent.width - 16; spacing: 1
            Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: parent.parent.name; size: 19; font { weight: Font.DemiBold; letterSpacing: 2 } color: "#a8b8c8" }
            Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: parent.parent.value; size: 26; font.weight: Font.Bold; color: parent.parent.tone }
            Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: parent.parent.state_; size: 15; color: "#8294a6" } }
    }
    ColumnLayout {
        anchors.fill: parent; spacing: 10
        RowLayout { spacing: 10; Layout.fillHeight: true
            Need { readonly property real hull: service.v.health ?? 1; name: "REPAIR"; value: F.pct(hull); state_: "HULL"; tone: F.need(hull) }
            Need { name: "REARM"; value: service.pods.map(pod => pod.amount ?? 0).join(" / ") || "—"; state_: service.pods.map(pod => F.word(pod.type, "COUNTERMEASURE_TYPE_")).join(" / ") || "CHECK AMMO"; tone: service.pods.some(pod => !pod.amount) ? "#ffb020" : "#4fd1e0" }
            Need { readonly property real fuel: Math.min(service.d.hydrogen_fuel ?? 1, service.d.quantum_fuel ?? 1); name: "REFUEL"; value: F.pct(service.d.hydrogen_fuel) + " / " + F.pct(service.d.quantum_fuel); state_: "HYDROGEN / QUANTUM"; tone: F.need(fuel) } }
        TouchButton { objectName: "services"; Layout.fillWidth: true; Layout.preferredHeight: 62; on: true; size: 23; text: "OPEN MOBIGLAS"; sub: "then choose Vehicle Maintenance"; action: "mobiglas" }
    }
}
