#!/usr/bin/env python3
"""Verre liquide pour le cadre de Caelestia : la barre, le bord et les panneaux (Réglages › Caelestia).

caelestia_verre.py etat             -> {"caelestia", "prisEnCharge", "installe", "actif", "image", "dossier"} (JSON)
caelestia_verre.py activer [image]  -> installe si besoin, puis allume le verre ; image : ce qui est derrière
                                       le cadre quand ce n'est pas le fond d'écran de Caelestia (l'image fixe
                                       d'un fond animé, par exemple)
caelestia_verre.py desactiver       -> éteint le verre : Caelestia reprend son apparence
caelestia_verre.py retirer          -> remet Caelestia comme avant (ContentWindow.qml restauré, fichiers retirés)

L'installation copie VerreCadre.qml et son shader (dossier caelestia/ de Tokimy) dans modules/drawers
de Caelestia, et ajoute à ContentWindow.qml de quoi remplir son cadre de verre quand le fichier
~/.local/state/caelestia/verre-liquide le demande. Une copie de ContentWindow.qml est gardée à côté
(ContentWindow.qml.avant-tokimy). Caelestia ne relit pas ses fichiers tout seul (watchFiles: false) :
après une installation ou un retrait, s'il tourne, il est relancé (une seconde sans barre). Allumer ou
éteindre le verre ensuite ne demande que le fichier verre-liquide, que Caelestia surveille.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
ETAT = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local" / "state")
CAELESTIA = CONFIG / "quickshell" / "caelestia"
TIROIRS = CAELESTIA / "modules" / "drawers"
FENETRE = TIROIRS / "ContentWindow.qml"
SAUVEGARDE = TIROIRS / "ContentWindow.qml.avant-tokimy"
DRAPEAU = ETAT / "caelestia" / "verre-liquide"
SOURCES = Path(__file__).resolve().parent.parent / "caelestia"
FICHIERS = ["VerreCadre.qml", "verre-cadre.frag", "verre-cadre.frag.qsb"]
MARQUE = "verre liquide (Tokimy)"

# Après « property color surfaceColour » : l'état du verre, lu dans le fichier écrit par Tokimy
PROPRIETES = """\
// verre liquide (Tokimy) : allumé quand ~/.local/state/caelestia/verre-liquide le demande
property bool verreLiquide: false
property string verreImage: "" // ce qui est derrière le cadre, quand ce n'est pas le fond d'écran

FileView {
    path: `${Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state"}/caelestia/verre-liquide`
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: {
        let r = null;
        try {
            r = JSON.parse(text());
        } catch (e) {}
        root.verreLiquide = r?.actif === true;
        root.verreImage = r?.image ?? "";
    }
    onLoadFailed: {
        root.verreLiquide = false;
        root.verreImage = "";
    }
}
"""

# Le calque qui dessine le cadre : en mode verre, la forme est dessinée en blanc (avec mipmaps) et
# VerreCadre la remplit ; sinon, l'ombre d'origine
CALQUE = """\
opacity: root.verreLiquide ? 1 : root.surfaceColour.a
layer.enabled: true
// verre liquide (Tokimy) : la forme du cadre en blanc, remplie de verre par VerreCadre
layer.mipmap: root.verreLiquide
layer.smooth: root.verreLiquide
layer.effect: root.verreLiquide ? effetVerre : effetOmbre

Component {
    id: effetOmbre

    MultiEffect {@CORPS@}
}

Component {
    id: effetVerre

    VerreCadre {
        fondEcran: root.verreImage || Wallpapers.current
        gauche: bar.implicitWidth
        haut: root.borderThickness
        droite: root.borderThickness
        bas: root.borderThickness
        rayon: root.borderRounding
        surface: Colours.palette.m3surface
        clair: Colours.light
        ombre: 0.24 * (1 - root.fsTransitionProg)
    }
}
"""

RE_IMPORT = re.compile(r"^import Quickshell[ \t]*\n", re.M)
RE_SURFACE = re.compile(r"^([ \t]*)property color surfaceColour:[^\n]*\n", re.M)
RE_CALQUE = re.compile(r"^(?P<i>[ \t]*)opacity: root\.surfaceColour\.a[ \t]*\n[ \t]*layer\.enabled: true[ \t]*\n"
                       r"[ \t]*layer\.effect: MultiEffect \{(?P<corps>[^{}]*)\}[ \t]*\n", re.M)
RE_GROUPE = re.compile(r"(BlobGroup \{\s*id: blobGroup\s*)color: root\.surfaceColour\b")


def decaler(texte, retrait):
    return "".join(retrait + l if l.strip() else l for l in texte.splitlines(True))


def modifier(t):
    """ContentWindow.qml avec le verre, ou None si cette version de Caelestia n'a pas les mêmes repères."""
    if MARQUE in t:
        return t
    if not RE_SURFACE.search(t) or not RE_CALQUE.search(t) or not RE_GROUPE.search(t):
        return None
    if not re.search(r"^import Quickshell\.Io[ \t]*$", t, re.M):
        if not RE_IMPORT.search(t):
            return None
        t = RE_IMPORT.sub(lambda m: m.group(0) + "import Quickshell.Io\n", t, count=1)
    t = RE_SURFACE.sub(lambda m: m.group(0) + "\n" + decaler(PROPRIETES, m.group(1)), t, count=1)

    def calque(m):
        # le corps du MultiEffect d'origine, un cran plus loin : il passe dans un Component
        lignes = [l.strip() for l in m.group("corps").strip().splitlines()]
        corps = "\n" + "".join("        " + l + "\n" if l else "\n" for l in lignes) + "    "
        return decaler(CALQUE.replace("@CORPS@", corps), m.group("i"))

    t = RE_CALQUE.sub(calque, t, count=1)
    return RE_GROUPE.sub(lambda m: m.group(1) + 'color: root.verreLiquide ? "white" : root.surfaceColour', t, count=1)


def lire_drapeau():
    try:
        d = json.loads(DRAPEAU.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def ecrire_drapeau(actif, image=""):
    DRAPEAU.parent.mkdir(parents=True, exist_ok=True)
    # écrit sur place (pas de fichier remplacé) : Caelestia surveille ce fichier
    with open(DRAPEAU, "w") as f:
        json.dump({"actif": actif, "image": image}, f)


def etat():
    t = FENETRE.read_text() if FENETRE.is_file() else ""
    installe = MARQUE in t and all((TIROIRS / f).is_file() for f in FICHIERS)
    return {
        "caelestia": FENETRE.is_file(),
        "prisEnCharge": installe or (bool(t) and modifier(t) is not None),
        "installe": installe,
        "actif": installe and lire_drapeau().get("actif") is True,
        "image": lire_drapeau().get("image") or "",
        "dossier": str(CAELESTIA),
    }


def caelestia_en_marche():
    try:
        r = subprocess.run(["qs", "list", "-c", "caelestia"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.stdout.startswith("Instance")


def redemarrer():
    """Relance Caelestia pour qu'il lise ses fichiers modifiés ; rien s'il ne tourne pas."""
    if not caelestia_en_marche():
        return False
    env = {k: v for k, v in os.environ.items() if not k.startswith("QS_")}
    subprocess.run(["qs", "kill", "-c", "caelestia"], env=env, capture_output=True, timeout=10)
    time.sleep(0.3)
    commande = ["caelestia", "shell", "-d"] if shutil.which("caelestia") else ["qs", "-c", "caelestia", "-n", "-d"]
    subprocess.Popen(commande, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    return True


def installer():
    """Renvoie "" si tout est en place (« change » : ContentWindow.qml vient d'être modifié), sinon l'erreur."""
    global change
    if not FENETRE.is_file():
        return "caelestia"
    t = FENETRE.read_text()
    nouveau = modifier(t)
    if nouveau is None:
        return "version"
    # le fichier surveillé doit exister avant que Caelestia ne se recharge
    if not DRAPEAU.exists():
        ecrire_drapeau(False)
    # les fichiers du verre d'abord : ContentWindow.qml s'en sert
    for nom in FICHIERS:
        source, cible = SOURCES / nom, TIROIRS / nom
        if not cible.is_file() or cible.read_bytes() != source.read_bytes():
            shutil.copyfile(source, cible)
    if nouveau != t:
        if not SAUVEGARDE.exists():
            shutil.copyfile(FENETRE, SAUVEGARDE)
        FENETRE.write_text(nouveau)
        change = True
    return ""


def retirer():
    if DRAPEAU.exists():
        ecrire_drapeau(False)
    t = FENETRE.read_text() if FENETRE.is_file() else ""
    global change
    if MARQUE in t:
        if not SAUVEGARDE.is_file():
            return "sauvegarde"
        FENETRE.write_text(SAUVEGARDE.read_text())
        change = True
    SAUVEGARDE.unlink(missing_ok=True)
    for nom in FICHIERS:
        (TIROIRS / nom).unlink(missing_ok=True)
    DRAPEAU.unlink(missing_ok=True)
    return ""


change = False


def main():
    commande = sys.argv[1] if len(sys.argv) > 1 else "etat"
    erreur = ""
    if commande == "activer":
        erreur = installer()
        if not erreur:
            ecrire_drapeau(True, sys.argv[2] if len(sys.argv) > 2 else "")
    elif commande == "desactiver":
        if etat()["installe"]:
            ecrire_drapeau(False)
    elif commande == "retirer":
        erreur = retirer()
    elif commande != "etat":
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    # le verre est lu au démarrage de Caelestia : après l'installation (drapeau déjà écrit) ou le retrait
    redemarre = change and redemarrer()
    print(json.dumps(dict(etat(), erreur=erreur, redemarre=redemarre)))


if __name__ == "__main__":
    main()
