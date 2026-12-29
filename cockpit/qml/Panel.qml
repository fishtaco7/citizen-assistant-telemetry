import QtQuick
Rectangle {
    id: panel
    property string title: ""
    property string note: ""
    property color accent: "#4fd1e0"
    property color noteColor: "#6d7f91"
    property string icon: ({ YOU: "person", FLIGHT: "chevrons", SURROUNDINGS: "air", "WHAT HAPPENED": "list", OXYGEN: "tank", FOOD: "food", WATER: "drop", BODY: "heat", OUTSIDE: "heat", AIR: "air", GRAVITY: "down", RADIATION: "rays",
        STATUS: "shield", "EVENT LOG": "list", "ACTIVE CONTRACTS": "board", CONTRACTS: "board", "SUIT & EMOTES": "hand", SPEED: "chevrons", ALTITUDE: "hill", HEADING: "compass", CLIMB: "updown", "G-FORCE": "dial",
        "POWER MANAGEMENT": "bolt", FUEL: "fuel", ROUTES: "crate", "THIS RUN": "compass", "THIS CONTRACT": "board", "YOUR RUN": "sliders", NOTES: "list", "QUICK NOTES": "hand", "FLIGHT SETTINGS": "sliders", "WHAT IT IS": "rock", "CAN YOU BREAK IT?": "bolt", SIGNATURES: "target", "WHERE TO MINE": "hill", "ORE FINDER": "target", "TOP LOCATIONS": "hill", "ON NYX I": "compass", "REFINERY BONUS": "crate", "WHAT TO BRING": "sliders", "ON BOARD": "crate",
        BLUEPRINTS: "board", CALCULATOR: "sliders", WARNINGS: "rays", WEAPONS: "target", NAVIGATION: "compass", "MY BUTTONS": "sliders", LANDED: "down" })[title] || ""
    default property alias content: body.data
    color: "#07101a"; radius: 5
    border { width: 1; color: Qt.alpha(accent, 0.24) }
    // A lit corner, so panels read as instruments and not as boxes.
    Rectangle { width: 34; height: 2; color: panel.accent; opacity: 0.8; visible: panel.title }
    Rectangle { width: 2; height: 18; color: panel.accent; opacity: 0.8; visible: panel.title }
    Icon { x: 15; y: 13; name: panel.icon; tone: panel.accent; visible: panel.icon }
    Label { x: panel.icon ? 46 : 16; y: 13; text: panel.title; size: 18; font.letterSpacing: 1.6; font.weight: Font.Bold; color: "#e2ecf5" }
    Label { anchors { right: parent.right; rightMargin: 16 } y: 14; text: panel.note; size: 17; color: panel.noteColor }
    Item { id: body; anchors { fill: parent; margins: 16; topMargin: panel.title ? 48 : 16 } }
}
