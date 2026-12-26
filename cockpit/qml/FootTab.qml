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
    component Cell: Stat { critical: tab.urgent.indexOf(title) >= 0; accent: critical ? "#ff5a62" : "#4fd1e0"; objectName: "stat-" + title; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 5 }
    PersonalPanel { Layout.preferredWidth: 620; Layout.maximumWidth: 620; Layout.fillHeight: true }
    GridLayout {
        Layout.fillWidth: true; Layout.fillHeight: true; columns: 4; columnSpacing: 14; rowSpacing: 14
        Repeater {
            model: [["OXYGEN", "oxygen"], ["FOOD", "hunger"], ["WATER", "thirst"]]
            Cell {
                required property var modelData
                readonly property real part: F.share(tab.vit[modelData[1]])
                title: modelData[0]; readonly property bool known: !!tab.vit[modelData[1]]?.max; value: known ? F.pct(part) : "—"; bar: part; ticks: ["0", "50", "100"]; barColor: F.level(part); tone: critical ? "#ff8a90" : "#e8f0f8"
                sub: !known || part >= 0.5 ? "" : modelData[1] === "hunger" ? (critical ? "Eat now" : "Eat soon") : modelData[1] === "thirst" ? (critical ? "Drink now" : "Drink soon") : critical ? "Get air now" : "Low"
            }
        }
        Cell { title: "BODY"; readonly property real heat: tab.vit.body_temperature?.current ?? 37; value: F.num(tab.vit.body_temperature?.current, 1); unit: "°C"; mark: (heat - 32) / 10; ticks: ["32", "37", "42"]; note: !tab.vit.body_temperature ? "" : heat < 35.5 ? "COLD" : heat > 38.5 ? "HOT" : "NORMAL"; tone: critical ? "#ff8a90" : "#e8f0f8"; noteColor: critical ? "#ff8a90" : note === "NORMAL" ? "#3fcfae" : "#ffb020" }
        Cell { title: "AIR"; readonly property bool known: !!Bridge.actor.environment; accent: !known ? "#4fd1e0" : tab.env.breathable_atmosphere ? "#5ed68a" : "#ffb020"; tone: known ? accent : "#e8f0f8"; value: !known ? "—" : tab.env.breathable_atmosphere ? "SAFE" : "UNSAFE"; sub: !known ? "" : tab.env.breathable_atmosphere ? "Helmet can come off" : "Keep your helmet on" }
        Cell { title: "OUTSIDE"; value: F.num(tab.env.external_temperature, 1); unit: "°C"; mark: ((tab.env.external_temperature ?? 0) + 80) / 160; ticks: ["-80", "0", "80"]; note: F.num(tab.vit.pressure, 2) + " ATM" }
        Cell { title: "GRAVITY"; value: F.num(tab.vit.gravity, 2); unit: "G"; bar: Math.min(1, (tab.vit.gravity || 0) / 2); ticks: ["0", "1", "2"] }
        Cell { title: "RADIATION"; value: F.num(tab.env.ambient_radiation_rate, 2); tone: critical ? "#ff8a90" : "#e8f0f8"; unit: "rad/s"; bar: Math.min(1, (tab.env.ambient_radiation_rate || 0) / 2); barColor: bar > 0.25 ? "#e86a6a" : "#3fcfae"; ticks: ["0", "1", "2+"] }
        Panel {
            Layout.columnSpan: 2; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 8; title: "STATUS"
            Column { width: parent.width; spacing: 9
                Repeater { model: [["STANCE", F.word(tab.st.locomotion, "ACTOR_LOCOMOTION_STATE_") || "—"], ["ZONE", !tab.st.location ? "—" : tab.st.location.armistice_zone ? "ARMISTICE" : "WEAPONS FREE"], ["LAW", tab.st.location?.jurisdiction?.display_name || "None"],
                                   ["CRIMESTAT", String(tab.st.crime_stat ?? 0)], ["DRUG LEVEL", ["CLEAR", "MILD", "HIGH", "OVERDOSE"][tab.vit.intoxication_level || 0] || "—"], ["aUEC", F.num(Number(tab.st.uec_balance || 0))]]
                    Item { required property var modelData; width: parent.width; height: 24
                        Label { text: modelData[0]; size: 17; color: "#8294a6" }
                        Label { anchors.right: parent.right; width: parent.width - 120; horizontalAlignment: Text.AlignRight; text: modelData[1]; size: 19; font.weight: Font.DemiBold
                            color: modelData[0] === "CRIMESTAT" && modelData[1] !== "0" ? "#e86a6a" : modelData[1] === "ARMISTICE" ? "#5ed68a" : "#e8f0f8" } } } }
        }
        Panel {
            Layout.columnSpan: 2; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1; Layout.preferredHeight: 8; title: "EVENT LOG"; note: Bridge.log.length || ""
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
    ContractPanel { Layout.preferredWidth: 520; Layout.maximumWidth: 520; Layout.fillHeight: true }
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
}
