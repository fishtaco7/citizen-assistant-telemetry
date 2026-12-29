import QtQuick
import Cockpit
import "fmt.js" as F
Panel {
    id: card
    readonly property var v: Bridge.vehicle
    // Navigation mode switches the shields off: nothing to show until they are back.
    readonly property bool bare: F.word(v.master_mode?.mode, "VEHICLE_MASTER_MODE_") === "NAVIGATION" && ((v.shields?.level ?? 0) < 0.005 || v.power?.shield_generators === false)
    readonly property var faces: bare ? [] : v.shields?.faces || []
    readonly property string doors: F.word(v.doors?.open_state, "DOOR_OPEN_STATE_")
    readonly property var jump: v.quantum_travel || ({})
    readonly property string jumping: F.word(jump.state, "QUANTUM_TRAVEL_STATE_")
    Column {
        width: parent.width - 116; spacing: 0
        Label { width: parent.width; text: card.v.name || "No vehicle"; size: 34; font.weight: Font.Bold }
        Label { width: parent.width; text: card.v.manufacturer || ""; size: 17; color: "#4fd1e0" }
        Row { topPadding: 8; spacing: 8
            Repeater { model: [[F.word(card.v.master_mode?.mode, "VEHICLE_MASTER_MODE_"), "#4fd1e0"], card.doors === "OPENED" ? ["DOORS OPEN", "#ffb020"] : card.doors === "CLOSED" ? ["DOORS " + (F.word(card.v.doors?.lock_state, "DOOR_LOCK_STATE_") || "CLOSED"), "#3fcfae"] : ["", "#4fd1e0"]]
                Rectangle { id: chip; required property var modelData; visible: modelData[0] !== ""; width: chipWord.implicitWidth + 16; height: 26; radius: 3; color: Qt.alpha(modelData[1], 0.12); border { width: 1; color: Qt.alpha(modelData[1], 0.55) }
                    Label { id: chipWord; anchors.centerIn: parent; text: chip.modelData[0]; size: 14; color: chip.modelData[1]; font { weight: Font.DemiBold; letterSpacing: 1 } } } } }
    }
    Item {
        id: view
        anchors { top: parent.top; topMargin: 100; bottom: rows.top; bottomMargin: 10; left: parent.left; right: parent.right }
        // Touch a wall of the ring to move shields to that side.
        ShipView {
            id: ship
            anchors { fill: parent; leftMargin: -10; rightMargin: -10 }
            name: card.v.name || ""; health: card.v.health ?? 1; faces: card.faces
            motion: Bridge.settings.ship_motion; solid: solidModels
            thrust: card.v.power?.engines ? Math.min(1, 0.4 + (card.v.flight?.instruments?.speed || 0) / 400) : 0
            Loader {
                anchors.fill: parent; active: solidModels && ship.name !== ""; source: "ShipModel.qml"
                onLoaded: { item.name = Qt.binding(() => ship.name); item.health = Qt.binding(() => ship.health); item.thrust = Qt.binding(() => ship.thrust); item.motion = Qt.binding(() => ship.motion) }
            }
            MouseArea {
                anchors.fill: parent; enabled: !card.bare
                onPressed: function(touch) { ship.pressed = ship.zoneAt(touch.x, touch.y) }
                onReleased: ship.pressed = ""
                onCanceled: ship.pressed = ""
                onClicked: function(touch) {
                    var side = ship.zoneAt(touch.x, touch.y)
                    if (side === "all") Bridge.toast("This ship has one shield all around", false)
                    else if (side !== "") { ship.flash(side); Bridge.raiseShield(side) }
                }
            }
            Repeater {
                model: card.faces.length === 4 ? ["front", "back", "left", "right"] : card.faces.length === 2 ? ["front", "back"] : []
                Label {
                    required property string modelData
                    required property int index
                    // Asked again whenever the size or the shield layout changes.
                    readonly property point spot: ship.width > 0 && ship.height > 0 && ship.faces.length ? ship.labelAt(modelData) : Qt.point(-999, -999)
                    x: Math.max(12, Math.min(ship.width - width - 12, spot.x - width / 2)); y: spot.y - height / 2
                    text: (index < 2 ? modelData.toUpperCase() + "  " : "") + F.pct(card.faces[index]); size: 18; font.weight: Font.DemiBold
                    style: Text.Outline; styleColor: "#0b1219"
                }
            }
        }
    }
    TouchButton { anchors { right: parent.right; top: parent.top } width: 104; height: 48; visible: card.faces.length > 1; text: "EVEN"; sub: "SHIELDS"; size: 15; onTapped: Bridge.raiseShield("even") }
    Row {
        id: rows
        anchors.bottom: parent.bottom; width: parent.width; spacing: 24
        Repeater {
            model: card.bare ? [["HULL", "health"]] : [["HULL", "health"], ["SHIELDS", "shields"]]
            Item {
                required property var modelData
                readonly property var amount: modelData[1] === "health" ? card.v.health : card.v.shields?.level
                objectName: "ship-" + modelData[1]; width: card.bare ? rows.width : (rows.width - 24) / 2; height: 56
                Label { text: modelData[0]; size: 17; color: "#8294a6"; anchors.baseline: share.baseline }
                Label { id: share; anchors.right: parent.right; text: F.pct(parent.amount); size: 32; font.weight: Font.Bold }
                Bar { anchors.bottom: parent.bottom; width: parent.width; height: 8; value: parent.amount ?? 0; fill: F.level(parent.amount ?? 0) }
            }
        }
    }
    // Quantum travel takes the card over while it matters.
    Rectangle {
        anchors.fill: view; radius: 8; color: "#0b1219"
        visible: card.jumping === "ALIGNING" || card.jumping === "TRAVELING"
        border { width: 2; color: "#c77dff" }
        Column {
            anchors.centerIn: parent; width: parent.width - 40; spacing: 8
            Label { text: card.jumping === "ALIGNING" ? "QUANTUM · ALIGNING" : "QUANTUM TRAVEL"; size: 18; color: "#c77dff"; font.letterSpacing: 2 }
            Label { width: parent.width; text: card.jump.destination?.display_name || "Destination"; size: 34; font.weight: Font.Bold }
            Label { visible: card.jumping === "TRAVELING"; text: F.clock(card.jump.eta_seconds); size: 64; font.weight: Font.Bold; color: "#c77dff" }
            Label { visible: card.jumping === "TRAVELING"; text: F.distance(card.jump.remaining_distance_m) + " to go"; size: 20; color: "#a8b8c8" }
            Label { visible: card.jumping === "ALIGNING"; text: "Spool " + F.pct(card.jump.spool_ratio) + "  ·  Calibration " + F.pct(card.jump.calibration_ratio); size: 20 }
            Bar { visible: card.jumping === "ALIGNING"; width: parent.width; fill: "#c77dff"; value: Math.min(card.jump.spool_ratio ?? 0, card.jump.calibration_ratio ?? 0) }
        }
    }
}
