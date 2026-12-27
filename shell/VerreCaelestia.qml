// Verre liquide pour le cadre de Caelestia (Réglages › Caelestia) : sa barre, son bord et ses panneaux
// deviennent du verre. scripts/caelestia_verre.py l'installe dans Caelestia (en gardant une copie de son
// fichier) puis l'allume ou l'éteint ; Caelestia suit le fichier ~/.local/state/caelestia/verre-liquide.
pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: c

    readonly property string script: `${Quickshell.shellDir}/../scripts/caelestia_verre.py`
    property bool lu: false
    property bool caelestia: false     // Caelestia est dans ~/.config/quickshell/caelestia
    property bool prisEnCharge: true   // son fichier a les repères attendus
    property bool installe: false
    property bool aJour: true          // le verre installé est celui de cette version de Tokimy
    property bool actif: false
    property bool enCours: false
    property string erreur: ""         // "", "caelestia", "version", "sauvegarde", "chargement" ou "relance"

    // Derrière le cadre : le fond d'écran de Caelestia, sauf pendant un fond animé de Tokimy (son image fixe)
    readonly property string image: Tokimy.fondVideo ? Tokimy.fondFixe : ""
    // seulement l'image, dans le fichier que suit Caelestia : rien n'est installé ni relancé
    onImageChanged: if (actif) lancer(["image", image])

    Component.onCompleted: lire()

    function lire(): void { lancer(["etat"]); }
    function basculer(v: bool): void {
        actif = v;
        lancer(v ? ["activer", image] : ["desactiver"]);
    }
    function retirer(): void { lancer(["retirer"]); }
    // un verre d'une version plus ancienne de Tokimy : réinstallé, puis allumé (Caelestia est relancé)
    function mettreAJour(): void {
        actif = true;
        lancer(["activer", image]);
    }

    // Une commande à la fois ; une demande arrivée pendant ce temps passe juste après
    property var suivante: null
    function lancer(args: var): void {
        if (proc.running) {
            suivante = args;
            return;
        }
        enCours = args[0] !== "etat";
        proc.command = ["python3", script].concat(args);
        proc.running = true;
    }

    Process {
        id: proc
        stdout: StdioCollector {
            id: sortie
            onStreamFinished: {
                let v = null;
                try { v = JSON.parse(sortie.text); } catch (e) { return; }
                c.caelestia = v.caelestia === true;
                c.prisEnCharge = v.prisEnCharge !== false;
                c.installe = v.installe === true;
                c.aJour = v.aJour !== false;
                c.actif = v.actif === true;
                c.erreur = v.erreur ?? "";
                c.lu = true;
                // fond animé lancé ou arrêté pendant que Tokimy était fermé : l'image derrière le verre suit
                if (c.actif && (v.image ?? "") !== c.image)
                    c.lancer(["image", c.image]);
            }
        }
        onExited: {
            c.enCours = false;
            if (c.suivante) {
                const s = c.suivante;
                c.suivante = null;
                c.lancer(s);
            }
        }
    }
}
