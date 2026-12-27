#!/usr/bin/env python3
"""Verre liquide pour le cadre de Caelestia : la barre, le bord et les panneaux (Réglages › Caelestia).

caelestia_verre.py etat             -> {"caelestia", "prisEnCharge", "installe", "actif", "image", "dossier"} (JSON)
caelestia_verre.py activer [image]  -> installe si besoin, puis allume le verre ; image : ce qui est derrière
                                       le cadre quand ce n'est pas le fond d'écran de Caelestia (l'image fixe
                                       d'un fond animé, par exemple)
caelestia_verre.py image [image]    -> change seulement cette image, si le verre est allumé
caelestia_verre.py desactiver       -> éteint le verre : Caelestia reprend son apparence
caelestia_verre.py retirer          -> remet Caelestia comme avant (ContentWindow.qml restauré, fichiers retirés)

L'installation copie VerreCadre.qml et son shader (dossier caelestia/ de Tokimy) dans modules/drawers
de Caelestia, et ajoute à ContentWindow.qml de quoi remplir son cadre de verre quand le fichier
~/.local/state/caelestia/verre-liquide le demande. Une copie de ContentWindow.qml est gardée à côté
(ContentWindow.qml.avant-tokimy). Caelestia ne relit pas ses fichiers tout seul (watchFiles: false) :
après une installation ou un retrait, s'il tourne, il est relancé (quelques secondes sans barre). S'il ne
repart pas avec le verre, ou si son journal dit qu'il n'a pas pu le charger, son fichier d'origine est
remis et il est relancé. Allumer ou éteindre le verre ensuite ne demande que le fichier verre-liquide,
que Caelestia surveille.

Chaque commande affiche l'état, plus « erreur » ("caelestia", "version", "sauvegarde", "chargement" ou
"relance") et « redemarre ».
"""
import json
import os
import re
import shutil
import signal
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
# Lancé depuis Tokimy, qs hériterait de ses variables QS_* et viserait Tokimy au lieu de Caelestia
ENV = {k: v for k, v in os.environ.items() if not k.startswith("QS_")}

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


def qs(*args):
    """Ce qu'affiche « qs args » (sans les variables de Tokimy) ; "" s'il ne répond pas."""
    try:
        return subprocess.run(["qs", *args], env=ENV, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def instances():
    """Les PID des Caelestia en marche."""
    try:
        return [int(i["pid"]) for i in json.loads(qs("list", "-c", "caelestia", "-j"))]
    except (ValueError, TypeError, KeyError):
        return []  # « No running instances… » n'est pas du JSON


def attendre(condition, delai):
    """Vrai dès que condition() l'est, faux au bout de « delai » secondes."""
    fin = time.monotonic() + delai
    while not condition():
        if time.monotonic() > fin:
            return False
        time.sleep(0.2)
    return True


def arreter():
    """Arrête Caelestia et attend qu'il soit fermé. Il y met un moment : relancé trop tôt, il se croirait
    encore en marche (-n) et ne repartirait pas, et la barre ne reviendrait pas."""
    for pid in instances():
        qs("kill", "--pid", str(pid))
    if attendre(lambda: not instances(), 5):
        return
    for pid in instances():  # bloqué : on force, comme « caelestia shell -r »
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    attendre(lambda: not instances(), 2)


def lancer_caelestia(par_hyprland):
    """Démarre Caelestia. Par Hyprland quand c'est possible : il reprend alors l'environnement de la session,
    comme au démarrage de l'ordinateur, et pas celui de Tokimy."""
    commande = "caelestia shell -d" if shutil.which("caelestia") else "qs -c caelestia -n -d"
    if par_hyprland and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") and shutil.which("hyprctl"):
        for essai in (["hyprctl", "eval", f"hl.dispatch(hl.dsp.exec_cmd({json.dumps(commande)}))"],  # config en Lua
                      ["hyprctl", "dispatch", "exec", commande]):  # config hyprlang
            try:
                r = subprocess.run(essai, env=ENV, capture_output=True, text=True, timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if r.returncode == 0 and r.stdout.strip() == "ok":
                return
    subprocess.Popen(commande.split(), env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def demarrer():
    """Démarre Caelestia s'il ne tourne pas (par Hyprland, sinon directement) ; vrai s'il tourne ensuite."""
    for par_hyprland in (True, False):
        if instances():
            return True
        lancer_caelestia(par_hyprland)
        if attendre(lambda: bool(instances()), 10):
            return True
    return False


def redemarrer():
    """Relance Caelestia pour qu'il relise ses fichiers ; vrai s'il est reparti."""
    arreter()
    return demarrer()


def verre_charge():
    """Faux si le Caelestia qui vient de démarrer n'a pas pu charger le verre, d'après son journal."""
    journal = ""

    def lu():
        nonlocal journal
        pids = instances()
        journal = qs("log", "--pid", str(pids[0])) if pids else ""
        return "Configuration Loaded" in journal or "Failed to load configuration" in journal

    if not attendre(lu, 20):
        return bool(instances())  # journal illisible : on s'en tient à « il tourne »
    if "Configuration Loaded" in journal:
        time.sleep(3)  # le cadre et son effet se créent juste après
        lu()
    if "Failed to load configuration" in journal:
        return False
    return not any(nom in journal for nom in ["ContentWindow.qml", "VerreCadre.qml", "verre-cadre.frag"])


def relancer(commande):
    """Relance Caelestia après « commande » (activer ou retirer) ; renvoie (redemarre, erreur)."""
    if commande != "activer":
        return (True, "") if redemarrer() else (False, "relance")
    if redemarrer() and verre_charge():
        return True, ""
    # le verre empêche Caelestia de repartir : son fichier d'origine est remis, et Caelestia relancé
    retirer()
    return (True, "chargement") if redemarrer() else (False, "relance")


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
    image = sys.argv[2] if len(sys.argv) > 2 else ""
    if commande == "_relancer":  # usage interne, voir plus bas
        redemarre, erreur = relancer(sys.argv[2])
        try:
            print(json.dumps({"redemarre": redemarre, "erreur": erreur}))
        except BrokenPipeError:
            pass  # Tokimy s'est fermé entre-temps : Caelestia est relancé quand même
        return
    erreur = ""
    if commande == "activer":
        erreur = installer()
        if not erreur:
            ecrire_drapeau(True, image)
    elif commande == "image":
        # Caelestia suit le fichier : rien à installer ni à relancer
        if etat()["actif"]:
            ecrire_drapeau(True, image)
    elif commande == "desactiver":
        if etat()["installe"]:
            ecrire_drapeau(False)
    elif commande == "retirer":
        erreur = retirer()
    elif commande != "etat":
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    # Caelestia lit ses fichiers au démarrage : relancé, s'il tourne, après l'installation (drapeau déjà
    # écrit) ou le retrait. La relance se fait dans un processus à part : si Tokimy se ferme ou se recharge
    # pendant ce temps, elle va quand même au bout, au lieu de laisser Caelestia arrêté.
    redemarre = False
    if change and instances():
        p = subprocess.run([sys.executable, __file__, "_relancer", commande], capture_output=True, text=True,
                           start_new_session=True)
        try:
            r = json.loads(p.stdout)
        except ValueError:
            r = {"erreur": "relance"}
        redemarre = r.get("redemarre") is True
        erreur = r.get("erreur") or erreur
    print(json.dumps(dict(etat(), erreur=erreur, redemarre=redemarre)))


if __name__ == "__main__":
    main()
