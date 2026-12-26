import QtQuick
import QtQuick.Layouts
import "fmt.js" as F
RowLayout {
    id: tab
    spacing: 14
    readonly property var v: Bridge.vehicle
    readonly property var d: v.flight?.instruments || ({})
    readonly property var s: v.flight?.settings || ({})
    readonly property var st: v.flight?.state || ({})
    readonly property bool onGround: !!st.is_landed && Bridge.settings.service_card
    ShipCard { Layout.preferredWidth: 480; Layout.fillHeight: true }
    GridLayout {
        Layout.fillWidth: true; Layout.fillHeight: true; columns: 2; columnSpacing: 14; rowSpacing: 14
        ServicePanel { objectName: "servicePanel"; visible: tab.onGround; Layout.columnSpan: 2; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 5 }
        Panel {
            visible: !tab.onGround
            Layout.columnSpan: 2; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 5
            title: "SPEED"; note: F.word(tab.v.master_mode?.mode, "VEHICLE_MASTER_MODE_") + (tab.v.master_mode && !tab.v.master_mode.spooled ? " · SPOOLING" : "")
            Label { id: big; text: F.speed(tab.d.speed)[0]; size: 104; font.weight: Font.Bold; y: -18 }
            Dial { anchors { right: parent.right; top: parent.top; topMargin: -22 } width: 176; height: 150; value: Math.min(1, (tab.d.speed || 0) / 1200); word: tab.d.speed > 1200 ? "MAX" : ""; tone: tab.d.speed > 1200 ? "#c77dff" : "#4fd1e0" }
            Label { text: F.speed(tab.d.speed)[1]; size: 30; color: "#8294a6"; anchors { left: big.right; leftMargin: 12; baseline: big.baseline } }
            Column {
                anchors { bottom: parent.bottom; left: parent.left; right: parent.right } spacing: 6
                Item { width: parent.width; height: 20
                    Label { text: tab.d.boost?.critical ? "BOOST · RECHARGING" : "BOOST"; size: 17; color: tab.d.boost?.critical ? "#e86a6a" : "#8294a6" }
                    Label { anchors.right: parent.right; text: F.pct(tab.d.boost?.reserves); size: 17 } }
                Bar { width: parent.width; height: 12; segments: 40; value: tab.d.boost?.reserves ?? 0; fill: tab.d.boost?.critical ? "#e86a6a" : "#4fd1e0" }
            }
        }
        Stat { Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 3; Layout.preferredWidth: 1; title: "ALTITUDE"; value: tab.d.altitude === undefined ? "SPACE" : F.distance(tab.d.altitude); sub: tab.d.altitude === undefined ? "" : F.distance(tab.d.radar_altitude) + " above ground" }
        Stat { Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 3; Layout.preferredWidth: 1; title: "HEADING"; value: F.num(tab.d.heading) + "°"; sub: ["North", "North-east", "East", "South-east", "South", "South-west", "West", "North-west"][Math.round((tab.d.heading || 0) / 45) % 8] }
        Stat { Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 3; Layout.preferredWidth: 1; title: "CLIMB"; value: (tab.d.vertical_speed_indicator > 0 ? "+" : "") + F.num(tab.d.vertical_speed_indicator, 1); unit: "m/s"; sub: Math.abs(tab.d.vertical_speed_indicator || 0) < 1 ? "Level" : tab.d.vertical_speed_indicator > 0 ? "Climbing" : "Descending"; tone: tab.d.vertical_speed_indicator < -40 && tab.d.radar_altitude < 800 && tab.d.altitude !== undefined ? "#e86a6a" : "#e8f0f8" }
        Stat { Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 3; Layout.preferredWidth: 1; title: "G-FORCE"; value: F.num(tab.d.g_meter?.current, 1); unit: "G"; note: "PEAK " + F.num(tab.d.g_meter?.max, 1); bar: Math.min(1, Math.abs(tab.d.g_meter?.current || 0) / 10); barColor: bar > 0.6 ? "#e86a6a" : "#3fcfae"; ticks: ["0", "5", "10"] }
    }
    PowerPanel { Layout.preferredWidth: 780; Layout.fillHeight: true }
    ColumnLayout {
        Layout.preferredWidth: 520; Layout.maximumWidth: 520; Layout.fillHeight: true; spacing: 14
        Panel {
            Layout.fillWidth: true; Layout.preferredHeight: 138; title: "FUEL"
            Column {
                width: parent.width; spacing: 12
                Repeater {
                    model: [["HYDROGEN", "hydrogen_fuel"], ["QUANTUM", "quantum_fuel"]]
                    Item {
                        required property var modelData
                        readonly property var amount: tab.d[modelData[1]]
                        width: parent.width; height: 24
                        Label { text: modelData[0]; size: 17; color: "#8294a6" }
                        Bar { x: 120; y: 5; height: 14; segments: 18; width: parent.width - 190; value: parent.amount ?? 0; fill: F.level(parent.amount ?? 0) }
                        Label { anchors.right: parent.right; text: F.pct(parent.amount); size: 20 }
                    }
                }
            }
        }
        ContractPanel { objectName: "flightContracts"; compact: true; visible: Bridge.contracts.length > 0; Layout.fillWidth: true; Layout.preferredHeight: 218; Layout.maximumHeight: 218 }
        Panel {
            Layout.fillWidth: true; Layout.fillHeight: true; title: "CONTROLS"
            GridLayout {
                anchors.fill: parent; columns: 3; rowSpacing: 10; columnSpacing: 10
                Repeater {
                    model: [["GEAR", "v_toggle_landing_system"], ["LIGHTS", "v_lights"], ["LANDING CALL", "v_atc_request"],
                            ["NAV / SCM", "v_master_mode_cycle"], ["COUPLED", "v_ifcs_vector_decoupling_toggle"], ["G-SAFE", "v_ifcs_toggle_gforce_safety"],
                            ["FLIGHT READY", "v_flightready"], ["VTOL", "v_vtol_toggle"], ["QUANTUM", "v_toggle_qdrive_engagement"]]
                    TouchButton {
                        required property var modelData
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1
                        objectName: "control-" + modelData[0]; text: modelData[0]; action: modelData[1]; size: 18
                        on: ({ GEAR: tab.st.gear === "VEHICLE_COMPONENT_DEPLOYMENT_STATE_DEPLOYED", LIGHTS: !!tab.v.lights_enabled,
                               "NAV / SCM": F.word(tab.v.master_mode?.mode, "VEHICLE_MASTER_MODE_") === "NAVIGATION",
                               COUPLED: !!tab.s.ifcs_coupled?.active, "G-SAFE": !!tab.s.ifcs_g_safe?.active,
                               VTOL: tab.st.vtol === "VEHICLE_COMPONENT_DEPLOYMENT_STATE_DEPLOYED" })[modelData[0]] || false
                        sub: modelData[0] === "GEAR" ? F.word(tab.st.gear, "VEHICLE_COMPONENT_DEPLOYMENT_STATE_") : modelData[0] === "NAV / SCM" ? F.word(tab.v.master_mode?.mode, "VEHICLE_MASTER_MODE_") : danger ? "HOLD" : on ? "ON" : ""
                    }
                }
            }
        }
    }
}
