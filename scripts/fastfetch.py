#!/usr/bin/env python3
"""Logo de fastfetch choisi dans Tokimy (Réglages › Terminal) : un seul logo, ou une catégorie tirée au hasard.

fastfetch.py etat                 -> réglage actuel, terminal, branchement et catégories (JSON)
fastfetch.py logos <categorie>    -> les logos d'une catégorie, avec leur aperçu (JSON)
fastfetch.py choisir '<json>'     -> enregistre {"mode": "categorie"|"logo"|"aucun", "categorie", "logo"}
fastfetch.py brancher             -> ajoute le petit crochet au shell du terminal (fish, bash ou zsh)
fastfetch.py debrancher           -> l'enlève (fastfetch reprend son logo habituel)
fastfetch.py tirer                -> les options d'un logo tiré au hasard (pour essayer)
fastfetch.py anime '<json>'       -> personnages d'AniList : {"texte", "page"} (vide : les plus aimés)
fastfetch.py ajouter '<json>'     -> télécharge et détoure [{id, nom, serie, image}] ; une ligne JSON par personnage
fastfetch.py detourer             -> détoure les portraits téléchargés qui ne le sont pas encore
fastfetch.py retirer <image>      -> efface un personnage téléchargé par Tokimy

Le crochet remplace la commande fastfetch par une fonction du même nom qui ajoute un logo tiré
dans ~/.config/tokimy/fastfetch-logos (une ligne par logo, options séparées par des tabulations).
Un fastfetch lancé avec son propre --logo garde le sien. Seule la recherche de personnages d'anime
passe par Internet (AniList, sans compte).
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

# Personnages d'anime ajoutés depuis AniList, détourés : un PNG par personnage, et leurs noms dans l'index
DONNEES = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local" / "share") / "tokimy"
ANIME = DONNEES / "fastfetch-anime"
INDEX_ANIME = ANIME / "index.json"

# Catégories d'images : leurs dossiers (le premier reçoit les ajouts) ; « anime » et « images » sont
# toujours proposées, les autres seulement si elles ont des images
DOSSIERS = [
    ("anime", "Personnages anime", "Anime characters", [ANIME, CONFIG / "fastfetch" / "cutouts"]),
    ("avatars", "Avatars", "Avatars", [CONFIG / "fastfetch" / "assets"]),
    ("images", "Mes images", "My images", [MES_IMAGES]),
]
TOUJOURS = {"anime", "images"}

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
    """Aperçu d'un logo intégré : {html}, gardé en cache (il ne change qu'avec fastfetch)."""
    fichier = CACHE / version_fastfetch() / (re.sub(r"[^A-Za-z0-9_.-]", "_", nom) + ".json")
    try:
        return json.loads(fichier.read_text())
    except (OSError, ValueError):
        pass
    try:
        brut = subprocess.run(["fastfetch", "--config", "none", "--logo", nom, "--structure", "break", "--pipe", "false"],
                              capture_output=True, text=True, timeout=5, env={**os.environ, "COLUMNS": "200"}).stdout
    except (OSError, subprocess.SubprocessError):
        return {"html": ""}
    visible = lambda l: re.sub(r"\x1b\[[0-9;]*m", "", l)
    lignes = [l.rstrip() for l in brut.splitlines()]
    while lignes and not visible(lignes[-1]).strip():
        lignes.pop()
    apercu = {"html": ansi_html("\n".join(lignes) + "\x1b[0m")}
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(json.dumps(apercu, ensure_ascii=False))
    return apercu


# ---------- Images ----------

def images_de(dossiers):
    """Images des dossiers, les plus récentes d'abord (les personnages ajoutés arrivent en tête)."""
    trouvees = []
    for dossier in dossiers:
        try:
            trouvees += [f for f in dossier.iterdir() if f.suffix.lower() in IMAGES and f.is_file()]
        except OSError:
            pass
    return [str(f) for f in sorted(trouvees, key=lambda f: f.stat().st_mtime, reverse=True)]


def dossiers_de(categorie):
    return next((d for i, _f, _e, d in DOSSIERS if i == categorie), None)


def categories_images():
    cats = []
    for ident, fr, en, dossiers in DOSSIERS:
        liste = images_de(dossiers)
        if liste or ident in TOUJOURS:
            cats.append({"id": ident, "nom": fr, "nomEn": en, "type": "images", "nombre": len(liste), "dossier": str(dossiers[0])})
    return cats


# ---------- Choix et liste tirée par le crochet ----------

def lignes_pour(reglage):
    """Les lignes de la liste : une par logo possible, options séparées par des tabulations."""
    mode = reglage.get("mode")
    if mode == "logo" and reglage.get("logo"):
        logos = [reglage["logo"]]
    elif mode == "categorie":
        cat = reglage.get("categorie", "")
        dossiers = dossiers_de(cat)
        logos = images_de(dossiers) if dossiers else categories_integrees(logos_integres()).get(cat, [])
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
    return f"""# Ajouté par Tokimy (Réglages › Terminal) : fastfetch montre le logo choisi dans Tokimy,
# un seul ou ceux d'une catégorie dans un ordre au hasard. Pour l'enlever : « Habituel » dans Tokimy, ou effacer ce fichier.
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
# Ajouté par Tokimy (Réglages › Terminal) : fastfetch montre le logo choisi dans Tokimy.
# (« function » : un alias fastfetch déjà là ne casse pas la définition)
function fastfetch {{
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


# ---------- Personnages d'anime (AniList) ----------

PERSO = "id name { full } image { large } favourites media(perPage: 1, sort: [POPULARITY_DESC]) { nodes { isAdult title { userPreferred } } }"


def lire_index():
    try:
        return json.loads(INDEX_ANIME.read_text())
    except (OSError, ValueError):
        return {}


def perso(c, index):
    """Un personnage d'AniList pour Tokimy, ou None (pas d'image, ou seulement dans un anime pour adultes)."""
    media = ((c.get("media") or {}).get("nodes") or [{}])[0] or {}
    image = (c.get("image") or {}).get("large") or ""
    if media.get("isAdult") or not image.startswith("https://s4.anilist.co/") or "/default." in image:
        return None
    return {"id": c["id"], "nom": (c.get("name") or {}).get("full") or "?", "serie": (media.get("title") or {}).get("userPreferred") or "",
            "image": image, "favoris": c.get("favourites") or 0, "ajoute": str(c["id"]) in index}


def anime_chercher(texte, page):
    """Les personnages les plus aimés, ou ceux d'un nom et ceux de l'anime qui porte ce titre."""
    import anime
    index = lire_index()
    try:
        if not texte:
            d = anime.demander(f"query ($p: Int) {{ persos: Page(page: $p, perPage: 30) {{ pageInfo {{ hasNextPage }} "
                               f"characters(sort: [FAVOURITES_DESC]) {{ {PERSO} }} }} }}", p=page)
            trouves, suite = d["persos"]["characters"], d["persos"]["pageInfo"]["hasNextPage"]
        else:
            d = anime.demander(f"query ($s: String, $p: Int) {{ persos: Page(page: $p, perPage: 30) {{ pageInfo {{ hasNextPage }} "
                               f"characters(search: $s, sort: [FAVOURITES_DESC]) {{ {PERSO} }} }} "
                               f"series: Page(page: 1, perPage: 1) {{ media(search: $s, type: ANIME, isAdult: false) {{ "
                               f"title {{ romaji english userPreferred }} characters(page: $p, perPage: 30, sort: [FAVOURITES_DESC]) {{ "
                               f"pageInfo {{ hasNextPage }} nodes {{ {PERSO} }} }} }} }} }}", s=texte, p=page)
            trouves, suite = d["persos"]["characters"], d["persos"]["pageInfo"]["hasNextPage"]
            # les personnages de l'anime, si son titre contient le texte cherché (« frieren », « jujutsu »…)
            for m in d["series"]["media"][:1]:
                titres = " ".join(t for t in (m.get("title") or {}).values() if t).lower()
                if texte.lower() in titres:
                    trouves = trouves + m["characters"]["nodes"]
                    suite = suite or m["characters"]["pageInfo"]["hasNextPage"]
    except Exception:  # réseau, quota d'AniList ou réponse inattendue
        return {"ok": False, "erreur": "reseau"}
    vus, resultats = set(), []
    for c in trouves:
        p = perso(c, index)
        if p and p["id"] not in vus:
            vus.add(p["id"])
            resultats.append(p)
    return {"ok": True, "page": page, "suite": bool(suite), "resultats": resultats}


def avec_moteur():
    """numpy et onnxruntime pour le détourage : relance avec le Python de Tokimy (effet de profondeur) s'il le faut."""
    try:
        import numpy  # noqa: F401
        import onnxruntime  # noqa: F401
        return True
    except ImportError:
        pass
    moteur = DONNEES / "venv" / "bin" / "python"
    if moteur.exists() and os.environ.get("TOKIMY_MOTEUR") != "1":
        os.environ["TOKIMY_MOTEUR"] = "1"
        os.execv(str(moteur), [str(moteur), os.path.abspath(__file__), *sys.argv[1:]])
    return False


def modele_detourage():
    """Le modèle anime s'il est installé, sinon celui de l'effet de profondeur ; vide s'il n'y en a pas."""
    try:
        import modeles
    except ImportError:
        return ""
    if not (DONNEES / "venv" / "bin" / "python").exists():
        return ""
    return "isnet-anime" if modeles.installe("isnet-anime") else (modeles.choisi() or "")


def detoureur(ident):
    """Une fonction image RGB -> RGBA rognée sur le personnage (None si le détourage échoue)."""
    import numpy as np
    import onnxruntime as ort
    from PIL import Image
    import modeles
    m = modeles.MODELES[ident]
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = max(1, (os.cpu_count() or 2) // 2)
    session = ort.InferenceSession(str(modeles.chemin(ident)), opts, providers=["CPUExecutionProvider"])
    entree = session.get_inputs()[0].name

    def detourer(img):
        x = np.asarray(img.resize((m["cote"], m["cote"]), Image.LANCZOS), dtype=np.float32)
        x = x / max(x.max(), 1e-6)
        x = ((x - np.array(m["moyenne"], dtype=np.float32)) / np.array(m["ecart"], dtype=np.float32)).transpose(2, 0, 1)[None]
        out = session.run(None, {entree: x.astype(np.float32)})[0][0, 0]
        if m.get("sigmoide"):
            out = 1 / (1 + np.exp(-out))
        out = (out - out.min()) / max(out.max() - out.min(), 1e-6)
        masque = np.asarray(Image.fromarray((out * 255).astype(np.uint8)).resize(img.size, Image.LANCZOS), dtype=np.float32) / 255
        alpha = np.clip((masque - 0.05) / 0.35, 0, 1)
        alpha[alpha < 0.16] = 0  # sans le halo flou des bords
        if not 0.03 <= float((alpha > 0.5).mean()) <= 0.97:
            return None  # rien trouvé, ou toute l'image : on garde le portrait
        rgba = Image.fromarray(np.dstack([np.asarray(img), (alpha * 255).astype(np.uint8)]), "RGBA")
        cadre = rgba.getchannel("A").getbbox()
        return rgba.crop(cadre) if cadre else None
    return detourer


def version_de(f):
    try:
        return int(Path(f).stat().st_mtime * 1000) % 1000000000
    except OSError:
        return 0


def nom_fichier(p):
    propre = re.sub(r"[^A-Za-z0-9]+", "-", p["nom"]).strip("-")[:40] or "perso"
    return f"{propre}-{p['id']}.png"


def anime_ajouter(liste, detourer=True):
    """Deux temps, une ligne JSON par étape pour la progression : tous les portraits d'abord (quelques secondes,
    ils s'affichent tout de suite), puis le détourage, environ 6 s par image sur un processeur, qui les
    remplace un à un. Les portraits pas encore détourés (Tokimy fermé entre-temps) sont repris ici."""
    from PIL import Image
    import io
    import urllib.request
    ANIME.mkdir(parents=True, exist_ok=True)
    index = lire_index()
    for i, p in enumerate(liste):
        ligne = {"etape": "telechargement", "id": p.get("id"), "fait": i + 1, "total": len(liste), "ok": False}
        try:
            if not str(p.get("image", "")).startswith("https://s4.anilist.co/"):
                raise ValueError("adresse")
            req = urllib.request.Request(p["image"], headers={"User-Agent": "tokimy-widgets"})
            with urllib.request.urlopen(req, timeout=20) as r:
                img = Image.open(io.BytesIO(r.read(8 * 1024 * 1024))).convert("RGB")
            fichier = nom_fichier(p)
            img.save(ANIME / fichier)
            index[str(p["id"])] = {"nom": p.get("nom", ""), "serie": p.get("serie", ""), "fichier": fichier, "detoure": False}
            INDEX_ANIME.write_text(json.dumps(index, ensure_ascii=False, indent=1))
            ligne.update(ok=True, chemin=str(ANIME / fichier), nom=p.get("nom", ""), version=version_de(ANIME / fichier))
        except Exception:
            ligne["erreur"] = "telechargement"
        print(json.dumps(ligne, ensure_ascii=False), flush=True)
    rafraichir_liste()
    if detourer:
        detourer_restants()
    print(json.dumps({"fin": True}), flush=True)


def detourer_restants():
    """Détoure les portraits téléchargés qui ne le sont pas encore (le fichier garde son nom)."""
    from PIL import Image
    index = lire_index()
    restants = [k for k, v in index.items() if not v.get("detoure") and (ANIME / v.get("fichier", "")).is_file()]
    ident = modele_detourage()
    if not restants or not ident or not avec_moteur():
        return
    try:
        couper = detoureur(ident)
    except Exception:
        return
    for j, k in enumerate(restants):
        ligne = {"etape": "detourage", "id": int(k) if k.isdigit() else k, "fait": j + 1, "total": len(restants), "ok": False}
        f = ANIME / index[k]["fichier"]
        try:
            sortie = couper(Image.open(f).convert("RGB"))
            if sortie is not None:
                sortie.save(f)
            ligne.update(ok=sortie is not None, chemin=str(f), version=version_de(f))
        except Exception:
            pass
        index[k]["detoure"] = True  # essayé : un portrait que le modèle ne sait pas détourer reste tel quel
        INDEX_ANIME.write_text(json.dumps(index, ensure_ascii=False, indent=1))
        print(json.dumps(ligne, ensure_ascii=False), flush=True)


def anime_retirer(chemin):
    f = Path(chemin)
    if f.parent != ANIME or f.suffix.lower() != ".png":
        return {"ok": False, "erreur": "dossier"}  # seulement les personnages ajoutés par Tokimy
    f.unlink(missing_ok=True)
    index = {k: v for k, v in lire_index().items() if v.get("fichier") != f.name}
    INDEX_ANIME.write_text(json.dumps(index, ensure_ascii=False, indent=1))
    reglage = lire_reglage()
    if reglage.get("mode") == "logo" and reglage.get("logo") == str(f):
        enregistrer({"mode": "aucun", "categorie": "", "logo": ""})
        debrancher()
    else:
        rafraichir_liste()
    return {"ok": True}


def rafraichir_liste():
    """Une image ajoutée ou retirée : la liste du terminal suit la catégorie en jeu."""
    reglage = lire_reglage()
    if reglage.get("mode") == "categorie" and dossiers_de(reglage.get("categorie", "")):
        enregistrer(reglage)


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
        "detourage": modele_detourage(),
        "aDetourer": sum(1 for v in lire_index().values() if not v.get("detoure") and (ANIME / v.get("fichier", "")).is_file()),
    }


def nombre_en_jeu():
    try:
        return sum(1 for l in LISTE.read_text().splitlines() if l.strip())
    except OSError:
        return 0


def logos(categorie):
    dossiers = dossiers_de(categorie)
    if dossiers is not None:
        noms = {v["fichier"]: v["nom"] for v in lire_index().values()}
        return [{"id": f, "nom": noms.get(Path(f).name, Path(f).stem), "image": f, "retirable": Path(f).parent == ANIME,
                 "version": version_de(f)} for f in images_de(dossiers)]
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
    elif commande == "anime":
        v = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
        ecrire_json(anime_chercher(str(v.get("texte", "")).strip()[:80], max(1, int(v.get("page", 1)))))
    elif commande == "ajouter" and len(sys.argv) > 2:
        v = json.loads(sys.argv[2])
        detourer = bool(v.get("detourer", True))
        if detourer and modele_detourage():
            avec_moteur()  # relance tout de suite avec le Python de Tokimy, avant les téléchargements
        anime_ajouter(v.get("persos", [])[:60], detourer)
    elif commande == "detourer":
        if modele_detourage():
            avec_moteur()
        detourer_restants()
        print(json.dumps({"fin": True}), flush=True)
    elif commande == "retirer" and len(sys.argv) > 2:
        ecrire_json(anime_retirer(sys.argv[2]))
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
