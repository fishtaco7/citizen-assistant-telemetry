import QtQuick
import "fmt.js" as F
// The warning on top of every tab. Touch the banner to silence it.
Item {
    id: banner
    readonly property var warning: Bridge.alert
    readonly property color tone: warning.key === "refinery" ? "#5ed68a" : warning.red ? "#e8404a" : "#ffb020"
    readonly property bool missile: warning.key === "missile" || warning.key === "lock"
    visible: !!warning.key
    property real beat: 1
    SequentialAnimation on beat { running: banner.visible; loops: Animation.Infinite
        NumberAnimation { to: 0.35; duration: banner.warning.red ? 190 : 420 } NumberAnimation { to: 1; duration: banner.warning.red ? 190 : 420 } }
    Repeater { model: 5         // a glow around the edge of the whole screen
        Rectangle { required property int index; anchors { fill: parent; margins: index * 7 } color: "transparent"; border { width: 7; color: Qt.alpha(banner.tone, banner.beat * (0.75 - index * 0.15)) } } }
    Rectangle {
        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: Bridge.tab === "foot" ? 470 : 90 }   // On Foot: below the gauges it is about
        width: 1180; height: 132; radius: 16; color: "#140709"
        border { width: 3; color: banner.tone }
        Repeater { model: 6     // arrows closing in from both sides
            Label { required property int index; readonly property int step: index % 3; anchors.verticalCenter: parent.verticalCenter
                visible: index < 3 || banner.warning.key !== "doors"
                x: index < 3 ? 34 + step * 42 : parent.width - width - 34 - step * 42
                text: index < 3 ? "›" : "‹"; size: 96; font.weight: Font.Bold; color: banner.tone; opacity: 0.35 + 0.65 * Math.abs(banner.beat - step * 0.25) } }
        Column { anchors.centerIn: parent; spacing: 0
            Label { anchors.horizontalCenter: parent.horizontalCenter; text: banner.warning.text || ""; size: 66; font { weight: Font.Bold; letterSpacing: 5 } color: Qt.tint("#ffffff", Qt.alpha(banner.tone, 0.55 * banner.beat)) }
            Label { anchors.horizontalCenter: parent.horizontalCenter; size: 20; color: "#dbe6f0"
                text: (banner.warning.test ? "TEST  ·  " : "") + (banner.missile ? (Bridge.weapons.countermeasures || []).map(pod => F.word(pod.type, "COUNTERMEASURE_TYPE_") + " " + (pod.amount ?? 0) + "  ·  ").join("") : "") + (banner.warning.detail ? banner.warning.detail + "  ·  " : "") + (banner.warning.key === "doors" ? "TOUCH TO IGNORE" : banner.warning.key === "refinery" ? "TOUCH TO CLOSE" : "TOUCH TO SILENCE") } }
        MouseArea { anchors.fill: parent; onClicked: Bridge.silenceAlert() }
        TouchButton { objectName: "closeDoors"; visible: banner.warning.key === "doors"; anchors { right: parent.right; rightMargin: 22; verticalCenter: parent.verticalCenter } width: 220; height: 92; text: "CLOSE DOORS"; size: 23; tone: banner.tone; on: true
            onTapped: { if (!banner.warning.test) Bridge.act("v_close_all_doors"); Bridge.silenceAlert() } }
    }
}
