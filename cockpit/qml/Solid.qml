import QtQuick
import QtQuick3D
// A hologram. The camera matches the projection the ring and floor are drawn with.
View3D {
    id: view
    property alias geometry: model.geometry
    property alias spin: model.eulerRotation
    property alias lift: model.y
    property real tilt: 48              // degrees, looking down
    property real distance: 520
    property real unit: 1               // pixels for one unit of the model at its middle
    property real middle: 0.5           // how far down the model's middle is
    property size panel: Qt.size(17, 30)
    property real seam: 1               // how strongly the hull panels show
    property real upright: 0            // 1: panels run up, not back
    property real worn: 0
    property real power: 1
    property real pulse: 0
    property real now: 0
    property real low: -35              // where the sweep of light starts and ends
    property real high: 45
    property color glass: "#c8f6ff"
    environment: SceneEnvironment {
        backgroundMode: SceneEnvironment.Transparent
        antialiasingMode: SceneEnvironment.MSAA; antialiasingQuality: SceneEnvironment.High
        tonemapMode: SceneEnvironment.TonemapModeNone
    }
    PerspectiveCamera {
        readonly property real rad: view.tilt * Math.PI / 180
        readonly property real down: (view.middle - 0.5) * view.height / view.unit * 100
        position: Qt.vector3d(0, view.distance * Math.sin(rad) + down * Math.cos(rad), view.distance * Math.cos(rad) - down * Math.sin(rad))
        eulerRotation.x: -view.tilt
        fieldOfView: 2 * Math.atan(view.height * 50 / view.unit / view.distance) * 180 / Math.PI
        clipNear: 50; clipFar: 2000
    }
    Model {
        id: model
        materials: CustomMaterial {
            property size panelSize: view.panel
            property vector2d panel: Qt.vector2d(panelSize.width, panelSize.height)
            property real worn: view.worn
            property real upright: view.upright
            property real seam: view.seam
            property real power: view.power
            property real pulse: view.pulse
            property real now: view.now
            property real low: view.low
            property real high: view.high
            property color glass: view.glass
            shadingMode: CustomMaterial.Shaded      // but there are no lamps
            // Only the nearest surface shows, not the parts inside.
            depthDrawMode: Material.OpaquePrePassDepthDraw
            sourceBlend: CustomMaterial.One; destinationBlend: CustomMaterial.OneMinusSrcAlpha
            vertexShader: "shaders/solid.vert"; fragmentShader: "shaders/solid.frag"
        }
    }
}
