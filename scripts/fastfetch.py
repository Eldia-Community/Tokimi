#!/usr/bin/env python3
"""Logo de fastfetch choisi dans Tokimy : un seul logo, ou une catégorie tirée au hasard.

fastfetch.py etat                 -> réglage actuel, terminal, branchement et catégories (JSON)
fastfetch.py logos <categorie>    -> les logos d'une catégorie, avec leur aperçu (JSON)
fastfetch.py choisir '<json>'     -> enregistre {"mode": "categorie"|"logo"|"aucun", "categorie", "logo"}
fastfetch.py brancher             -> ajoute le petit crochet au shell du terminal (fish, bash ou zsh)
fastfetch.py debrancher           -> l'enlève (fastfetch reprend son logo habituel)
fastfetch.py tirer                -> les options d'un logo tiré au hasard (pour essayer)

Le crochet remplace la commande fastfetch par une fonction du même nom qui ajoute un logo tiré
dans ~/.config/tokimy/fastfetch-logos (une ligne par logo, options séparées par des tabulations).
Un fastfetch lancé avec son propre --logo garde le sien. Rien n'est envoyé sur Internet.
"""
import html
import json
import os
import random
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache") / "tokimy" / "fastfetch"
REGLAGE = CONFIG / "tokimy" / "fastfetch.json"
LISTE = CONFIG / "tokimy" / "fastfetch-logos"
MES_IMAGES = CONFIG / "tokimy" / "fastfetch-images"
# Ordre de passage tiré au hasard : chaque logo de la liste passe une fois avant de revenir
FILE = CACHE.parent / "fastfetch-file"
IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
# Images : hauteur en lignes et marges, comme le « ff » d'origine ; le type est choisi par le crochet
# (@image : kitty-direct dans kitty, chafa ailleurs)
OPTIONS_IMAGE = ["--logo-type", "@image", "--logo-height", "10", "--logo-preserve-aspect-ratio", "true",
                 "--logo-padding-left", "2", "--logo-padding-right", "3"]

# Dossiers d'images proposés comme catégories, s'ils contiennent des images
DOSSIERS = [
    ("anime", "Personnages anime", "Anime characters", CONFIG / "fastfetch" / "cutouts"),
    ("avatars", "Avatars", "Avatars", CONFIG / "fastfetch" / "assets"),
    ("images", "Mes images", "My images", MES_IMAGES),
]

POPULAIRES = ["arch", "CachyOS", "Debian", "ubuntu", "Fedora", "linuxmint", "manjaro", "EndeavourOS", "NixOS",
              "pop", "Gentoo", "opensuse-tumbleweed", "void", "Alpine", "Kali", "Garuda", "Zorin", "Elementary",
              "MX", "artix", "SteamOS", "Omarchy", "nobara", "Kubuntu", "Slackware", "Solus", "Deepin", "rocky",
              "Almalinux", "Asahi", "Bazzite", "Vanilla", "Nitrux", "KDE Neon"]

# Familles, dans l'ordre : le premier motif qui correspond l'emporte
FAMILLES = [
    ("arch", "Arch et dérivées", "Arch and derivatives",
     r"arch|artix|arco|manjaro|cachyos|endeavour|garuda|rebornos|steam|cleanjaro|parabola|hyperbola|obarun|"
     r"chakra|antergos|anarchy|bredos|omarchy|crystal|athenaos|axos|exodia|lainos|meowix|archbox|parch|"
     r"tearch|calinix|biglinux|snigdha|ataraxia|mabox|bluelight|archlabs|xferience|aster\b"),
    ("debian", "Debian et Ubuntu", "Debian and Ubuntu",
     r"debian|ubuntu|uwuntu|mint|lmde|^pop|elementary|zorin|kali|parrot|deepin|^mx|devuan|raspbian|pureos|"
     r"tails|peppermint|neon|linuxlite|bodhi|antix|bunsenlabs|feren|siduction|sparky|q4os|trisquel|emmabuntus|"
     r"kaisen|pardus|endless|tuxedo|rhino|pikaos|vanilla|nitrux|anduinos|armbian|dietpi|droidian|galliumos|"
     r"huayra|lilidog|lliurex|netrunner|refracta|salentos|septor|sharklinux|^uos|elive|finnix|gxde|cutefish|"
     r"blankon|hamonikr|quirinux|regolith|pengwin|osmc|libreelec|proxmox|truenas|ubuntu|linspire|xubuntu|"
     r"kubuntu|lubuntu|kylin|cuerdos|lingmo|nebios"),
    ("fedora", "Fedora et Red Hat", "Fedora and Red Hat",
     r"fedora|rhel|centos|rocky|alma|nobara|ultramarine|qubes|amazon|^ol$|scientific|eurolinux|korora|"
     r"chapeau|aurora|secureblue|heliumos|miraclelinux|redos|clearos|vzlinux|azurelinux|cbl-mariner|"
     r"openeuler|euleros|bazzite|kalpa|asahi"),
    ("suse", "SUSE", "SUSE", r"suse"),
    ("bsd", "BSD", "BSD", r"bsd|dragonfly|bitrig|opnsense|ravynos"),
    ("autres", "Autres systèmes", "Other systems",
     r"macos|osx|apple|windows|android|haiku|aix|irix|solaris|omnios|openindiana|smartos|minix|os2warp|"
     r"templeos|amiga|interix|z/os|harmonyos|grapheneos|sailfish|asteroidos|^mer$|freemint|^gnu$|redstar|"
     r"serenity|fuchsia"),
    ("independantes", "Autres distributions", "Other distributions",
     r"gentoo|funtoo|calculate|sabayon|redcore|pentoo|exherbo|crux|linuxfromscratch|kiss|nixos|guix|void|"
     r"alpine|slackware|salix|slackel|solus|clear linux|mageia|pclinuxos|mandriva|rosa|puppy|tinycore|"
     r"chimera|gobolinux|bedrock|^t2|venom|glaucus|iglunix|carbs|sabotage|serpent|aerynos|kaos|nutyx|"
     r"frugalware|source mage|lunar|adélie|adelie|aosc|stock linux|massos|januslinux|eweos|ironclad|"
     r"porteus|slitaz|dahlia|clover|cereus|macaroni|kogaion|evolutionos"),
]


def ecrire_json(v):
    sys.stdout.write(json.dumps(v, ensure_ascii=False) + "\n")


def lire_reglage():
    try:
        return json.loads(REGLAGE.read_text())
    except (OSError, ValueError):
        return {"mode": "aucun", "categorie": "", "logo": ""}


# ---------- Logos intégrés à fastfetch ----------

def logos_integres():
    """Noms des logos intégrés, tels que fastfetch --list-logos les donne."""
    try:
        sortie = subprocess.run(["fastfetch", "--list-logos"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    noms = []
    for ligne in sortie.splitlines():
        if ligne.strip().startswith("Custom logos"):
            break
        m = re.match(r"\s*\d+\)\s+\"([^\"]+)\"", ligne)
        if m:
            noms.append(m.group(1))
    return noms


def famille(nom):
    for ident, _fr, _en, motif in FAMILLES:
        if re.search(motif, nom, re.IGNORECASE):
            return ident
    return "independantes"


def categories_integrees(noms):
    """{identifiant: [noms]} pour les familles, les populaires, les petits logos et tous."""
    cats = {ident: [] for ident, *_ in FAMILLES}
    minuscules = {n.lower(): n for n in noms}
    cats["populaires"] = [minuscules[p.lower()] for p in POPULAIRES if p.lower() in minuscules]
    cats["petits"] = [n for n in noms if "small" in n.lower()]
    for n in noms:
        if "small" in n.lower() or "_old" in n.lower():
            continue  # variantes : rangées dans « Petits logos » ou « Tous » seulement
        cats[famille(n)].append(n)
    cats["tous"] = list(noms)
    return cats


NOMS_INTEGRES = {
    "populaires": ("Populaires", "Popular"),
    **{ident: (fr, en) for ident, fr, en, _ in FAMILLES},
    "petits": ("Petits logos", "Small logos"),
    "tous": ("Tous les logos", "All logos"),
}

# Couleurs des 16 couleurs ANSI (thème sombre courant), pour l'aperçu
ANSI = ["#3b3f4a", "#e06c75", "#98c379", "#e5c07b", "#61afef", "#c678dd", "#56b6c2", "#dcdfe4",
        "#5c6370", "#ff7a85", "#b5e890", "#ffd68a", "#7cc4ff", "#de95f0", "#7fdbe6", "#ffffff"]


def couleur_256(n):
    if n < 16:
        return ANSI[n]
    if n < 232:
        n -= 16
        niveaux = [0, 95, 135, 175, 215, 255]
        return "#%02x%02x%02x" % (niveaux[n // 36], niveaux[(n // 6) % 6], niveaux[n % 6])
    g = 8 + (n - 232) * 10
    return "#%02x%02x%02x" % (g, g, g)


def ansi_html(texte):
    """Texte coloré ANSI -> HTML pour un Text de Qt (RichText), espaces gardés."""
    morceaux = []
    couleur = None
    gras = False
    for partie in re.split(r"(\x1b\[[0-9;]*m)", texte):
        m = re.fullmatch(r"\x1b\[([0-9;]*)m", partie)
        if m:
            codes = [int(c) if c else 0 for c in m.group(1).split(";")]
            i = 0
            while i < len(codes):
                c = codes[i]
                if c == 0:
                    couleur, gras = None, False
                elif c == 1:
                    gras = True
                elif c == 22:
                    gras = False
                elif 30 <= c <= 37:
                    couleur = ANSI[c - 30 + (8 if gras else 0)]
                elif 90 <= c <= 97:
                    couleur = ANSI[c - 90 + 8]
                elif c == 39:
                    couleur = None
                elif c == 38 and i + 2 < len(codes) and codes[i + 1] == 5:
                    couleur = couleur_256(codes[i + 2])
                    i += 2
                elif c == 38 and i + 4 < len(codes) and codes[i + 1] == 2:
                    couleur = "#%02x%02x%02x" % tuple(max(0, min(255, v)) for v in codes[i + 2:i + 5])
                    i += 4
                i += 1
            continue
        if not partie:
            continue
        t = html.escape(partie)
        morceaux.append(f'<span style="color:{couleur}">{t}</span>' if couleur else t)
    return "".join(morceaux)


_VERSION = []


def version_fastfetch():
    if not _VERSION:
        try:
            _VERSION.append(subprocess.run(["fastfetch", "--version"], capture_output=True, text=True).stdout.split()[1])
        except (OSError, IndexError):
            _VERSION.append("?")
    return _VERSION[0]


def apercu_integre(nom):
    """Aperçu d'un logo intégré : {html, lignes, colonnes}, gardé en cache (il ne change qu'avec fastfetch)."""
    fichier = CACHE / version_fastfetch() / (re.sub(r"[^A-Za-z0-9_.-]", "_", nom) + ".json")
    try:
        return json.loads(fichier.read_text())
    except (OSError, ValueError):
        pass
    try:
        brut = subprocess.run(["fastfetch", "--config", "none", "--logo", nom, "--structure", "break", "--pipe", "false"],
                              capture_output=True, text=True, timeout=5, env={**os.environ, "COLUMNS": "200"}).stdout
    except (OSError, subprocess.SubprocessError):
        return {"html": "", "lignes": 0, "colonnes": 0}
    visible = lambda l: re.sub(r"\x1b\[[0-9;]*m", "", l)
    lignes = [l.rstrip() for l in brut.splitlines()]
    while lignes and not visible(lignes[-1]).strip():
        lignes.pop()
    apercu = {
        "html": ansi_html("\n".join(lignes) + "\x1b[0m"),
        "lignes": len(lignes),
        "colonnes": max((len(visible(l)) for l in lignes), default=0),
    }
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(json.dumps(apercu, ensure_ascii=False))
    return apercu


# ---------- Images ----------

def images_de(dossier):
    try:
        return sorted(str(f) for f in dossier.iterdir() if f.suffix.lower() in IMAGES and f.is_file())
    except OSError:
        return []


def categories_images():
    cats = []
    for ident, fr, en, dossier in DOSSIERS:
        liste = images_de(dossier)
        if liste or ident == "images":
            cats.append({"id": ident, "nom": fr, "nomEn": en, "type": "images", "nombre": len(liste), "dossier": str(dossier)})
    return cats


# ---------- Choix et liste tirée par le crochet ----------

def lignes_pour(reglage):
    """Les lignes de la liste : une par logo possible, options séparées par des tabulations."""
    mode = reglage.get("mode")
    if mode == "logo" and reglage.get("logo"):
        logos = [reglage["logo"]]
    elif mode == "categorie":
        cat = reglage.get("categorie", "")
        dossier = next((d for i, _f, _e, d in DOSSIERS if i == cat), None)
        logos = images_de(dossier) if dossier else categories_integrees(logos_integres()).get(cat, [])
    else:
        return []
    lignes = []
    for logo in logos:
        if Path(logo).suffix.lower() in IMAGES and os.path.isabs(logo):
            lignes.append("\t".join(["--logo", logo, *OPTIONS_IMAGE]))
        else:
            lignes.append("\t".join(["--logo", logo]))
    return lignes


def enregistrer(reglage):
    REGLAGE.parent.mkdir(parents=True, exist_ok=True)
    REGLAGE.write_text(json.dumps(reglage, ensure_ascii=False, indent=2) + "\n")
    lignes = lignes_pour(reglage)
    if lignes:
        LISTE.write_text("\n".join(lignes) + "\n")
    else:
        LISTE.unlink(missing_ok=True)
    FILE.unlink(missing_ok=True)
    return len(lignes)


# ---------- Crochet dans le shell ----------

DEBUT = "# >>> tokimy fastfetch >>>"
FIN = "# <<< tokimy fastfetch <<<"


def shell_utilisateur():
    nom = Path(os.environ.get("SHELL", "")).name
    try:
        import pwd
        nom = Path(pwd.getpwuid(os.getuid()).pw_shell).name or nom
    except (ImportError, KeyError):
        pass
    return nom if nom in ("fish", "bash", "zsh") else ""


def crochet_fish():
    return CONFIG / "fish" / "conf.d" / "tokimy-fastfetch.fish"


# Options qui ne montrent pas de logo (aide, listes, création de config) ou qui en donnent déjà un
SANS_LOGO = "-l|-h|-v|--logo*|--help*|--version|--list-*|--gen-config*|--print-*"


def texte_fish():
    motif = "^(" + SANS_LOGO.replace("*", ".*") + ")$"
    return f"""# Ajouté par Tokimy (onglet Terminal) : fastfetch montre le logo choisi dans Tokimy,
# un seul ou ceux d'une catégorie dans un ordre au hasard. Pour l'enlever : Tokimy › Terminal, ou effacer ce fichier.
function fastfetch --wraps fastfetch --description "fastfetch avec le logo choisi dans Tokimy"
    set -l liste "{LISTE}"
    set -l file "{FILE}"
    if string match -qr -- '{motif}' $argv; or not test -s $liste
        command fastfetch $argv
        return
    end
    # chaque logo passe une fois, dans un ordre tiré au hasard, avant de revenir
    if not test -s $file
        mkdir -p (dirname $file)
        shuf $liste >$file 2>/dev/null; or cat $liste >$file
    end
    set -l choix (head -n 1 $file)
    sed -i 1d $file 2>/dev/null
    set -l type chafa
    if test "$TERM" = xterm-kitty; or set -q KITTY_WINDOW_ID
        set type kitty-direct
    end
    command fastfetch (string split \\t -- (string replace -a @image $type -- $choix)) $argv
end
"""


def texte_posix(zsh):
    # zsh découpe avec ${{=ligne}} sans développer les jokers ; bash les coupe avec set -f
    decoupe = "${=ligne}" if zsh else "$ligne"
    sans_joker = "" if zsh else "\n    local -; set -f"
    return f"""{DEBUT}
# Ajouté par Tokimy (onglet Terminal) : fastfetch montre le logo choisi dans Tokimy.
fastfetch() {{
    local liste="{LISTE}" file="{FILE}" ligne type=chafa a
    for a in "$@"; do
        case "$a" in {SANS_LOGO}) command fastfetch "$@"; return ;; esac
    done
    [ -s "$liste" ] || {{ command fastfetch "$@"; return; }}
    if [ ! -s "$file" ]; then
        mkdir -p "${{file%/*}}"
        shuf "$liste" >"$file" 2>/dev/null || cat "$liste" >"$file"
    fi
    ligne=$(head -n 1 "$file")
    sed -i 1d "$file" 2>/dev/null
    {{ [ "$TERM" = xterm-kitty ] || [ -n "$KITTY_WINDOW_ID" ]; }} && type=kitty-direct
    ligne=${{ligne//@image/$type}}{sans_joker}
    local IFS=$'\\t'
    command fastfetch {decoupe} "$@"
}}
{FIN}
"""


def rc_posix(shell):
    return HOME / (".zshrc" if shell == "zsh" else ".bashrc")


def retirer_bloc(fichier):
    try:
        texte = fichier.read_text()
    except OSError:
        return
    nouveau = re.sub(rf"\n?{re.escape(DEBUT)}.*?{re.escape(FIN)}\n?", "\n", texte, flags=re.S)
    if nouveau != texte:
        fichier.write_text(nouveau.rstrip("\n") + "\n")


def branche():
    shell = shell_utilisateur()
    if shell == "fish":
        return crochet_fish().exists()
    if shell in ("bash", "zsh"):
        try:
            return DEBUT in rc_posix(shell).read_text()
        except OSError:
            return False
    return False


def brancher():
    """Pose le crochet, ou le remet à jour s'il a changé ; rien n'est réécrit s'il est déjà bon."""
    shell = shell_utilisateur()
    if shell == "fish":
        fichier, texte = crochet_fish(), texte_fish()
        if not (fichier.exists() and fichier.read_text() == texte):
            fichier.parent.mkdir(parents=True, exist_ok=True)
            fichier.write_text(texte)
    elif shell in ("bash", "zsh"):
        rc, bloc = rc_posix(shell), texte_posix(shell == "zsh")
        try:
            actuel = rc.read_text()
        except OSError:
            actuel = ""
        if bloc not in actuel:
            retirer_bloc(rc)
            with rc.open("a") as f:
                f.write("\n" + bloc)
    else:
        return {"ok": False, "erreur": "shell"}
    return {"ok": True, "shell": shell}


def debrancher():
    crochet_fish().unlink(missing_ok=True)
    FILE.unlink(missing_ok=True)
    for shell in ("bash", "zsh"):
        retirer_bloc(rc_posix(shell))
    return {"ok": True}


# ---------- Commandes ----------

def etat():
    noms = logos_integres()
    cats = categories_integrees(noms)
    integrees = [{"id": i, "nom": fr, "nomEn": en, "type": "integre", "nombre": len(cats.get(i, []))}
                 for i, (fr, en) in NOMS_INTEGRES.items() if cats.get(i)]
    return {
        "fastfetch": shutil.which("fastfetch") is not None,
        "shell": shell_utilisateur(),
        "branche": branche(),
        "reglage": lire_reglage(),
        "enJeu": nombre_en_jeu(),
        "categories": categories_images() + integrees,
        "dossierImages": str(MES_IMAGES),
    }


def nombre_en_jeu():
    try:
        return sum(1 for l in LISTE.read_text().splitlines() if l.strip())
    except OSError:
        return 0


def logos(categorie):
    dossier = next((d for i, _f, _e, d in DOSSIERS if i == categorie), None)
    if dossier is not None:
        return [{"id": f, "nom": Path(f).stem, "image": f} for f in images_de(dossier)]
    noms = categories_integrees(logos_integres()).get(categorie, [])
    version_fastfetch()  # lue une fois, avant les fils
    # la première fois, des centaines d'aperçus à dessiner : plusieurs fastfetch à la fois
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as fils:
        apercus = list(fils.map(apercu_integre, noms))
    return [{"id": n, "nom": n, **a} for n, a in zip(noms, apercus)]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    commande = sys.argv[1]
    if commande == "etat":
        ecrire_json(etat())
    elif commande == "logos" and len(sys.argv) > 2:
        ecrire_json(logos(sys.argv[2]))
    elif commande == "choisir" and len(sys.argv) > 2:
        reglage = json.loads(sys.argv[2])
        reglage = {"mode": reglage.get("mode", "aucun"), "categorie": reglage.get("categorie", ""), "logo": reglage.get("logo", "")}
        n = enregistrer(reglage)
        resultat = {"ok": True, "nombre": n}
        if n:
            resultat.update(brancher())
        else:
            debrancher()  # logo habituel : plus rien d'ajouté au shell
        ecrire_json(resultat)
    elif commande == "brancher":
        ecrire_json(brancher())
    elif commande == "debrancher":
        ecrire_json(debrancher())
    elif commande == "tirer":
        try:
            lignes = LISTE.read_text().splitlines()
        except OSError:
            lignes = []
        print(random.choice(lignes).replace("\t", " ") if lignes else "")
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
