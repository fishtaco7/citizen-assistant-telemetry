import QtQuick
import QtQuick.Layouts
import "fmt.js" as F
// Every ore on the left, everything about the chosen one beside it.
RowLayout {
    id: tab
    spacing: 14
    readonly property var ore: Bridge.finder
    readonly property bool known: !!ore.name
    Panel {
        id: finder
        property string show: "ALL"
        readonly property string wanted: search.text.trim().toLowerCase()
        readonly property var rows: Bridge.finderRows.filter(o => (finder.show === "ALL" || (finder.show === "NYX I" ? o.nyx !== "" : o.kind.toUpperCase() === finder.show))
            && (!finder.wanted || o.name.toLowerCase().indexOf(finder.wanted) >= 0 || (o.top + " " + o.nyx).toLowerCase().indexOf(finder.wanted) >= 0))
        Layout.preferredWidth: 800; Layout.maximumWidth: 800; Layout.fillHeight: true; title: "ORE FINDER"
        Row { anchors.right: parent.right; y: -42; spacing: 6
            Repeater { model: ["ALL", "SHIP", "ROC", "FPS", "NYX I"]
                TouchButton { required property string modelData; objectName: "find-" + modelData; width: 92; height: 38; text: modelData; size: 15; on: finder.show === modelData; onTapped: { finder.show = modelData; list.positionViewAtBeginning() } } } }
        Rectangle {
            width: parent.width; height: 46; radius: 8; color: "#121b25"; border { width: 1; color: search.activeFocus ? "#4fd1e0" : "#2a3a48" }
            TextInput {
                id: search
                objectName: "finderSearch"
                anchors { fill: parent; leftMargin: 16; rightMargin: 56 } verticalAlignment: TextInput.AlignVCenter; maximumLength: 40; clip: true
                color: "#e8f0f8"; font { family: "Bahnschrift"; pixelSize: 19 }
                onActiveFocusChanged: Bridge.wantFocus(activeFocus)
                onAccepted: focus = false
                Label { anchors.verticalCenter: parent.verticalCenter; visible: !search.text; text: "Search an ore or a place…"; size: 19; color: "#6d7f91" }
            }
            TouchButton { objectName: "finderClear"; visible: search.text !== ""; anchors { right: parent.right; margins: 4; top: parent.top; bottom: parent.bottom } width: 48; text: "×"; size: 24; border.width: 0; onTapped: { search.text = ""; search.focus = false } }
        }
        Label { x: 16; y: 54; text: finder.show === "NYX I" ? "ORE  ·  LIKELY BIOME AND REGIONS" : "ORE  ·  BEST PLACE"; size: 14; color: "#6d7f91" }
        Label { anchors { right: parent.right; rightMargin: 14 } y: 54; text: "aUEC / SCU  ·  SCAN NUMBER"; size: 14; color: "#6d7f91" }
        ListView {
            id: list
            objectName: "finderList"
            anchors { fill: parent; topMargin: 78; bottomMargin: 50 } clip: true; spacing: 5; model: finder.rows
            delegate: Rectangle {
                id: line
                required property var modelData
                readonly property bool on: tab.ore.slug === modelData.slug
                objectName: "ore-" + modelData.slug
                width: ListView.view.width; height: 60; radius: 6; color: on ? "#1b2c39" : press.pressed ? "#16222d" : "#0f171f"
                Rectangle { width: 4; height: parent.height - 20; y: 10; radius: 2; color: line.modelData.color; opacity: line.on ? 1 : 0.5 }
                Label { x: 16; y: 8; width: parent.width - 190; text: line.modelData.name.toUpperCase(); size: 20; font.weight: Font.DemiBold }
                Label { x: 16; y: 34; width: parent.width - 150; text: finder.show === "NYX I" ? line.modelData.nyx : line.modelData.top; size: 16; color: "#8294a6" }
                Label { anchors { right: parent.right; rightMargin: 14 } y: 8; text: line.modelData.price; size: 20; font.weight: Font.DemiBold }
                Label { anchors { right: parent.right; rightMargin: 14 } y: 34; text: finder.show === "NYX I" ? line.modelData.nyxScan : line.modelData.scan; size: 16; color: "#8294a6" }
                MouseArea { id: press; anchors.fill: parent; onClicked: { search.focus = false; Bridge.showOre(line.modelData.name) } }
            }
        }
        Label { y: 92; visible: list.count === 0; width: parent.width; wrapMode: Text.WordWrap; size: 19; color: "#8294a6"
            text: Bridge.finderRows.length ? "Nothing found" : tab.ore.state === "SYNCING" ? "Loading the ore list…" : Bridge.isDemo ? "The demo does not download the ore list." : "The ore list could not be loaded. Tap REFRESH to try again." }
        RowLayout {
            anchors { bottom: parent.bottom; left: parent.left; right: parent.right } height: 40; spacing: 12
            Rectangle { Layout.preferredWidth: 10; Layout.preferredHeight: 10; radius: 5; color: tab.ore.state === "LIVE" ? "#5ed68a" : "#ffb020" }
            Label { objectName: "finderState"; Layout.fillWidth: true; text: tab.ore.state + "  ·  " + tab.ore.source; size: 16; color: "#8294a6" }
            TouchButton { objectName: "finderRefresh"; visible: !Bridge.isDemo; Layout.preferredWidth: 130; Layout.fillHeight: true; text: "REFRESH"; size: 15; dim: tab.ore.state === "SYNCING"; onTapped: Bridge.refreshOres() }
        }
    }
    Panel {
        Layout.fillWidth: true; Layout.fillHeight: true; title: "TOP LOCATIONS"; accent: tab.ore.color || "#4fd1e0"
        note: tab.known && tab.ore.loaded ? tab.ore.spots.length + (tab.ore.spots.length === 1 ? " HOTSPOT" : " HOTSPOTS") : ""
        Label { id: name; objectName: "finderName"; visible: tab.known; width: parent.width; text: (tab.ore.name || "").toUpperCase(); size: 44; font.weight: Font.Bold; color: tab.ore.color || "#e8f0f8" }
        Label { id: facts; visible: tab.known; anchors { top: name.bottom; topMargin: 2 } width: parent.width; text: tab.ore.facts || ""; size: 19; color: "#c4d0dc" }
        GridView {
            id: spots
            objectName: "finderSpots"
            anchors { fill: parent; topMargin: 92 } clip: true; cellWidth: width / 2; cellHeight: 82; model: tab.ore.spots || []
            delegate: Item {
                id: spot
                required property var modelData
                width: spots.cellWidth; height: spots.cellHeight
                Rectangle {
                    anchors { fill: parent; rightMargin: 6; bottomMargin: 6 } radius: 6; color: "#0f171f"
                    Label { x: 12; y: 8; text: spot.modelData.rank; size: 17; font.weight: Font.Bold; color: tab.ore.color || "#4fd1e0" }
                    Label { x: 44; y: 7; width: parent.width - 134; text: spot.modelData.name; size: 19; font.weight: Font.DemiBold }
                    Label { anchors { right: parent.right; rightMargin: 12 } y: 7; text: spot.modelData.share + "%"; size: 19; font.weight: Font.DemiBold; color: "#5ed68a" }
                    Label { x: 44; y: 31; width: parent.width - 56; text: spot.modelData.sub; size: 15; color: "#8294a6" }
                    Label { x: 44; y: 51; width: parent.width - 56; text: spot.modelData.gear; size: 15; color: "#d6a84a" }
                }
            }
        }
        Label { y: tab.known ? 100 : 0; visible: spots.count === 0; width: parent.width; wrapMode: Text.WordWrap; size: 20; color: "#8294a6"
            text: tab.ore.state === "SYNCING" ? "Loading locations…" : !tab.known ? "Tap an ore." : Bridge.isDemo ? "The demo does not download locations." : "This ore could not be loaded. Tap REFRESH to try again." }
    }
    ColumnLayout {
        Layout.preferredWidth: 640; Layout.maximumWidth: 640; Layout.fillHeight: true; spacing: 14
        Panel {
            objectName: "finderNyx"
            readonly property var places: tab.ore.nyx || []
            visible: places.length > 0; Layout.fillWidth: true; Layout.preferredHeight: Math.min(230, 58 + places.length * 56); title: "ON NYX I"; accent: "#5ed68a"; note: "REGIONS ARE A BEST GUESS"
            ListView {
                anchors.fill: parent; clip: true; spacing: 6; model: parent.parent.places
                delegate: Rectangle {
                    required property var modelData
                    width: ListView.view.width; height: 50; radius: 6; color: "#0f171f"
                    Label { x: 12; y: 4; width: parent.width - 100; text: modelData.title; size: 18; font.weight: Font.DemiBold }
                    Label { x: 12; y: 27; width: parent.width - 24; text: modelData.sub.replace("Nyx I · ", ""); size: 15; color: "#8294a6" }
                    Label { anchors { right: parent.right; rightMargin: 12 } y: 4; text: modelData.right; size: 18; color: "#5ed68a" }
                }
            }
        }
        Panel {
            Layout.fillWidth: true; Layout.fillHeight: true; title: "REFINERY BONUS"
            GridView {
                id: refineries
                anchors.fill: parent; clip: true; cellWidth: width / 2; cellHeight: 28; model: tab.ore.refineries || []
                delegate: Item {
                    required property var modelData
                    width: refineries.cellWidth; height: 28
                    Label { anchors.verticalCenter: parent.verticalCenter; width: parent.width - 74; text: modelData.name; size: 16; color: "#c4d0dc" }
                    Label { anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter } text: (modelData.bonus > 0 ? "+" : "") + modelData.bonus + "%"; size: 17; font.weight: Font.DemiBold; color: modelData.bonus > 0 ? "#5ed68a" : modelData.bonus < 0 ? "#e86a6a" : "#8294a6" }
                }
            }
            Label { visible: refineries.count === 0; text: "—"; size: 19; color: "#6d7f91" }
        }
        Panel {
            visible: (tab.ore.gear || []).length > 0; Layout.fillWidth: true; Layout.preferredHeight: 196; title: "WHAT TO BRING"; accent: "#ffb020"
            Flickable {
                anchors.fill: parent; clip: true; contentHeight: bring.height
                Column {
                    id: bring
                    width: parent.width; spacing: 7
                    Repeater { model: tab.ore.gear || []
                        Item { required property var modelData; width: parent.width; height: 21
                            Label { text: modelData.title; size: 14; color: "#6d7f91"; font.letterSpacing: 1; anchors.verticalCenter: parent.verticalCenter }
                            Label { x: 84; width: parent.width - 84; text: modelData.text; size: 17; anchors.verticalCenter: parent.verticalCenter } } }
                    Repeater { model: tab.ore.warnings || []
                        Label { required property string modelData; width: parent.width; text: modelData; size: 16; color: "#d6a84a"; wrapMode: Text.WordWrap } }
                }
            }
        }
    }
}
