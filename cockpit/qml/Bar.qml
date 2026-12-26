import QtQuick
// A level. With "segments" it is a row of cells, like a battery.
Item {
    id: bar
    property real value: 0
    property color fill: "#4fd1e0"
    property int segments: 0
    readonly property real part: Math.max(0, Math.min(1, value || 0))
    height: 10
    Rectangle { visible: !bar.segments; anchors.fill: parent; radius: 2; color: "#14202b"
        Rectangle { height: parent.height; radius: 2; color: bar.fill; width: parent.width * bar.part
            Behavior on width { NumberAnimation { duration: 150 } } } }
    Repeater { model: bar.segments
        Rectangle { required property int index; readonly property real step: (bar.width + 3) / bar.segments
            x: index * step; width: step - 3; height: bar.height; radius: 1
            color: index < Math.ceil(bar.part * bar.segments - 0.01) ? bar.fill : "#14202b" } }
}
