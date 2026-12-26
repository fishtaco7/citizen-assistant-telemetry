import QtQuick
import QtQuick.Layouts
RowLayout {
    spacing: 14
    Repeater { model: 4; Mfd { required property int index; slot: index; Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 1 } }
}
