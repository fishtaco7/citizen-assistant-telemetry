import QtQuick
import QtQuick.Layouts
// The same bar as the Citizen Assistant overlay, sized for fingers.
Rectangle {
    id: bar
    property bool setupOpen: false
    signal setupTapped()
    readonly property var tabs: [["flight", "FLIGHT"], ["foot", "FPS"], ["mfd", "MFD"], ["mining", "MINING"], ["finder", "ORE FINDER"], ["hauling", "HAULING"], ["blueprints", "BLUEPRINTS"], ["notes", "NOTES"], ["keys", "KEYBINDS"], ["servers", "SERVERS"]]
    radius: 6
    gradient: Gradient { GradientStop { position: 0; color: "#22333e" } GradientStop { position: 0.55; color: "#141d27" } GradientStop { position: 1; color: "#0c1219" } }
    border { width: 1; color: Qt.alpha("#4fd1e0", 0.35) }
    Rectangle { anchors { bottom: parent.bottom; left: parent.left; right: parent.right; leftMargin: 18; rightMargin: 18 } height: 2; color: Qt.alpha("#4fd1e0", 0.55) }
    component Line: Rectangle { Layout.preferredWidth: 1; Layout.preferredHeight: 28; Layout.leftMargin: 14; Layout.rightMargin: 14; color: Qt.alpha("#4fd1e0", 0.3) }
    RowLayout {
        anchors { fill: parent; leftMargin: 24; rightMargin: 12 } spacing: 8
        Rectangle { Layout.preferredWidth: 17; Layout.preferredHeight: 17; rotation: 45; color: Qt.alpha("#4fd1e0", 0.15); border { width: 2; color: "#4fd1e0" } antialiasing: true }
        Label { text: "CITIZEN ASSISTANT"; size: 20; Layout.leftMargin: 12; font { family: "Segoe UI"; weight: Font.Bold; letterSpacing: 2 } }
        Line {}
        Repeater { model: bar.tabs
            BarButton { required property var modelData; text: modelData[1]; on: !bar.setupOpen && Bridge.tab === modelData[0]; onTapped: { if (bar.setupOpen) bar.setupTapped(); Bridge.setTab(modelData[0]) } } }
        Item { Layout.fillWidth: true }
        Row {
            spacing: 10; Layout.rightMargin: 4
            readonly property color tone: Bridge.status === "live" ? (Bridge.isDemo ? "#ffb020" : "#5ed68a") : "#e86a6a"
            Rectangle { width: 11; height: 11; radius: 6; anchors.verticalCenter: parent.verticalCenter; color: parent.tone }
            Label { size: 16; color: parent.tone; font { family: "Segoe UI"; weight: Font.DemiBold; letterSpacing: 1.4 }
                text: Bridge.status === "live" ? (Bridge.isDemo ? "DEMO" : "CONNECTED") : Bridge.status === "passphrase" ? "NEEDS PASSPHRASE" : "WAITING FOR GAME" }
        }
        Line {}
        BarButton { text: "AUTO TAB"; size: 16; on: Bridge.settings.auto_switch; onTapped: Bridge.save("auto_switch", !on) }
        BarButton { objectName: "settingsButton"; text: "SETTINGS"; size: 16; on: bar.setupOpen; onTapped: bar.setupTapped() }
        // Closes the settings while they are open, and the app otherwise.
        BarButton { objectName: "closeButton"; implicitWidth: 72; text: "✕"; hold: true; tapToo: bar.setupOpen; onTapped: bar.setupOpen ? bar.setupTapped() : Bridge.quit() }
    }
}
