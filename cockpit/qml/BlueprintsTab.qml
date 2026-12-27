import QtQuick
import QtQuick.Layouts
RowLayout {
    id: tab
    spacing: 14
    readonly property var book: Bridge.book
    readonly property var r: book.recipe
    readonly property var contracts: r.contracts || []
    readonly property var materials: r.materials || []
    function find(text) { search.text = text; search.focus = false }
    Component.onCompleted: { book.open(); search.text = book.query }
    // The overlay may add a blueprint while this tab is open.
    Timer { interval: 5000; repeat: true; running: true; onTriggered: tab.book.open() }
    Panel {
        Layout.preferredWidth: 760; Layout.maximumWidth: 760; Layout.fillHeight: true; title: tab.book.mine ? "YOUR BLUEPRINTS" : "BLUEPRINTS"; icon: "board"
        TouchButton { objectName: "blueprintsOwned"; y: -43; anchors.right: parent.right; width: 210; height: 38; size: 17; text: tab.book.count; on: tab.book.mine
            onTapped: { search.focus = false; tab.book.showMine(!tab.book.mine); list.positionViewAtBeginning() } }
        Rectangle {
            width: parent.width; height: 54; radius: 8; color: "#121b25"; border { width: 1; color: search.activeFocus ? "#4fd1e0" : "#2a3a48" }
            TextInput {
                id: search
                objectName: "blueprintSearch"
                anchors { fill: parent; leftMargin: 16; rightMargin: 60 } verticalAlignment: TextInput.AlignVCenter; maximumLength: 80
                color: "#e8f0f8"; font { family: "Bahnschrift"; pixelSize: 20 } clip: true
                onTextChanged: tab.book.search(text)
                onActiveFocusChanged: Bridge.wantFocus(activeFocus)
                onAccepted: focus = false
                Label { anchors.verticalCenter: parent.verticalCenter; visible: !search.text; text: tab.book.mine ? "Search your blueprints…" : "Search blueprints, missions or materials…"; color: "#6d7f91" }
            }
            TouchButton { objectName: "blueprintClear"; visible: search.text !== ""; anchors { right: parent.right; margins: 5; top: parent.top; bottom: parent.bottom } width: 50; text: "×"; size: 26; border.width: 0; onTapped: tab.find("") }
        }
        ListView {
            id: list
            objectName: "blueprintList"
            anchors { fill: parent; topMargin: 66 } clip: true; spacing: 6; model: tab.book.rows
            delegate: Rectangle {
                id: row
                required property var modelData
                readonly property bool on: !modelData.pool && tab.r.name === modelData.name
                width: ListView.view.width; height: 84; radius: 6; color: on ? "#1b2c39" : press.pressed ? "#16222d" : modelData.pool ? "#10242b" : "#0f171f"
                border { width: modelData.pool ? 1 : 0; color: Qt.alpha("#4fd1e0", 0.35) }
                Label { x: 14; y: 8; width: parent.width - 110; text: row.modelData.name; size: 20; font.weight: Font.DemiBold; color: row.on ? "#4fd1e0" : "#e8f0f8" }
                Label { x: 14; y: 34; width: parent.width - 28; text: row.modelData.where; size: 16; color: "#8294a6" }
                Label { x: 14; y: 56; width: parent.width - 28; text: row.modelData.craft; size: 16; color: row.modelData.pool ? "#4fd1e0" : "#c99a4a" }
                Label { anchors { right: parent.right; rightMargin: 14 } y: 10; text: row.modelData.pool ? "CONTRACT" : row.modelData.owned ? "HAVE" : ""; size: 15; font.weight: Font.DemiBold; color: row.modelData.pool ? "#4fd1e0" : "#5ed68a" }
                MouseArea { id: press; anchors.fill: parent; onClicked: { search.focus = false; row.modelData.pool ? tab.find(row.modelData.name) : tab.book.show(row.modelData.name) } }
            }
        }
        Label { y: 80; visible: list.count === 0; width: parent.width; wrapMode: Text.WordWrap; color: "#6d7f91"
            text: tab.book.mine && !search.text ? "None recorded yet. The overlay records them while it runs." : "Nothing found" }
    }
    Panel {
        Layout.preferredWidth: 580; Layout.maximumWidth: 580; Layout.fillHeight: true; title: "CONTRACTS"; note: tab.contracts.length || ""; accent: "#5ed68a"
        ListView {
            id: jobs
            anchors.fill: parent; clip: true; spacing: 8; model: tab.contracts.length
            delegate: Rectangle {
                id: job
                required property int index
                readonly property var c: tab.contracts[index] || ({})
                width: ListView.view.width; height: words.height + 24; radius: 8; color: hit.pressed ? "#16222d" : "#0f171f"
                Column { id: words; x: 14; y: 12; width: parent.width - 28; spacing: 4
                    Label { width: parent.width; text: job.c.title || ""; size: 20; font.weight: Font.DemiBold; wrapMode: Text.WordWrap; maximumLineCount: 2 }
                    Repeater { model: [["FACTION", job.c.faction], ["NEEDS", job.c.required], ["GUILD", job.c.guild], ["WHERE", job.c.where], ["SET", job.c.progress]]
                        Item { required property var modelData; visible: !!modelData[1]; width: words.width; height: value.height
                            Label { y: 2; text: parent.modelData[0]; size: 14; color: "#6d7f91" }
                            Label { id: value; x: 84; width: parent.width - 84; text: parent.modelData[1] || ""; size: 17; color: "#c4d0dc"; wrapMode: Text.WordWrap; maximumLineCount: 2 } } } }
                MouseArea { id: hit; anchors.fill: parent; onClicked: { tab.book.showMine(false); tab.find(job.c.title) } }
            }
        }
        Label { visible: tab.contracts.length === 0; width: parent.width; wrapMode: Text.WordWrap; size: 20; color: "#6d7f91"; text: tab.r.name ? "No contract is known for this blueprint." : "Tap a blueprint to see the contracts that award it." }
    }
    Panel {
        Layout.fillWidth: true; Layout.fillHeight: true; accent: "#ffb020"; title: "CALCULATOR"; note: tab.r.owned ? "YOU HAVE THIS" : ""
        Label { visible: tab.materials.length === 0; width: parent.width; wrapMode: Text.WordWrap; size: 20; color: "#6d7f91"; text: tab.r.name ? "No recipe data for this blueprint." : "Tap a blueprint, then set the quality of each material." }
        RowLayout {
            anchors.fill: parent; spacing: 18; visible: tab.materials.length > 0
            ColumnLayout {
                id: steps
                Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10
                RowLayout { spacing: 8; Layout.preferredHeight: 48; Layout.maximumHeight: 48
                    Label { Layout.fillWidth: true; text: tab.r.name || ""; size: 26; font.weight: Font.Bold }
                    Repeater { model: tab.r.tiers > 1 ? tab.r.tiers : 0
                        TouchButton { required property int index; Layout.preferredWidth: 90; Layout.fillHeight: true; text: "TIER " + (index + 1); size: 16; on: tab.r.tier === index; onTapped: tab.book.setTier(index) } }
                    Label { text: "ALL"; size: 15; color: "#6d7f91" }
                    Repeater { model: [500, 750, 1000]
                        TouchButton { required property int modelData; objectName: "all-" + modelData; Layout.preferredWidth: 74; Layout.fillHeight: true; text: modelData; size: 17; onTapped: tab.book.setAll(modelData) } } }
                // A count, so the sliders survive while a finger moves one.
                Repeater { model: tab.materials.length
                    Rectangle {
                        id: part
                        required property int index
                        readonly property var m: tab.materials[index] || ({})
                        readonly property int rows: tab.materials.length
                        Layout.fillWidth: true; Layout.preferredHeight: Math.min(150, (steps.height - 48 - 10 * rows) / rows); radius: 8; color: "#0f171f"
                        Column { x: 16; width: 210; anchors.verticalCenter: parent.verticalCenter; spacing: 1
                            Label { width: parent.width; text: (part.m.slot || "").toUpperCase(); size: 14; color: "#6d7f91"; font.letterSpacing: 1.5 }
                            Label { width: parent.width; text: part.m.name || ""; size: 21; font.weight: Font.DemiBold }
                            Label { text: part.m.amount || ""; size: 18; color: "#ffb020" }
                            TouchButton { visible: part.m.options > 1; width: 90; height: 30; text: "SWAP"; size: 15; onTapped: tab.book.nextOption(part.index) } }
                        QualitySlider { id: dial; objectName: "quality-" + part.index; anchors { left: parent.left; right: parent.right; leftMargin: 234; rightMargin: 16; verticalCenter: parent.verticalCenter; verticalCenterOffset: -12 }
                            value: part.m.quality ?? 0; least: part.m.floor ?? 0; onMoved: function(value) { tab.book.setQuality(part.index, value) } }
                        Label { anchors { left: dial.left; right: dial.right; top: dial.bottom; topMargin: 5 } text: part.m.effect || "No effect on stats"; size: 17; color: part.m.effect ? "#5ed68a" : "#6d7f91" }
                    } }
                Item { Layout.fillHeight: true }
            }
            Rectangle {
                Layout.preferredWidth: 340; Layout.maximumWidth: 340; Layout.fillHeight: true; radius: 8; color: "#0f171f"
                Column { x: 18; y: 14; width: parent.width - 36; spacing: 8
                    Label { text: "CRAFT QUALITY"; size: 15; color: "#6d7f91"; font.letterSpacing: 1.5 }
                    Label { text: tab.r.quality ?? "—"; size: 58; font.weight: Font.Bold; color: "#ffb020" }
                    Label { text: "CHANGE FROM BASE"; size: 15; color: "#6d7f91"; font.letterSpacing: 1.5 }
                    Label { visible: !(tab.r.stats || []).length; text: "No stat changes"; size: 18; color: "#8294a6" }
                    Repeater { model: tab.r.stats || []
                        Item { required property var modelData; width: parent.width; height: 34
                            Label { width: parent.width - 110; text: parent.modelData.name; size: 19; anchors.verticalCenter: parent.verticalCenter }
                            Label { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: parent.modelData.value; size: 21; font.weight: Font.DemiBold; color: parent.modelData.zero ? "#8294a6" : "#5ed68a" } } } }
            }
        }
    }
}
