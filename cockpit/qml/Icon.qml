import QtQuick
// Small line drawings on a 24 x 24 grid.
Canvas {
    id: icon
    property string name: ""
    property color tone: "#4fd1e0"
    readonly property var shapes: ({
        person: "M12 3 a3 3 0 1 0 0.01 0 M5 21 v-6 l3 -4 h8 l3 4 v6",
        drop: "M12 3 L6.5 12 a6.5 6.5 0 1 0 11 0 Z",
        food: "M7 3 v7 M4 3 v5 l3 2 l3 -2 v-5 M7 10 v11 M17 21 v-18 l-3 4 v7 h3",
        tank: "M8 8 h8 v13 h-8 Z M10 8 v-3 h4 v3 M8 13 h8",
        heat: "M10 14 v-10 h4 v10 a4 4 0 1 1 -4 0 M12 9 v8",
        air: "M3 9 h12 l3 -3 M3 13 h17 M3 17 h10 l3 3",
        down: "M12 3 v13 M7 11 l5 5 l5 -5 M4 21 h16",
        rays: "M12 9 v6 M9 12 h6 M12 2 v3 M12 19 v3 M2 12 h3 M19 12 h3 M5 5 l2 2 M17 17 l2 2 M19 5 l-2 2 M7 17 l-2 2",
        shield: "M12 3 L20 6 v6 L12 21 L4 12 v-6 Z",
        list: "M4 6 h2 M9 6 h11 M4 12 h2 M9 12 h11 M4 18 h2 M9 18 h11",
        board: "M6 5 h12 v16 h-12 Z M9 5 v-2 h6 v2 M9 11 h6 M9 15 h6",
        hand: "M4 12 h5 l3 -8 l3 16 l2 -8 h3",
        chevrons: "M5 12 l7 -7 l7 7 M5 19 l7 -7 l7 7",
        hill: "M2 20 L9 7 L13 14 L16 10 L22 20 Z",
        compass: "M12 2 L16 12 L12 22 L8 12 Z M8 12 h8",
        updown: "M12 3 v18 M7 8 l5 -5 l5 5 M7 16 l5 5 l5 -5",
        dial: "M4 18 L4 12 L8 6 L16 6 L20 12 L20 18 M12 17 L16 10",
        bolt: "M13 2 L5 14 h6 l-1 8 L19 10 h-6 Z",
        fuel: "M5 21 v-18 h9 v18 Z M5 10 h9 M14 8 l4 3 v8 h2 v-10",
        sliders: "M4 7 h9 M17 7 h3 M15 4 v6 M4 17 h3 M11 17 h9 M9 14 v6",
        rock: "M8 4 L17 5 L21 13 L15 20 L6 19 L3 11 Z M8 4 L11 12 L21 13 M11 12 L6 19",
        target: "M12 5 L19 12 L12 19 L5 12 Z M12 2 v4 M12 18 v4 M2 12 h4 M18 12 h4",
        crate: "M4 7 L12 3 L20 7 V17 L12 21 L4 17 Z M4 7 L12 11 L20 7 M12 11 V21" })
    width: 22; height: 22
    onToneChanged: requestPaint()
    onNameChanged: requestPaint()
    onPaint: {
        var c = getContext("2d"); c.reset()
        if (!shapes[name]) return
        c.scale(width / 24, height / 24); c.lineWidth = 1.9; c.lineJoin = "round"; c.lineCap = "round"; c.strokeStyle = tone
        c.path = shapes[name]; c.stroke()
    }
}
