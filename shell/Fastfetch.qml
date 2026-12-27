// Logo de fastfetch choisi dans Tokimy (onglet Terminal) : un seul logo, ou ceux d'une catégorie,
// un nouveau à chaque terminal ouvert, dans un ordre tiré au hasard (scripts/fastfetch.py)
pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: f

    readonly property string script: `${Quickshell.shellDir}/../scripts/fastfetch.py`
    property bool lu: false            // le premier état est arrivé
    property bool installe: true       // fastfetch est sur l'ordinateur
    property string shell: ""          // fish, bash ou zsh ; vide : un shell que Tokimy ne sait pas régler
    property var reglage: ({ mode: "aucun", categorie: "", logo: "" })
    property int enJeu: 0              // logos dans la liste du terminal
    property var categories: []        // { id, nom, nomEn, type : "images" ou "integre", nombre, dossier }
    property string dossierImages: ""

    property string vue: ""            // catégorie montrée dans la grille
    property var logos: []             // { id, nom, image } ou { id, nom, html }
    property bool chargement: false
    // « Tous » a des centaines de logos : la grille grandit par paquets, sans recréer ceux déjà là
    readonly property int paquet: 45
    readonly property ListModel affiches: ListModel {}

    readonly property var categorieVue: categories.find(c => c.id === vue) ?? null
    readonly property var categorieChoisie: reglage.mode === "categorie" ? categories.find(c => c.id === reglage.categorie) ?? null : null

    function nomDe(c: var): string { return c ? Tokimy.tr(c.nom, c.nomEn) : ""; }
    // Nom lisible d'un logo choisi : le nom du fichier pour une image
    // Adresse d'une image locale, sûre même avec « # » ou « ? » dans le nom ; v : version, pour la recharger
    function adresse(chemin: string, v: int): string { return "file://" + chemin.split("/").map(encodeURIComponent).join("/") + `?v=${v}`; }
    function nomLogo(logo: string): string { return logo.startsWith("/") ? logo.split("/").pop().replace(/\.[^.]+$/, "") : logo; }

    function lire(): void {
        etatProc.lancer(["python3", script, "etat"], v => {
            if (!v)
                return;
            f.installe = v.fastfetch !== false;
            f.shell = v.shell ?? "";
            f.reglage = v.reglage ?? f.reglage;
            f.enJeu = v.enJeu ?? 0;
            f.categories = v.categories ?? [];
            f.dossierImages = v.dossierImages ?? "";
            f.detourage = v.detourage ?? "";
            f.aDetourer = v.aDetourer ?? 0;
            f.lu = true;
            // première ouverture : la catégorie en jeu, sinon la première qui a des logos
            if (!f.vue || !f.categorieVue) {
                const enJeu = f.categorieChoisie;
                f.voir(enJeu ? enJeu.id : (f.categories.find(c => c.nombre > 0)?.id ?? ""));
            }
        });
    }

    // à l'ouverture de l'onglet : l'état, et la grille relue (images ajoutées dans un dossier)
    function rafraichir(): void {
        lire();
        if (vue)
            voir(vue);
    }

    function voir(id: string): void {
        if (id !== vue) {
            vue = id;
            logos = [];
            affiches.clear();
        }
        if (!id)
            return;
        chargement = true;
        logosProc.lancer(["python3", script, "logos", id], v => {
            if (id !== f.vue)
                return;
            f.logos = Array.isArray(v) ? v : [];
            f.affiches.clear();
            f.montrerPlus();
            f.chargement = false;
        });
    }

    function montrerPlus(): void {
        affiches.append(logos.slice(affiches.count, affiches.count + paquet)
            .map(l => f.ligneGrille(l)));
    }
    function ligneGrille(l: var): var {
        return { ident: l.id, nom: l.nom, html: l.html ?? "", image: l.image ?? "", version: l.version ?? 0, retirable: l.retirable === true };
    }

    // mode : "categorie" (au hasard dans la catégorie), "logo" (toujours le même) ou "aucun" (logo habituel)
    function choisir(mode: string, categorie: string, logo: string): void {
        reglage = { mode: mode, categorie: categorie, logo: logo }; // affiché tout de suite, le script confirme
        choixProc.lancer(["python3", script, "choisir", JSON.stringify(reglage)], v => f.lire());
    }

    function ouvrirDossier(dossier: string): void {
        if (dossier)
            Quickshell.execDetached(["sh", "-c", 'mkdir -p "$1" && exec xdg-open "$1"', "sh", dossier]);
    }

    // ---------- Personnages d'anime d'AniList (catégorie « Personnages anime ») ----------
    property var persos: []            // { id, nom, serie, image, favoris, ajoute }
    property string persosEtat: ""     // "", "cours", "vide", "erreur"
    property string persosTexte: ""
    property int persosPage: 1
    property bool persosSuite: false
    property bool persosCherches: false
    property bool detourer: true       // enlever le fond des portraits
    property string detourage: ""      // modèle qui détoure ; vide : aucun, les portraits gardent leur fond
    property int aDetourer: 0          // portraits téléchargés pas encore détourés
    property var enCours: ({})         // id -> true : dans la file d'ajout
    property var fileAjouts: []        // lots qui attendent le lot en cours
    property string etape: ""          // "", "telechargement", "detourage"
    property int fait: 0
    property int total: 0

    function chercherPersos(plus: bool): void {
        persosEtat = "cours";
        persosProc.lancer(["python3", script, "anime", JSON.stringify({ texte: persosTexte, page: plus ? persosPage + 1 : 1 })], v => {
            if (!v || v.ok !== true) {
                f.persosEtat = "erreur";
                return;
            }
            const vus = new Set(plus ? f.persos.map(p => p.id) : []);
            f.persos = (plus ? f.persos : []).concat(v.resultats.filter(p => !vus.has(p.id)));
            f.persosPage = v.page;
            f.persosSuite = v.suite;
            f.persosEtat = f.persos.length ? "" : "vide";
            f.persosCherches = true;
        });
    }

    // Ajoute des personnages ; un lot à la fois, les suivants attendent
    function ajouterPersos(liste: var): void {
        const nouveaux = liste.filter(p => !p.ajoute && !enCours[p.id]);
        if (!nouveaux.length)
            return;
        const attente = Object.assign({}, enCours);
        for (const p of nouveaux)
            attente[p.id] = true;
        enCours = attente;
        fileAjouts = fileAjouts.concat([nouveaux.map(p => ({ id: p.id, nom: p.nom, serie: p.serie, image: p.image }))]);
        suivantAjout();
    }
    function detourerRestants(): void {
        fileAjouts = fileAjouts.concat([null]);
        suivantAjout();
    }
    function suivantAjout(): void {
        if (ajoutProc.running || !fileAjouts.length)
            return;
        const lot = fileAjouts[0];
        fileAjouts = fileAjouts.slice(1);
        ajoutProc.command = lot ? ["python3", script, "ajouter", JSON.stringify({ persos: lot, detourer: detourer })] : ["python3", script, "detourer"];
        ajoutProc.running = true;
    }
    function marquerAjoute(id: var, ok: bool): void {
        if (ok)
            persos = persos.map(p => p.id === id ? Object.assign({}, p, { ajoute: true }) : p);
        const reste = Object.assign({}, enCours);
        delete reste[id];
        enCours = reste;
    }

    function retirer(chemin: string): void {
        retraitProc.lancer(["python3", script, "retirer", chemin], v => {
            if (v?.ok !== true)
                return;
            for (let i = 0; i < f.affiches.count; i++)
                if (f.affiches.get(i).ident === chemin) {
                    f.affiches.remove(i);
                    break;
                }
            f.logos = f.logos.filter(l => l.id !== chemin);
            f.persos = f.persos.map(p => chemin.endsWith(`-${p.id}.png`) ? Object.assign({}, p, { ajoute: false }) : p);
            f.lire();
        });
    }

    Process {
        id: ajoutProc
        stdout: SplitParser {
            onRead: ligne => {
                let v = null;
                try { v = JSON.parse(ligne); } catch (e) { return; }
                if (v.fin)
                    return;
                f.etape = v.etape;
                f.fait = v.fait;
                f.total = v.total;
                if (v.etape === "telechargement") {
                    f.marquerAjoute(v.id, v.ok === true);
                    // le portrait arrive en tête de la grille, sans la recharger
                    if (v.ok && f.vue === "anime" && !f.logos.some(l => l.id === v.chemin)) {
                        const l = { id: v.chemin, nom: v.nom, image: v.chemin, retirable: true, version: v.version };
                        f.logos = [l].concat(f.logos);
                        f.affiches.insert(0, f.ligneGrille(l));
                    }
                } else if (v.ok) {
                    // détouré : la même image, rechargée sur place
                    for (let i = 0; i < f.affiches.count; i++)
                        if (f.affiches.get(i).ident === v.chemin) {
                            f.affiches.setProperty(i, "version", v.version);
                            break;
                        }
                }
            }
        }
        onExited: {
            f.etape = "";
            if (!f.fileAjouts.length)
                f.enCours = ({});
            f.lire();
            f.suivantAjout();
        }
    }

    component Script: Process {
        id: proc
        property var fini: null
        function lancer(commande: var, suite: var): void {
            running = false;
            fini = suite;
            command = commande;
            running = true;
        }
        stdout: StdioCollector {
            id: sortie
            onStreamFinished: {
                let v = null;
                try { v = JSON.parse(sortie.text); } catch (e) { return; }
                if (proc.fini) proc.fini(v);
            }
        }
    }
    Script { id: etatProc }
    Script { id: logosProc }
    Script { id: choixProc }
    Script { id: persosProc }
    Script { id: retraitProc }
}
