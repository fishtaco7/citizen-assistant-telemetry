import QtQuick
// One tap = one action. Dangerous ones must be held, so a brush does nothing.
Rectangle {
    id: button
    property string text: ""
    property string sub: ""
    property string action: ""          // game action sent on a tap
    property bool on: false
    property bool danger: action !== "" && Bridge.isDangerous(action)
    property bool dim: false
    property color tone: danger ? "#e86a6a" : "#4fd1e0"
    property int size: 20
    property bool holdable: false       // a longer press does something else
    signal tapped()
    signal held()
    function fire() { if (action !== "") Bridge.act(action); tapped() }

    radius: 4
    color: area.pressed ? Qt.alpha(tone, 0.34) : on ? Qt.alpha(tone, 0.20) : "#0c1722"
    border { width: on ? 2 : 1; color: Qt.alpha(tone, on ? 0.9 : 0.3) }
    opacity: dim ? 0.45 : 1
    clip: true

    Rectangle {
        height: parent.height; radius: 4; color: Qt.alpha(button.tone, 0.45)
        width: parent.width * hold.progress
    }
    Column {
        anchors.centerIn: parent; width: parent.width - 12; spacing: 2
        Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: button.text; size: button.size; font.weight: Font.DemiBold; color: button.on || button.danger ? button.tone : "#dbe6f0"; wrapMode: Text.WordWrap; maximumLineCount: 2 }
        Label { width: parent.width; horizontalAlignment: Text.AlignHCenter; visible: text; text: button.danger && button.sub === "" ? "HOLD" : button.sub; size: 15; color: "#8294a6" }
    }
    NumberAnimation {
        id: hold
        property real progress: 0
        property bool used: false
        target: hold; property: "progress"; from: 0; to: 1; duration: button.danger ? 800 : 550
        onFinished: area.finish()
    }
    MouseArea {
        id: area
        anchors.fill: parent
        // As in BarButton: the clock decides too, not only the drawn bar.
        property real since: 0
        property bool waiting: false
        function rest() { waiting = false; hold.stop(); hold.progress = 0 }
        function finish() { if (!waiting) return; rest(); if (button.danger) button.fire(); else { hold.used = true; button.held() } }
        onPressed: { hold.used = false; if (button.danger || button.holdable) { since = Date.now(); waiting = true; hold.start() } }
        onReleased: { if (waiting && containsMouse && Date.now() - since >= hold.duration) finish(); rest() }
        onCanceled: rest()
        onClicked: if (!button.danger && !hold.used) button.fire()
    }
}
