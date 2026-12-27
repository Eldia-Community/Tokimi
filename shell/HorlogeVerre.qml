import QtQuick
import QtQuick.Effects

// Horloge en verre liquide, comme l'écran verrouillé d'iOS 26 et de macOS Tahoe : des chiffres
// en verre épais aux bords arrondis, qui courbent le fond d'écran (voir shaders/verre-liquide.frag).
// Quand l'heure change, chaque chiffre qui change glisse vers le haut et laisse monter le suivant
// (voir Roulant.qml), et un reflet traverse le verre. La couleur choisie colore la date et,
// légèrement, le verre.
Item {
    id: h

    // Remplis par Hote.qml
    property real u: 1
    property color teinte: "white"
    property string police: ""
    property bool ombreLignes: true // ombre dessinée ici : celle de Hote.qml ternirait le verre
    property rect place: Qt.rect(0, 0, 0, 0) // position du widget à l'écran, puis taille de l'écran

    property string heures: Tokimy.heures
    property string minutes: Tokimy.minutes

    readonly property real marge: 44 * u // le relief et l'ombre débordent des chiffres
    readonly property real flouRelief: Math.max(8, Math.min(72, Math.round(22 * u))) // largeur du bord arrondi
    readonly property bool flou: Tokimy.fond !== "" && !Tokimy.fondAnime && place.width > 0
    // le verre tire vers la couleur choisie, sans jamais perdre sa transparence
    readonly property color verreCouleur: Qt.tint("#ffffff", Qt.rgba(teinte.r, teinte.g, teinte.b, 0.22))

    implicitWidth: Math.max(date.width, zone.width)
    implicitHeight: zone.y + zone.height

    Txt {
        id: date
        anchors.horizontalCenter: parent.horizontalCenter
        text: Tokimy.jour
        color: h.teinte
        font { family: h.police; weight: Font.DemiBold; pixelSize: 34 * h.u }
        layer.enabled: h.ombreLignes
        layer.effect: Ombre { teinte: h.teinte }
    }

    // Reflet qui traverse le verre quand l'heure change (un seul à la fois)
    property real eclat: 0
    function eclater(): void {
        if (!balayage.running)
            balayage.restart();
    }
    NumberAnimation {
        id: balayage
        target: h
        property: "eclat"
        from: 0.001
        to: 1
        duration: 1100
        easing.type: Easing.InOutSine
        onFinished: h.eclat = 0
    }

    Item {
        id: zone
        anchors.horizontalCenter: parent.horizontalCenter
        y: date.height - 34 * h.u
        width: chiffres.width + 2 * h.marge
        height: chiffres.height + 2 * h.marge

        // Forme des chiffres, sans couleur : sert de masque et de relief
        Item {
            id: forme
            anchors.fill: parent
            visible: false
            layer.enabled: true
            Row {
                id: chiffres
                anchors.centerIn: parent
                spacing: 18 * h.u
                component Groupe: Roulant {
                    famille: h.police
                    taille: 300 * h.u
                    spacing: -6 * h.u // serrés comme le texte d'origine
                    rendu: Text.QtRendering // bords lisses à cette taille, pour un relief régulier
                    onChange: h.eclater()
                }
                Groupe { texte: h.heures }
                Groupe { texte: h.minutes }
            }
        }
        // Le relief : la forme floutée, plus haute au cœur des chiffres qu'à leurs bords.
        // Gardé en demi-flottants : la pente reste douce, sans marches sur le reflet.
        MultiEffect {
            id: relief
            anchors.fill: parent
            source: forme
            autoPaddingEnabled: false // même taille que la forme : les deux se superposent pixel à pixel
            blurEnabled: true
            blur: 1
            blurMax: h.flouRelief
            visible: false
            layer.enabled: true
            layer.format: ShaderEffectSource.RGBA16F
        }

        // Le morceau de fond d'écran qui est derrière, cadré comme le fond lui-même
        Item {
            id: derriere
            anchors.fill: parent
            visible: false
            clip: true
            layer.enabled: true
            Image {
                x: -(h.place.x + zone.x)
                y: -(h.place.y + zone.y)
                width: h.place.width
                height: h.place.height
                source: h.flou ? `file://${Tokimy.fond.split("/").map(encodeURIComponent).join("/")}` : ""
                sourceSize.width: 2560
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
            }
        }
        MultiEffect {
            id: fondFlou
            anchors.fill: parent
            source: derriere
            autoPaddingEnabled: false
            blurEnabled: true
            blur: 0.5 // verre un peu dépoli : le fond se devine, les chiffres restent lisibles
            blurMax: 32
            saturation: 0.25
            visible: false
            layer.enabled: true
        }

        // Ombre douce sous le verre, pour le détacher du fond
        MultiEffect {
            anchors.fill: parent
            visible: h.ombreLignes
            source: forme
            autoPaddingEnabled: false
            maskEnabled: true // l'ombre seule, autour : jamais sous le verre
            maskSource: forme
            maskInverted: true
            shadowEnabled: true
            shadowColor: "black"
            shadowOpacity: 0.26
            shadowBlur: 1
            shadowVerticalOffset: 10 * h.u
        }

        ShaderEffect {
            anchors.fill: parent
            property var fond: fondFlou
            property var relief: relief
            property var forme: forme
            property vector2d pas: Qt.vector2d(1 / Math.max(1, width), 1 / Math.max(1, height))
            property real pente: h.flouRelief * 0.9
            property real refraction: 30 * h.u
            property real avecFond: h.flou ? 1 : 0
            property color teinteVerre: h.verreCouleur
            property vector2d lumiere: Qt.vector2d(-0.45, -0.9)
            property real eclat: h.eclat
            fragmentShader: Qt.resolvedUrl("shaders/verre-liquide.frag.qsb")
            // Gardé en mémoire : le verre n'est recalculé que quand l'heure ou le reflet change,
            // pas à chaque image redessinée ailleurs sur le bureau (paroles, visualiseur…)
            layer.enabled: true
        }
    }
}
