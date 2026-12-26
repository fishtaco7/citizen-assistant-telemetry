import QtQuick
import QtQuick.Layouts
RowLayout {
    id: tab
    spacing: 14
    readonly property var notes: Bridge.notes
    readonly property string place: (Bridge.actor.state?.location?.hierarchy || []).map(p => p.display_name).join(" › ")
    Component.onDestruction: { notes.save(); Bridge.wantFocus(false) }
    Panel {
        Layout.fillWidth: true; Layout.fillHeight: true; title: "NOTES"; note: "SAVED AS YOU TYPE"
        Rectangle {
            anchors.fill: parent; radius: 6; color: "#0c141d"; border { width: 1; color: editor.activeFocus ? "#4fd1e0" : "#1e2b38" }
            Flickable {
                id: page
                anchors { fill: parent; margins: 16 } clip: true; contentHeight: editor.height; flickableDirection: Flickable.VerticalFlick
                function follow(box) { if (contentY > box.y) contentY = box.y; else if (contentY + height < box.y + box.height) contentY = box.y + box.height - height }
                TextEdit {
                    id: editor
                    objectName: "notesText"
                    width: page.width; height: Math.max(implicitHeight, page.height); wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText; selectionColor: "#2b6f7a"
                    color: "#e8f0f8"; font { family: "Bahnschrift"; pixelSize: 24 }
                    Component.onCompleted: text = tab.notes.text
                    onTextChanged: tab.notes.edit(text)
                    onCursorRectangleChanged: if (activeFocus) page.follow(cursorRectangle)
                    onActiveFocusChanged: { Bridge.wantFocus(activeFocus); if (!activeFocus) tab.notes.save() }
                    Keys.onEscapePressed: focus = false
                }
                Connections { target: tab.notes; function onChanged() { if (editor.text !== tab.notes.text) { editor.text = tab.notes.text; page.contentY = Math.max(0, page.contentHeight - page.height) } } }
            }
            Label { x: 16; y: 16; visible: !editor.text && !editor.activeFocus; text: "Tap here and type on your keyboard."; size: 24; color: "#6d7f91" }
        }
    }
    Panel {
        Layout.preferredWidth: 420; Layout.maximumWidth: 420; Layout.fillHeight: true; title: "QUICK NOTES"
        ColumnLayout {
            anchors.fill: parent; spacing: 12
            TouchButton { objectName: "noteDone"; Layout.fillWidth: true; Layout.preferredHeight: 76; text: "DONE TYPING"; sub: "GIVES THE KEYBOARD BACK TO THE GAME"; on: editor.activeFocus; dim: !editor.activeFocus; onTapped: editor.focus = false }
            TouchButton { objectName: "notePlace"; Layout.fillWidth: true; Layout.preferredHeight: 76; text: "ADD WHERE I AM"; sub: tab.place || "LOCATION UNKNOWN"; dim: !tab.place; onTapped: if (tab.place) tab.notes.add(tab.place + "  " + Qt.formatTime(new Date(), "HH:mm")) }
            TouchButton { objectName: "noteTime"; Layout.fillWidth: true; Layout.preferredHeight: 76; text: "ADD THE TIME"; onTapped: tab.notes.add(Qt.formatDateTime(new Date(), "d MMM, HH:mm") + "  ") }
            TouchButton { objectName: "noteOverlay"; visible: tab.notes.hasOverlay; Layout.fillWidth: true; Layout.preferredHeight: 76; text: "COPY FROM OVERLAY"; sub: "ADDS THE OVERLAY'S NOTES AT THE END"; onTapped: tab.notes.copyOverlay() }
            Item { Layout.fillHeight: true }
            Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; size: 16; color: "#8294a6"; text: "These notes stay on this PC, apart from the overlay's. While you type, your keyboard doesn't reach the game." }
        }
    }
}
