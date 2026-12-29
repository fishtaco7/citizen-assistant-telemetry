import QtQuick
// Drag for tens, or tap and hold the ends for single steps.
Item {
    id: slider
    property int value: 0
    property int least: 0
    property int most: 1000
    property int by: 10                 // what a drag snaps to
    property string shown: value
    signal moved(int value)
    height: 50
    component Step: Rectangle {
        id: step
        property string text: ""
        property int by: 1
        width: 56; height: 50; radius: 8; color: area.pressed ? Qt.alpha("#4fd1e0", 0.3) : "#121b25"; border { width: 1; color: Qt.alpha("#4fd1e0", 0.3) }
        Label { anchors.centerIn: parent; text: step.text; size: 28; font.weight: Font.DemiBold }
        MouseArea { id: area; anchors.fill: parent; onPressed: slider.moved(slider.value + step.by) }
        Timer { interval: 400; running: area.pressed; onTriggered: again.start() }
        Timer { id: again; interval: 45; repeat: true; onTriggered: area.pressed ? slider.moved(slider.value + step.by * 5) : stop() }
    }
    Step { id: less; objectName: slider.objectName + "-less"; text: "−"; by: -1 }
    Step { id: more; objectName: slider.objectName + "-more"; text: "+"; anchors { right: number.left; rightMargin: 8 } }
    Label { id: number; anchors { right: parent.right; verticalCenter: parent.verticalCenter } width: 74; horizontalAlignment: Text.AlignRight; text: slider.shown; size: 28; font.weight: Font.Bold }
    Item {
        id: track
        anchors { left: less.right; right: more.left; leftMargin: 24; rightMargin: 24; top: parent.top; bottom: parent.bottom }
        readonly property real part: (slider.value - slider.least) / Math.max(1, slider.most - slider.least)
        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 8; radius: 4; color: "#1e2b38"
            Rectangle { width: parent.width * track.part; height: 8; radius: 4; color: "#4fd1e0" } }
        Rectangle { x: parent.width * track.part - 16; anchors.verticalCenter: parent.verticalCenter; width: 32; height: 32; radius: 16; color: drag.pressed ? "#4fd1e0" : "#e8f4ff" }
        MouseArea {
            id: drag
            objectName: slider.objectName + "-drag"
            anchors { fill: parent; leftMargin: -20; rightMargin: -20 } preventStealing: true
            function go(x) { var raw = slider.least + (x - 20) / track.width * (slider.most - slider.least); slider.moved(Math.max(slider.least, Math.min(slider.most, Math.round(raw / slider.by) * slider.by))) }
            onPressed: function(touch) { go(touch.x) }
            onPositionChanged: function(touch) { go(touch.x) }
        }
    }
}
