import QtQuick
import QtQuick.Layouts
// Where you have been: the last server, every visit, and the ones you get most.
RowLayout {
    id: tab
    spacing: 14
    readonly property var book: Bridge.servers
    readonly property var last: book.rows[0] || null
    readonly property string empty: !Bridge.settings.game_log ? "Turn on \"Read the game's log\" in Settings, under Screen reading." : book.reading ? "Reading the game's old logs ..." : "No servers yet. They are listed once you join one."
    component Head: Label { size: 14; color: "#6d7f91"; font.letterSpacing: 1 }
    Panel {
        Layout.preferredWidth: 520; Layout.maximumWidth: 520; Layout.fillHeight: true; title: tab.last && tab.last.here ? "SERVER NOW" : "LAST SERVER"; icon: "target"; accent: tab.last && tab.last.here ? "#5ed68a" : "#4fd1e0"
        Label { visible: !tab.last; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 6; size: 20; color: "#8294a6"; text: tab.empty }
        Column {
            visible: !!tab.last; anchors.verticalCenter: parent.verticalCenter; width: parent.width; spacing: 10
            Label { objectName: "lastServer"; width: parent.width; horizontalAlignment: Text.AlignHCenter; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 24; text: tab.last ? tab.last.name || tab.last.number : ""; size: tab.last && tab.last.name ? 60 : 150; font.weight: Font.Bold; color: tab.last && tab.last.here ? "#5ed68a" : "#4fd1e0" }
            Label { objectName: "lastName"; anchors.horizontalCenter: parent.horizontalCenter; text: tab.last ? tab.last.shard : ""; size: 28; font.weight: Font.DemiBold }
            Label { anchors.horizontalCenter: parent.horizontalCenter; text: tab.last ? tab.last.region : ""; size: 26; color: "#c4d0dc" }
            Label { anchors.horizontalCenter: parent.horizontalCenter; text: tab.last ? "Joined " + tab.last.day.replace(/^(Today|Yesterday)$/, m => m.toLowerCase()) + " at " + tab.last.clock : ""; size: 24; color: "#c4d0dc" }
            Label { anchors.horizontalCenter: parent.horizontalCenter; text: tab.last ? tab.last.here ? tab.last.stay : tab.last.stay ? "Stayed " + tab.last.stay.toLowerCase() : "" : ""; size: 24; color: "#8294a6" }
        }
    }
    Panel {
        Layout.fillWidth: true; Layout.fillHeight: true; title: "PAST SERVERS"; icon: "list"; note: tab.book.rows.length ? tab.book.rows.length + " visits" : ""
        Head { x: 18; text: "SERVER" } Head { x: 380; text: "REGION" } Head { x: 580; text: "JOINED" } Head { x: 880; text: "STAYED" } Head { anchors { right: parent.right; rightMargin: 18 } text: "TIMES THERE" }
        ListView {
            objectName: "pastServers"
            anchors { fill: parent; topMargin: 26 } clip: true; spacing: 6; model: tab.book.rows
            delegate: Rectangle {
                id: row
                required property var modelData
                width: ListView.view.width; height: 58; radius: 6; color: modelData.here ? Qt.alpha("#5ed68a", 0.14) : "#0f171f"; opacity: modelData.old ? 0.5 : 1
                Column { x: 18; anchors.verticalCenter: parent.verticalCenter
                    Label { width: 350; text: row.modelData.name || row.modelData.shard; size: 25; font.weight: Font.Bold; color: row.modelData.here ? "#5ed68a" : row.modelData.old ? "#8294a6" : "#4fd1e0" }
                    Label { visible: !!row.modelData.name; text: row.modelData.shard; size: 15; color: "#8294a6" } }
                Label { x: 380; anchors.verticalCenter: parent.verticalCenter; width: 190; text: row.modelData.region; size: 21 }
                Label { x: 580; anchors.verticalCenter: parent.verticalCenter; width: 280; text: row.modelData.day + "  ·  " + row.modelData.clock; size: 21; font.weight: Font.DemiBold }
                Label { x: 880; anchors.verticalCenter: parent.verticalCenter; width: 230; text: row.modelData.stay; size: 20; color: row.modelData.here ? "#5ed68a" : "#c4d0dc" }
                Label { anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } text: row.modelData.old ? "OLDER PATCH" : row.modelData.visits + "×"; size: row.modelData.old ? 15 : 21; color: "#8294a6" }
            }
        }
        Label { visible: !tab.last; y: 34; text: tab.empty; size: 20; color: "#8294a6" }
    }
    Panel {
        Layout.preferredWidth: 620; Layout.maximumWidth: 620; Layout.fillHeight: true; title: "MOST VISITED THIS PATCH"; icon: "board"; accent: "#ffb020"
        ListView {
            anchors.fill: parent; clip: true; spacing: 6; model: tab.book.often
            delegate: Rectangle {
                id: often
                required property var modelData
                width: ListView.view.width; height: 66; radius: 6; color: "#0f171f"
                Column { x: 18; anchors.verticalCenter: parent.verticalCenter; spacing: 2
                    Label { text: often.modelData.name || often.modelData.shard; size: 23; font.weight: Font.Bold; color: "#ffb020" }
                    Label { text: (often.modelData.name ? often.modelData.number + "  ·  " : "") + often.modelData.region + "  ·  last " + often.modelData.day.replace(/^(Today|Yesterday)$/, m => m.toLowerCase()) + ", " + often.modelData.clock; size: 17; color: "#8294a6" } }
                Column { anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } spacing: 2
                    Label { anchors.right: parent.right; text: often.modelData.visits + (often.modelData.visits === 1 ? " visit" : " visits"); size: 20; font.weight: Font.DemiBold }
                    Label { anchors.right: parent.right; text: often.modelData.total; size: 17; color: "#8294a6" } }
            }
        }
    }
}
