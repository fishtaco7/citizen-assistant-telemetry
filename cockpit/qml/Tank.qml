import QtQuick
import "fmt.js" as F
// A supply as a standing tank that empties from the top.
Gauge {
    id: tank
    property string icon: ""
    property real part: 0
    readonly property color fill: F.level(part)
    Icon { id: sign; anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 16 } width: 30; height: 30; name: tank.icon; tone: tank.critical ? "#ff8a90" : "#4fd1e0" }
    Label { id: name; anchors { horizontalCenter: parent.horizontalCenter; top: sign.bottom; topMargin: 8 } text: tank.title; size: 17; font { weight: Font.Bold; letterSpacing: 1.4 } }
    Rectangle {
        id: glass
        anchors { top: name.bottom; topMargin: 14; bottom: words.top; bottomMargin: 12; horizontalCenter: parent.horizontalCenter }
        width: parent.width - 44; radius: 12; color: "#0d1924"; border { width: 1; color: "#24404d" }
        Rectangle {
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 4 }
            height: (parent.height - 8) * Math.max(0, Math.min(1, tank.part)); radius: 9; color: Qt.alpha(tank.fill, 0.38)
            Rectangle { width: parent.width; height: 3; radius: 1; color: tank.fill; visible: tank.part > 0 }
        }
        Repeater { model: 3
            Rectangle { required property int index; x: 1; y: glass.height * (index + 1) / 4; width: 12; height: 1; color: "#3a5765" } }
        Label { anchors.centerIn: parent; text: tank.value; size: 34; font.weight: Font.Bold; color: tank.tone; style: Text.Outline; styleColor: "#07101a" }
    }
    Label { id: words; anchors { bottom: parent.bottom; bottomMargin: 12; horizontalCenter: parent.horizontalCenter } width: parent.width - 12; horizontalAlignment: Text.AlignHCenter; text: tank.sub || " "; size: 16; color: tank.critical ? "#ff8a90" : "#ffb020" }
}
