import QtQuick
import QtQuick.Layouts
import "fmt.js" as F
// The game reports each system as on or off, never how much power it has.
Panel {
    id: panel
    property bool compact: false
    readonly property var power: Bridge.vehicle.power || ({})
    title: "POWER MANAGEMENT"
    note: Bridge.settings.key_presses || Bridge.isDemo ? "" : "−  +  ARE OFF IN SETUP"
    accent: "#ffb020"

    ColumnLayout {
        anchors.fill: parent; spacing: 12
        // Pips no system is using, read from OUTPUT on the ship's display.
        Rectangle {
            id: spare
            objectName: "spare"
            readonly property int unused: Bridge.output.left ?? -1
            readonly property int total: Bridge.output.total ?? 0
            opacity: Bridge.output.old && unused >= 0 ? 0.55 : 1
            readonly property color tone: unused > 0 ? "#70fcff" : "#6d7f91"
            Layout.fillWidth: true; Layout.preferredHeight: 50; Layout.maximumHeight: 50
            radius: 4; color: unused > 0 ? Qt.alpha(tone, 0.13) : "#0f171f"; border { width: unused > 0 ? 2 : 1; color: unused > 0 ? tone : "#1d2935" }
            Label { id: spareCount; x: 14; anchors.verticalCenter: parent.verticalCenter; visible: spare.unused > 0; text: spare.unused; size: 36; font.weight: Font.Bold; color: spare.tone }
            Label { id: spareWord; objectName: "spareWord"; anchors.verticalCenter: parent.verticalCenter; x: spare.unused > 0 ? spareCount.width + 26 : 14; size: spare.unused > 0 ? 19 : 16; color: spare.tone; font { weight: Font.DemiBold; letterSpacing: 1.2 }
                text: spare.unused > 0 ? "AVAILABLE" : spare.unused === 0 ? "ALL " + spare.total + " PIPS IN USE" : Bridge.settings.auto_read ? "AVAILABLE PIPS: OPEN POWER MANAGEMENT" : "TAP TO SHOW AVAILABLE PIPS" }
            Row { id: free; visible: spare.unused > 0; spacing: 5; anchors { left: spareWord.right; leftMargin: 16; verticalCenter: parent.verticalCenter }
                readonly property int room: Math.max(0, Math.floor((spareTotal.x - spareWord.x - spareWord.width - 30) / 19))
                Repeater { model: Math.min(free.room, Math.max(0, spare.unused)); Rectangle { width: 14; height: 24; radius: 2; color: spare.tone } } }
            Label { id: spareTotal; anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter } visible: spare.unused > 0; text: (Bridge.output.old ? "LAST SEEN  ·  " : "") + "OF " + spare.total; size: 17; color: "#8294a6" }
            MouseArea { anchors.fill: parent; enabled: !Bridge.settings.auto_read && !Bridge.isDemo; onClicked: Bridge.save("auto_read", true) }
        }
        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 12
            Repeater {
                model: [["WEAPONS", "weapons", "v_power_toggle_weapons", "weapons"],
                        ["ENGINES", "engines", "v_power_toggle_thrusters", "engine"],
                        ["SHIELDS", "shield_generators", "v_power_toggle_shields", "shields"]]
                ColumnLayout {
                    id: column
                    required property var modelData
                    readonly property string key: "v_engineering_assignment_" + modelData[3]
                    readonly property bool keys: Bridge.settings.key_presses || Bridge.isDemo
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; spacing: 8
                    TouchButton {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 2
                        text: column.modelData[0]; size: panel.compact ? 20 : 23
                        on: !!panel.power[column.modelData[1]]; tone: on ? "#5ed68a" : "#e86a6a"
                        action: column.modelData[2]
                        sub: (on ? "ONLINE" : "OFFLINE") + (danger ? " · HOLD" : "")
                    }
                    Pips {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 3
                        readonly property string name: column.modelData[1] === "shield_generators" ? "shields" : column.modelData[1]
                        objectName: "pips-" + name
                        count: Bridge.pips[name] ?? -1
                        slots: online ? Bridge.room[name] ?? 0 : 0
                        online: !!panel.power[column.modelData[1]]
                    }
                    RowLayout {
                        Layout.fillHeight: true; Layout.preferredHeight: 2; spacing: 8
                        TouchButton { Layout.fillWidth: true; Layout.fillHeight: true; text: "−"; size: 44; tone: "#ffb020"; dim: !column.keys; onTapped: Bridge.pressKey(column.key + "_decrease", false) }
                        TouchButton { Layout.fillWidth: true; Layout.fillHeight: true; text: "+"; size: 44; tone: "#ffb020"; dim: !column.keys; onTapped: Bridge.pressKey(column.key + "_increase", false) }
                    }
                    RowLayout {
                        visible: !panel.compact
                        Layout.fillHeight: true; Layout.preferredHeight: 1.3; spacing: 8
                        TouchButton { Layout.fillWidth: true; Layout.fillHeight: true; text: "MIN"; size: 18; tone: "#ffb020"; dim: !column.keys; onTapped: Bridge.pressKey(column.key + "_min", true) }
                        TouchButton { Layout.fillWidth: true; Layout.fillHeight: true; text: "MAX"; size: 18; tone: "#ffb020"; dim: !column.keys; onTapped: Bridge.pressKey(column.key + "_max", true) }
                    }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true; Layout.preferredHeight: 64; Layout.maximumHeight: 64; spacing: 12
            TouchButton { Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; text: panel.power.powerplants ? "SHIP POWER OFF" : "SHIP POWER ON"; size: 18; action: panel.power.powerplants ? "v_power_set_off" : "v_power_set_on" }
            TouchButton { Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; text: "RESET SPLIT"; size: 18; tone: "#ffb020"; dim: !(Bridge.settings.key_presses || Bridge.isDemo); onTapped: Bridge.pressKey("v_engineering_assignment_reset", false) }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: [["PLANT", "powerplants"], ["COOLING", "coolers"], ["LIFE", "life_support"], ["RADAR", "sensors"], ["GRAVITY", "gravity_generators"]]
                RowLayout {
                    required property var modelData
                    Layout.fillWidth: true; spacing: 6
                    Rectangle { width: 12; height: 12; radius: 6; color: panel.power[modelData[1]] ? "#5ed68a" : "#3a4754" }
                    Label { Layout.fillWidth: true; text: modelData[0]; size: 15; color: "#8294a6" }
                }
            }
        }
    }
}
