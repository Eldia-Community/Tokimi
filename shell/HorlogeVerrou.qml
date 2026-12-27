import QtQuick

Column {
    id: h
    property real u: 1
    property color teinte: "white"
    property string police: ""
    spacing: -20 * u

    Txt {
        anchors.horizontalCenter: parent.horizontalCenter
        text: Tokimy.jour
        color: h.teinte
        opacity: 0.9
        font { family: h.police; weight: Font.DemiBold; pixelSize: 32 * h.u }
    }
    // les chiffres qui changent glissent vers le haut, comme sur l'écran verrouillé d'iOS
    Roulant {
        anchors.horizontalCenter: parent.horizontalCenter
        texte: `${Tokimy.heures}:${Tokimy.minutes}`
        couleur: h.teinte
        famille: h.police
        taille: 210 * h.u
        spacing: -4 * h.u
    }
}
