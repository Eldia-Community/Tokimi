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

    signal retour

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
                        source: tuile.estImage ? "file://" + tuile.image : ""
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
                HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: if (!tuile.garde) Fastfetch.choisir("logo", "", tuile.ident) }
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
        text: Tokimy.tr("Le changement se voit dans les nouveaux terminaux. Tokimy ajoute à votre shell un petit réglage, enlevé avec « Habituel ». Rien n'est envoyé sur Internet.",
            "The change shows in new terminals. Tokimy adds a small setting to your shell, removed with “Usual”. Nothing is sent over the Internet.")
    }
}
