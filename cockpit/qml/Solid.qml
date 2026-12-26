import QtQuick
import QtQuick3D
import QtQuick3D.Helpers
// A lit model. The camera matches the projection the ring and floor are drawn with.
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
    property real worn: 0
    property real power: 1
    property real pulse: 0
    property color glass: "#2fb4dc"
    environment: SceneEnvironment {
        backgroundMode: SceneEnvironment.Transparent
        antialiasingMode: SceneEnvironment.MSAA; antialiasingQuality: SceneEnvironment.High
        tonemapMode: SceneEnvironment.TonemapModeFilmic
        // A made-up sky, only so that metal and glass have something to reflect.
        lightProbe: Texture { textureData: ProceduralSkyTextureData { skyTopColor: "#20303c"; skyHorizonColor: "#c4dbe6"; groundBottomColor: "#05080b"; groundHorizonColor: "#33444f"; sunEnergy: 3; textureQuality: ProceduralSkyTextureData.SkyTextureQualityLow } }
        probeExposure: 0.45
    }
    PerspectiveCamera {
        readonly property real rad: view.tilt * Math.PI / 180
        readonly property real down: (view.middle - 0.5) * view.height / view.unit * 100
        position: Qt.vector3d(0, view.distance * Math.sin(rad) + down * Math.cos(rad), view.distance * Math.cos(rad) - down * Math.sin(rad))
        eulerRotation.x: -view.tilt
        fieldOfView: 2 * Math.atan(view.height * 50 / view.unit / view.distance) * 180 / Math.PI
        clipNear: 50; clipFar: 2000
    }
    DirectionalLight { eulerRotation: Qt.vector3d(-52, -38, 0); brightness: 1.5; color: "#fff4e6" }
    DirectionalLight { eulerRotation: Qt.vector3d(-18, 60, 0); brightness: 0.35; color: "#7fc8ff" }
    DirectionalLight { eulerRotation: Qt.vector3d(-25, 170, 0); brightness: 0.6; color: "#5fd6ea" }
    Model {
        id: model
        materials: CustomMaterial {
            property size panelSize: view.panel
            property vector2d panel: Qt.vector2d(panelSize.width, panelSize.height)
            property real worn: view.worn
            property real seam: view.seam
            property real power: view.power
            property real pulse: view.pulse
            property color glass: view.glass
            property color edge: "#3fc4dc"
            shadingMode: CustomMaterial.Shaded
            vertexShader: "shaders/solid.vert"; fragmentShader: "shaders/solid.frag"
        }
    }
}
