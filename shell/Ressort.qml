import QtQuick

// Animation à ressort, réglée comme celles de SwiftUI (iOS 17 à 26) : une durée perçue et un rebond.
//   doux    : rebond 0    (.smooth)
//   vif     : rebond 0.15 (.snappy)
//   rebondi : rebond 0.3  (.bouncy)
// Comme les ressorts d'Apple, elle repart de la vitesse en cours quand la cible change en route :
// un survol interrompu ou un appui relâché tôt restent fluides.
//
// SpringAnimation avance par pas de 16 ms : vitesse = vitesse × (1 − amortissement)
// + raideur × écart, puis position += vitesse × 0,016. Les deux réglages ci-dessous donnent
// à chaque pas exactement la décroissance et la fréquence du ressort d'Apple
// (pulsation w = 2π / durée, amortissement relatif z = 1 − rebond). Mesuré : même dépassement
// qu'iOS (4,6 % pour « rebondi ») et 90 % du trajet atteints au même instant.
//
// Exemple : Behavior on scale { Ressort { duree: 0.35; rebond: 0.3 } }
SpringAnimation {
    property real duree: 0.5
    property real rebond: 0.15

    readonly property real _pas: 0.016
    readonly property real _w: 2 * Math.PI / Math.max(0.05, duree)
    readonly property real _z: 1 - Math.min(0.95, Math.max(0, rebond))
    readonly property real _amorti: Math.exp(-_z * _w * _pas)
    readonly property real _wd: _w * Math.sqrt(Math.max(0, 1 - _z * _z))

    damping: 1 - _amorti * _amorti
    spring: (1 + _amorti * _amorti - 2 * _amorti * Math.cos(_wd * _pas)) / _pas
    epsilon: 0.001
}
