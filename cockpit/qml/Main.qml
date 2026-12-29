import QtQuick
import QtQuick.Layouts
import "fmt.js" as F
Rectangle {
    id: root
    color: "#03070c"
    // Drawn for 2560 x 720 and scaled to any other screen.
    readonly property real zoom: Math.max(0.1, Math.min(width / 2560, height / 720))
    property bool setupOpen: !Bridge.settings.paired
    Item {
        width: root.width / root.zoom; height: root.height / root.zoom
        scale: root.zoom; transformOrigin: Item.TopLeft
        TopBar {
            id: header
            z: 2
            anchors { top: parent.top; topMargin: 6; left: parent.left; right: parent.right; leftMargin: 14; rightMargin: 14 } height: 66
            setupOpen: root.setupOpen; onSetupTapped: root.setupOpen = !root.setupOpen
        }
        Item {
            id: page
            anchors { top: header.bottom; bottom: foot.top; left: parent.left; right: parent.right; margins: 14; topMargin: 4; bottomMargin: 6 }
            Loader { anchors.fill: parent; source: ({ flight: "FlightTab.qml", foot: "FootTab.qml", mfd: "MfdTab.qml", mining: "MiningTab.qml", finder: "FinderTab.qml", blueprints: "BlueprintsTab.qml", keys: "KeysTab.qml", hauling: "HaulingTab.qml", notes: "NotesTab.qml", servers: "ServersTab.qml" })[Bridge.tab] }
        }
        RowLayout {
            id: foot
            anchors { bottom: parent.bottom; left: parent.left; right: parent.right; leftMargin: 18; rightMargin: 18 } height: 40; spacing: 10
            // How things are, in a few words.
            Row {
                id: health
                Layout.preferredWidth: 300; spacing: 12
                readonly property var hurt: Bridge.personal.injuries
                readonly property string urgent: F.critical(Bridge.actor).join(", ")     // text: only a real change redraws
                readonly property bool aboard: !!Bridge.vehicle.annunciators
                readonly property var bad: aboard ? Object.keys(Bridge.vehicle.annunciators).filter(k => /MAJOR|MINOR/.test(Bridge.vehicle.annunciators[k])) : []
                readonly property bool major: bad.some(k => Bridge.vehicle.annunciators[k].indexOf("MAJOR") >= 0)
                readonly property string words: Bridge.alert.text || (Bridge.status !== "live" ? "NO GAME DATA" : urgent.length ? "CRITICAL: " + urgent : aboard ? (bad.length ? "SHIP NEEDS A LOOK" : "SHIP ALL GOOD") : hurt.length ? "HURT: " + hurt.map(h => h.part.toUpperCase()).join(", ") : "SUIT ALL GOOD")
                readonly property color tone: Bridge.alert.text ? (Bridge.alert.key === "refinery" ? "#5ed68a" : Bridge.alert.red ? "#e8404a" : "#ffb020") : Bridge.status !== "live" ? "#6d7f91" : urgent.length || major ? "#e8404a" : bad.length || (!aboard && hurt.length) ? "#ffb020" : "#3fcfae"
                Rectangle { width: 11; height: 11; radius: 6; color: health.tone; anchors.verticalCenter: parent.verticalCenter }
                Label { objectName: "statusLine"; width: 270; text: health.words; size: 17; color: health.tone; font { weight: Font.Bold; letterSpacing: 1.4 } }
            }
            // One light for each system; those that need you are named.
            Row {
                visible: health.aboard; spacing: 5
                Repeater { model: Object.keys(F.SYSTEMS)
                    Rectangle { required property string modelData; width: 16; height: 6; radius: 3; anchors.verticalCenter: parent.verticalCenter; color: F.lamp(Bridge.vehicle.annunciators?.[modelData]) } }
            }
            Repeater { model: health.bad
                Label { required property string modelData; objectName: "needs-" + modelData; text: F.SYSTEMS[modelData] || modelData.toUpperCase(); size: 16; color: F.lamp(Bridge.vehicle.annunciators?.[modelData]); font.weight: Font.DemiBold; Layout.leftMargin: 8 } }
            Item { Layout.fillWidth: true }
            Repeater { model: [["", F.word(Bridge.actor.state?.operator_mode, "ACTOR_OPERATOR_MODE_")], ["FRAME RATE", F.num(Bridge.fps || Bridge.game.debug?.fps)], ["PING", F.num(Bridge.game.debug?.network?.ping_ms)], ["SERVER RATE", F.num(Bridge.game.debug?.server?.fps)]]
                Label { required property var modelData; visible: modelData[1] !== "" && modelData[1] !== "—"; text: modelData.join(" ").trim(); size: 17; color: "#8294a6"; Layout.leftMargin: 14 } }
            Label { id: time; size: 20; Layout.leftMargin: 20; Timer { interval: 1000; repeat: true; running: true; triggeredOnStart: true; onTriggered: time.text = Qt.formatTime(new Date(), Bridge.settings.clock_24h ? "HH:mm" : "h:mm AP") } }
        }
        Setup { objectName: "settings"; anchors { fill: parent; topMargin: 72 } visible: root.setupOpen; onClosed: root.setupOpen = false }
        AlertBanner { anchors.fill: parent }
        Rectangle {
            id: toast
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 56 }
            width: message.implicitWidth + 60; height: 56; radius: 28; color: "#1b2733"; opacity: 0; visible: opacity > 0
            property bool good: true
            border { width: 2; color: good ? "#5ed68a" : "#ffb020" }
            Label { id: message; anchors.centerIn: parent; size: 21 }
            Behavior on opacity { NumberAnimation { duration: 120 } }
            Timer { id: fade; interval: 2200; onTriggered: toast.opacity = 0 }
            Connections { target: Bridge; function onToast(text, good) { message.text = text; toast.good = good; toast.opacity = 1; fade.restart() } }
        }
    }
}
