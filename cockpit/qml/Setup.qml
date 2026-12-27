import QtQuick
import QtQuick.Layouts
// Settings: a list of pages on the left, the chosen page on the right.
Rectangle {
    id: setup
    signal closed()
    property string page: Bridge.settings.paired ? "alerts" : "game"
    readonly property var s: Bridge.settings
    readonly property var pages: [["game", "GAME LINK", Bridge.status === "live" ? "Connected" : "Not connected"], ["alerts", "ALERTS", s.alert_volume > 0 ? "Sound " + Math.round(s.alert_volume * 100) + "%" : "Silent"],
        ["display", "DISPLAY", "Screen, clock, ship"], ["controls", "CONTROLS", s.key_presses ? "Key presses on" : "Key presses off"], ["reading", "SCREEN READING", s.auto_read ? "On" : "Off"], ["about", "ABOUT", Bridge.update.ready ? "Update ready" : "Version " + appVersion]]
    color: "#05080c"
    MouseArea { anchors.fill: parent }
    component Switch: TouchButton { implicitWidth: 116; implicitHeight: 60; text: on ? "ON" : "OFF"; tone: on ? "#5ed68a" : "#8294a6" }
    component Words: Label { Layout.fillWidth: true; wrapMode: Text.WordWrap; size: 20; lineHeight: 1.25; maximumLineCount: 20; color: "#c4d0dc" }
    component Choice: Rectangle {
        id: choice
        property string title: ""
        property string text: ""
        property string key: ""
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 1; Layout.maximumHeight: 130; radius: 8; color: "#0f171f"
        Column { x: 20; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 180; spacing: 4
            Label { text: choice.title; size: 23; font.weight: Font.DemiBold }
            Label { width: parent.width; text: choice.text; size: 18; color: "#8294a6"; wrapMode: Text.WordWrap; maximumLineCount: 3 } }
        Switch { anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } width: 116; height: 64; on: !!setup.s[choice.key]; onTapped: Bridge.save(choice.key, !on) }
    }
    RowLayout {
        anchors { fill: parent; margins: 14 } spacing: 14
        Panel {
            Layout.preferredWidth: 420; Layout.maximumWidth: 420; Layout.fillHeight: true; title: "SETTINGS"
            ColumnLayout { anchors.fill: parent; spacing: 8
                Repeater { model: setup.pages
                    Rectangle {
                        required property var modelData
                        readonly property bool on: setup.page === modelData[0]
                        objectName: "page-" + modelData[0]
                        Layout.fillWidth: true; Layout.fillHeight: true; radius: 10; color: on ? Qt.alpha("#4fd1e0", 0.16) : "#0f171f"
                        Rectangle { width: 4; radius: 2; color: "#4fd1e0"; visible: parent.on; anchors { left: parent.left; top: parent.top; bottom: parent.bottom; margins: 10 } }
                        Label { x: 28; anchors.verticalCenter: parent.verticalCenter; text: parent.modelData[1]; size: 20; color: parent.on ? "#4fd1e0" : "#a8b8c8"; font { family: "Segoe UI"; weight: Font.DemiBold; letterSpacing: 2 } }
                        Label { anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } text: parent.modelData[2]; size: 16; color: "#8294a6" }
                        MouseArea { anchors.fill: parent; onClicked: setup.page = parent.modelData[0] }
                    } }
                TouchButton { Layout.fillWidth: true; Layout.preferredHeight: 66; text: "DONE"; on: true; size: 23; onTapped: setup.closed() } }
        }
        Panel {
            Layout.fillWidth: true; Layout.fillHeight: true; title: (setup.pages.find(p => p[0] === setup.page) || ["", ""])[1]
            Loader { anchors.fill: parent; sourceComponent: ({ game: game, alerts: warnings, display: display, controls: controls, reading: reading, about: about })[setup.page] }
        }
    }
    Component { id: game
        RowLayout { spacing: 30
            Words { Layout.fillHeight: true; Layout.preferredWidth: 1; size: 22
                text: "In Star Citizen, open Options > Comms, FOIP, VR & Head Tracking and scroll to the end.\n\n•  Set Game Telemetry to Yes.\n•  Set Game Telemetry Actions to Yes, so the buttons here work.\n•  Game Telemetry Debug Info adds FPS and ping. It is optional.\n•  Leave Local Services Access on Local Only.\n•  Click Game Telemetry Passphrase to copy it, then tap PASTE PASSPHRASE." }
            ColumnLayout { Layout.preferredWidth: 560; Layout.maximumWidth: 560; spacing: 12
                TouchButton { Layout.fillWidth: true; Layout.preferredHeight: 96; text: setup.s.paired ? "REPLACE PASSPHRASE" : "PASTE PASSPHRASE"; size: 24; on: !setup.s.paired; onTapped: Bridge.pastePassphrase() }
                TouchButton { Layout.fillWidth: true; Layout.preferredHeight: 64; visible: setup.s.paired && !Bridge.isDemo; text: "FORGET PASSPHRASE"; size: 18; tone: "#8294a6"; onTapped: Bridge.forgetPassphrase() }
                Item { Layout.fillHeight: true } } } }
    Component { id: warnings
        RowLayout { spacing: 24
            GridLayout { Layout.fillWidth: true; Layout.fillHeight: true; columns: 2; columnSpacing: 12; rowSpacing: 12
                Repeater { model: Bridge.alertList
                    Rectangle {
                        id: row
                        required property var modelData
                        readonly property bool on: setup.s.alerts[modelData.key]
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; radius: 8; color: "#0f171f"
                        Rectangle { width: 5; radius: 2; anchors { left: parent.left; top: parent.top; bottom: parent.bottom; margins: 12 } color: row.modelData.key === "refinery" ? "#5ed68a" : row.modelData.red ? "#e8404a" : "#ffb020"; opacity: row.on ? 1 : 0.3 }
                        Column { x: 32; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 290; spacing: 4
                            Label { width: parent.width; text: row.modelData.text; size: 23; font.weight: Font.DemiBold; color: row.on ? "#e8f0f8" : "#8294a6" }
                            Label { width: parent.width; text: row.modelData.about; size: 17; color: "#8294a6"; wrapMode: Text.WordWrap; maximumLineCount: 3 } }
                        Row { anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter } spacing: 10
                            TouchButton { objectName: "test-" + row.modelData.key; width: 104; height: 60; text: "TEST"; size: 18; onTapped: Bridge.testAlert(row.modelData.key) }
                            Switch { objectName: "alert-" + row.modelData.key; width: 104; height: 60; on: row.on; onTapped: Bridge.setAlert(row.modelData.key, !on) } }
                    } } }
            ColumnLayout { Layout.preferredWidth: 440; Layout.maximumWidth: 440; spacing: 14
                Label { text: "VOLUME"; size: 18; color: "#8294a6"; font.letterSpacing: 2 }
                RowLayout { spacing: 10
                    TouchButton { objectName: "quieter"; Layout.preferredWidth: 96; Layout.preferredHeight: 76; text: "−"; size: 34; onTapped: Bridge.save("alert_volume", Math.max(0, Math.round(setup.s.alert_volume * 10 - 1) / 10)) }
                    ColumnLayout { spacing: 8
                        Label { Layout.alignment: Qt.AlignHCenter; text: setup.s.alert_volume > 0 ? Math.round(setup.s.alert_volume * 100) + "%" : "SILENT"; size: 28; font.weight: Font.Bold }
                        Bar { Layout.fillWidth: true; value: setup.s.alert_volume } }
                    TouchButton { objectName: "louder"; Layout.preferredWidth: 96; Layout.preferredHeight: 76; text: "+"; size: 34; onTapped: Bridge.save("alert_volume", Math.min(1, Math.round(setup.s.alert_volume * 10 + 1) / 10)) } }
                Choice { title: "Spoken words"; key: "alert_voice"; text: "Says the warning over the tone." }
                RowLayout { visible: setup.s.alert_voice; spacing: 10
                    Repeater { model: [["COCKPIT RADIO", false], ["WINDOWS", true]]
                        TouchButton { required property var modelData; objectName: modelData[1] ? "voice-windows" : "voice-own"; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: 60; size: 18; text: modelData[0]
                            on: setup.s.alert_windows === modelData[1]; onTapped: Bridge.save("alert_windows", modelData[1]) } } }
                Words { size: 17; color: "#8294a6"; text: "The most urgent warning shows first. Touch it to silence it until it has passed." }
                Item { Layout.fillHeight: true } } } }
    Component { id: display
        RowLayout { spacing: 24
            ColumnLayout { Layout.fillWidth: true; Layout.preferredWidth: 1; spacing: 12
                Choice { title: "Switch tabs by itself"; key: "auto_switch"; text: "On Foot when you get up, Flight when you sit down, Mining in mining mode." }
                Choice { title: "Service panel when landed"; key: "service_card"; text: "Hull, countermeasures and fuel take the place of the speed on the Flight tab." }
                Choice { title: "Moving ship"; key: "ship_motion"; text: "The ship sways and its engines flicker. Off uses less of your processor." }
                Choice { title: "24-hour clock"; key: "clock_24h"; text: "The time in the bottom corner." }
                Item { Layout.fillHeight: true; Layout.maximumHeight: 1 } }
            ColumnLayout { Layout.preferredWidth: 640; Layout.maximumWidth: 640; spacing: 10
                Label { text: "SHOW ON"; size: 18; color: "#8294a6"; font.letterSpacing: 2 }
                TouchButton { Layout.fillWidth: true; Layout.preferredHeight: 68; text: "FIND XENEON EDGE"; on: setup.s.screen === ""; onTapped: Bridge.save("screen", "") }
                Repeater { model: setup.s.screens
                    TouchButton { required property string modelData; Layout.fillWidth: true; Layout.preferredHeight: 68; text: modelData || "This screen"; on: modelData !== "" && setup.s.screen === modelData; onTapped: Bridge.save("screen", modelData) } }
                Item { Layout.fillHeight: true } } } }
    Component { id: controls
        RowLayout { spacing: 24
            ColumnLayout { Layout.fillWidth: true; Layout.preferredWidth: 1; spacing: 14
                Choice { title: "Key presses for power and shield sides"; key: "key_presses"; text: "The game has no app command for these, so each tap presses your in-game key once." }
                Words { text: "CIG's telemetry rules cover only the game's own app commands, not key presses, so turning this on is your call.\n\nKeys are only sent while Star Citizen is the active window. If one is missing here, give that binding a keyboard key in the game. It shows up within a few seconds." }
                Item { Layout.fillHeight: true } }
            GridLayout { Layout.preferredWidth: 900; Layout.maximumWidth: 900; Layout.fillHeight: true; columns: 2; columnSpacing: 10; rowSpacing: 8
                Repeater { model: Bridge.pressedKeys
                    Rectangle { required property var modelData; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; radius: 8; color: "#0f171f"
                        Label { x: 18; anchors.verticalCenter: parent.verticalCenter; text: parent.modelData.label; size: 19 }
                        Label { anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } text: parent.modelData.key || "NOT SET"; size: 20; font.weight: Font.DemiBold; color: parent.modelData.key ? "#4fd1e0" : "#ffb020" } } } } } }
    Component { id: reading
        ColumnLayout { spacing: 16
            Choice { Layout.maximumWidth: 1300; title: "Read the game screen"; key: "auto_read"; text: "The game does not report pips, rocks or mined ore. Pips are found by themselves while a ship display shows Power Management. The rest is read from the boxes you set below." }
            Choice { Layout.maximumWidth: 1300; title: "Read the game's log"; key: "game_log"; text: "Your weapons, armour, injuries, contracts and refinery orders come from the log file the game writes on this PC. It is only read." }
            RowLayout { Layout.maximumWidth: 1300; Layout.preferredHeight: 110; Layout.maximumHeight: 110; spacing: 12
                Repeater { model: [["SCAN SIGNATURE", "scan"], ["ORE ON BOARD", "cargo"], ["ROCK MASS", "rock"], ["POWER PIPS", "pips"], ["POWER OUTPUT", "output"]]
                    TouchButton { required property var modelData; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; size: 22; text: modelData[0]; on: !!setup.s.areas[modelData[1]]; sub: on ? "AREA SET" : /^POWER/.test(modelData[0]) ? "AUTOMATIC" : "SET AREA"; onTapped: Bridge.pickRegion(modelData[1]) } } }
            Words { Layout.maximumWidth: 1300; text: "Tap one and drag a box around that part of the ship's display on your game screen. The two POWER boxes are only a spare, for a ship whose display is not found. Only the game's own window is looked at, and pictures are not kept." }
            Item { Layout.fillHeight: true } } }
    Component { id: about
        ColumnLayout { spacing: 16
            Words { Layout.maximumWidth: 1300; size: 22; text: "Citizen Assistant Telemetry " + appVersion + "\n\nUnofficial and independent. Not endorsed or supported by RSI or Cloud Imperium Games.\n\nYour game data stays on this PC. Ore locations come from scminer.rocks, trade prices from UEX (uexcorp.space). The ships and the figure are shapes made for this app, not the game's own models." }
            Rectangle { Layout.fillWidth: true; Layout.maximumWidth: 1300; Layout.preferredHeight: 110; radius: 4; color: "#0f171f"; border { width: Bridge.update.ready ? 2 : 0; color: "#5ed68a" }
                Column { x: 20; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 300; spacing: 4
                    Label { text: "Updates"; size: 23; font.weight: Font.DemiBold }
                    Label { objectName: "updateText"; width: parent.width; size: 18; color: Bridge.update.ready ? "#5ed68a" : "#8294a6"; text: Bridge.update.text || "Gets the newest version from GitHub. Your settings are kept." } }
                TouchButton { objectName: "updateButton"; anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter } width: 230; height: 72; size: 21; enabled: !Bridge.update.busy; dim: Bridge.update.busy; on: !!Bridge.update.ready; tone: Bridge.update.ready ? "#5ed68a" : "#4fd1e0"
                    text: Bridge.update.busy ? "WAIT" : Bridge.update.ready ? "UPDATE" : "CHECK FOR UPDATE"; onTapped: Bridge.updateApp() } }
            Item { Layout.fillHeight: true } } }
}
