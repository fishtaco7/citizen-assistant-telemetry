import QtQuick
import "fmt.js" as F
// Every contract you have; the one tracked in the game comes first.
Panel {
    id: panel
    property bool compact: false        // only what to do next
    property string opened: ""          // the contract whose blueprints are all shown
    property real now: Date.now()
    title: "ACTIVE CONTRACTS"; accent: "#ffb020"
    note: Bridge.contracts.length ? Bridge.contracts.length + " ACTIVE" : ""; noteColor: accent
    Timer { interval: 1000; repeat: true; running: panel.visible; triggeredOnStart: true; onTriggered: panel.now = Date.now() }
    component Chip: Rectangle {
        property string text: ""
        property color tone: "#4fd1e0"
        width: word.implicitWidth + 16; height: 26; radius: 3; color: Qt.alpha(tone, 0.12); border { width: 1; color: Qt.alpha(tone, 0.55) }
        Label { id: word; anchors.centerIn: parent; text: parent.text; size: 14; color: parent.tone; font { weight: Font.DemiBold; letterSpacing: 1 } }
    }
    ListView {
        id: list
        objectName: "contracts"
        anchors.fill: parent; clip: true; spacing: 8; model: Bridge.contracts
        delegate: Rectangle {
            id: job
            required property var modelData
            required property int index
            readonly property var m: modelData
            readonly property color tone: m.tracked ? "#ffb020" : "#4fd1e0"
            readonly property real remaining: m.ends ? (m.ends - panel.now) / 1000 : -1
            readonly property var goals: panel.compact ? m.goals.filter(g => !g.done && !g.failed) : m.goals
            readonly property bool open: panel.opened === m.title
            readonly property string pay: m.pay ? F.num(m.pay) + " aUEC" : ""
            width: ListView.view.width; height: body.height + (panel.compact ? 12 : 24); radius: 4; color: m.tracked ? Qt.alpha(tone, 0.07) : "#0b1621"
            Rectangle { width: 3; color: job.tone; anchors { left: parent.left; top: parent.top; bottom: parent.bottom } }
            Column {
                id: body
                x: 18; y: panel.compact ? 6 : 12; width: parent.width - 32; spacing: panel.compact ? 3 : 7
                Label { visible: !panel.compact; size: 14; color: job.tone; font { letterSpacing: 1.4; weight: Font.DemiBold }
                    text: (job.m.tracked ? "TRACKED" : (job.index < 9 ? "0" : "") + (job.index + 1)) + (job.m.kind ? "  /  " + job.m.kind.toUpperCase() : "") }
                Item { width: parent.width; height: title.height
                    Label { id: title; width: parent.width - count.width - 14; text: job.m.title; size: panel.compact ? 19 : 24; font.weight: Font.Bold; wrapMode: Text.WordWrap; maximumLineCount: panel.compact ? 1 : 2 }
                    Label { id: count; anchors.right: parent.right; y: 3; visible: job.m.total > 0; text: job.m.done + " / " + job.m.total; size: 17; color: job.tone } }
                Label { width: parent.width; visible: text && !panel.compact; size: 16; color: "#8294a6"; text: job.m.giver }
                Row { visible: !panel.compact && (job.m.rep > 0 || job.m.illegal || job.m.blueprints.length > 0); spacing: 8
                    Chip { visible: job.m.rep > 0; text: "+" + job.m.rep + " REP"; tone: "#5ed68a" }
                    Chip { visible: job.m.blueprints.length > 0; text: job.m.missing ? "BLUEPRINT" : "BLUEPRINTS ALL OWNED"; tone: job.m.missing ? "#4fd1e0" : "#6d7f91" }
                    Chip { visible: job.m.illegal; text: "ILLEGAL"; tone: "#e86a6a" } }
                // What it can drop: the ones you are missing come first.
                Rectangle { visible: !panel.compact && job.m.blueprints.length > 0; width: parent.width; height: drops.height + 16; radius: 3; color: "#0a1722"; border { width: 1; color: Qt.alpha(job.tone, 0.3) }
                    Column { id: drops; x: 12; y: 8; width: parent.width - 24; spacing: 0
                        Item { width: parent.width; height: 34
                            Label { text: "POSSIBLE BLUEPRINTS"; size: 14; color: job.tone; anchors.verticalCenter: parent.verticalCenter; font { letterSpacing: 1.2; weight: Font.DemiBold } }
                            Label { anchors { right: parent.right; verticalCenter: parent.verticalCenter } size: 14; color: "#8294a6"
                                text: (job.m.blueprints.length - job.m.missing) + " of " + job.m.blueprints.length + " owned" + (job.m.blueprints.length > 3 ? (job.open ? "   ▴" : "   ▾") : "") }
                            MouseArea { objectName: "drops-" + job.index; anchors.fill: parent; onClicked: panel.opened = job.open ? "" : job.m.title } }
                        Repeater { model: job.open ? job.m.blueprints : job.m.blueprints.slice(0, 3)
                            Item { id: drop; required property var modelData; required property int index; width: drops.width; height: 32
                                Label { width: 24; anchors.verticalCenter: parent.verticalCenter; text: drop.modelData.owned ? "✓" : "◇"; size: 17; color: drop.modelData.owned ? "#5ed68a" : "#4fd1e0" }
                                Label { x: 26; width: parent.width - 50; anchors.verticalCenter: parent.verticalCenter; text: drop.modelData.name; size: 18; color: drop.modelData.owned ? "#6d7f91" : "#e8f0f8" }
                                Label { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: "›"; size: 20; color: "#6d7f91" }
                                MouseArea { objectName: "drop-" + job.index + "-" + drop.index; anchors.fill: parent; onClicked: Bridge.showBlueprint(drop.modelData.name) } } } } }
                Repeater { model: job.goals
                    Row { id: goal; required property var modelData; width: body.width; spacing: 10
                        Label { width: 18; text: goal.modelData.done ? "✓" : goal.modelData.failed ? "✕" : "›"; size: 18; color: goal.modelData.done ? "#5ed68a" : goal.modelData.failed ? "#e86a6a" : job.tone }
                        Label { width: parent.width - 28; text: goal.modelData.text; size: panel.compact ? 17 : 18; color: goal.modelData.done ? "#6d7f91" : "#dbe6f0"; wrapMode: Text.WordWrap; maximumLineCount: panel.compact ? 1 : 2 } } }
                Bar { width: parent.width; visible: !panel.compact && job.m.total > 0; height: 7; segments: Math.min(20, job.m.total * 4); value: job.m.done / Math.max(1, job.m.total); fill: job.tone }
                Item { visible: !panel.compact; width: parent.width; height: 46
                    Column { Label { text: job.m.paidBefore ? "PAID LAST TIME" : "PAY"; size: 13; color: "#6d7f91"; font.letterSpacing: 1.2 }
                        Label { objectName: "pay-" + job.index; text: job.pay || "See the contract in game"; size: job.pay ? 24 : 17; font.weight: job.pay ? Font.Bold : Font.Normal; color: job.pay ? "#e8f0f8" : "#8294a6" } }
                    Column { visible: job.remaining >= 0; anchors.right: parent.right; Label { anchors.right: parent.right; text: "TIME LEFT"; size: 13; color: "#6d7f91"; font.letterSpacing: 1.2 }
                        Label { anchors.right: parent.right; text: F.clock(job.remaining); size: 24; font.weight: Font.Bold; color: job.remaining < 600 ? "#e86a6a" : "#e8f0f8" } } }
                Label { visible: panel.compact && text; width: parent.width; size: 16; color: job.remaining >= 0 && job.remaining < 600 ? "#e86a6a" : "#a8b8c8"
                    text: [job.pay, job.m.missing ? job.m.missing + (job.m.missing > 1 ? " blueprints to get" : " blueprint to get") : "", job.remaining >= 0 ? F.clock(job.remaining) + " left" : ""].filter(Boolean).join("  ·  ") }
            }
        }
    }
    Label { visible: list.count === 0; width: parent.width; wrapMode: Text.WordWrap; text: "No active contract"; size: 20; color: "#6d7f91" }
}
