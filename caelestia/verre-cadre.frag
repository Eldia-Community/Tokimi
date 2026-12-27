#version 440
// Verre liquide pour le cadre de Caelestia : la barre, le bord autour de l'écran et les panneaux
// qui en sortent. Le fond d'écran est vu à travers, un peu flouté, et courbé près des bords.
//
// - Cadre (barre + bord) : sa forme est connue (un rectangle aux coins arrondis évidé dans
//   l'écran) ; la distance au bord intérieur est calculée exactement, d'où une lentille et un
//   liseré nets.
// - Panneaux (tableau de bord, lanceur, notifications...) : leur forme vient du dessin de
//   Caelestia (« forme »), qui fond les panneaux dans le cadre ; leur bord est retrouvé dans ce
//   dessin. Leur verre est plus couvrant, pour que le texte reste lisible.
// - Là où un panneau est collé au cadre, il n'y a pas de bord : ni lentille, ni liseré.
// - Ombre douce autour de la forme.
//
// Recompiler après une modification (qt6-shadertools) :
//   /usr/lib/qt6/bin/qsb --glsl "100 es,120,150" --hlsl 50 --msl 12 -o verre-cadre.frag.qsb verre-cadre.frag

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 taille;        // taille de la fenêtre, en pixels
    vec4 bords;         // épaisseur du cadre : gauche (la barre), haut, droite, bas
    float rayon;        // arrondi des coins intérieurs du cadre
    float biseau;       // largeur du bord bombé
    float epaisseur;    // déviation de la lumière au bord, en pixels
    float dispersion;   // 0 à 1
    vec4 voile;         // couleur du verre du cadre ; a : sa force
    vec4 voilePanneau;  // couleur du verre des panneaux ; a : sa force
    float clair;        // 1 : thème clair
    vec2 lumiere;       // d'où vient la lumière (y vers le bas)
    float ombre;        // force de l'ombre
    float flou;         // flou du fond d'écran, en pixels
};

layout(binding = 1) uniform sampler2D forme; // la forme dessinée par Caelestia, en blanc (avec mipmaps)
layout(binding = 2) uniform sampler2D fond;  // le fond d'écran, cadré comme le vrai (avec mipmaps)

// Distance signée au bord d'un rectangle aux coins arrondis (négative dedans), et direction vers
// l'extérieur
float boite(vec2 p, vec2 demi, float r, out vec2 dehors) {
    vec2 q = abs(p) - demi + r;
    if (q.x > 0.0 && q.y > 0.0)
        dehors = normalize(q);
    else
        dehors = q.x > q.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
    dehors *= sign(p + 1e-6);
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

// Le fond d'écran flouté : neuf lectures dans une version réduite de l'image. Au bord de l'écran,
// l'image se prolonge (pas de bande sombre, contrairement à un flou qui mélange du vide).
vec3 fondA(vec2 px, float r) {
    float lod = max(log2(max(r, 1.0)) - 0.5, 0.0);
    vec2 d = r * 0.6 / taille;
    vec2 uv = px / taille;
    vec3 s = textureLod(fond, clamp(uv, vec2(0.0), vec2(1.0)), lod).rgb * 0.2;
    const vec2 cercle[8] = vec2[8](vec2(1.0, 0.0), vec2(0.707, 0.707), vec2(0.0, 1.0), vec2(-0.707, 0.707),
                                   vec2(-1.0, 0.0), vec2(-0.707, -0.707), vec2(0.0, -1.0), vec2(0.707, -0.707));
    for (int i = 0; i < 8; i++)
        s += textureLod(fond, clamp(uv + cercle[i] * d, vec2(0.0), vec2(1.0)), lod).rgb * 0.1;
    return s;
}

float masque(vec2 px, float lod) {
    return textureLod(forme, clamp(px / taille, vec2(0.0), vec2(1.0)), lod).a;
}

// Lentille : le fond pris un peu plus loin dans la direction « dir », chaque couleur un peu
// différemment. r : flou à cet endroit (moindre sur le bord bombé, qui concentre la lumière)
vec3 lentille(vec2 px, vec2 dir, float r) {
    float disp = dispersion * 0.35;
    return vec3(fondA(px + dir * (1.0 + disp), r).r, fondA(px + dir, r).g, fondA(px + dir * (1.0 - disp), r).b);
}

// Bord bombé en quart de cercle : 0 au bord, 1 là où le verre devient plat ; renvoie la pente
float pente(float t) {
    float s = 1.0 - t;
    float h = sqrt(max(1.0 - s * s, 0.0));
    return min(s / max(h, 0.06), 6.0) / 6.0;
}

void main() {
    vec2 px = qt_TexCoord0 * taille;
    float a = texture(forme, qt_TexCoord0).a;
    vec2 L = normalize(lumiere + vec2(1e-5));

    // Hors de la forme : seulement l'ombre (la forme floutée, un peu décalée vers le bas)
    if (a < 0.004) {
        float o = 0.5 * masque(px - vec2(0.0, 2.0), 2.5) + 0.5 * masque(px - vec2(0.0, 3.0), 3.5);
        fragColor = vec4(0.0, 0.0, 0.0, o * ombre) * qt_Opacity;
        return;
    }

    // Le trou du cadre, c'est-à-dire l'écran moins la barre et le bord
    vec2 trouMin = bords.xy;
    vec2 trouMax = taille - bords.zw;
    vec2 demi = max((trouMax - trouMin) * 0.5, vec2(1.0));
    float r = min(rayon, min(demi.x, demi.y));
    vec2 versCadre;
    float dTrou = boite(px - (trouMin + trouMax) * 0.5, demi, r, versCadre); // > 0 : dans le cadre

    // ---- Cadre ----
    // Un panneau collé juste en face ? Alors ce bord n'existe pas
    float bordReel = 1.0 - masque(px - versCadre * (max(dTrou, 0.0) + 2.5), 0.0);
    float t = clamp(dTrou / max(biseau, 1.0), 0.0, 1.0);
    float p = pente(t) * bordReel;
    vec3 c = lentille(px, -versCadre * epaisseur * p, mix(flou, flou * 0.35, p));
    float luma = dot(c, vec3(0.299, 0.587, 0.114));
    c = mix(vec3(luma), c, 1.15);
    c = mix(c, voile.rgb, voile.a);
    c *= 1.0 - 0.10 * p * smoothstep(0.0, 0.5, t);
    // Liseré au bord intérieur, plus vif face à la lumière ; ménisque plus doux juste dedans
    vec2 n = -versCadre; // la surface regarde vers le trou
    float face = pow(max(dot(n, L), 0.0), 1.5);
    float dos = pow(max(dot(n, -L), 0.0), 1.5);
    float lisere = 1.0 - smoothstep(0.0, 1.8, dTrou);
    float menisque = 1.0 - smoothstep(0.5, 5.0, dTrou);
    c += bordReel * (lisere * (0.14 + 0.55 * face + 0.30 * dos) + menisque * (0.12 * face + 0.05 * dos));
    vec4 cadre = vec4(clamp(c, 0.0, 1.0), 1.0);

    // ---- Panneaux ----
    // Leur bord, retrouvé dans la forme : un peu floutée, elle baisse près du bord
    float e = masque(px, 1.3);
    float bordP = clamp((1.0 - e) * 2.6, 0.0, 1.0);
    float h = 3.0;
    vec2 g = vec2(masque(px + vec2(h, 0.0), 2.0) - masque(px - vec2(h, 0.0), 2.0),
                  masque(px + vec2(0.0, h), 2.0) - masque(px - vec2(0.0, h), 2.0));
    vec2 nP = length(g) > 1e-4 ? -normalize(g) : vec2(0.0, -1.0);
    // Un peu de lentille aussi, sur une bande plus étroite
    float tP = clamp((masque(px, 3.0) - 0.5) * 2.0, 0.0, 1.0);
    float pP = pente(tP);
    vec3 cp = lentille(px, nP * epaisseur * 0.6 * pP, mix(flou * 1.3, flou * 0.5, pP));
    cp = mix(cp, voilePanneau.rgb, voilePanneau.a);
    float faceP = pow(max(dot(nP, L), 0.0), 1.5);
    float dosP = pow(max(dot(nP, -L), 0.0), 1.5);
    cp += bordP * (0.10 + 0.45 * faceP + 0.22 * dosP);
    vec4 panneau = vec4(clamp(cp, 0.0, 1.0), 1.0);

    // Là où un panneau rejoint le cadre, on passe de l'un à l'autre en douceur
    float k = mix(8.0, 0.5, bordReel);
    float dansCadre = smoothstep(-k, k, dTrou);
    vec4 couleur = mix(panneau, cadre, dansCadre);
    fragColor = vec4(couleur.rgb * a, a) * qt_Opacity;
}
