import QtQuick
import QtQuick.Layouts
RowLayout {
    id: tab
    spacing: 14
    readonly property var book: Bridge.hauling
    readonly property var c: book.choices
    readonly property var d: book.detail
    function tone(name) { return name === "good" ? "#5ed68a" : name === "warn" ? "#ffb020" : "#e8f0f8" }
    Component.onCompleted: { book.open(); search.text = book.query }
    Component.onDestruction: Bridge.wantFocus(false)
    Timer { interval: 60000; repeat: true; running: true; onTriggered: tab.book.open() }
    component Heading: Label { size: 14; color: "#6d7f91"; font.letterSpacing: 1.5 }
    component Field: Rectangle {
        id: field
        property alias text: input.text
        property alias input: input
        property string hint: ""
        signal entered(string text)
        radius: 6; color: "#121b25"; border { width: 1; color: input.activeFocus ? "#4fd1e0" : "#2a3a48" }
        TextInput { id: input; anchors { fill: parent; leftMargin: 14; rightMargin: 14 } verticalAlignment: TextInput.AlignVCenter; clip: true; maximumLength: 60; selectByMouse: false
            color: "#e8f0f8"; font { family: "Bahnschrift"; pixelSize: 20 }
            onActiveFocusChanged: { Bridge.wantFocus(activeFocus); if (!activeFocus) field.entered(text) }
            onAccepted: focus = false }
        Label { x: 14; anchors.verticalCenter: parent.verticalCenter; visible: !input.text; text: field.hint; color: "#6d7f91"; size: 18 }
    }
    Panel {
        Layout.preferredWidth: 380; Layout.maximumWidth: 380; Layout.fillHeight: true; title: "YOUR RUN"
        ColumnLayout {
            anchors.fill: parent; spacing: 8
            Heading { text: "CARGO HOLD, SCU" }
            RowLayout { spacing: 8
                TouchButton { objectName: "holdLess"; Layout.preferredWidth: 60; Layout.preferredHeight: 50; text: "−"; size: 26; onTapped: tab.book.setHold(tab.c.hold - 8) }
                Field { id: hold; objectName: "holdField"; Layout.fillWidth: true; Layout.preferredHeight: 50; text: tab.c.hold; input.inputMethodHints: Qt.ImhDigitsOnly; input.validator: IntValidator { bottom: 0; top: 5000 }
                    input.horizontalAlignment: TextInput.AlignHCenter; onEntered: function(text) { if (parseInt(text)) tab.book.setHold(parseInt(text)); hold.text = Qt.binding(() => tab.c.hold) } }
                TouchButton { objectName: "holdMore"; Layout.preferredWidth: 60; Layout.preferredHeight: 50; text: "+"; size: 26; onTapped: tab.book.setHold(tab.c.hold + 8) } }
            GridLayout { columns: 4; rowSpacing: 6; columnSpacing: 6
                Repeater { model: [16, 32, 64, 96, 128, 256, 512, 1000]; Chip { required property int modelData; objectName: "hold-" + modelData; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: 42; text: modelData; on: tab.c.hold === modelData; onTapped: tab.book.setHold(modelData) } } }
            Heading { text: "MONEY TO SPEND, aUEC"; Layout.topMargin: 4 }
            GridLayout { columns: 3; rowSpacing: 6; columnSpacing: 6
                Repeater { model: [["ANY", 0], ["100K", 1e5], ["250K", 25e4], ["500K", 5e5], ["1M", 1e6], ["5M", 5e6]]; Chip { required property var modelData; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: 42; text: modelData[0]; on: tab.c.money === modelData[1]; onTapped: tab.book.setMoney(modelData[1]) } } }
            Heading { text: "ONLY SHOW"; Layout.topMargin: 4 }
            GridLayout { columns: 2; rowSpacing: 6; columnSpacing: 6
                Repeater { model: [["AUTO-LOAD", "auto"], ["CITY / STATION", "major"], ["ENOUGH STOCK", "stock"], ["LOW GRAVITY", "light"]]; Chip { required property var modelData; objectName: "only-" + modelData[1]; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: 42; text: modelData[0]; on: tab.c.only.indexOf(modelData[1]) >= 0; onTapped: tab.book.toggleOnly(modelData[1]) } } }
            Item { Layout.fillHeight: true }
            RowLayout { spacing: 10
                Label { Layout.fillWidth: true; text: tab.book.status; size: 15; color: tab.book.busy ? "#ffb020" : "#8294a6"; wrapMode: Text.WordWrap; maximumLineCount: 2 }
                TouchButton { objectName: "renew"; Layout.preferredWidth: 120; Layout.preferredHeight: 48; text: "REFRESH"; size: 16; dim: tab.book.busy; onTapped: tab.book.renew() } }
        }
    }
    Panel {
        Layout.fillWidth: true; Layout.fillHeight: true; title: "ROUTES"; note: tab.book.count
        RowLayout {
            id: sorts
            width: parent.width; height: 46; spacing: 6
            Field { id: search; objectName: "haulSearch"; Layout.fillWidth: true; Layout.fillHeight: true; hint: "Cargo or place…"; onTextChanged: tab.book.search(text)
                TouchButton { objectName: "haulClear"; visible: search.text !== ""; anchors { right: parent.right; margins: 4; top: parent.top; bottom: parent.bottom } width: 46; text: "×"; size: 24; border.width: 0; onTapped: { search.text = ""; search.input.focus = false } } }
            Repeater { model: [["PROFIT", "profit"], ["PER MIN", "minute"], ["PER SCU", "scu"], ["ROI", "roi"], ["NEAREST", "near"], ["FASTEST", "fast"], ["CHEAPEST", "cheap"]]
                Chip { required property var modelData; objectName: "sort-" + modelData[1]; Layout.fillHeight: true; text: modelData[0]; on: tab.c.sort === modelData[1]; onTapped: { tab.book.setSort(modelData[1]); list.positionViewAtBeginning() } } }
        }
        ListView {
            id: list
            objectName: "haulRoutes"
            anchors { fill: parent; topMargin: 56 } clip: true; spacing: 6; model: tab.book.routes
            delegate: Rectangle {
                id: row
                required property var modelData
                readonly property bool on: tab.d.kind === "run" && tab.d.id === modelData.id
                width: ListView.view.width; height: 78; radius: 6; color: on ? "#1b2c39" : press.pressed ? "#16222d" : "#0f171f"
                Label { x: 14; y: 9; width: parent.width - 330; text: row.modelData.ware; size: 21; font.weight: Font.DemiBold; color: row.on ? "#4fd1e0" : "#e8f0f8" }
                Label { x: 14; y: 43; width: parent.width - 330; text: row.modelData.from + "  →  " + row.modelData.to; size: 17; color: "#a8b8c8" }
                Label { anchors { right: parent.right; rightMargin: 14 } y: 6; text: row.modelData.profit; size: 25; font.weight: Font.Bold; color: "#5ed68a" }
                Label { anchors { right: parent.right; rightMargin: 14 } y: 45; text: row.modelData.facts; size: 16; color: row.modelData.short ? "#ffb020" : "#8294a6" }
                MouseArea { id: press; anchors.fill: parent; onClicked: { search.input.focus = false; tab.book.show("run", row.modelData.id) } }
            }
        }
        Label { y: 76; visible: list.count === 0; width: parent.width; wrapMode: Text.WordWrap; color: "#8294a6"; text: tab.book.busy ? "Getting the newest prices…" : tab.c.only.length || search.text ? "No route fits these choices." : "No prices yet. Tap REFRESH." }
    }
    Panel {
        Layout.preferredWidth: 540; Layout.maximumWidth: 540; Layout.fillHeight: true; accent: "#5ed68a"; title: tab.d.kind === "job" ? "THIS CONTRACT" : "THIS RUN"
        Item {
            anchors.fill: parent; visible: !!tab.d.kind
            Column {
                id: top; width: parent.width; spacing: 2
                Item { width: parent.width; height: name.height
                    Label { id: name; width: parent.width - (big.visible ? big.width + 14 : 0); text: tab.d.title || ""; size: 25; font.weight: Font.Bold; wrapMode: Text.WordWrap; maximumLineCount: 2 }
                    Label { id: big; visible: text !== ""; anchors.right: parent.right; text: tab.d.big || ""; size: 27; font.weight: Font.Bold; color: "#5ed68a" } }
                Label { topPadding: 6; width: parent.width; text: tab.d.from || ""; size: 20; color: "#4fd1e0" }
                Label { width: parent.width; text: tab.d.fromSub || ""; size: 16; color: "#8294a6" }
                Label { visible: !!tab.d.to; topPadding: 4; width: parent.width; text: "→  " + (tab.d.to || ""); size: 20; color: "#4fd1e0" }
                Label { visible: !!tab.d.to; width: parent.width; text: tab.d.toSub || ""; size: 16; color: "#8294a6" }
            }
            Flickable {
                anchors { top: top.bottom; topMargin: 10; bottom: note.top; bottomMargin: 8; left: parent.left; right: parent.right } clip: true; contentHeight: facts.height
                Column { id: facts; width: parent.width
                    Repeater { model: tab.d.facts || []
                        Item { required property var modelData; width: facts.width; height: 29
                            Label { text: modelData[0]; size: 15; color: "#6d7f91"; anchors.verticalCenter: parent.verticalCenter }
                            Label { x: modelData[0] ? 140 : 0; width: parent.width - x; horizontalAlignment: Text.AlignRight; anchors.verticalCenter: parent.verticalCenter; text: modelData[1]; size: modelData[0] ? 19 : 16; color: modelData[0] ? tab.tone(modelData[2]) : "#8294a6" } } }
                    Repeater { model: tab.d.drops || []
                        Rectangle { required property var modelData; width: facts.width; height: 56; color: "transparent"
                            Label { y: 6; width: parent.width; text: modelData.scu + " SCU  " + modelData.ware; size: 19; font.weight: Font.DemiBold }
                            Label { y: 31; width: parent.width; text: (modelData.from ? modelData.from + "  →  " : "") + modelData.to; size: 16; color: "#8294a6" } } } }
            }
            Label { id: note; anchors { bottom: keep.top; bottomMargin: 8 } width: parent.width; text: tab.d.note || ""; size: 15; color: "#6d7f91"; wrapMode: Text.WordWrap; maximumLineCount: 2 }
            TouchButton { id: keep; objectName: "haulNote"; anchors.bottom: parent.bottom; width: parent.width; height: 48; text: "ADD TO NOTES"; size: 17; onTapped: { Bridge.notes.add(tab.d.line); Bridge.toast("Added to your notes", true) } }
        }
        Label { visible: !tab.d.kind; width: parent.width; wrapMode: Text.WordWrap; color: "#6d7f91"; text: "Tap a route or a contract." }
    }
    Panel {
        Layout.preferredWidth: 600; Layout.maximumWidth: 600; Layout.fillHeight: true; accent: "#ffb020"; title: "CONTRACTS"; note: tab.book.contracts.length || ""
        GridLayout {
            id: ranks
            width: parent.width; columns: 4; rowSpacing: 6; columnSpacing: 6
            Repeater { model: ["ALL", "TRAINEE", "ROOKIE", "JUNIOR", "MEMBER", "EXPERIENCED"]; Chip { required property string modelData; objectName: "rank-" + modelData; tone: "#ffb020"; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: 42; text: modelData; on: tab.c.rank === modelData; onTapped: tab.book.setRank(modelData) } }
            Chip { objectName: "jobsNyx"; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: 42; text: "NYX ONLY"; on: tab.c.nyx; onTapped: tab.book.toggle("nyx") }
            Chip { objectName: "jobsFit"; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: 42; text: "FITS HOLD"; on: tab.c.fits; onTapped: tab.book.toggle("fits") }
        }
        ListView {
            id: jobs
            objectName: "haulContracts"
            anchors { fill: parent; topMargin: 100 } clip: true; spacing: 6; model: tab.book.contracts
            delegate: Rectangle {
                id: job
                required property var modelData
                readonly property bool on: tab.d.kind === "job" && tab.d.id === modelData.id
                width: ListView.view.width; height: 86; radius: 6; color: on ? "#2c2618" : hit.pressed ? "#1e1c16" : "#0f171f"
                Label { x: 14; y: 8; width: parent.width - 170; text: job.modelData.title; size: 18; font.weight: Font.DemiBold; color: job.on ? "#ffb020" : "#e8f0f8" }
                Label { x: 14; y: 33; width: parent.width - 170; text: job.modelData.sub; size: 15; color: "#8294a6" }
                Label { x: 14; y: 56; width: parent.width - 28; text: job.modelData.facts; size: 16; color: job.modelData.fits ? "#a8b8c8" : "#ffb020" }
                Label { anchors { right: parent.right; rightMargin: 14 } y: 8; text: job.modelData.pay; size: job.modelData.pay === "ON THE BOARD" ? 14 : 20; font.weight: Font.Bold; color: "#5ed68a" }
                Label { anchors { right: parent.right; rightMargin: 14 } y: 34; text: job.modelData.rank; size: 14; color: "#ffb020" }
                MouseArea { id: hit; anchors.fill: parent; onClicked: tab.book.show("job", job.modelData.id) }
            }
        }
        Label { y: 116; visible: jobs.count === 0; width: parent.width; wrapMode: Text.WordWrap; color: "#8294a6"; text: "No contract fits these choices." }
    }
}
