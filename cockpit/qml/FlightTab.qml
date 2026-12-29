import QtQuick
import QtQuick.Layouts
import "fmt.js" as F
// The ship, flying it, its power, and then your contracts and fuel.
RowLayout {
    id: tab
    spacing: 14
    readonly property var v: Bridge.vehicle
    readonly property var d: v.flight?.instruments || ({})
    readonly property bool onGround: !!v.flight?.state?.is_landed && Bridge.settings.service_card
    ShipCard { Layout.preferredWidth: 520; Layout.maximumWidth: 520; Layout.fillHeight: true }
    ColumnLayout {
        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 14
        ServicePanel { objectName: "servicePanel"; visible: tab.onGround; Layout.fillWidth: true; Layout.fillHeight: true }
        FlightPanel { visible: !tab.onGround; Layout.fillWidth: true; Layout.fillHeight: true }
    }
    PowerPanel { Layout.preferredWidth: 760; Layout.fillHeight: true }
    ColumnLayout {
        Layout.preferredWidth: 480; Layout.maximumWidth: 480; Layout.fillHeight: true; spacing: 14
        ContractPanel { objectName: "flightContracts"; Layout.fillWidth: true; Layout.fillHeight: true }
        Panel {
            Layout.fillWidth: true; Layout.preferredHeight: 132; title: "FUEL"
            Row {
                width: parent.width; spacing: 24
                Repeater {
                    model: [["HYDROGEN", "hydrogen_fuel"], ["QUANTUM", "quantum_fuel"]]
                    Item {
                        required property var modelData
                        readonly property var amount: tab.d[modelData[1]]
                        width: (parent.width - 24) / 2; height: 60
                        Label { text: modelData[0]; size: 17; color: "#8294a6"; anchors.baseline: left.baseline }
                        Label { id: left; anchors.right: parent.right; text: F.pct(parent.amount); size: 28; font.weight: Font.Bold }
                        Bar { y: 42; height: 8; width: parent.width; value: parent.amount ?? 0; fill: F.level(parent.amount ?? 0) }
                    }
                }
            }
        }
    }
}
