import QtQuick
// A button in the top bar: plain words, softly lit when chosen.
Rectangle {
    id: button
    property string text: ""
    property bool on: false
    property bool hold: false           // must be held, and turns red
    property int size: 19
    signal tapped()
    readonly property color tone: hold ? "#e86a6a" : "#4fd1e0"
    implicitWidth: word.implicitWidth + 44; implicitHeight: 52; radius: 4; clip: true
    color: area.pressed ? Qt.alpha(tone, 0.26) : on ? Qt.alpha(tone, 0.12) : "transparent"
    Rectangle { height: parent.height; radius: 4; color: Qt.alpha(button.tone, 0.5); width: parent.width * timer.progress }
    Rectangle { visible: button.on; height: 3; radius: 1; color: button.tone; anchors { bottom: parent.bottom; left: parent.left; right: parent.right; margins: 0 } }
    Label { id: word; anchors.centerIn: parent; text: button.text; size: button.size; color: button.on || area.pressed ? button.tone : "#a8b8c8"; font { family: "Segoe UI"; weight: Font.DemiBold; letterSpacing: 2 } }
    NumberAnimation { id: timer; property real progress: 0; target: timer; property: "progress"; from: 0; to: 1; duration: 800; onFinished: { progress = 0; button.tapped() } }
    MouseArea {
        id: area
        anchors.fill: parent
        onPressed: if (button.hold) timer.start()
        onReleased: { if (timer.running) Bridge.toast("Hold to close", false); timer.stop(); timer.progress = 0 }
        onCanceled: { timer.stop(); timer.progress = 0 }
        onClicked: if (!button.hold) button.tapped()
    }
}
