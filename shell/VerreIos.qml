import QtQuick
import QtQuick.Effects

// Verre liquide d'iOS 26, pour le dock, le centre de contrôle et les boutons.
// Ce qui est derrière (le fond d'écran, cadré exactement comme le vrai) est un peu flouté, puis
// passe par shaders/verre-ios.frag : lentille au bord, dispersion, reflets qui suivent le pointeur,
// lumière qui part du point d'appui, apparition par la lentille plutôt qu'en fondu.
//
// Comme sur iOS, un grand verre est plus « épais » : bord bombé plus large, lumière plus déviée,
// ombre plus profonde. Les petits verres passent d'un coup du clair au sombre selon le fond ;
// les grands s'adaptent en douceur.
//
// Exemple : VerreIos { width: 64; height: 64; place: Qt.rect(x, y, Screen.width, Screen.height); presse: zone.pressed }
// Pour qu'un bouton gonfle sous le doigt et rebondisse au relâché comme sur iOS : scale: 1 + 0.12 * verre.appui
Item {
    id: v

    // Position de ce verre à l'écran (x, y), puis taille de l'écran (width, height)
    property rect place: Qt.rect(0, 0, 0, 0)
    // Image derrière le verre : le fond d'écran (pour une vidéo, son image fixe)
    property string image: Tokimy.fondFixe || Tokimy.fond
    // Ou un élément de la taille de l'écran à mettre derrière (une capture, par exemple) : il remplace l'image
    property Item source: null

    readonly property real cote: Math.min(width, height)
    property real rayon: cote / 2
    property real biseau: Math.max(6, Math.min(30, cote * 0.3))
    property real epaisseur: Math.max(5, Math.min(22, cote * 0.2))
    property real dispersion: 0.7
    property real flou: Math.max(4, Math.min(12, cote * 0.12)) // en pixels
    property color teinte: "transparent" // à réserver aux actions principales, comme sur iOS
    property bool ombre: true

    // Montré ou non : le verre apparaît en se mettant à courber la lumière
    property bool montre: true
    property real materialise: montre ? 1 : 0
    Behavior on materialise { Ressort { duree: 0.45; rebond: 0 } }

    // Appui : le verre s'illumine depuis le point touché, puis revient en rebondissant
    property bool presse: false
    property point appuiPos: Qt.point(width / 2, height / 2)
    property real appui: presse ? 1 : 0
    Behavior on appui { Ressort { duree: v.presse ? 0.22 : 0.5; rebond: v.presse ? 0 : 0.3 } }

    // Clair ou sombre, d'après le fond derrière le verre (0 : clair, 1 : sombre)
    readonly property real clarteFond: place.width > 0 && !source
        ? Tokimy.clarte(place.x / place.width, place.y / place.height, width / place.width, height / place.height, place.width / Math.max(1, place.height))
        : 0.2
    readonly property bool petit: cote < 90
    property real sombre: petit ? (clarteFond < 0.55 ? 1 : 0) : Math.max(0, Math.min(1, (0.68 - clarteFond) / 0.3))
    Behavior on sombre { Ressort { duree: 0.5; rebond: 0 } }
    // Couleur du contenu posé dessus
    readonly property color encre: sombre > 0.5 ? "#f5f5f7" : "#1d1d1f"
    readonly property color encre2: sombre > 0.5 ? Qt.rgba(0.96, 0.96, 0.97, 0.62) : Qt.rgba(0.11, 0.11, 0.12, 0.6)

    // Reflets : la lumière vient d'en haut à gauche ; elle suit le pointeur quand il survole le verre
    property bool lumiereSuit: true
    property real eclat: survol.hovered ? 1.3 : 1
    Behavior on eclat { Ressort { duree: 0.4; rebond: 0 } }
    HoverHandler { id: survol; enabled: v.lumiereSuit }
    property real lx: survol.hovered ? Math.max(-1, Math.min(1, (survol.point.position.x - width / 2) / Math.max(1, width / 2))) - 0.16 : -0.45
    property real ly: survol.hovered ? Math.max(-1, Math.min(1, (survol.point.position.y - height / 2) / Math.max(1, height / 2))) - 0.35 : -1
    Behavior on lx { Ressort { duree: 0.6; rebond: 0 } }
    Behavior on ly { Ressort { duree: 0.6; rebond: 0 } }

    // De quoi prendre le fond juste à côté de la forme (la lentille va le chercher), plus le flou
    readonly property real marge: Math.ceil(epaisseur * 1.4 + flou * 2 + 4)
    readonly property bool dessinable: width > 0 && height > 0
    readonly property bool dessine: dessinable && materialise > 0.001

    RectangularShadow {
        anchors.fill: parent
        visible: v.ombre && v.dessine
        radius: Math.min(v.rayon, v.cote / 2)
        offset.y: Math.round(2 + v.cote * 0.06)
        blur: 8 + v.cote * 0.3
        color: Qt.rgba(0, 0, 0, (0.1 + Math.min(0.14, v.cote / 700)) * Math.min(1, v.materialise))
    }

    Item {
        id: derriere
        x: -v.marge
        y: -v.marge
        width: v.width + 2 * v.marge
        height: v.height + 2 * v.marge
        visible: false
        clip: true
        layer.enabled: v.dessinable
        // Sans fond connu : une matière unie
        Rectangle { anchors.fill: parent; color: v.sombre > 0.5 ? "#2b2c31" : "#d7d8dc" }
        Image {
            visible: !v.source
            x: v.marge - v.place.x
            y: v.marge - v.place.y
            width: v.place.width
            height: v.place.height
            // chemin encodé : un « # » ou un « ? » dans le nom ne coupe pas l'adresse
            source: v.image && !v.source && v.place.width > 0 ? `file://${v.image.split("/").map(encodeURIComponent).join("/")}` : ""
            sourceSize.width: 1920
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
        }
        ShaderEffectSource {
            anchors.fill: parent
            visible: !!v.source
            sourceItem: v.source
            sourceRect: Qt.rect(v.place.x - v.marge, v.place.y - v.marge, width, height)
        }
    }
    MultiEffect {
        id: floute
        anchors.fill: derriere
        source: derriere
        visible: false
        layer.enabled: v.dessinable
        blurEnabled: v.flou > 0
        blurMax: 32
        blur: Math.min(1, v.flou / 32)
        autoPaddingEnabled: false
    }
    ShaderEffect {
        anchors.fill: derriere
        visible: v.dessine
        fragmentShader: "shaders/verre-ios.frag.qsb"
        property var fond: floute
        property vector2d taille: Qt.vector2d(width, height)
        property real marge: v.marge
        property real rayon: Math.min(v.rayon, v.cote / 2)
        property real biseau: v.biseau
        property real epaisseur: v.epaisseur
        property real dispersion: v.dispersion
        property real materialise: v.materialise
        property vector4d teinte: Qt.vector4d(v.teinte.r, v.teinte.g, v.teinte.b, v.teinte.a)
        property real sombre: v.sombre
        property vector2d lumiere: Qt.vector2d(v.lx, v.ly)
        property real eclat: v.eclat
        property vector2d appuiPos: Qt.vector2d(v.appuiPos.x + v.marge, v.appuiPos.y + v.marge)
        property real appui: Math.max(0, v.appui) // le rebond du relâché ne doit pas assombrir
    }
}
