import QtQuick
import QtQuick.Layouts
RowLayout {
    id: tab
    spacing: 14
    property string group: "spaceship_power"
    Panel {
        Layout.preferredWidth: 420; Layout.maximumWidth: 420; Layout.fillHeight: true; title: "CATEGORIES"
        ListView {
            anchors.fill: parent; clip: true; spacing: 6; model: Bridge.keyGroups
            delegate: TouchButton { required property var modelData; width: ListView.view.width; height: 56; text: modelData.label; size: 17; on: tab.group === modelData.name && find.text === ""; onTapped: { find.text = ""; tab.group = modelData.name } }
        }
    }
    Panel {
        Layout.fillWidth: true; Layout.fillHeight: true; title: "YOUR KEYS"; note: "★ ADDS IT TO YOUR BUTTONS"
        Rectangle {
            id: box
            width: parent.width; height: 54; radius: 8; color: "#121b25"; border { width: 1; color: find.activeFocus ? "#4fd1e0" : "#2a3a48" }
            TextInput {
                id: find
                anchors { fill: parent; leftMargin: 16; rightMargin: 60 } verticalAlignment: TextInput.AlignVCenter
                color: "#e8f0f8"; font { family: "Bahnschrift"; pixelSize: 20 } clip: true
                onActiveFocusChanged: Bridge.wantFocus(activeFocus)
                onAccepted: focus = false
                Label { anchors.verticalCenter: parent.verticalCenter; visible: !find.text; text: "Search every key…"; color: "#6d7f91" }
            }
            TouchButton { visible: find.text !== ""; anchors { right: parent.right; margins: 5; top: parent.top; bottom: parent.bottom } width: 50; text: "×"; size: 26; border.width: 0; onTapped: { find.text = ""; find.focus = false } }
        }
        ListView {
            id: list
            anchors { fill: parent; topMargin: 66 } clip: true; spacing: 6
            model: Bridge.keyRows(tab.group, find.text)
            delegate: Rectangle {
                id: row
                required property var modelData
                width: ListView.view.width; height: 64; radius: 6; color: "#0f171f"
                RowLayout {
                    anchors { fill: parent; leftMargin: 14; rightMargin: 8 } spacing: 14
                    Column { Layout.fillWidth: true; Layout.preferredWidth: 3
                        Label { width: parent.width; text: row.modelData.label; size: 19; font.weight: Font.DemiBold }
                        Label { width: parent.width; visible: find.text !== ""; text: row.modelData.group; size: 15; color: "#6d7f91" } }
                    Label { Layout.fillWidth: true; Layout.preferredWidth: 2; text: row.modelData.keys || "—"; size: 19; color: row.modelData.keys ? "#ffb020" : "#3a4754" }
                    Label { Layout.fillWidth: true; Layout.preferredWidth: 2; text: row.modelData.stick || "—"; size: 18; color: row.modelData.stick ? "#4fd1e0" : "#3a4754" }
                    TouchButton { Layout.preferredWidth: 100; Layout.preferredHeight: 50; opacity: row.modelData.remote ? 1 : 0; enabled: row.modelData.remote; text: "SEND"; size: 17; action: row.modelData.remote ? row.modelData.name : ""; sub: danger ? "HOLD" : "" }
                    TouchButton { Layout.preferredWidth: 56; Layout.preferredHeight: 50; opacity: row.modelData.remote ? 1 : 0; enabled: row.modelData.remote; text: "★"; size: 22; tone: "#ffb020"; on: Bridge.settings.deck.indexOf(row.modelData.name) >= 0; onTapped: Bridge.toggleDeck(row.modelData.name) }
                }
            }
        }
        Label { y: 76; visible: list.count === 0; text: "Nothing found"; color: "#6d7f91" }
    }
    Panel {
        Layout.preferredWidth: 760; Layout.maximumWidth: 760; Layout.fillHeight: true; title: "MY BUTTONS"; note: Bridge.settings.deck.length + " / 15"; accent: "#ffb020"
        GridLayout {
            anchors.fill: parent; columns: 5; rowSpacing: 12; columnSpacing: 12
            Repeater { model: 15
                TouchButton { required property int index; readonly property string name: Bridge.settings.deck[index] || ""
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1
                    text: name ? Bridge.label(name) : ""; action: name; size: 18; enabled: name !== ""; dim: name === ""; sub: danger ? "HOLD" : "" } }
        }
    }
}
