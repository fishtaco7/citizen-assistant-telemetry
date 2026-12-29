import QtQuick
import QtQuick.Layouts
import "fmt.js" as F
RowLayout {
    id: tab
    spacing: 14
    readonly property var scan: Bridge.scan
    readonly property var targets: Bridge.settings.targets
    ColumnLayout {
        Layout.preferredWidth: 600; Layout.maximumWidth: 600; Layout.fillHeight: true; spacing: 14
        Panel {
            Layout.fillWidth: true; Layout.fillHeight: true; title: "WHAT IT IS"; accent: tab.scan.color || "#4fd1e0"
            TouchButton { objectName: "oreVoice"; anchors.right: parent.right; y: -43; width: 134; height: 40; size: 16; text: on ? "VOICE ON" : "VOICE OFF"; on: Bridge.settings.ore_voice; tone: on ? "#5ed68a" : "#8294a6"; onTapped: Bridge.save("ore_voice", !on) }
            Rectangle {
                id: card
                visible: !!tab.scan.found; width: parent.width; height: 116; radius: 8; color: Qt.alpha(tab.scan.color || "#4fd1e0", 0.1); border { width: 1; color: Qt.alpha(tab.scan.color || "#4fd1e0", 0.5) }
                Label { x: 16; y: 10; text: (tab.scan.rarity || "").toUpperCase() + (tab.scan.place ? "  ·  NYX I" : ""); size: 15; color: tab.scan.color || "#8294a6"; font.letterSpacing: 1 }
                Label { x: 16; y: 28; width: parent.width - 130; text: (tab.scan.name || "").toUpperCase(); size: 44; font.weight: Font.Bold; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 24 }
                Label { x: 16; y: 82; text: tab.scan.found ? tab.scan.count + (tab.scan.count === 1 ? " rock" : " rocks") + "  ·  scan " + F.num(tab.scan.value) : ""; size: 19; color: "#c4d0dc" }
                Canvas { // a rock in the ore's colour
                    anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } width: 84; height: 84
                    property color tone: tab.scan.color || "#4fd1e0"
                    onToneChanged: requestPaint()
                    onPaint: { var c = getContext("2d"), p = [[28, 6], [60, 10], [80, 38], [68, 72], [34, 80], [6, 56], [8, 24]], m = [44, 40]; c.reset(); c.lineWidth = 2; c.strokeStyle = tone
                        p.forEach((a, i) => { var b = p[(i + 1) % 7]; c.fillStyle = Qt.alpha(tone, 0.12 + 0.09 * ((i * 3) % 5)); c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.lineTo(m[0], m[1]); c.closePath(); c.fill(); c.stroke() }) }
                }
            }
            Column {
                visible: !!tab.scan.found; anchors { top: card.bottom; topMargin: 10; left: parent.left; right: parent.right } spacing: 6
                Label { width: parent.width; visible: !!tab.scan.others; size: 18; color: "#ffb020"; text: "Could also be " + tab.scan.others }
                Label { width: parent.width; visible: !(tab.scan.parts || []).length && text; size: 18; color: "#8294a6"; wrapMode: Text.WordWrap; text: tab.scan.detail || "" }
                Label { visible: (tab.scan.parts || []).length > 0; text: "WHAT'S IN THE ROCK"; size: 14; color: "#6d7f91"; font.letterSpacing: 1 }
                Repeater { model: tab.scan.parts || []
                    Item { id: part; required property var modelData; required property int index; width: parent.width; height: 24
                        Label { width: 150; text: part.modelData.name; size: 18; font.weight: part.index ? Font.Normal : Font.DemiBold }
                        Rectangle { x: 156; y: 7; width: parent.width - 246; height: 10; radius: 5; color: "#18222d"
                            Rectangle { x: parent.width * part.modelData.low / 100; width: Math.max(6, parent.width * (part.modelData.high - part.modelData.low) / 100); height: 10; radius: 5; color: part.index ? "#4fd1e0" : tab.scan.color } }
                        Label { anchors.right: parent.right; text: part.modelData.low + "–" + part.modelData.high + "%"; size: 17; color: "#c4d0dc" } } }
            }
            RowLayout {
                visible: !!tab.scan.found && (tab.scan.crack || []).length > 0; anchors { bottom: parent.bottom; left: parent.left; right: parent.right } height: 68; spacing: 8
                Repeater { model: tab.scan.crack || []
                    Rectangle { required property var modelData; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; radius: 6; color: "#0f171f"
                        Label { x: 12; y: 9; text: modelData.title; size: 13; color: "#6d7f91"; font.letterSpacing: 1 }
                        Label { x: 12; y: 27; text: modelData.word; size: 22; font.weight: Font.Bold; color: modelData.color }
                        Rectangle { anchors { bottom: parent.bottom; left: parent.left; right: parent.right; margins: 8; bottomMargin: 5 } height: 3; radius: 2; color: modelData.color } } }
            }
            Column { visible: !tab.scan.found; width: parent.width; spacing: 12
                Label { text: "NO SCAN YET"; size: 44; font.weight: Font.Bold; color: "#3a4754" }
                Label { width: parent.width; size: 20; color: "#8294a6"; wrapMode: Text.WordWrap; text: !Bridge.settings.areas.scan ? "Set the SCAN SIGNATURE area once in Settings, under Screen reading." : !Bridge.settings.auto_read ? "Reading is off. Turn it on in Settings, under Screen reading." : "Scan a rock in the game." }
 }
        }
        GridLayout {
            Layout.fillWidth: true; Layout.preferredHeight: 186; Layout.maximumHeight: 186; columns: 3; rowSpacing: 8; columnSpacing: 8
            Repeater { model: [["MINING MODE", "v_set_mining_mode"], ["SCAN MODE", "v_set_scan_mode"], ["PING", "v_invoke_ping"], ["LASER TYPE", "v_toggle_mining_laser_type"], ["MODULE 1", "v_mining_use_consumable1"], ["MODULE 2", "v_mining_use_consumable2"], ["MODULE 3", "v_mining_use_consumable3"], ["FLIGHT MODE", "v_set_flight_mode"], ["DUMP VOLATILES", "v_jettison_volatile_cargo"]]
                TouchButton { required property var modelData; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1; text: modelData[0]; action: modelData[1]; size: 17; sub: danger ? "HOLD" : ""
                    on: modelData[0] === "MINING MODE" && F.word(Bridge.actor.state?.operator_mode, "ACTOR_OPERATOR_MODE_") === "MINING" } }
        }
    }
    BreakPanel { Layout.preferredWidth: 560; Layout.maximumWidth: 560; Layout.fillHeight: true }
    ColumnLayout {
        Layout.preferredWidth: 540; Layout.maximumWidth: 540; Layout.fillHeight: true; spacing: 14
        Panel {
            id: calculator
            readonly property var parts: Bridge.rock.parts || []
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 3; title: "ROCK COMPOSITION"; icon: "sliders"; accent: "#5ed68a"
            RowLayout { id: sum; visible: calculator.parts.length > 0; width: parent.width; height: 48
                Label { objectName: "rockTotal"; text: (Bridge.rock.total || 0).toFixed(2) + " SCU"; size: 34; font.weight: Font.Bold; color: "#5ed68a" }
                Label { Layout.fillWidth: true; horizontalAlignment: Text.AlignRight; text: "in " + F.num(Bridge.rock.mass) + " kg"; size: 18; color: "#8294a6" } }
            ListView {
                objectName: "rockParts"
                anchors { fill: parent; topMargin: 54 } clip: true; spacing: 5; model: calculator.parts
                delegate: Rectangle {
                    id: share
                    required property var modelData
                    width: ListView.view.width; height: 42; radius: 6; color: "#0f171f"; opacity: modelData.inert ? 0.6 : 1
                    RowLayout { anchors { fill: parent; leftMargin: 12; rightMargin: 12 } spacing: 8
                        Label { Layout.fillWidth: true; Layout.preferredWidth: 4; text: share.modelData.name; size: 19; font.weight: Font.DemiBold }
                        Label { Layout.fillWidth: true; Layout.preferredWidth: 2; text: share.modelData.quality ? "Q " + share.modelData.quality : ""; size: 17; color: F.level(Number(share.modelData.quality) / 1000) }
                        Label { Layout.fillWidth: true; Layout.preferredWidth: 2; horizontalAlignment: Text.AlignRight; text: share.modelData.percent + "%"; size: 17; color: "#8294a6" }
                        Label { Layout.fillWidth: true; Layout.preferredWidth: 3; horizontalAlignment: Text.AlignRight; text: share.modelData.scu.toFixed(2) + " SCU"; size: 19; font.weight: Font.DemiBold; color: share.modelData.inert ? "#8294a6" : "#5ed68a" } }
                }
            }
            Label { visible: calculator.parts.length === 0; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 6; size: 19; color: "#8294a6"
                text: !Bridge.settings.areas.rock ? "Set the ROCK MASS area once in Settings, under Screen reading: from MASS down to the last material." : Bridge.rock.mass ? "The materials could not be read. The area has to reach from MASS down to the last line under COMPOSITION." : "Aim at a rock in mining mode." }
        }
        Panel {
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 2; title: "ON BOARD"; accent: "#ffb020"
            TouchButton { visible: Bridge.cargo.length > 0; anchors.right: parent.right; y: -42; width: 90; height: 38; text: "CLEAR"; size: 15; tone: "#8294a6"; onTapped: Bridge.clearCargo() }
            ListView {
                anchors.fill: parent; clip: true; spacing: 6; model: Bridge.cargo
                delegate: Rectangle {
                    id: lump
                    required property var modelData
                    readonly property real part: Number(modelData.quality) / 1000
                    width: ListView.view.width; height: 50; radius: 6; color: "#0f171f"
                    RowLayout { anchors.fill: parent
                        Label { Layout.fillWidth: true; Layout.preferredWidth: 3; leftPadding: 12; text: lump.modelData.name; size: 19; font.weight: Font.DemiBold }
                        Label { Layout.fillWidth: true; Layout.preferredWidth: 2; text: lump.modelData.amount || "—"; size: 18 }
                        Column { Layout.fillWidth: true; Layout.preferredWidth: 3; spacing: 3
                            Label { text: lump.modelData.quality ? "Quality " + lump.modelData.quality : "—"; size: 17; font.weight: Font.DemiBold; color: lump.modelData.quality ? F.level(lump.part) : "#6d7f91" }
                            Bar { visible: lump.modelData.quality !== ""; width: parent.width - 16; height: 5; value: lump.part; fill: F.level(lump.part) } } }
                    MouseArea { anchors.fill: parent; onClicked: Bridge.showOre(lump.modelData.name) }
                }
            }
            Label { visible: Bridge.cargo.length === 0; width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 6; size: 19; color: "#8294a6"
                text: Bridge.settings.areas.cargo ? "Show your mined ore on a ship display while in mining mode." : "The game does not share this, so it is read from your ship's display. Set the ORE ON BOARD area once in Settings, under Screen reading." }
        }
    }
    Panel {
        id: table
        property string show: "all"
        readonly property string wanted: search.text.trim().toLowerCase()
        readonly property var rows: Bridge.ores.filter(o => (table.show === "all" || (table.show === "nyx" ? o.nyx !== "—" : tab.targets.indexOf(o.name) >= 0))
            && (!table.wanted || o.name.toLowerCase().indexOf(table.wanted) >= 0 || o.rarity.toLowerCase().indexOf(table.wanted) === 0 || o.values.concat(o.nyx).some(v => v.replace(",", "").indexOf(table.wanted.replace(",", "")) === 0)))
        Layout.fillWidth: true; Layout.fillHeight: true; title: "SIGNATURES"
        Row { anchors { right: parent.right } y: -42; spacing: 6
            Repeater { model: [["ALL", "all"], ["TARGETS", "targets"], ["NYX I", "nyx"]]
                TouchButton { required property var modelData; objectName: "show-" + modelData[1]; width: 104; height: 38; text: modelData[0]; size: 15; on: table.show === modelData[1]; onTapped: table.show = modelData[1] } } }
        Rectangle {
            width: parent.width; height: 46; radius: 8; color: "#121b25"; border { width: 1; color: search.activeFocus ? "#4fd1e0" : "#2a3a48" }
            TextInput {
                id: search
                objectName: "oreSearch"
                anchors { fill: parent; leftMargin: 16; rightMargin: 56 } verticalAlignment: TextInput.AlignVCenter; maximumLength: 40; clip: true
                color: "#e8f0f8"; font { family: "Bahnschrift"; pixelSize: 19 }
                onActiveFocusChanged: Bridge.wantFocus(activeFocus)
                onAccepted: focus = false
                Label { anchors.verticalCenter: parent.verticalCenter; visible: !search.text; text: "Search an ore, rarity or scan number…"; size: 19; color: "#6d7f91" }
            }
            TouchButton { objectName: "oreClear"; visible: search.text !== ""; anchors { right: parent.right; margins: 4; top: parent.top; bottom: parent.bottom } width: 48; text: "×"; size: 24; border.width: 0; onTapped: { search.text = ""; search.focus = false } }
        }
        RowLayout {
            y: 54; width: parent.width - 50; height: 22; spacing: 6
            Repeater { model: ["ORE", "1 ROCK", "2", "3", "4", "5", "6", "NYX I"]
                Label { required property string modelData; required property int index; Layout.preferredWidth: index ? 1 : 2; Layout.fillWidth: true; text: modelData; size: 14; color: "#6d7f91"; leftPadding: index ? 0 : 12; horizontalAlignment: index ? Text.AlignHCenter : Text.AlignLeft } }
        }
        ListView {
            id: list
            objectName: "oreList"
            anchors { fill: parent; topMargin: 80 } clip: true; spacing: 5; model: table.rows
            delegate: Rectangle {
                id: line
                required property var modelData
                readonly property bool target: tab.targets.indexOf(modelData.name) >= 0
                width: ListView.view.width; height: 48; radius: 6
                color: Bridge.ore === modelData.name ? "#1b2c39" : press.pressed ? "#16222d" : "#0f171f"
                RowLayout {
                    anchors { fill: parent; rightMargin: 50 } spacing: 6
                    Repeater { model: [line.modelData.name].concat(line.modelData.values, [line.modelData.nyx])
                        Rectangle {
                            required property string modelData
                            required property int index
                            readonly property bool hit: index > 0 && modelData === F.num(tab.scan.value)
                            Layout.preferredWidth: index ? 1 : 2; Layout.fillWidth: true; Layout.preferredHeight: 34; radius: 5; color: hit ? Qt.alpha("#ffb020", 0.22) : "transparent"; border { width: hit ? 1 : 0; color: "#ffb020" }
                            Label { anchors.verticalCenter: parent.verticalCenter; width: parent.width; text: parent.modelData; size: 17; leftPadding: parent.index ? 0 : 12; horizontalAlignment: parent.index ? Text.AlignHCenter : Text.AlignLeft
                                font.weight: parent.index ? Font.Normal : Font.DemiBold; color: parent.hit ? "#ffb020" : parent.index ? "#a8b8c8" : line.modelData.color } } }
                }
                MouseArea { id: press; anchors.fill: parent; onClicked: { search.focus = false; Bridge.showOre(line.modelData.name) } }
                Item { objectName: "star-" + line.modelData.name; anchors.right: parent.right; width: 50; height: parent.height
                    Label { anchors.centerIn: parent; text: line.target ? "★" : "☆"; size: 24; font.family: "Segoe UI Symbol"; color: line.target ? "#ffb020" : "#4b5b6a" }
                    MouseArea { anchors.fill: parent; onClicked: Bridge.toggleTarget(line.modelData.name) } }
            }
        }
        Label { y: 92; visible: list.count === 0; width: parent.width; wrapMode: Text.WordWrap; size: 19; color: "#6d7f91"; text: table.show === "targets" && !table.wanted ? "No targets yet. Tap the star of an ore you are after." : "Nothing found" }
    }
}
