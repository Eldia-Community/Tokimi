// Onglet Terminal de l'éditeur : le logo que fastfetch montre dans le terminal (Fastfetch.qml)
import QtQuick

Column {
    id: pt
    spacing: 12

    component Titre: Txt { color: "#f2f2f5"; font { family: "Rubik"; pixelSize: 15; weight: Font.DemiBold } }
    component Note: Txt { width: pt.width; wrapMode: Text.Wrap; color: "#a9abb5"; font { family: "Rubik"; pixelSize: 13 } }
    // Un choix parmi d'autres (catégorie)
    component Puce: Btn { implicitHeight: 30; radius: 15 }

    readonly property var reglage: Fastfetch.reglage
    readonly property var ici: Fastfetch.categorieVue
    readonly property string nomIci: Fastfetch.nomDe(ici)
    readonly property bool hasardIci: reglage.mode === "categorie" && reglage.categorie === Fastfetch.vue
    readonly property bool anime: Fastfetch.vue === "anime"
    property bool catalogue: false // catalogue d'AniList ouvert

    signal retour

    // temps restant du détourage, environ 6 s par portrait
    function reste(fr: bool): string {
        const min = Math.round((Fastfetch.total - Fastfetch.fait) * 6 / 60);
        return min < 1 ? (fr ? "moins d'une minute" : "less than a minute") : fr ? `encore environ ${min} min` : `about ${min} min left`;
    }

    // à chaque ouverture de l'onglet : l'état du terminal, et les images ajoutées entre-temps
    Component.onCompleted: Fastfetch.rafraichir()

    Btn { icone: "chevron_left"; texte: Tokimy.tr("Réglages", "Settings"); onClic: pt.retour() }
    Titre { text: Tokimy.tr("Logo de fastfetch", "Fastfetch logo") }
    Note {
        text: Tokimy.tr("Le dessin que fastfetch affiche dans le terminal. Choisissez une catégorie : chaque nouveau terminal montre un autre de ses logos, jusqu'à les avoir tous vus. Ou cliquez sur un logo pour le garder.",
            "The picture fastfetch shows in your terminal. Pick a category: each new terminal shows another of its logos, until you have seen them all. Or click a logo to keep it.")
    }

    // ---------- Ce qui est en place ----------
    Rectangle {
        width: pt.width
        height: Math.max(58, textes.height + 24)
        radius: 14
        color: "#2a2c33"
        Rectangle {
            id: pastille
            anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
            width: 34
            height: 34
            radius: 17
            color: pt.reglage.mode === "aucun" ? "#3d3f47" : "#f2f2f5"
            Icone {
                anchors.centerIn: parent
                text: pt.reglage.mode === "categorie" ? "shuffle" : pt.reglage.mode === "logo" ? "push_pin" : "terminal"
                font.pixelSize: 19
                color: pt.reglage.mode === "aucun" ? "#f2f2f5" : "#17181c"
            }
        }
        Column {
            id: textes
            anchors { left: pastille.right; leftMargin: 12; right: habituel.visible ? habituel.left : parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
            spacing: 2
            Txt {
                width: parent.width
                elide: Text.ElideRight
                color: "#f2f2f5"
                font { family: "Rubik"; pixelSize: 14; weight: Font.Medium }
                text: pt.reglage.mode === "categorie" ? Tokimy.tr(`Au hasard : ${Fastfetch.nomDe(Fastfetch.categorieChoisie) || pt.reglage.categorie}`, `Shuffle: ${Fastfetch.nomDe(Fastfetch.categorieChoisie) || pt.reglage.categorie}`)
                    : pt.reglage.mode === "logo" ? Tokimy.tr(`Toujours : ${Fastfetch.nomLogo(pt.reglage.logo)}`, `Always: ${Fastfetch.nomLogo(pt.reglage.logo)}`)
                    : Tokimy.tr("Logo habituel de fastfetch", "Fastfetch's usual logo")
            }
            Txt {
                width: parent.width
                wrapMode: Text.Wrap
                color: "#a9abb5"
                font { family: "Rubik"; pixelSize: 12 }
                text: pt.reglage.mode === "categorie" ? Tokimy.tr(`${Fastfetch.enJeu} logos, un autre à chaque terminal`, `${Fastfetch.enJeu} logos, another one in each terminal`)
                    : pt.reglage.mode === "logo" ? Tokimy.tr("Le même dans chaque terminal", "The same one in every terminal")
                    : Tokimy.tr("Choisissez une catégorie ou un logo ci-dessous.", "Pick a category or a logo below.")
            }
        }
        Btn {
            id: habituel
            visible: pt.reglage.mode !== "aucun"
            anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
            icone: "undo"
            texte: Tokimy.tr("Habituel", "Usual")
            onClic: Fastfetch.choisir("aucun", "", "")
        }
    }
    Note {
        visible: Fastfetch.lu && !Fastfetch.installe
        color: "#ffd9a0"
        text: Tokimy.tr("fastfetch n'est pas installé : installez-le pour voir ces logos dans le terminal.", "fastfetch is not installed: install it to see these logos in your terminal.")
    }
    Note {
        visible: Fastfetch.lu && Fastfetch.installe && Fastfetch.shell === ""
        color: "#ffd9a0"
        text: Tokimy.tr("Votre terminal utilise un shell que Tokimy ne sait pas régler : seuls fish, bash et zsh le sont.", "Your terminal uses a shell Tokimy cannot set up: only fish, bash and zsh are supported.")
    }

    // ---------- Catégories ----------
    Item { width: 1; height: 2 }
    Titre { text: Tokimy.tr("Catégories", "Categories") }
    Flow {
        width: pt.width
        spacing: 6
        Repeater {
            model: Fastfetch.categories
            Puce {
                required property var modelData
                texte: `${Fastfetch.nomDe(modelData)} · ${modelData.nombre}`
                icone: pt.reglage.mode === "categorie" && pt.reglage.categorie === modelData.id ? "shuffle" : ""
                actif: Fastfetch.vue === modelData.id
                onClic: Fastfetch.voir(modelData.id)
            }
        }
    }
    Note { visible: !Fastfetch.lu; text: Tokimy.tr("Chargement…", "Loading…") }

    // Toute la catégorie, un logo différent à chaque terminal
    Btn {
        visible: pt.ici !== null
        width: pt.width
        enabled: (pt.ici?.nombre ?? 0) > 0
        actif: pt.hasardIci
        icone: pt.hasardIci ? "check" : "shuffle"
        texte: pt.hasardIci ? Tokimy.tr(`En place : au hasard dans « ${pt.nomIci} »`, `In use: shuffling “${pt.nomIci}”`)
            : Tokimy.tr(`Au hasard dans « ${pt.nomIci} »`, `Shuffle “${pt.nomIci}”`)
        onClic: if (!pt.hasardIci) Fastfetch.choisir("categorie", Fastfetch.vue, "")
    }

    // Catégories d'images : leur dossier, à remplir soi-même
    Row {
        visible: pt.ici?.type === "images"
        width: pt.width
        spacing: 8
        Note {
            width: pt.width - dossierBtn.width - 8
            anchors.verticalCenter: parent.verticalCenter
            text: (pt.ici?.dossier ?? "").replace(Tokimy.home, "~")
        }
        Btn { id: dossierBtn; icone: "folder_open"; texte: Tokimy.tr("Ouvrir", "Open"); onClic: Fastfetch.ouvrirDossier(pt.ici.dossier) }
    }
    Note {
        visible: pt.ici?.type === "images" && pt.ici.nombre === 0
        text: Tokimy.tr("Mettez vos images (PNG, JPG ou WebP) dans ce dossier, puis revenez sur cet onglet.", "Put your pictures (PNG, JPG or WebP) in this folder, then come back to this tab.")
    }
    // ---------- Personnages d'anime : catalogue d'AniList ----------
    Btn {
        visible: pt.anime
        width: pt.width
        icone: pt.catalogue ? "expand_less" : "person_add"
        texte: pt.catalogue ? Tokimy.tr("Fermer le catalogue", "Close the catalog") : Tokimy.tr("Ajouter des personnages d'anime", "Add anime characters")
        onClic: {
            pt.catalogue = !pt.catalogue;
            if (pt.catalogue && !Fastfetch.persosCherches)
                Fastfetch.chercherPersos(false);
        }
    }
    // téléchargement puis détourage, même catalogue fermé
    Column {
        visible: Fastfetch.etape !== ""
        width: pt.width
        spacing: 6
        Txt {
            width: parent.width
            wrapMode: Text.Wrap
            color: "#f2f2f5"
            font { family: "Rubik"; pixelSize: 13 }
            text: Fastfetch.etape === "telechargement" ? Tokimy.tr(`Téléchargement des portraits : ${Fastfetch.fait} sur ${Fastfetch.total}`, `Downloading portraits: ${Fastfetch.fait} of ${Fastfetch.total}`)
                : Tokimy.tr(`Détourage : ${Fastfetch.fait} sur ${Fastfetch.total}, ${pt.reste(true)}. Les portraits sont déjà dans le terminal.`,
                    `Removing backgrounds: ${Fastfetch.fait} of ${Fastfetch.total}, ${pt.reste(false)}. The portraits are already in your terminal.`)
        }
        Rectangle {
            width: parent.width
            height: 5
            radius: 3
            color: "#3d3f47"
            Rectangle {
                height: parent.height
                radius: 3
                color: "#7fd3ad"
                width: parent.width * (Fastfetch.total > 0 ? Fastfetch.fait / Fastfetch.total : 0)
                Behavior on width { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
            }
        }
    }
    Btn {
        visible: pt.anime && Fastfetch.etape === "" && Fastfetch.aDetourer > 0 && Fastfetch.detourage !== ""
        icone: "content_cut"
        texte: Tokimy.tr(`Détourer les ${Fastfetch.aDetourer} portraits restants`, `Remove the background of ${Fastfetch.aDetourer} remaining portraits`)
        onClic: Fastfetch.detourerRestants()
    }
    Column {
        visible: pt.anime && pt.catalogue
        width: pt.width
        spacing: 10

        Row {
            spacing: 8
            Champ {
                id: recherchePerso
                width: pt.width - chercherPerso.width - 8
                indice: Tokimy.tr("Gojo, Frieren, One Piece… vide : les plus aimés", "Gojo, Frieren, One Piece… empty: most liked")
                Component.onCompleted: texte = Fastfetch.persosTexte
                onValide: { Fastfetch.persosTexte = texte.trim(); Fastfetch.chercherPersos(false); }
            }
            Btn { id: chercherPerso; icone: "search"; texte: Tokimy.tr("Chercher", "Search"); enabled: Fastfetch.persosEtat !== "cours"; onClic: recherchePerso.valide() }
        }
        Bascule {
            width: pt.width
            enabled: Fastfetch.detourage !== ""
            nom: Tokimy.tr("Enlever le fond", "Remove the background")
            aide: Fastfetch.detourage === "isnet-anime" ? Tokimy.tr("Avec le modèle Anime de Tokimy, environ 6 s par personnage, sur votre ordinateur.", "With Tokimy's Anime model, about 6 s per character, on your computer.")
                : Fastfetch.detourage !== "" ? Tokimy.tr("Avec le modèle de détourage de Tokimy, environ 6 s par personnage, sur votre ordinateur. Le modèle Anime (Réglages › Effet de profondeur) détoure mieux les dessins.", "With Tokimy's cutout model, about 6 s per character, on your computer. The Anime model (Settings › Depth effect) handles drawings better.")
                : Tokimy.tr("Téléchargez d'abord un modèle de détourage dans Réglages › Effet de profondeur, de préférence Anime. Sans lui, les portraits gardent leur fond.", "First download a cutout model in Settings › Depth effect, ideally Anime. Without one, portraits keep their background.")
            valeur: Fastfetch.detourer && Fastfetch.detourage !== ""
            onChange: v => Fastfetch.detourer = v
        }
        Btn {
            readonly property int reste: Fastfetch.persos.filter(p => !p.ajoute && !Fastfetch.enCours[p.id]).length
            visible: reste > 0
            width: pt.width
            actif: true
            icone: "group_add"
            texte: Tokimy.tr(`Tout ajouter (${reste})`, `Add them all (${reste})`)
            onClic: Fastfetch.ajouterPersos(Fastfetch.persos)
        }
        Note {
            visible: Fastfetch.persosEtat !== ""
            text: Fastfetch.persosEtat === "cours" ? Tokimy.tr("Recherche…", "Searching…")
                : Fastfetch.persosEtat === "vide" ? Tokimy.tr("Aucun personnage trouvé. Essayez un autre nom, ou le titre de l'anime.", "No character found. Try another name, or the anime's title.")
                : Tokimy.tr("Pas de réponse d'AniList. Vérifiez la connexion, ou réessayez dans une minute.", "No answer from AniList. Check your connection, or try again in a minute.")
        }
        Grid {
            id: grillePersos
            width: pt.width
            columns: 3
            spacing: 8
            readonly property real cote: (width - spacing * (columns - 1)) / columns
            Repeater {
                model: Fastfetch.persos
                Rectangle {
                    id: carte
                    required property var modelData
                    readonly property bool attente: Fastfetch.enCours[modelData.id] === true
                    width: grillePersos.cote
                    height: Math.round(grillePersos.cote * 1.42)
                    radius: 12
                    color: "#26282e"
                    clip: true
                    Image {
                        anchors.fill: parent
                        source: carte.modelData.image
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        sourceSize.width: 240
                        opacity: status === Image.Ready ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 180 } }
                    }
                    // nom et anime lisibles sur n'importe quel portrait
                    Rectangle {
                        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                        height: 46
                        gradient: Gradient {
                            GradientStop { position: 0; color: "transparent" }
                            GradientStop { position: 1; color: "#e6000000" }
                        }
                    }
                    Column {
                        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 7 }
                        Txt { width: parent.width; elide: Text.ElideRight; text: carte.modelData.nom; color: "#f2f2f5"; font { family: "Rubik"; pixelSize: 12; weight: Font.Medium } }
                        Txt { width: parent.width; elide: Text.ElideRight; text: carte.modelData.serie; color: "#c9cad1"; font { family: "Rubik"; pixelSize: 10 } }
                    }
                    // ajouté, en cours, ou au survol : ajouter
                    Rectangle {
                        visible: carte.modelData.ajoute || carte.attente || survolPerso.hovered
                        anchors { right: parent.right; top: parent.top; margins: 6 }
                        width: 26
                        height: 26
                        radius: 13
                        color: carte.modelData.ajoute ? "#7fd3ad" : "#e617181c"
                        Icone {
                            anchors.centerIn: parent
                            text: carte.modelData.ajoute ? "check" : carte.attente ? "hourglass_top" : "add"
                            font.pixelSize: 17
                            color: carte.modelData.ajoute ? "#10241b" : "#f2f2f5"
                        }
                    }
                    HoverHandler { id: survolPerso; cursorShape: carte.modelData.ajoute ? Qt.ArrowCursor : Qt.PointingHandCursor }
                    TapHandler { onTapped: Fastfetch.ajouterPersos([carte.modelData]) }
                }
            }
        }
        Btn {
            visible: Fastfetch.persos.length > 0 && Fastfetch.persosSuite
            icone: "expand_more"
            texte: Fastfetch.persosEtat === "cours" ? Tokimy.tr("Chargement…", "Loading…") : Tokimy.tr("Plus de personnages", "More characters")
            enabled: Fastfetch.persosEtat !== "cours"
            onClic: Fastfetch.chercherPersos(true)
        }
        Note { text: Tokimy.tr("Seuls le texte cherché et la page sont envoyés à AniList, sans compte ; les portraits viennent de son serveur d'images. Les personnages des animes pour adultes ne sont pas montrés.", "Only your search and the page number are sent to AniList, without an account; portraits come from its image server. Characters from adult anime are not shown.") }
        Item { width: 1; height: 4 }
        Titre { text: Tokimy.tr("Vos personnages", "Your characters") }
    }

    Note { visible: Fastfetch.chargement; text: Tokimy.tr("Préparation des logos…", "Preparing the logos…") }

    // ---------- Les logos de la catégorie : un clic garde celui-ci ----------
    Grid {
        id: grille
        width: pt.width
        columns: 3
        spacing: 8
        readonly property real cote: (width - spacing * (columns - 1)) / columns
        Repeater {
            model: Fastfetch.affiches
            Rectangle {
                id: tuile
                required property string ident
                required property string nom
                required property string html
                required property string image
                required property int version
                required property bool retirable
                readonly property bool garde: pt.reglage.mode === "logo" && pt.reglage.logo === ident
                readonly property bool estImage: image !== ""
                // les images au nom tiré au hasard (comme 743e82d3700f) n'affichent pas leur nom
                readonly property string etiquette: estImage && /^[0-9a-f]{8,}$/i.test(nom) ? "" : nom
                width: grille.cote
                height: Math.round(grille.cote * 0.95)
                radius: 12
                color: survol.hovered ? "#30323a" : "#26282e"
                border { width: garde ? 2 : 1; color: garde ? "#f2f2f5" : "#33353d" }
                Behavior on color { ColorAnimation { duration: 120 } }

                // zone du dessin, au-dessus du nom
                Item {
                    id: cadre
                    anchors { fill: parent; margins: 8; bottomMargin: tuile.etiquette ? 24 : 8 }
                    // logo intégré : du texte en couleurs, écrit en 10 px puis réduit pour tenir
                    // (rendu Qt : net à toute taille, sans texture par vignette, même pour les 544 logos)
                    Text {
                        id: dessin
                        visible: !tuile.estImage
                        anchors.centerIn: parent
                        textFormat: Text.RichText
                        text: tuile.estImage ? "" : `<pre>${tuile.html}</pre>`
                        font { family: "monospace"; pixelSize: 10 }
                        color: "#dcdfe4"
                        scale: implicitWidth > 0 ? Math.min(1.3, cadre.width / implicitWidth, cadre.height / implicitHeight) : 1
                        renderType: Text.QtRendering
                    }
                    Image {
                        visible: tuile.estImage
                        anchors.fill: parent
                        source: tuile.estImage ? Fastfetch.adresse(tuile.image, tuile.version) : ""
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                        sourceSize.height: 220
                        smooth: true
                        mipmap: true
                    }
                }
                Txt {
                    visible: tuile.etiquette !== ""
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 7 }
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: tuile.etiquette
                    color: tuile.garde ? "#f2f2f5" : "#a9abb5"
                    font { family: "Rubik"; pixelSize: 11 }
                }
                // le logo gardé, ou au survol : l'épingle
                Rectangle {
                    visible: tuile.garde || survol.hovered
                    anchors { right: parent.right; top: parent.top; margins: 6 }
                    width: 22
                    height: 22
                    radius: 11
                    color: tuile.garde ? "#f2f2f5" : "#cc17181c"
                    Icone { anchors.centerIn: parent; text: "push_pin"; font.pixelSize: 14; color: tuile.garde ? "#17181c" : "#f2f2f5" }
                }
                // personnage ajouté par Tokimy : le retirer
                Rectangle {
                    visible: tuile.retirable && survol.hovered
                    anchors { left: parent.left; top: parent.top; margins: 6 }
                    width: 22
                    height: 22
                    radius: 11
                    color: survolRetrait.hovered ? "#e06c75" : "#cc17181c"
                    Icone { anchors.centerIn: parent; text: "close"; font.pixelSize: 14; color: "#f2f2f5" }
                    HoverHandler { id: survolRetrait }
                    TapHandler { onTapped: Fastfetch.retirer(tuile.ident) }
                }
                HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: if (!tuile.garde && !survolRetrait.hovered) Fastfetch.choisir("logo", "", tuile.ident) }
            }
        }
    }
    Btn {
        visible: Fastfetch.affiches.count < Fastfetch.logos.length
        icone: "expand_more"
        texte: Tokimy.tr(`Plus de logos (${Fastfetch.logos.length - Fastfetch.affiches.count})`, `More logos (${Fastfetch.logos.length - Fastfetch.affiches.count})`)
        onClic: Fastfetch.montrerPlus()
    }
    Note {
        visible: Fastfetch.lu
        text: Tokimy.tr("Le changement se voit dans les nouveaux terminaux. Tokimy ajoute à votre shell un petit réglage, enlevé avec « Habituel ».",
            "The change shows in new terminals. Tokimy adds a small setting to your shell, removed with “Usual”.")
    }
}
