import QtQuick

// Texte d'horloge dont chaque caractère qui change glisse vers le haut et laisse monter le
// suivant, avec un léger rebond, comme les chiffres de l'écran verrouillé d'iOS. La largeur suit
// en douceur (un « 1 » est plus étroit qu'un « 4 ») : l'heure se recentre toute seule.
Row {
    id: r

    property string texte
    property string famille: ""
    property int graisse: Font.Bold
    property real taille: 100
    property color couleur: "white"
    property int rendu: Text.NativeRendering
    property int duree: 650 // en ms
    property real course: 0.13 // hauteur du glissement, en part de la taille du texte

    // un caractère vient de changer (pas au premier affichage)
    signal change()

    Repeater {
        model: r.texte.length

        Item {
            id: rl
            required property int index
            readonly property string caractere: r.texte.charAt(index)
            property string ancien: ""
            property string montre: ""
            property real avance: 1 // 0 au début du passage, 1 à la fin
            property real fondu: 1

            width: actuel.implicitWidth
            height: actuel.implicitHeight
            Behavior on width {
                enabled: rl.ancien !== ""
                NumberAnimation { duration: r.duree; easing.type: Easing.OutCubic }
            }

            onCaractereChanged: {
                if (montre === "" || caractere === montre)
                    return;
                ancien = montre;
                montre = caractere;
                passage.restart();
                r.change();
            }
            Component.onCompleted: montre = caractere // premier affichage : sans animation

            ParallelAnimation {
                id: passage
                NumberAnimation { target: rl; property: "avance"; from: 0; to: 1; duration: r.duree; easing.type: Easing.OutBack; easing.overshoot: 1.4 }
                NumberAnimation { target: rl; property: "fondu"; from: 0; to: 1; duration: r.duree * 0.7; easing.type: Easing.OutQuad }
            }

            component Car: Text {
                anchors.horizontalCenter: parent.horizontalCenter
                textFormat: Text.PlainText
                renderType: r.rendu
                color: r.couleur
                font { family: r.famille; weight: r.graisse; pixelSize: r.taille }
            }
            Car {
                text: rl.ancien
                y: -rl.avance * r.course * r.taille
                opacity: 1 - rl.fondu
                scale: 1 - 0.08 * rl.avance
                visible: opacity > 0.01
            }
            Car {
                id: actuel
                text: rl.montre
                y: (1 - rl.avance) * r.course * r.taille
                opacity: rl.fondu
                scale: 0.92 + 0.08 * rl.avance
            }
        }
    }
}
