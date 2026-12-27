import QtQuick

// Verre liquide pour le cadre de Caelestia (barre, bord, panneaux). Activé depuis Tokimy, qui écrit
// « true » dans ~/.local/state/caelestia/verre-liquide.
// S'utilise comme effet du calque qui dessine le cadre (layer.effect, avec layer.mipmap) : la forme
// y est dessinée en blanc, et ce composant la remplit de verre (voir verre-cadre.frag).
Item {
    id: v

    property var source // le calque du cadre, donné par layer.effect

    property string fondEcran: "" // chemin du fond d'écran
    // Épaisseur du cadre : la barre à gauche, le bord ailleurs ; arrondi des coins intérieurs
    property real gauche: 60
    property real haut: 10
    property real droite: 10
    property real bas: 10
    property real rayon: 25
    property color surface: "#1c1b1f" // couleur de surface du thème de Caelestia
    property bool clair: false
    property real ombre: 0.24

    Image {
        id: image
        anchors.fill: parent
        visible: false
        // chemin encodé : un « # » ou un « ? » dans le nom ne coupe pas l'adresse
        source: v.fondEcran ? `file://${v.fondEcran.split("/").map(encodeURIComponent).join("/")}` : ""
        sourceSize.width: 1920
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        // le shader floute en lisant une version réduite : il lui faut les mipmaps du calque
        layer.enabled: true
        layer.mipmap: true
        layer.smooth: true
    }
    // Sans fond d'écran : une couleur unie
    Rectangle {
        id: uni
        anchors.fill: parent
        visible: false
        layer.enabled: image.status !== Image.Ready
        layer.mipmap: true
        layer.smooth: true
        color: v.surface
    }

    ShaderEffect {
        anchors.fill: parent
        fragmentShader: "verre-cadre.frag.qsb"
        property var forme: v.source
        property var fond: image.status === Image.Ready ? image : uni
        property vector2d taille: Qt.vector2d(width, height)
        property vector4d bords: Qt.vector4d(v.gauche, v.haut, v.droite, v.bas)
        property real rayon: v.rayon
        property real biseau: 16
        property real epaisseur: 18
        property real dispersion: 0.7
        property vector4d voile: Qt.vector4d(v.surface.r, v.surface.g, v.surface.b, v.clair ? 0.3 : 0.38)
        property vector4d voilePanneau: Qt.vector4d(v.surface.r, v.surface.g, v.surface.b, v.clair ? 0.62 : 0.7)
        property real clair: v.clair ? 1 : 0
        property vector2d lumiere: Qt.vector2d(-0.45, -1)
        property real ombre: v.ombre
        property real flou: 12
    }
}
