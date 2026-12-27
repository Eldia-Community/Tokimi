#version 440
// Verre liquide d'iOS 26 pour une forme arrondie (dock, panneaux, boutons) : la forme est calculée
// (rectangle aux coins arrondis), pas dessinée, donc nette à toute taille.
//
// - Lentille : près du bord, le verre se bombe en quart de cercle et ramène vers l'intérieur ce qui
//   est juste à côté de la forme ; le cœur, plat, laisse voir le fond sans le déformer.
// - Dispersion : rouge, vert et bleu ne dévient pas tout à fait autant, comme dans un vrai verre.
// - Lumière : un lisere net tout autour, plus vif du côté d'où vient la lumière (elle suit le
//   pointeur, comme le verre d'iOS suit les mouvements du téléphone), un reflet plus doux en face.
// - Appui : le verre s'illumine depuis le point d'appui, et la lumière s'étale dans la forme.
// - Matérialisation : à 0, le verre ne courbe rien et ne se voit pas ; il apparaît en se mettant à
//   courber la lumière, au lieu d'un fondu.
// - Adaptation : sur un fond sombre, le verre fonce un peu ; sur un fond clair, il s'éclaircit.
//
// Recompiler après une modification (qt6-shadertools) :
//   /usr/lib/qt6/bin/qsb --glsl "100 es,120,150" --hlsl 50 --msl 12 -o verre-ios.frag.qsb verre-ios.frag

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 taille;        // taille de toute la zone dessinée, marge comprise, en pixels
    float marge;        // marge autour de la forme : de quoi prendre le fond juste à côté
    float rayon;        // rayon des coins, en pixels
    float biseau;       // largeur du bord bombé, en pixels
    float epaisseur;    // déviation au bord, en pixels
    float dispersion;   // 0 à 1
    float materialise;  // 0 à 1
    vec4 teinte;        // couleur du verre ; a : sa force
    float sombre;       // 0 : fond clair, 1 : fond sombre
    vec2 lumiere;       // d'où vient la lumière (y vers le bas)
    float eclat;        // force des reflets (survol : un peu plus)
    vec2 appuiPos;      // point d'appui, en pixels dans la zone
    float appui;        // 0 à 1
};

layout(binding = 1) uniform sampler2D fond; // ce qui est derrière la zone, déjà un peu flouté

// Distance signée au bord d'un rectangle aux coins arrondis (négative dedans), et direction vers
// l'extérieur
float distanceForme(vec2 p, vec2 demi, float r, out vec2 dehors) {
    vec2 q = abs(p) - demi + r;
    if (q.x > 0.0 && q.y > 0.0)
        dehors = normalize(q);
    else
        dehors = q.x > q.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0);
    dehors *= sign(p + 1e-6);
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

vec3 echantillon(vec2 px) {
    return texture(fond, clamp(px / taille, vec2(0.0), vec2(1.0))).rgb;
}

void main() {
    vec2 px = qt_TexCoord0 * taille;
    vec2 demi = taille * 0.5 - marge;
    float r = min(rayon, min(demi.x, demi.y));
    vec2 dehors;
    float d = distanceForme(px - taille * 0.5, demi, r, dehors);

    // Hors de la forme : rien (le bord est adouci sur un pixel)
    float couverture = clamp(0.5 - d, 0.0, 1.0);
    if (couverture <= 0.0) {
        fragColor = vec4(0.0);
        return;
    }

    float m = clamp(materialise, 0.0, 1.0);
    float b = max(biseau, 1.0);
    // t : 0 au bord, 1 là où le verre devient plat ; h : hauteur, en quart de cercle
    float t = clamp(-d / b, 0.0, 1.0);
    float s = 1.0 - t;
    float h = sqrt(max(1.0 - s * s, 0.0));
    // pente du bombé, bornée : très forte au bord, nulle sur le plat
    float pente = min(s / max(h, 0.06), 6.0) / 6.0;

    // Lentille : on va chercher le fond un peu plus loin vers l'extérieur, d'autant plus près du bord
    float devie = epaisseur * m * pente;
    vec2 dir = dehors * devie;
    float disp = dispersion * 0.35;
    vec3 c;
    c.r = echantillon(px + dir * (1.0 + disp)).r;
    c.g = echantillon(px + dir).g;
    c.b = echantillon(px + dir * (1.0 - disp)).b;

    // Vibrance : un peu plus de couleur, comme le verre d'Apple
    float luma = dot(c, vec3(0.299, 0.587, 0.114));
    c = mix(vec3(luma), c, 1.18);
    // Teinte choisie
    c = mix(c, teinte.rgb, teinte.a * m);
    // Adaptation au fond : voile clair ou sombre
    c = mix(c * 0.93 + 0.07, c * 0.78, sombre);
    // Profondeur : le bord bombé est un peu plus sombre juste avant le lisere
    c *= 1.0 - 0.10 * m * pente * smoothstep(0.0, 0.5, t);

    // Lumière : un lisere net d'un pixel et demi tout autour, très vif face à la lumière et plus
    // discret en face ; juste à l'intérieur, un ménisque plus doux du côté éclairé
    vec2 L = normalize(lumiere + vec2(1e-5));
    float face = pow(max(dot(dehors, L), 0.0), 1.5);
    float dos = pow(max(dot(dehors, -L), 0.0), 1.5);
    float lisere = 1.0 - smoothstep(0.0, 1.8, -d);
    float menisque = 1.0 - smoothstep(0.5, 5.0, -d);
    float interieur = pow(s, 3.0);
    float lumi = eclat * m * (lisere * (0.16 + 0.62 * face + 0.34 * dos)
                              + menisque * (0.14 * face + 0.06 * dos)
                              + interieur * (0.05 * face + 0.025 * dos));
    c += vec3(lumi);

    // Appui : la lumière part du point d'appui et s'étale
    float rayonAppui = mix(0.25, 0.9, appui) * max(demi.x, demi.y);
    float dAppui = length(px - appuiPos) / max(rayonAppui, 1.0);
    c += vec3(0.20 * appui * m * exp(-dAppui * dAppui * 1.6));

    float alpha = couverture * smoothstep(0.0, 0.35, m);
    fragColor = vec4(clamp(c, 0.0, 1.0) * alpha, alpha) * qt_Opacity;
}
