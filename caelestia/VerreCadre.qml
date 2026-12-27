import QtQuick

// Verre liquide pour le cadre de Caelestia (barre, bord, panneaux), façon iOS 26. Activé depuis
// Tokimy, qui écrit dans ~/.local/state/caelestia/verre-liquide.
// S'utilise comme effet du calque qui dessine le cadre (layer.effect, avec layer.mipmap) : la forme
// y est dessinée en blanc, et ce composant la remplit de verre (voir verre-cadre.frag).
Item {
    id: v

    property var source // le calque du cadre, donné par layer.effect

    // Le fond d'écran derrière le verre : une Image avec layer.mipmap, gardée chargée à côté pour
    // rallumer le verre sans attendre ; fondPret : elle a une image à montrer
    property Item fond: null
    property bool fondPret: false
    property real prog: 1 // 0 : le cadre d'origine, 1 : le verre
    // Épaisseur du cadre : la barre à gauche, le bord ailleurs ; arrondi des coins intérieurs
    property real gauche: 60
    property real haut: 10
    property real droite: 10
    property real bas: 10
    property real rayon: 25
    property color surface: "#1c1b1f" // couleur de surface du thème ; son alpha : l'opacité du cadre d'origine
    property bool clair: false
    property real ombre: 0.24 // ombre du verre
    property real ombreOrigine: 0.7 // ombre du cadre d'origine

    // Sans fond d'écran : une couleur unie
    Rectangle {
        id: uni
        anchors.fill: parent
        visible: false
        layer.enabled: !v.fondPret
        layer.mipmap: true
        layer.smooth: true
        color: Qt.rgba(v.surface.r, v.surface.g, v.surface.b, 1)
    }

    ShaderEffect {
        anchors.fill: parent
        fragmentShader: "verre-cadre.frag.qsb"
        property var forme: v.source
        property var fond: v.fondPret && v.fond ? v.fond : uni
        property vector2d taille: Qt.vector2d(width, height)
        property vector4d bords: Qt.vector4d(v.gauche, v.haut, v.droite, v.bas)
        property real rayon: v.rayon
        property real biseau: 30
        property real epaisseur: 26
        property real dispersion: 0.8
        property vector4d surface: Qt.vector4d(v.surface.r, v.surface.g, v.surface.b, v.surface.a)
        property real clair: v.clair ? 1 : 0
        property vector2d lumiere: Qt.vector2d(0.5, -1)
        property real ombre: v.ombre
        property real ombreOrigine: v.ombreOrigine
        property real flou: 6
        property real flouPanneau: 14
        property real prog: v.prog
    }
}
