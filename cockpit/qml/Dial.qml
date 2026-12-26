import QtQuick
// A three-quarter ring of ticks that light up with the value.
Canvas {
    id: dial
    property real value: 0
    property string word: ""
    property color tone: "#4fd1e0"
    readonly property int lit: Math.round(Math.max(0, Math.min(1, value)) * 36)     // drawn again only when a tick changes
    onLitChanged: requestPaint()
    onToneChanged: requestPaint()
    onPaint: {
        var c = getContext("2d"), r = Math.min(width, height) / 2 - 4; c.reset(); c.translate(width / 2, height / 2)
        for (var i = 0; i < 36; i++) {
            var a = Math.PI * (0.75 + 1.5 * i / 35), inner = r - (i % 7 ? 11 : 17)
            c.beginPath(); c.lineWidth = 3; c.strokeStyle = i < lit ? tone : "#1a2834"
            c.moveTo(Math.cos(a) * inner, Math.sin(a) * inner); c.lineTo(Math.cos(a) * r, Math.sin(a) * r); c.stroke()
        }
    }
    Icon { anchors.centerIn: parent; width: 34; height: 34; name: "chevrons"; tone: dial.tone; visible: !dial.word }
    Label { anchors.centerIn: parent; text: dial.word; size: 20; font.weight: Font.Bold; color: dial.tone }
}
