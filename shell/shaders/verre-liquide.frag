#version 440
// Verre liquide, dans l'esprit d'iOS 26 et de macOS Tahoe : des chiffres en verre épais aux bords
// arrondis, qui courbent le fond d'écran près de leurs bords et accrochent la lumière.
//
// La hauteur du verre vient de la forme floutée des chiffres : plate au cœur, elle descend en
// quart de cercle jusqu'au bord. Sa pente donne la normale, d'où la réfraction, le reflet de
// Fresnel sur le pourtour et le reflet de la lumière.
//
// Recompiler après une modification (qt6-shadertools) :
//   /usr/lib/qt6/bin/qsb --glsl "100 es,120,150" --hlsl 50 --msl 12 -o verre-liquide.frag.qsb verre-liquide.frag

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 pas;          // taille d'un pixel, en coordonnées de texture
    float pente;       // largeur du bord arrondi, en pixels
    float refraction;  // déviation maximale au bord, en pixels
    float avecFond;    // 1 : le fond d'écran est derrière ; 0 : fond animé, verre seul
    vec4 teinteVerre;  // couleur du verre (blanc par défaut)
    vec2 lumiere;      // d'où vient la lumière (y vers le bas)
    float eclat;       // 0 à 1 : passage de lumière quand les chiffres changent
};

layout(binding = 1) uniform sampler2D fond;    // le fond d'écran derrière les chiffres, un peu flouté
layout(binding = 2) uniform sampler2D relief;  // la forme des chiffres, floutée
layout(binding = 3) uniform sampler2D forme;   // la forme nette des chiffres

// Hauteur du verre, de 0 au bord à 1 au cœur : un quart de cercle, pour un bord bien rond.
// Au bord net des chiffres, la forme floutée vaut à peu près 0,5.
float hauteur(vec2 uv) {
    float t = clamp((texture(relief, uv).a - 0.4) / 0.6, 0.0, 1.0);
    float r = 1.0 - t;
    return sqrt(max(1.0 - r * r, 0.0));
}

void main() {
    vec2 uv = qt_TexCoord0;
    float a = texture(forme, uv).a;
    if (a < 0.002) {
        fragColor = vec4(0.0);
        return;
    }

    // Pente : différences centrées sur trois lignes (Sobel), plus douces qu'un seul écart
    vec2 dx = vec2(pas.x * 1.5, 0.0);
    vec2 dy = vec2(0.0, pas.y * 1.5);
    float hg = hauteur(uv - dx), hd = hauteur(uv + dx);
    float hh = hauteur(uv - dy), hb = hauteur(uv + dy);
    float hgh = hauteur(uv - dx - dy), hdh = hauteur(uv + dx - dy);
    float hgb = hauteur(uv - dx + dy), hdb = hauteur(uv + dx + dy);
    vec2 g = vec2((hd - hg) * 2.0 + (hdh - hgh) + (hdb - hgb),
                  (hb - hh) * 2.0 + (hgb - hgh) + (hdb - hdh)) / (8.0 * 1.5); // par pixel
    vec2 s = -g * pente;                        // tourné vers l'extérieur, fort près du bord
    vec3 n = normalize(vec3(s, 1.0));
    float h = hauteur(uv);
    float bord = 1.0 - n.z;                     // 0 sur le plat, vers 1 sur le bord

    // Réfraction : près du bord, le fond venu d'à côté est ramené dans le verre,
    // avec une irisation légère (chaque couleur un peu plus déviée que la précédente)
    vec2 dev = n.xy * refraction * pas;
    vec3 vu = vec3(texture(fond, uv + dev).r,
                   texture(fond, uv + dev * 1.04).g,
                   texture(fond, uv + dev * 1.08).b);

    vec3 verre = teinteVerre.rgb;
    vec3 base = mix(verre * 0.62, vu, avecFond);
    // le verre épais éclaircit un peu le fond, davantage sur le pourtour (Fresnel)
    float fresnel = pow(bord, 1.6);
    vec3 c = mix(base, verre, 0.22 + 0.4 * fresnel) * 1.04 + 0.03;

    // Lumière : reflet doux sur le côté tourné vers elle, et un plus faible en face (reflet interne)
    vec3 L = normalize(vec3(lumiere, 0.75));
    vec3 H = normalize(L + vec3(0.0, 0.0, 1.0));
    float reflet = pow(max(dot(n, H), 0.0), 36.0) * smoothstep(0.02, 0.25, bord);
    vec2 cote = length(n.xy) > 0.0001 ? normalize(n.xy) : vec2(0.0);
    float face = dot(cote, normalize(lumiere));
    float interne = pow(max(-face, 0.0), 2.0) * fresnel * 0.35;
    // liseré : la frontière même du verre, un trait de lumière fin aux deux bouts du reflet
    float lisere = (1.0 - smoothstep(0.0, 0.2, h)) * (0.45 + 0.55 * abs(face));
    // passage de lumière quand l'heure change : une bande claire qui traverse les chiffres
    float bande = eclat > 0.0 ? exp(-pow((uv.x - uv.y * 0.35 - (eclat * 1.6 - 0.3)) * 7.0, 2.0)) * sin(eclat * 3.14159) : 0.0;
    c += verre * (reflet * 0.9 + interne + lisere * 0.5 + bande * 0.22 * (0.4 + h));

    // Sans fond d'écran à travers, le verre reste translucide et vit de ses reflets
    float opacite = mix(0.4, 1.0, avecFond);
    float alpha = a * clamp(opacite + fresnel * 0.5 + reflet + lisere * 0.5, 0.0, 1.0);
    fragColor = vec4(min(c, vec3(1.0)) * alpha, alpha) * qt_Opacity;
}
