import QtQuick
import QtQuick.Layouts
import "fmt.js" as F
RowLayout {
    id: tab
    spacing: 14
    readonly property var vit: Bridge.actor.vitals || ({})
    readonly property var st: Bridge.actor.state || ({})
    readonly property var env: Bridge.actor.environment || ({})
    readonly property string urgent: F.critical(Bridge.actor).join(", ")     // text: only a real change redraws
    PersonalPanel { Layout.preferredWidth: 620; Layout.maximumWidth: 620; Layout.fillHeight: true }
    Repeater {
        model: [["OXYGEN", "oxygen", "tank", "Low", "Get air now"], ["FOOD", "hunger", "food", "Eat soon", "Eat now"], ["WATER", "thirst", "drop", "Drink soon", "Drink now"]]
        Tank {
            required property var modelData
            readonly property bool known: !!tab.vit[modelData[1]]?.max
            Layout.preferredWidth: 142; Layout.fillHeight: true
            title: modelData[0]; icon: modelData[2]; part: F.share(tab.vit[modelData[1]]); value: known ? F.pct(part) : "—"
            critical: tab.urgent.indexOf(title) >= 0; tone: critical ? "#ff8a90" : "#e8f0f8"; sub: !known || part >= 0.5 ? "" : modelData[critical ? 4 : 3]
        }
    }
    // One small tile for each reading. Only a body that is too cold flashes.
    GridLayout {
        Layout.fillWidth: true; Layout.fillHeight: true; columns: 2; rowSpacing: 10; columnSpacing: 10
        component Tile: Gauge {
            id: tile
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1
            Column {
                anchors { left: parent.left; right: parent.right; margins: 12; verticalCenter: parent.verticalCenter } spacing: 1
                Label { text: tile.title; size: 16; color: tile.critical ? "#ffb3b7" : "#8294a6"; font.letterSpacing: 1 }
                Label { width: parent.width; text: tile.value; size: 27; font.weight: Font.Bold; color: tile.critical ? "#ff8a90" : tile.tone; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 16 }
                Label { width: parent.width; visible: text; text: tile.sub; size: 15; color: tile.critical ? "#ffb3b7" : "#8294a6"; elide: Text.ElideRight }
            }
        }
        Tile { title: "AIR"; readonly property bool known: !!Bridge.actor.environment; tone: !known ? "#e8f0f8" : tab.env.breathable_atmosphere ? "#5ed68a" : "#ffb020"; value: !known ? "—" : tab.env.breathable_atmosphere ? "SAFE" : "UNSAFE"; sub: !known ? "" : tab.env.breathable_atmosphere ? "Helmet can come off" : "Keep your helmet on" }
        Tile { title: "OUTSIDE"; readonly property var heat: tab.env.external_temperature; value: heat === undefined ? "—" : F.num(heat, 1) + " °C"; tone: heat < -20 ? "#7fb4ff" : heat > 45 ? "#ffb020" : "#e8f0f8"; sub: tab.vit.pressure === undefined ? "" : F.num(tab.vit.pressure, 2) + " ATM" }
        Tile { title: "BODY"; critical: heat > 0 && heat < 34; readonly property var heat: tab.vit.body_temperature?.current; value: heat === undefined ? "—" : F.num(heat, 1) + " °C"; sub: heat === undefined ? "" : heat < 35.5 ? "Cold" : heat > 38.5 ? "Hot" : "Normal" }
        Tile { title: "GRAVITY"; value: tab.vit.gravity === undefined ? "—" : F.num(tab.vit.gravity, 2) + " G" }
        Tile { title: "RADIATION"; value: tab.env.ambient_radiation_rate === undefined ? "—" : F.num(tab.env.ambient_radiation_rate, 2) + " rad/s" }
        Tile { title: "ZONE"; value: !tab.st.location ? "—" : tab.st.location.armistice_zone ? "ARMISTICE" : "WEAPONS FREE"; tone: value === "ARMISTICE" ? "#5ed68a" : "#e8f0f8"; sub: tab.st.location?.jurisdiction?.display_name || "" }
        Tile { title: "CRIMESTAT"; value: String(tab.st.crime_stat ?? 0); tone: value !== "0" ? "#ffb020" : "#e8f0f8" }
        Tile { title: "STANCE"; value: F.word(tab.st.locomotion, "ACTOR_LOCOMOTION_STATE_") || "—" }
        Tile { title: "DRUG LEVEL"; value: ["CLEAR", "MILD", "HIGH", "OVERDOSE"][tab.vit.intoxication_level || 0] || "—" }
        Tile { title: "aUEC"; value: F.num(Number(tab.st.uec_balance || 0)) }
    }
    Panel {
        Layout.preferredWidth: 430; Layout.maximumWidth: 430; Layout.fillHeight: true; title: "SUIT & EMOTES"
        GridLayout {
            anchors.fill: parent; columns: 3; rowSpacing: 10; columnSpacing: 10
            Repeater {
                model: [["MOBIGLAS", "mobiglas"], ["STAR MAP", "v_starmap"], ["INVENTORY", "pc_pit_inventory"], ["LIGHT", "toggle_flashlight"], ["HELMET", "toggleEquipHelmet"], ["WIPE VISOR", "visor_wipe"],
                        ["Wave", "emote_wave"], ["Salute", "emote_salute"], ["Yes", "emote_agree"], ["No", "emote_disagree"], ["Cheer", "emote_cheer"], ["Dance", "emote_dance"], ["Point", "emote_point"], ["Come", "emote_come"], ["Laugh", "emote_laugh"]]
                TouchButton { required property var modelData; required property int index
                    Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 1
                    text: modelData[0]; action: modelData[1]; size: 17; tone: index < 6 ? "#4fd1e0" : "#c77dff" }
            }
        }
    }
    ColumnLayout {
        Layout.preferredWidth: 520; Layout.maximumWidth: 520; Layout.fillHeight: true; spacing: 14
        ContractPanel { Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 6 }
        Panel {
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredHeight: 5; title: "WHAT HAPPENED"; note: Bridge.log.length || ""
            ListView { objectName: "events"; anchors.fill: parent; clip: true; spacing: 7; model: Bridge.log
                delegate: Row {
                    id: line
                    required property var modelData
                    readonly property color tone: ({ bad: "#e86a6a", good: "#5ed68a", gear: "#4fd1e0" })[modelData.tone] || "#ffb020"
                    width: ListView.view.width; spacing: 10
                    Rectangle { width: 7; height: 7; radius: 4; y: 8; color: line.tone }
                    Label { width: 74; text: line.modelData.time; size: 17; color: "#6d7f91" }
                    Label { width: line.width - 101; text: line.modelData.text; size: 18; wrapMode: Text.WordWrap; maximumLineCount: 2 } } }
            Label { visible: Bridge.log.length === 0; text: "Nothing yet"; size: 18; color: "#6d7f91" }
        }
    }
}
