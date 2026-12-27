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
            .map(l => ({ ident: l.id, nom: l.nom, html: l.html ?? "", image: l.image ?? "" })));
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
}
