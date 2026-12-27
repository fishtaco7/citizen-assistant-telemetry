import QtQuick
import QtQuick.Layouts
import "fmt.js" as F
// Can your laser break the rock you are looking at?
Panel {
    id: panel
    property bool choosing: false       // the list of lasers and modules
    property string crafting: ""        // the laser whose crafted power is set
    readonly property int extra: Bridge.crafted[crafting] || 0
    function signed(v) { return (v > 0 ? "+" : "") + v + "%" }
    function power(laser) { return laser.max * (1 + (Bridge.crafted[laser.name] || 0) / 100) }
    readonly property var a: Bridge.advice
    readonly property var gear: Bridge.laser
    readonly property bool counted: Bridge.settings.laser_counted
    function percent(v) { return v === undefined || v < 0 ? "—" : F.num(v) + "%" }
    title: crafting ? "CRAFTED " + crafting.toUpperCase() : choosing ? "YOUR LASER" : "CAN YOU BREAK IT?"; accent: a.have && !choosing ? a.color : "#4fd1e0"
    note: choosing && !crafting ? "HOLD A LASER IF IT IS CRAFTED   ·   MODULES " + gear.modules.length + " / " + gear.slots : ""
    ColumnLayout {
        visible: !panel.choosing
        anchors.fill: parent; spacing: 10
        RowLayout { Layout.fillWidth: true; Layout.preferredHeight: 82; Layout.maximumHeight: 82; spacing: 10
            Repeater { model: [["MASS", Bridge.rock.mass ? F.num(Bridge.rock.mass) + " kg" : "—"], ["RESISTANCE", panel.percent(Bridge.rock.resistance)], ["INSTABILITY", Bridge.rock.instability >= 0 ? F.num(Bridge.rock.instability) : "—"]]
                Rectangle { required property var modelData; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; radius: 6; color: "#0f171f"
                    Label { x: 14; y: 10; text: modelData[0]; size: 14; color: "#6d7f91"; font.letterSpacing: 1 }
                    Label { x: 14; y: 32; width: parent.width - 20; text: modelData[1]; size: 30; font.weight: Font.DemiBold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 18 } } } }
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true; radius: 8; color: panel.a.have ? Qt.alpha(panel.a.color, 0.1) : "#0f171f"; border { width: panel.a.have ? 1 : 0; color: Qt.alpha(panel.a.color || "#4fd1e0", 0.6) }
            Item { visible: panel.a.have; anchors { fill: parent; margins: 16 }
                Label { objectName: "verdict"; width: parent.width - power.width - 10; text: panel.a.title || ""; size: 38; font.weight: Font.Bold; color: panel.a.color || "#e8f0f8"; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 22 }
                Label { id: power; anchors.right: parent.right; text: panel.a.share > 9 ? "900%+" : F.pct(panel.a.share); size: 38; font.weight: Font.Bold; color: panel.a.color || "#e8f0f8" }
                Label { y: 50; width: parent.width; text: panel.a.text || ""; size: 18; color: "#c4d0dc"; wrapMode: Text.WordWrap; maximumLineCount: 2 }
                Label { anchors { left: parent.left; bottom: track.top; bottomMargin: 6 } text: "LASER POWER IT TAKES"; size: 14; color: "#8294a6"; font.letterSpacing: 1 }
                Bar { id: track; anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 12; value: panel.a.share || 0; fill: panel.a.color || "#4fd1e0" }
            }
            Column { visible: !panel.a.have; x: 16; y: 14; width: parent.width - 32; spacing: 6
                Label { width: parent.width; text: Bridge.settings.areas.rock ? "Aim at a rock in mining mode." : "Set the ROCK MASS area once in Settings, under Screen reading."; size: 18; color: "#8294a6"; wrapMode: Text.WordWrap }
                Label { width: parent.width; text: "Your laser breaks up to"; size: 18; color: "#c4d0dc" }
                Repeater { model: panel.a.limits || []
                    Label { required property var modelData; text: F.num(modelData.mass) + " kg  at " + modelData.resistance + "% resistance"; size: 20; font.weight: Font.DemiBold } } }
        }
        RowLayout { Layout.fillWidth: true; Layout.preferredHeight: 60; Layout.maximumHeight: 60; spacing: 10
            TouchButton { objectName: "chooseLaser"; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 3; text: (panel.gear.count > 1 ? panel.gear.count + " × " : "") + panel.gear.name + (Bridge.crafted[panel.gear.name] ? "  " + panel.signed(Bridge.crafted[panel.gear.name]) : ""); sub: panel.gear.modules.join(", ") || "Tap to change laser"; size: 19; onTapped: panel.choosing = true }
            TouchButton { objectName: "counted"; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 2; text: panel.counted ? "WITH LASER" : "ROCK ALONE"; sub: "Resistance shown"; size: 17; onTapped: Bridge.toggleCounted() } }
        Label { text: "GADGET ON THE ROCK"; size: 14; color: "#6d7f91"; font.letterSpacing: 1 }
        GridLayout { Layout.fillWidth: true; Layout.preferredHeight: 122; Layout.maximumHeight: 122; columns: 3; rowSpacing: 8; columnSpacing: 8
            Repeater { model: Bridge.gadgets
                TouchButton { required property var modelData; objectName: "gadget-" + modelData.name; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1; text: modelData.name; sub: modelData.about; size: 18; on: Bridge.gadget === modelData.name; onTapped: Bridge.setGadget(modelData.name) } } }
    }
    ColumnLayout {
        visible: panel.choosing && !panel.crafting
        anchors.fill: parent; spacing: 8
        GridLayout { Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 5; columns: 3; rowSpacing: 6; columnSpacing: 6
            Repeater { model: Bridge.lasers
                TouchButton { required property var modelData; objectName: "laser-" + modelData.name; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1; text: modelData.name; holdable: true; sub: "Size " + modelData.size + " · " + F.num(panel.power(modelData)) + (Bridge.crafted[modelData.name] ? " (" + panel.signed(Bridge.crafted[modelData.name]) + ")" : ""); onHeld: { Bridge.setLaser(modelData.name); panel.crafting = modelData.name } size: 16; on: panel.gear.name === modelData.name; onTapped: Bridge.setLaser(modelData.name) } }
            TouchButton { objectName: "laserCount"; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1; text: "× " + panel.gear.count; sub: "Lasers on the rock"; size: 18; tone: "#ffb020"; onTapped: Bridge.stepLasers() } }
        GridLayout { Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 4; columns: 4; rowSpacing: 6; columnSpacing: 6
            Repeater { model: Bridge.modules
                TouchButton { required property var modelData; objectName: "module-" + modelData.name; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1; text: modelData.name; size: 15; tone: modelData.active ? "#ffb020" : "#c77dff"; dim: panel.gear.slots === 0; on: panel.gear.modules.indexOf(modelData.name) >= 0; onTapped: Bridge.toggleModule(modelData.name) } } }
        TouchButton { objectName: "laserDone"; Layout.fillWidth: true; Layout.preferredHeight: 52; Layout.maximumHeight: 52; text: "DONE"; on: true; onTapped: panel.choosing = false }
    }
    ColumnLayout {
        visible: panel.crafting !== ""
        anchors.fill: parent; spacing: 16
        Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; size: 19; color: "#c4d0dc"; text: "How much stronger is it than a standard one? The materials it was made from decide this." }
        Label { objectName: "craftedPower"; text: panel.signed(panel.extra); size: 64; font.weight: Font.Bold; color: panel.extra < 0 ? "#ffb020" : "#5ed68a" }
        Label { readonly property var laser: Bridge.lasers.find(l => l.name === panel.crafting); text: laser ? "Power " + F.num(panel.power(laser)) + "   ·   standard " + F.num(laser.max) : ""; size: 20 }
        QualitySlider { objectName: "craftedSlider"; Layout.fillWidth: true; Layout.preferredHeight: 50; least: -36; most: 44; by: 1; value: panel.extra; shown: panel.signed(value); onMoved: function(value) { Bridge.setCrafted(panel.crafting, value) } }
        Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; size: 17; color: "#8294a6"; text: "Not sure? Open this laser on the BLUEPRINTS tab and set the quality of its materials. Laser Power there is this number." }
        Item { Layout.fillHeight: true }
        RowLayout { Layout.fillWidth: true; Layout.preferredHeight: 60; Layout.maximumHeight: 60; spacing: 10
            TouchButton { objectName: "craftedReset"; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; text: "STANDARD"; dim: panel.extra === 0; onTapped: Bridge.setCrafted(panel.crafting, 0) }
            TouchButton { objectName: "craftedDone"; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; text: "DONE"; on: true; onTapped: panel.crafting = "" } }
    }
}
