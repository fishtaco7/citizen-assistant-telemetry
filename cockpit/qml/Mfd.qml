import QtQuick
import QtQuick.Layouts
import "fmt.js" as F
// One display. The arrows at the bottom turn it to another page.
ColumnLayout {
    id: mfd
    property int slot: 0
    readonly property string page: Bridge.settings.mfds[slot]
    readonly property var names: ({ status: "SHIP STATUS", power: "POWER", config: "FLIGHT SETTINGS", weapons: "WEAPONS", travel: "NAVIGATION", systems: "WARNINGS", contract: "CONTRACT" })
    spacing: 10
    Loader {
        Layout.fillWidth: true; Layout.fillHeight: true
        sourceComponent: ({ status: status, power: power, config: config, weapons: weapons, travel: travel, systems: systems, contract: contract })[mfd.page]
    }
    RowLayout {
        Layout.fillWidth: true; Layout.preferredHeight: 60; Layout.maximumHeight: 60; spacing: 10
        TouchButton { Layout.preferredWidth: 90; Layout.fillHeight: true; text: "‹"; size: 34; onTapped: Bridge.turnMfd(mfd.slot, -1) }
        Label { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: mfd.names[mfd.page]; size: 20; font.letterSpacing: 2; color: "#4fd1e0" }
        TouchButton { Layout.preferredWidth: 90; Layout.fillHeight: true; text: "›"; size: 34; onTapped: Bridge.turnMfd(mfd.slot, 1) }
    }
    Component { id: status; ShipCard {} }
    Component { id: power; PowerPanel { compact: true } }
    Component { id: contract; ContractPanel {} }
    Component {
        id: config
        Panel {
            title: "FLIGHT SETTINGS"
            GridLayout {
                anchors.fill: parent; columns: 2; rowSpacing: 10; columnSpacing: 10
                Repeater {
                    model: [["Coupled", "ifcs_coupled", "v_ifcs_vector_decoupling_toggle"], ["G-safe", "ifcs_g_safe", "v_ifcs_toggle_gforce_safety"],
                            ["VTOL", "vtol", "v_vtol_toggle"], ["Wind assist", "ifcs_wind_compensation", "v_ifcs_wind_compensation_toggle"],
                            ["Collision assist", "ifcs_proximity_assist", "v_ifcs_proximity_assist_toggle"], ["Speed limiter", "ifcs_speed_limiter", "v_ifcs_speed_limiter_toggle"],
                            ["Lights", "lights", "v_lights"], ["Stability", "ifcs_stability", "v_ifcs_stability_toggle"]]
                    TouchButton {
                        required property var modelData
                        objectName: modelData[1]
                        // VTOL and the lights are not settings, the game reports them elsewhere.
                        readonly property string vtol: F.word(Bridge.vehicle.flight?.state?.vtol, "VEHICLE_COMPONENT_DEPLOYMENT_STATE_")
                        readonly property bool moving: modelData[1] === "vtol" && vtol.slice(-3) === "ING"
                        readonly property var value: modelData[1] === "vtol" ? { enabled: vtol !== "", active: vtol.indexOf("DEPLOY") === 0 }
                            : modelData[1] === "lights" ? { enabled: !!Bridge.vehicle.name, active: !!Bridge.vehicle.lights_enabled }
                            : Bridge.vehicle.flight?.settings?.[modelData[1]]
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1
                        text: modelData[0]; action: modelData[2]; size: 19; on: !!value?.active; dim: !value?.enabled
                        sub: !value?.enabled ? "NOT ON THIS SHIP" : moving ? "MOVING" : on ? "ON" : "OFF"
                    }
                }
            }
        }
    }
    Component {
        id: weapons
        Panel {
            id: guns
            readonly property var w: Bridge.weapons
            title: "WEAPONS"; note: w.preset_name || ""; accent: "#e86a6a"
            ListView {
                anchors { top: parent.top; left: parent.left; right: parent.right; bottom: low.top; bottomMargin: 12 }
                clip: true; spacing: 8; model: (guns.w.weapons || []).length
                delegate: Rectangle {
                    required property int index
                    readonly property var gun: (guns.w.weapons || [])[index] || ({})
                    width: ListView.view.width; height: 56; radius: 6; color: gun.contained_in_preset ? "#16222d" : "#0f171f"
                    Label { x: 12; width: parent.width - 130; anchors.verticalCenter: parent.verticalCenter; text: gun.name || ""; size: 18; color: gun.contained_in_preset ? "#e8f0f8" : "#8294a6" }
                    Label { anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } text: !gun.is_powered ? "NO POWER" : gun.ready_to_fire ? "READY" : "SAFE"; size: 17; color: !gun.is_powered ? "#e86a6a" : gun.ready_to_fire ? "#5ed68a" : "#ffb020" }
                }
            }
            ColumnLayout {
                id: low
                anchors { bottom: parent.bottom; left: parent.left; right: parent.right } spacing: 10
                RowLayout { spacing: 10
                    Repeater { model: (guns.w.countermeasures || []).length
                        Label { required property int index; readonly property var pod: guns.w.countermeasures?.[index] || ({}); Layout.fillWidth: true; text: F.word(pod.type, "COUNTERMEASURE_TYPE_") + "  " + (pod.amount ?? 0); size: 22; font.weight: Font.DemiBold } } }
                RowLayout { spacing: 10; Layout.preferredHeight: 70
                    TouchButton { Layout.fillWidth: true; Layout.fillHeight: true; text: "GIMBALS"; size: 18; sub: on ? "LOCKED" : "FREE"; on: !!guns.w.settings?.gimbals_locked; action: "v_weapon_gimbals_state_toggle" }
                    TouchButton { Layout.fillWidth: true; Layout.fillHeight: true; text: "STAGGER"; size: 18; sub: on ? "ON" : "OFF"; on: !!guns.w.settings?.staggered_fire; action: "v_weapon_staggered_fire_toggle" } }
            }
        }
    }
    Component {
        id: travel
        Panel {
            id: nav
            readonly property var jump: Bridge.vehicle.quantum_travel || ({})
            title: "NAVIGATION"; accent: "#c77dff"; note: F.word(jump.state, "QUANTUM_TRAVEL_STATE_")
            Column { width: parent.width; spacing: 10
                Label { width: parent.width; text: nav.jump.destination?.display_name || "No destination"; size: 30; font.weight: Font.Bold }
                Label { text: nav.jump.eta_seconds === undefined ? "" : F.clock(nav.jump.eta_seconds) + "  ·  " + F.distance(nav.jump.remaining_distance_m); size: 24; color: "#c77dff"; visible: text }
                Label { text: "Quantum fuel " + F.pct(Bridge.vehicle.flight?.instruments?.quantum_fuel); size: 20; color: "#a8b8c8" } }
            GridLayout { anchors { bottom: parent.bottom; left: parent.left; right: parent.right } height: parent.height * 0.56; columns: 2; rowSpacing: 10; columnSpacing: 10
                Repeater { model: [["QUANTUM MODE", "v_set_quantum_mode"], ["ENGAGE", "v_toggle_qdrive_engagement"], ["NAV", "v_master_mode_set_nav"], ["SCM", "v_master_mode_set_scm"], ["STAR MAP", "v_starmap"], ["LANDING CALL", "v_atc_request"]]
                    TouchButton { required property var modelData; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1; text: modelData[0]; action: modelData[1]; size: 18; sub: danger ? "HOLD" : "" } } }
        }
    }
    Component {
        id: systems
        Panel {
            title: "WARNINGS"; accent: "#ffb020"
            GridLayout { anchors.fill: parent; columns: 2; rowSpacing: 10; columnSpacing: 10
                Repeater { model: [["Power", "pwr"], ["Weapons", "wpn"], ["Thrusters", "thr"], ["Shields", "shld"], ["Cooling", "cool"], ["Quantum drive", "qdrv"], ["Radar", "radr"], ["Proximity", "prox"], ["Hit", "hit"], ["Missile", "misl"]]
                    Rectangle {
                        id: lamp
                        required property var modelData
                        readonly property string value: Bridge.vehicle.annunciators?.[modelData[1]] || ""
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; radius: 6
                        color: Qt.alpha(F.lamp(value), 0.16); border { width: 1; color: F.lamp(value) }
                        Label { x: 14; anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; size: 19 }
                        Label { anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } size: 16; color: F.lamp(lamp.value)
                                text: lamp.value.indexOf("MAJOR") >= 0 ? "FAULT" : lamp.value.indexOf("MINOR") >= 0 ? "CHECK" : lamp.value.indexOf("OFF") >= 0 ? "OFF" : lamp.value ? "OK" : "—" }
                    } } }
        }
    }
}
