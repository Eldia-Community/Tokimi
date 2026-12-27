#version 440
// Verre liquide d'iOS 26 pour le cadre de Caelestia : la barre, le bord autour de l'écran et les
// panneaux qui en sortent.
//
// - Verre clair : le fond d'écran se voit au travers, à peine flouté. Un voile (sombre, ou clair
//   en thème clair) s'épaissit seulement là où le fond est vif, pour que la barre reste lisible.
// - Lentille : près de chaque bord, le verre se bombe et ramène vers l'intérieur ce qui est juste
//   à côté, chaque couleur un peu différemment (dispersion).
// - Lumière : un liseré net tout autour, un reflet brillant sur le bombé du côté éclairé, un
//   reflet interne plus doux en face, et le bord qui s'éclaircit (Fresnel).
// - Cadre (barre + bord) : sa forme est connue, la distance au bord intérieur est calculée
//   exactement. Panneaux : leur forme vient du dessin de Caelestia ; leur verre est plus flouté et
//   plus voilé, pour le texte. Là où un panneau est collé au cadre, il n'y a pas de bord.
// - Apparition (prog) : à 0, le cadre d'origine (couleur de surface, ombre de Caelestia) ; le
//   verre apparaît en se mettant à courber la lumière.
//
// Recompiler après une modification (qt6-shadertools) :
//   /usr/lib/qt6/bin/qsb --glsl "100 es,120,150" --hlsl 50 --msl 12 -o verre-cadre.frag.qsb verre-cadre.frag

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 taille;         // taille de la fenêtre, en pixels
    vec4 bords;          // épaisseur du cadre : gauche (la barre), haut, droite, bas
    float rayon;         // arrondi des coins intérieurs du cadre
    float biseau;        // largeur du bord bombé, en pixels
    float epaisseur;     // déviation de la lumière au bord, en pixels
    float dispersion;    // 0 à 1
    vec4 surface;        // couleur de surface du thème ; a : opacité du cadre d'origine
    float clair;         // 1 : thème clair
    vec2 lumiere;        // d'où vient la lumière (y vers le bas)
    float ombre;         // force de l'ombre du verre
    float ombreOrigine;  // force de l'ombre du cadre d'origine
    float flou;          // flou du verre du cadre, en pixels
    float flouPanneau;   // flou du verre des panneaux, en pixels
    float prog;          // 0 : cadre d'origine, 1 : verre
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

vec2 uvDe(vec2 px) {
    return clamp(px / taille, vec2(0.0), vec2(1.0));
}

float luminance(vec3 c) {
    return dot(c, vec3(0.299, 0.587, 0.114));
}

// Le fond d'écran flouté sur un rayon r (pixels), lu dans une version réduite de l'image : au bord
// de l'écran, l'image se prolonge (pas de bande sombre). Petit flou : quatre lectures ; grand :
// neuf, pour rester lisse.
vec3 fondFlou(vec2 px, float r) {
    if (r < 0.75)
        return textureLod(fond, uvDe(px), 0.0).rgb;
    if (r < 6.0) {
        float lod = max(log2(r) - 0.8, 0.0);
        vec2 d1 = vec2(0.55, 0.22) * r;
        vec2 d2 = vec2(-0.22, 0.55) * r;
        return 0.25 * (textureLod(fond, uvDe(px + d1), lod).rgb + textureLod(fond, uvDe(px - d1), lod).rgb
                     + textureLod(fond, uvDe(px + d2), lod).rgb + textureLod(fond, uvDe(px - d2), lod).rgb);
    }
    float lod = max(log2(r) - 0.5, 0.0);
    vec2 d = vec2(r * 0.6);
    vec3 s = textureLod(fond, uvDe(px), lod).rgb * 0.2;
    const vec2 cercle[8] = vec2[8](vec2(1.0, 0.0), vec2(0.707, 0.707), vec2(0.0, 1.0), vec2(-0.707, 0.707),
                                   vec2(-1.0, 0.0), vec2(-0.707, -0.707), vec2(0.0, -1.0), vec2(0.707, -0.707));
    for (int i = 0; i < 8; i++)
        s += textureLod(fond, uvDe(px + cercle[i] * d), lod).rgb * 0.1;
    return s;
}

// Lentille : le fond pris plus loin dans la direction « dir », chaque couleur un peu différemment
// (sans déviation, une seule lecture)
vec3 lentille(vec2 px, vec2 dir, float r) {
    if (dot(dir, dir) < 0.25)
        return fondFlou(px, r);
    // l'écart entre les couleurs reste petit (2 px au plus) : un liseré irisé, pas un arc-en-ciel
    vec2 ecart = normalize(dir) * min(length(dir) * dispersion * 0.3, 2.0);
    return vec3(fondFlou(px + dir + ecart, r).r, fondFlou(px + dir, r).g, fondFlou(px + dir - ecart, r).b);
}

float masque(vec2 px, float lod) {
    return textureLod(forme, uvDe(px), lod).a;
}

// Pente d'un bord bombé en quart de cercle : t de 0 (le bord) à 1 (le plat). Très forte au bord,
// nulle sur le plat, bornée à 1
float pente(float t) {
    float s = 1.0 - t;
    float h = sqrt(max(1.0 - s * s, 0.0));
    return min(s / max(h, 0.06), 6.0) / 6.0;
}

// Voile : plus épais là où le fond est vif (thème sombre) ou sombre (thème clair)
float voile(vec2 px, float base, float maxi) {
    float l = luminance(textureLod(fond, uvDe(px), 5.5).rgb);
    float ecart = clair > 0.5 ? max(0.62 - l, 0.0) : max(l - 0.2, 0.0);
    return clamp(base + 0.8 * ecart, base, maxi);
}

// Le verre vu à travers : vibrance, voile, puis lumière du bord.
// n2 : vers l'extérieur du verre ; p : pente du bombé ; lisere, menisque : 1 tout au bord
vec3 eclairer(vec3 c, float va, vec2 n2, float p, float lisere, float menisque, float force) {
    c = mix(vec3(luminance(c)), c, 1.22);
    c = mix(c, surface.rgb, va);
    vec2 L2 = normalize(lumiere + vec2(1e-5));
    float face = pow(max(dot(n2, L2), 0.0), 1.2);
    float dos = pow(max(dot(n2, -L2), 0.0), 1.2);
    // reflet sur le bombé : la normale du verre (penchée vers l'extérieur) face à la lumière
    vec3 n = normalize(vec3(n2 * p * 2.4, 1.0));
    vec3 H = normalize(normalize(vec3(L2, 0.9)) + vec3(0.0, 0.0, 1.0));
    float reflet = pow(max(dot(n, H), 0.0), 40.0) * smoothstep(0.04, 0.35, p);
    float fresnel = p * p;
    float l = force * (lisere * (0.38 + 0.70 * face + 0.50 * dos)
                     + menisque * (0.18 * face + 0.13 * dos)
                     + reflet * 0.75
                     + fresnel * (0.10 + 0.14 * dos)
                     + 0.025); // le verre ajoute un peu de lumière
    // le bombé est un peu plus sombre juste avant le liseré : de la profondeur
    c *= 1.0 - 0.14 * force * p * (1.0 - lisere);
    return c + vec3(l);
}

void main() {
    vec2 px = qt_TexCoord0 * taille;
    float a = texture(forme, qt_TexCoord0).a;
    float m = clamp(prog, 0.0, 1.0);

    // Hors de la forme : seulement l'ombre (la forme floutée ; celle du verre descend un peu)
    if (a < 0.004) {
        vec2 dy = vec2(0.0, 2.5 * m);
        float o = 0.5 * masque(px - dy, 2.5) + 0.5 * masque(px - dy * 1.3, 3.5);
        fragColor = vec4(0.0, 0.0, 0.0, o * mix(ombreOrigine, ombre, m)) * qt_Opacity;
        return;
    }

    // Le trou du cadre, c'est-à-dire l'écran moins la barre et le bord
    vec2 trouMin = bords.xy;
    vec2 trouMax = taille - bords.zw;
    vec2 demi = max((trouMax - trouMin) * 0.5, vec2(1.0));
    float r = min(rayon, min(demi.x, demi.y));
    vec2 versCadre;
    float dTrou = boite(px - (trouMin + trouMax) * 0.5, demi, r, versCadre); // > 0 : dans le cadre

    // Un panneau collé juste en face ? Alors ce bord du cadre n'existe pas
    float bordReel = 1.0 - masque(px - versCadre * (max(dTrou, 0.0) + 2.5), 0.0);
    // Là où un panneau rejoint le cadre, on passe de l'un à l'autre en douceur ; ailleurs, un seul
    // des deux est calculé
    float k = mix(8.0, 0.5, bordReel);
    float partCadre = smoothstep(-k, k, dTrou);
    vec3 cadre = vec3(0.0);
    vec3 panneau = vec3(0.0);

    // ---- Cadre ----
    if (partCadre > 0.0) {
        float d = max(dTrou, 0.0);
        float t = clamp(d / max(biseau, 1.0), 0.0, 1.0);
        vec2 n2 = -versCadre; // le verre regarde vers le trou
        float p = pente(t) * bordReel;
        // la lentille s'étale sur tout le bombé, plus forte au bord
        float q = (1.0 - t) * (1.0 - t) * bordReel;
        vec3 c = lentille(px, n2 * epaisseur * q * m, mix(flou, flou * 0.4, q));
        float lisere = (1.0 - smoothstep(0.0, 1.6, d)) * bordReel;
        float menisque = (1.0 - smoothstep(0.6, 6.0, d)) * bordReel;
        cadre = eclairer(c, voile(px + n2 * epaisseur * q, 0.16, 0.58), n2, p, lisere, menisque, m);
    }

    // ---- Panneaux ----
    if (partCadre < 1.0) {
        // Leur bord, retrouvé dans la forme : un peu floutée, elle baisse près du bord
        float e = masque(px, 1.3);
        float bordP = clamp((1.0 - e) * 2.6, 0.0, 1.0);
        float h = 3.0;
        vec2 g = vec2(masque(px + vec2(h, 0.0), 2.0) - masque(px - vec2(h, 0.0), 2.0),
                      masque(px + vec2(0.0, h), 2.0) - masque(px - vec2(0.0, h), 2.0));
        vec2 nP = length(g) > 1e-4 ? -normalize(g) : vec2(0.0, -1.0);
        float tP = clamp((masque(px, 4.0) - 0.5) * 2.0, 0.0, 1.0);
        float pP = pente(clamp((masque(px, 2.5) - 0.5) * 2.0, 0.0, 1.0));
        float qP = (1.0 - tP) * (1.0 - tP);
        vec3 cp = lentille(px, nP * epaisseur * 0.8 * qP * m, mix(flouPanneau, flouPanneau * 0.45, qP));
        panneau = eclairer(cp, voile(px, 0.36, 0.7), nP, pP, bordP, bordP * 0.6, m);
    }
    vec3 verre = mix(panneau, cadre, partCadre);

    // Apparition : du cadre d'origine au verre
    vec3 couleur = mix(surface.rgb, clamp(verre, 0.0, 1.0), m);
    float opacite = a * mix(surface.a, 1.0, m);
    fragColor = vec4(couleur * opacite, opacite) * qt_Opacity;
}
