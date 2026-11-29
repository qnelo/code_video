/**
 * Loxosceles laeta (Nicolet, 1849) — araña de rincón chilena.
 * Lámina científica animada en Canvas 2D puro: sin imágenes ni URLs externas, todo es procedural.
 *
 * Fases (40 s a 60 fps = 2400 cuadros):
 *   I    0–9 s      Eclosión: ooteca algodonosa, juveniles translúcidos de ~2 mm y una exuvia.
 *   II   9–19 s     Hábitat lucífugo: oculta tras el marco de un cuadro; la luz del día se apaga y sale.
 *                   Acercamiento anatómico: violín, 6 ojos en 3 díadas, quelíceros y pedipalpos.
 *   III  19–29,5 s  Tela en hamaca en un rincón de 90°, carrera en ráfagas y salto de escape ante la luz.
 *   IV   29,5–40 s  Caza de un pececillo de plata y veneno con esfingomielinasa D.
 *
 * Determinismo: cada cuadro depende solo de su número. El azar sale de generadores con semilla fija y
 * lo que se precalcula (texturas, pelos, hilos de la tela) no depende del cuadro.
 *
 * En este repo:  ./preview.sh proyectos/loxosceles-laeta-claude
 *                ./render.sh proyectos/loxosceles-laeta-claude --cuadro 300,900,1500,2100
 * Suelto (Vite / Puppeteer):  import { drawFrame } from "./escena.js";  drawFrame(ctx, n, 2400)
 */

export const CONFIG = {
  modo: "canvas",
  fps: 60,
  segundos: 40,
  ancho: 1920,
  alto: 1080,
  formato: "mp4",
  audio: "musica.wav", // generada por musica.ts a partir del montaje
  crf: 17,
  fondo: "#0b0907",
};

const W = CONFIG.ancho;
const H = CONFIG.alto;
const TAU = Math.PI * 2;
const SERIF = "'Palatino Linotype', Palatino, P052, 'Noto Serif', 'DejaVu Serif', serif";
const SANS = "'Noto Sans', 'DejaVu Sans', 'Liberation Sans', sans-serif";
const CREMA = "#efe4cc";
const NOCHE = "#0a0f1e";

// ─────────────────────────────────────────────────────────────────────────────
// 1. Utilidades deterministas
// ─────────────────────────────────────────────────────────────────────────────

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
/** 0 → 1 al entrar en `a`, 1 → 0 al salir en `b`, con rampas de `f` segundos. */
const ventana = (t, a, b, f = 0.5) => smooth(a, a + f, t) * (1 - smooth(b - f, b, t));

/** Generador con semilla (mulberry32): misma semilla, misma secuencia. */
function azar(semilla) {
  let a = semilla >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Hash entero → [0, 1). Sin estado: sirve para ruido y para variar detalles por índice. */
function hash(i, j = 0, s = 0) {
  let h = Math.imul(i | 0, 374761393) ^ Math.imul(j | 0, 668265263) ^ Math.imul((s | 0) + 1, 1440662683);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

/** Ruido de valor suave, periódico cada `P` celdas (para texturas que se repiten sin costura). */
function ruido(x, y, P = 1 << 20, s = 0) {
  const ix = Math.floor(x), iy = Math.floor(y), fx = x - ix, fy = y - iy;
  const ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy);
  const m = (n) => ((n % P) + P) % P;
  const a = hash(m(ix), m(iy), s), b = hash(m(ix + 1), m(iy), s);
  const c = hash(m(ix), m(iy + 1), s), d = hash(m(ix + 1), m(iy + 1), s);
  return lerp(lerp(a, b, ux), lerp(c, d, ux), uy);
}

/** Interpola claves [[t, valor], ...]; cada tramo arranca y frena, así una ruta se recorre en ráfagas. */
function claves(kf, t) {
  if (t <= kf[0][0]) return kf[0][1];
  for (let i = 1; i < kf.length; i++) {
    if (t < kf[i][0]) return lerp(kf[i - 1][1], kf[i][1], smooth(kf[i - 1][0], kf[i][0], t));
  }
  return kf[kf.length - 1][1];
}

function rgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function mezcla(a, b, f) {
  const A = rgb(a), B = rgb(b);
  const c = A.map((v, i) => Math.round(lerp(v, B[i], f)));
  return "#" + ((1 << 24) | (c[0] << 16) | (c[1] << 8) | c[2]).toString(16).slice(1);
}
const rgba = (hex, a) => {
  const [r, g, b] = rgb(hex);
  return `rgba(${r},${g},${b},${a})`;
};

/** Local (u adelante, v izquierda) → mundo, para un cuerpo en (x, y) con rumbo `rb`. */
const aMundo = (x, y, rb, u, v) => [x + Math.cos(rb) * u - Math.sin(rb) * v, y + Math.sin(rb) * u + Math.cos(rb) * v];

/** Curva cerrada suave por los puntos medios (controles en los vértices). */
function curvaCerrada(ctx, pts) {
  const n = pts.length;
  const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  let m = mid(pts[n - 1], pts[0]);
  ctx.beginPath();
  ctx.moveTo(m[0], m[1]);
  for (let i = 0; i < n; i++) {
    m = mid(pts[i], pts[(i + 1) % n]);
    ctx.quadraticCurveTo(pts[i][0], pts[i][1], m[0], m[1]);
  }
  ctx.closePath();
}

/** Contorno bilateral: `medio` va del frente (v=0) a la cola (v=0) por el lado izquierdo; se refleja. */
function contornoSimetrico(ctx, medio) {
  curvaCerrada(ctx, [...medio, ...medio.slice(1, -1).reverse().map(([u, v]) => [u, -v])]);
}

/** Segmento ahusado (de ancho wa a wb) con extremos redondos. */
function segmento(ctx, ax, ay, bx, by, wa, wb) {
  const dx = bx - ax, dy = by - ay, l = Math.hypot(dx, dy) || 1e-6;
  const nx = -dy / l, ny = dx / l, ha = wa / 2, hb = wb / 2;
  ctx.beginPath();
  ctx.moveTo(ax + nx * ha, ay + ny * ha);
  ctx.lineTo(bx + nx * hb, by + ny * hb);
  ctx.lineTo(bx - nx * hb, by - ny * hb);
  ctx.lineTo(ax - nx * ha, ay - ny * ha);
  ctx.fill();
  ctx.beginPath();
  ctx.arc(ax, ay, ha, 0, TAU);
  ctx.moveTo(bx + hb, by);
  ctx.arc(bx, by, hb, 0, TAU);
  ctx.fill();
}

// ─────────────────────────────────────────────────────────────────────────────
// 2. Cámaras: el mundo está en milímetros, z hacia arriba (o hacia el observador en una pared)
// ─────────────────────────────────────────────────────────────────────────────

/**
 * Vista ortográfica: `k` píxeles por mm, centrada en (cx, cy). v = { az, inc, roll }: `az` gira el plano,
 * `inc` lo inclina (0 = cenital; z sube en pantalla) y `roll` gira la imagen. Es afín, así que las
 * texturas del plano se dibujan con un `setTransform`.
 */
function camaraOrto(cx, cy, k, ox = W / 2, oy = H / 2, v = {}) {
  const { az = 0, inc = 0, roll = 0 } = v;
  const ca = Math.cos(az), sa = Math.sin(az), ci = Math.cos(inc), si = Math.sin(inc), cr = Math.cos(roll), sr = Math.sin(roll);
  const proyectar = (x, y, z = 0) => {
    const dx = x - cx, dy = y - cy, u = dx * ca + dy * sa, w = (dy * ca - dx * sa) * ci + z * si;
    return { x: ox + (u * cr - w * sr) * k, y: oy - (u * sr + w * cr) * k, s: k, ok: true };
  };
  return {
    proyectar,
    poligono(ctx, pts) {
      ctx.beginPath();
      pts.forEach((p, i) => {
        const q = proyectar(p[0], p[1], p[2] ?? 0);
        i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y);
      });
      ctx.closePath();
    },
  };
}

/** Cámara en perspectiva que mira desde `ojo` hacia `mira`; `focal` en píxeles. */
function camaraPersp(ojo, mira, focal, roll = 0) {
  const f = [mira[0] - ojo[0], mira[1] - ojo[1], mira[2] - ojo[2]];
  const nf = Math.hypot(...f);
  f.forEach((_, i) => (f[i] /= nf));
  let r = [f[1], -f[0], 0];
  const nr = Math.hypot(...r);
  r.forEach((_, i) => (r[i] /= nr));
  let u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]];
  if (roll) {
    const c = Math.cos(roll), s = Math.sin(roll), r0 = r;
    r = r0.map((x, i) => x * c + u[i] * s);
    u = u.map((x, i) => x * c - r0[i] * s);
  }
  const CERCA = 4;
  const camara = (x, y, z) => {
    const d = [x - ojo[0], y - ojo[1], z - ojo[2]];
    return [d[0] * r[0] + d[1] * r[1] + d[2] * r[2], d[0] * u[0] + d[1] * u[1] + d[2] * u[2], d[0] * f[0] + d[1] * f[1] + d[2] * f[2]];
  };
  const pantalla = (c) => {
    const s = focal / Math.max(c[2], CERCA);
    return { x: W / 2 + c[0] * s, y: H / 2 - c[1] * s, s, ok: c[2] > CERCA };
  };
  return {
    proyectar: (x, y, z = 0) => pantalla(camara(x, y, z)),
    /** Polígono recortado contra el plano cercano (los que cruzan por detrás de la cámara no se deforman). */
    poligono(ctx, pts) {
      const cs = pts.map((p) => camara(p[0], p[1], p[2] ?? 0));
      const out = [];
      for (let i = 0; i < cs.length; i++) {
        const a = cs[i], b = cs[(i + 1) % cs.length];
        const ina = a[2] >= CERCA, inb = b[2] >= CERCA;
        if (ina) out.push(a);
        if (ina !== inb) {
          const t = (CERCA - a[2]) / (b[2] - a[2]);
          out.push([lerp(a[0], b[0], t), lerp(a[1], b[1], t), CERCA]);
        }
      }
      ctx.beginPath();
      out.forEach((c, i) => {
        const q = pantalla(c);
        i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y);
      });
      ctx.closePath();
    },
  };
}

/** Órbita: cámara a `dist` mm de `mira`, con azimut y elevación en radianes. */
function camaraOrbita(mira, az, el, dist, focal, roll = 0) {
  const ojo = [
    mira[0] + dist * Math.cos(el) * Math.cos(az),
    mira[1] + dist * Math.cos(el) * Math.sin(az),
    mira[2] + dist * Math.sin(el),
  ];
  return camaraPersp(ojo, mira, focal, roll);
}

/**
 * Transformación afín del plano z = cte alrededor de (x, y) con rumbo `rb`: aproxima localmente la
 * proyección para dibujar un cuerpo pequeño en milímetros locales (u adelante, v izquierda).
 */
function marcoLocal(cam, x, y, z, rb) {
  const c = Math.cos(rb), s = Math.sin(rb), e = 0.5;
  const o = cam.proyectar(x, y, z);
  const a = cam.proyectar(x + c * e, y + s * e, z);
  const b = cam.proyectar(x - s * e, y + c * e, z);
  return [(a.x - o.x) / e, (a.y - o.y) / e, (b.x - o.x) / e, (b.y - o.y) / e, o.x, o.y];
}

// ─────────────────────────────────────────────────────────────────────────────
// 3. Rutas y movimiento
// ─────────────────────────────────────────────────────────────────────────────

/** Catmull-Rom por los puntos, con tabla de longitud de arco para recorrerla a velocidad controlada. */
function ruta(puntos) {
  const pts = [];
  for (let i = 0; i < puntos.length - 1; i++) {
    const p0 = puntos[Math.max(0, i - 1)], p1 = puntos[i], p2 = puntos[i + 1], p3 = puntos[Math.min(puntos.length - 1, i + 2)];
    for (let k = 0; k < 24; k++) {
      const u = k / 24, u2 = u * u, u3 = u2 * u;
      const cr = (a, b, c, d) => 0.5 * (2 * b + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u2 + (-a + 3 * b - 3 * c + d) * u3);
      pts.push([cr(p0[0], p1[0], p2[0], p3[0]), cr(p0[1], p1[1], p2[1], p3[1])]);
    }
  }
  pts.push(puntos[puntos.length - 1]);
  const acum = [0];
  for (let i = 1; i < pts.length; i++) acum.push(acum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  const largo = acum[acum.length - 1];
  const punto = (s) => {
    s = clamp(s, 0, largo);
    let lo = 0, hi = acum.length - 1;
    while (hi - lo > 1) {
      const m = (lo + hi) >> 1;
      if (acum[m] <= s) lo = m;
      else hi = m;
    }
    const f = (s - acum[lo]) / (acum[hi] - acum[lo] || 1);
    return [lerp(pts[lo][0], pts[hi][0], f), lerp(pts[lo][1], pts[hi][1], f)];
  };
  const rumbo = (s) => {
    const a = punto(s - 1.5), b = punto(s + 1.5);
    return Math.atan2(b[1] - a[1], b[0] - a[0]);
  };
  return { largo, punto, rumbo };
}

/** Recorrido: ruta + claves [[t, fracción 0..1]] que dan la distancia avanzada s(t) en mm. */
function movimiento(puntos, kf) {
  const r = ruta(puntos);
  return { r, s: (t) => claves(kf, t) * r.largo };
}

// ─────────────────────────────────────────────────────────────────────────────
// 4. Anatomía de Loxosceles laeta (hembra adulta, mm, vista dorsal; u adelante, v izquierda)
// ─────────────────────────────────────────────────────────────────────────────

// Prosoma piriforme, más angosto en la región cefálica (~5,9 × 4,8 mm).
const PROSOMA = [[2.85, 0], [2.78, 0.7], [2.4, 1.25], [1.7, 1.8], [0.7, 2.28], [-0.5, 2.42], [-1.6, 2.2], [-2.5, 1.6], [-3.0, 0.75], [-3.1, 0]];
// Mancha en violín: el cuerpo ancho rodea la zona ocular y el cuello corre hacia atrás, hasta la fóvea.
const VIOLIN = [[2.28, 0], [2.22, 0.42], [1.98, 0.7], [1.58, 0.8], [1.18, 0.68], [0.8, 0.46], [0.35, 0.3], [-0.3, 0.24], [-0.95, 0.22], [-1.3, 0.32], [-1.62, 0.26], [-1.75, 0]];
// Opistosoma oval y voluminoso de hembra (~8,2 × 6,7 mm).
const ABDOMEN = [[-3.25, 0], [-3.4, 1.3], [-4.0, 2.4], [-5.3, 3.1], [-7.2, 3.38], [-9.1, 3.05], [-10.4, 2.2], [-11.2, 1.1], [-11.45, 0]];
// Seis ojos en tres díadas: una mediana al frente (algo mayor) y dos laterales, en U abierta hacia atrás.
const OJOS = [[2.45, 0.2, 0.2], [2.1, 0.86, 0.165], [1.8, 0.99, 0.16]];
// Patas: raíz en el prosoma, largo total y ángulo del pie en reposo (desde el frente, hacia afuera).
// Proporciones aproximadas: II la más larga, III la más corta; todas finas y largas.
const PATAS = [
  { u: 1.45, v: 1.75, L: 23, a: 0.6 },
  { u: 0.5, v: 2.15, L: 26, a: 1.12 },
  { u: -0.55, v: 2.15, L: 19.5, a: 1.98 },
  { u: -1.5, v: 1.75, L: 24, a: 2.6 },
];
const ALCANCE = 0.78;

// Pilosidad aterciopelada del abdomen y setas del prosoma, fijas en coordenadas locales.
const PELOS_ABD = (() => {
  const r = azar(77), out = [[], []];
  for (let i = 0; i < 620; i++) {
    const u = lerp(-3.7, -11.1, r());
    const m = 3.3 * Math.sqrt(Math.max(0, 1 - ((u + 7.35) / 4.05) ** 2));
    const v = (r() * 2 - 1) * m * 0.93;
    const ang = Math.PI - (v / 3.4) * 0.6 + (r() - 0.5) * 0.6, l = 0.28 + r() * 0.4;
    out[r() < 0.55 ? 0 : 1].push([u, v, u + Math.cos(ang) * l, v + Math.sin(ang) * l]);
  }
  return out;
})();
const PELOS_PRO = (() => {
  const r = azar(91), out = [];
  for (let i = 0; i < 90; i++) {
    const u = lerp(-2.6, 2.1, r());
    const m = 2.1 * Math.sqrt(Math.max(0, 1 - ((u + 0.1) / 2.8) ** 2)), v = (r() * 2 - 1) * m;
    const ang = Math.atan2(-v * 0.4, 1) + (r() - 0.5) * 0.5, l = 0.2 + r() * 0.2;
    out.push([u, v, u + Math.cos(ang) * l, v + Math.sin(ang) * l]);
  }
  return out;
})();

const PALETAS = {
  adulta: {
    alfa: 1, pata: "#8b5e38", pataBorde: "#3b2514", pataLuz: "#c99a66", articulacion: "#4a2e18", seda: "#dcc6a4",
    pro0: "#c7935c", pro1: "#9a6537", pro2: "#5e3a1d", borde: "#3a2210", violin: "#3b2312", estria: "#5a3418",
    abd0: "#86674d", abd1: "#5c4230", abd2: "#38271a", pelo1: "#d6bf9e", pelo2: "#24170e",
    quel: "#6b3a1e", unia: "#1f120a", ojo: "#0d0907", anillo: "#e2c9a0", palpo: "#93643c", pelos: true,
  },
  // Recién emergidos: cutícula pálida, translúcida, sin el violín marcado todavía.
  juvenil: {
    alfa: 0.8, pata: "#eadfc8", pataBorde: "#9c8a6c", pataLuz: "#fbf6ea", articulacion: "#b9a582", seda: "#f4ecdc",
    pro0: "#f2e8d2", pro1: "#ddcba8", pro2: "#b9a27c", borde: "#8d7856", violin: null, estria: "#b49c76",
    abd0: "#ece0c6", abd1: "#d4c19c", abd2: "#a99270", pelo1: "#fff8ea", pelo2: "#9c8866",
    quel: "#d7c09a", unia: "#7a5e3c", ojo: "#2a1a10", anillo: "#f3e7cf", palpo: "#e6d9bf", pelos: false,
  },
  // Muda: solo la cutícula vacía, casi transparente.
  exuvia: {
    alfa: 0.5, pata: "#e3d3b1", pataBorde: "#8a7350", pataLuz: "#fbf3e2", articulacion: "#a88f68", seda: "#efe2c8",
    pro0: "#efe1c3", pro1: "#d8c49d", pro2: "#b39a72", borde: "#7d6644", violin: "#b69a70", estria: "#a68c66",
    abd0: "#e6d7b8", abd1: "#cdb994", abd2: "#a28b67", pelo1: "#fff6e6", pelo2: "#8f7a58",
    quel: "#cdb48c", unia: "#7d6444", ojo: null, anillo: "#f6ead2", palpo: "#dcccaa", pelos: false,
  },
};
const CACHE_PAL = new Map();
/** Paleta oscurecida hacia el azul nocturno (`osc` 0..1). */
function paleta(nombre, osc = 0) {
  const q = Math.round(clamp(osc) * 40) / 40, k = nombre + q;
  if (!CACHE_PAL.has(k)) {
    const p = {};
    for (const [c, v] of Object.entries(PALETAS[nombre])) p[c] = typeof v === "string" ? mezcla(v, NOCHE, q * 0.85) : v;
    CACHE_PAL.set(k, p);
  }
  return CACHE_PAL.get(k);
}

/** IK de dos huesos en el plano vertical raíz–pie: la rodilla (fémur–patela) sube, como en una araña. */
function rodilla(raiz, pie, l1, l2) {
  const dx = pie[0] - raiz[0], dy = pie[1] - raiz[1], dz = pie[2] - raiz[2];
  const dh = Math.hypot(dx, dy) || 1e-6, d = Math.min(Math.hypot(dh, dz), (l1 + l2) * 0.999);
  const a = Math.atan2(dz, dh) + Math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1));
  return [raiz[0] + (dx / dh) * l1 * Math.cos(a), raiz[1] + (dy / dh) * l1 * Math.cos(a), raiz[2] + l1 * Math.sin(a)];
}

/**
 * Articulaciones de una pata: fémur hasta la rodilla, tibia arqueada, metatarso y tarso hasta el suelo.
 * `giro` rota la rodilla hacia afuera en planta: vista desde arriba la pata se quiebra en la patela.
 */
function geometriaPata(raiz, pie, L, giro = 0) {
  const rod = rodilla(raiz, pie, 0.4 * L, 0.6 * L);
  const ox0 = rod[0] - raiz[0], oy0 = rod[1] - raiz[1], cg = Math.cos(giro), sg = Math.sin(giro);
  rod[0] = raiz[0] + ox0 * cg - oy0 * sg;
  rod[1] = raiz[1] + ox0 * sg + oy0 * cg;
  const dh = Math.hypot(pie[0] - raiz[0], pie[1] - raiz[1]) || 1e-6;
  const ox = (pie[0] - raiz[0]) / dh, oy = (pie[1] - raiz[1]) / dh;
  const dl = Math.hypot(pie[0] - rod[0], pie[1] - rod[1], pie[2] - rod[2]);
  const tob = [lerp(rod[0], pie[0], 0.45) + ox * 0.05 * dl, lerp(rod[1], pie[1], 0.45) + oy * 0.05 * dl, lerp(rod[2], pie[2], 0.45) + 0.14 * dl];
  const tar = [lerp(tob[0], pie[0], 0.78), lerp(tob[1], pie[1], 0.78), lerp(tob[2], pie[2], 0.78) + 0.03 * dl];
  return { raiz, rod, tob, tar, pie };
}

/**
 * Estado de una araña que recorre `mov` en el instante `t`. Marcha en tetrápodo alterno
 * (I y III de un lado con II y IV del otro): cada pie queda clavado donde lo dejó y vuela al
 * siguiente apoyo, ambos calculados desde la distancia recorrida, así que es determinista.
 *
 * o: { mov, t, esc, altura(x,y), salto, quel, abd, tantear, palpar, pie(i, pie, raiz) }
 */
function arana(o) {
  const esc = o.esc ?? 1, alt = o.altura ?? (() => 0), mov = o.mov, t = o.t;
  const s = mov.s(t), vel = Math.abs(mov.s(t + 0.02) - mov.s(t - 0.02)) / 0.04;
  const [x, y] = mov.r.punto(s), rb = mov.r.rumbo(s);
  const zs = alt(x, y), salto = o.salto ?? 0;
  const z = zs + 1.8 * esc + salto;
  const C = 12 * esc, duty = 0.55, mueve = clamp(vel / (6 * esc)), recoge = clamp(salto / (2.5 * esc));
  const tantear = (o.tantear ?? 0) * (1 - mueve);
  // Quieta desde hace un rato: los pies se reacomodan a la postura de reposo, de a uno.
  const calma = 1 - clamp(Math.abs(s - mov.s(t - 0.45)) / (2.5 * esc));
  const patas = [];
  for (let i = 0; i < 8; i++) {
    const sd = i < 4 ? 1 : -1, par = i % 4, P = PATAS[par];
    const fase = ((par % 2 === 0) === (sd > 0) ? 0 : 0.5) + par * 0.04;
    const reposo = (ss) => {
      const [qx, qy] = mov.r.punto(ss);
      return aMundo(qx, qy, mov.r.rumbo(ss), (P.u + ALCANCE * P.L * Math.cos(P.a)) * esc, sd * (P.v + ALCANCE * P.L * Math.sin(P.a)) * esc);
    };
    const u = s / C + fase, k = Math.floor(u), f = u - k;
    let pie;
    if (f < duty) pie = [...reposo((k + duty / 2 - fase) * C), 0];
    else {
      const w = (f - duty) / (1 - duty), e = smooth(0, 1, w);
      const a = reposo((k + duty / 2 - fase) * C), b = reposo((k + 1 + duty / 2 - fase) * C);
      pie = [lerp(a[0], b[0], e), lerp(a[1], b[1], e), Math.sin(Math.PI * w) * 2.5 * esc * mueve];
    }
    const cl = smooth(0, 1, clamp(calma * 1.7 - par * 0.16 - (sd > 0 ? 0 : 0.08)));
    if (cl > 0) {
      const n = reposo(s);
      pie = [lerp(pie[0], n[0], cl), lerp(pie[1], n[1], cl), pie[2] * (1 - cl) + Math.sin(Math.PI * cl) * 1.2 * esc * (1 - calma)];
    }
    pie[2] += alt(pie[0], pie[1]);
    const raiz = [...aMundo(x, y, rb, P.u * esc, sd * P.v * esc), z - 0.3 * esc];
    // Patas I: tantean el aire cuando está quieta (son sensoriales).
    if (par === 0 && tantear > 0) pie[2] += tantear * Math.max(0, Math.sin(t * 6 + sd * 1.9)) * 3 * esc;
    // En el salto las patas se recogen bajo el cuerpo.
    if (recoge > 0) {
      pie = [lerp(pie[0], lerp(raiz[0], pie[0], 0.62), recoge), lerp(pie[1], lerp(raiz[1], pie[1], 0.62), recoge), lerp(pie[2], z - 1.2 * esc, recoge)];
    }
    if (o.pie) pie = o.pie(i, pie, raiz);
    patas.push(geometriaPata(raiz, pie, P.L * esc, sd * (par < 2 ? 0.34 : -0.3)));
  }
  return { x, y, z, zs, rumbo: rb, esc, vel, patas, t, quel: o.quel ?? 0, abd: o.abd ?? 1, palpar: o.palpar ?? 0 };
}

/** Exuvia: cutícula vacía con las patas plegadas y el caparazón levantado como tapa. */
function exuvia(x, y, rumbo, esc) {
  const patas = [];
  for (let i = 0; i < 8; i++) {
    const sd = i < 4 ? 1 : -1, P = PATAS[i % 4], j = hash(i, 3, 9) - 0.5;
    const pts = [[...aMundo(x, y, rumbo, P.u * esc, sd * P.v * esc), 0.25 * esc]];
    let ang = P.a + j * 0.6;
    for (const [fr, giro] of [[0.36, 0], [0.3, 0.9 + j], [0.22, -0.8 - j], [0.08, 0.5]]) {
      ang += giro;
      const d = rumbo + sd * ang, q = pts[pts.length - 1], l = P.L * esc * fr;
      pts.push([q[0] + Math.cos(d) * l, q[1] + Math.sin(d) * l, 0.1 * esc]);
    }
    patas.push({ raiz: pts[0], rod: pts[1], tob: pts[2], tar: pts[3], pie: pts[4] });
  }
  return { x, y, z: 0.3 * esc, zs: 0, rumbo, esc, patas, t: 0, quel: 0, abd: 0.82, palpar: 0, tapa: { du: 0.7, dv: 0.3, rot: 0.28 } };
}

// ─────────────────────────────────────────────────────────────────────────────
// 5. Dibujo de la araña
// ─────────────────────────────────────────────────────────────────────────────

function dibujarPata(ctx, cam, g, esc, pal, i, det) {
  const P = [g.raiz, g.rod, g.tob, g.tar, g.pie].map((p) => cam.proyectar(p[0], p[1], p[2]));
  const w = [0.62, 0.5, 0.36, 0.25, 0.17].map((x, k) => x * esc * P[k].s);
  ctx.fillStyle = pal.pataBorde;
  for (let k = 0; k < 4; k++) segmento(ctx, P[k].x, P[k].y, P[k + 1].x, P[k + 1].y, w[k] + 1.2, w[k + 1] + 1.2);
  ctx.fillStyle = pal.pata;
  for (let k = 0; k < 4; k++) segmento(ctx, P[k].x, P[k].y, P[k + 1].x, P[k + 1].y, w[k], w[k + 1]);
  // Brillo de la cutícula hacia la luz (arriba a la izquierda en pantalla)
  ctx.strokeStyle = pal.pataLuz;
  ctx.lineWidth = Math.max(0.6, w[1] * 0.25);
  ctx.beginPath();
  P.forEach((p, k) => (k ? ctx.lineTo(p.x - w[k] * 0.18, p.y - w[k] * 0.18) : ctx.moveTo(p.x - w[k] * 0.18, p.y - w[k] * 0.18)));
  ctx.save();
  ctx.globalAlpha *= 0.5;
  ctx.stroke();
  ctx.restore();
  // Articulaciones: patela y unión tibia–metatarso algo más oscuras
  ctx.fillStyle = pal.articulacion;
  ctx.beginPath();
  for (const k of [1, 2]) {
    ctx.moveTo(P[k].x + w[k] * 0.55, P[k].y);
    ctx.arc(P[k].x, P[k].y, w[k] * 0.55, 0, TAU);
  }
  ctx.fill();
  // Sedas táctiles en tibia, metatarso y tarso
  if (det > 5) {
    ctx.strokeStyle = pal.seda;
    ctx.lineWidth = Math.max(0.5, 0.045 * det);
    ctx.beginPath();
    for (let k = 1; k < 4; k++) {
      const a = P[k], b = P[k + 1], l = Math.hypot(b.x - a.x, b.y - a.y) || 1, ux = (b.x - a.x) / l, uy = (b.y - a.y) / l;
      const n = k === 3 ? 3 : 7;
      for (let j = 0; j < n; j++) {
        const fr = (j + 0.5) / n, sd = j % 2 ? 1 : -1, wk = lerp(w[k], w[k + 1], fr) / 2;
        const ang = sd * (0.45 + 0.35 * hash(i, k * 9 + j)), ca = Math.cos(ang), sa = Math.sin(ang);
        const hx = ux * ca - uy * sa, hy = ux * sa + uy * ca, len = (0.45 + 0.5 * hash(j, i, k)) * det;
        const bx = lerp(a.x, b.x, fr) - uy * sd * wk, by = lerp(a.y, b.y, fr) + ux * sd * wk;
        ctx.moveTo(bx, by);
        ctx.lineTo(bx + hx * len, by + hy * len);
      }
    }
    ctx.save();
    ctx.globalAlpha *= 0.7;
    ctx.stroke();
    ctx.restore();
  }
}

function trazoAbdomen(ctx, abd) {
  ctx.save();
  ctx.translate(-3.2, 0);
  ctx.scale(abd, abd);
  ctx.translate(3.2, 0);
  contornoSimetrico(ctx, ABDOMEN);
  ctx.restore();
}

/** Cuerpo en coordenadas locales (mm de hembra adulta; la escala ya está aplicada). */
function cuerpo(ctx, e, pal, det, hl) {
  const t = e.t;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  // Pedipalpos: largos y finos, de hembra (sin bulbo copulador)
  for (const sd of [1, -1]) {
    let ang = sd * 0.34 + Math.sin(t * 2.1 + sd * 1.3) * 0.08 + e.palpar * Math.sin(t * 11 + sd * 2) * 0.14;
    let p = [2.3, sd * 0.92];
    const pts = [p];
    for (const l of [1.9, 1.35, 1.75]) {
      p = [p[0] + Math.cos(ang) * l, p[1] + Math.sin(ang) * l];
      pts.push(p);
      ang -= sd * 0.13;
    }
    const ws = [0.42, 0.36, 0.3, 0.2];
    for (const [col, extra] of [[pal.pataBorde, 0.14], [pal.palpo, 0]]) {
      ctx.fillStyle = col;
      for (let k = 0; k < 3; k++) segmento(ctx, pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1], ws[k] + extra, ws[k + 1] + extra);
    }
  }

  // Quelíceros fusionados en la base, con uñas inoculadoras que se abren al morder
  for (const sd of [1, -1]) {
    ctx.beginPath();
    ctx.ellipse(3.0, sd * 0.43, 0.9, 0.47, sd * 0.1, 0, TAU);
    const g = ctx.createLinearGradient(2.2, 0, 3.9, 0);
    g.addColorStop(0, pal.borde);
    g.addColorStop(0.55, pal.quel);
    g.addColorStop(1, pal.pro1);
    ctx.fillStyle = g;
    ctx.fill();
    ctx.lineWidth = 0.07;
    ctx.strokeStyle = pal.borde;
    ctx.stroke();
    const ab = e.quel;
    ctx.beginPath();
    ctx.moveTo(3.72, sd * 0.55);
    ctx.quadraticCurveTo(4.1 + 0.35 * ab, sd * (0.55 + 0.35 * ab), 3.98 + 0.6 * ab, sd * (0.18 + 0.55 * ab));
    ctx.lineWidth = 0.16;
    ctx.strokeStyle = pal.unia;
    ctx.stroke();
  }

  // Pedicelo
  ctx.fillStyle = pal.borde;
  ctx.fillRect(-3.45, -0.42, 0.5, 0.84);

  // Opistosoma
  trazoAbdomen(ctx, e.abd);
  let g = ctx.createRadialGradient(-7.0 + hl[0] * 1.5, hl[1] * 1.5, 0.3, -7.3, 0, 4.6 * e.abd);
  g.addColorStop(0, pal.abd0);
  g.addColorStop(0.65, pal.abd1);
  g.addColorStop(1, pal.abd2);
  ctx.fillStyle = g;
  ctx.fill();
  ctx.save();
  ctx.translate(-3.2, 0);
  ctx.scale(e.abd, e.abd);
  ctx.translate(3.2, 0);
  if (pal.pelos && det > 6) {
    ctx.lineWidth = 0.05;
    PELOS_ABD.forEach((grupo, gi) => {
      ctx.strokeStyle = gi ? pal.pelo2 : pal.pelo1;
      ctx.globalAlpha = (gi ? 0.45 : 0.32) * pal.alfa;
      ctx.beginPath();
      for (const [u0, v0, u1, v1] of grupo) {
        ctx.moveTo(u0, v0);
        ctx.lineTo(u1, v1);
      }
      ctx.stroke();
    });
    ctx.globalAlpha = pal.alfa;
  }
  // Hileras
  ctx.fillStyle = pal.borde;
  ctx.beginPath();
  ctx.ellipse(-11.3, 0.22, 0.3, 0.17, 0, 0, TAU);
  ctx.ellipse(-11.3, -0.22, 0.3, 0.17, 0, 0, TAU);
  ctx.fill();
  ctx.restore();
  // Brillo aterciopelado
  g = ctx.createRadialGradient(-6.8 + hl[0] * 1.8, hl[1] * 1.8, 0.1, -6.8 + hl[0] * 1.8, hl[1] * 1.8, 3);
  g.addColorStop(0, "rgba(255,240,220,0.16)");
  g.addColorStop(1, "rgba(255,240,220,0)");
  ctx.fillStyle = g;
  trazoAbdomen(ctx, e.abd);
  ctx.fill();
  ctx.lineWidth = 0.08;
  ctx.strokeStyle = pal.abd2;
  ctx.stroke();

  // Prosoma
  ctx.save();
  if (e.tapa) {
    ctx.translate(e.tapa.du, e.tapa.dv);
    ctx.rotate(e.tapa.rot);
  }
  contornoSimetrico(ctx, PROSOMA);
  g = ctx.createRadialGradient(0.2 + hl[0] * 0.8, hl[1] * 0.8, 0.2, 0, 0, 3.1);
  g.addColorStop(0, pal.pro0);
  g.addColorStop(0.6, pal.pro1);
  g.addColorStop(1, pal.pro2);
  ctx.fillStyle = g;
  ctx.fill();
  ctx.lineWidth = 0.09;
  ctx.strokeStyle = pal.borde;
  ctx.stroke();
  // Estrías radiales desde la fóvea
  ctx.strokeStyle = pal.estria;
  ctx.lineWidth = 0.07;
  ctx.globalAlpha = 0.5 * pal.alfa;
  ctx.beginPath();
  for (const sd of [1, -1]) {
    for (const [u, v] of [[1.0, 1.95], [-0.05, 2.2], [-1.05, 2.1], [-2.1, 1.55]]) {
      ctx.moveTo(-1.5 + (u + 1.5) * 0.25, sd * v * 0.25);
      ctx.lineTo(-1.5 + (u + 1.5) * 0.88, sd * v * 0.88);
    }
  }
  ctx.stroke();
  ctx.globalAlpha = pal.alfa;
  // Violín: borde difuso y luego el cuerpo
  if (pal.violin) {
    ctx.save();
    ctx.fillStyle = pal.violin;
    ctx.globalAlpha = 0.3 * pal.alfa;
    ctx.translate(0.25, 0);
    ctx.scale(1.07, 1.12);
    ctx.translate(-0.25, 0);
    contornoSimetrico(ctx, VIOLIN);
    ctx.fill();
    ctx.restore();
    ctx.fillStyle = pal.violin;
    ctx.globalAlpha = 0.86 * pal.alfa;
    contornoSimetrico(ctx, VIOLIN);
    ctx.fill();
    ctx.globalAlpha = pal.alfa;
  }
  // Fóvea
  ctx.strokeStyle = pal.borde;
  ctx.lineWidth = 0.16;
  ctx.beginPath();
  ctx.moveTo(-1.35, 0);
  ctx.lineTo(-1.75, 0);
  ctx.stroke();
  // Setas recostadas del caparazón
  if (det > 9) {
    ctx.strokeStyle = pal.pelo1;
    ctx.globalAlpha = 0.35 * pal.alfa;
    ctx.lineWidth = 0.04;
    ctx.beginPath();
    for (const [u0, v0, u1, v1] of PELOS_PRO) {
      ctx.moveTo(u0, v0);
      ctx.lineTo(u1, v1);
    }
    ctx.stroke();
    ctx.globalAlpha = pal.alfa;
  }
  // Ojos: 3 díadas
  for (const sd of [1, -1]) {
    for (const [u, v, r] of OJOS) {
      ctx.beginPath();
      ctx.arc(u, sd * v, r * 1.35, 0, TAU);
      ctx.fillStyle = rgba(pal.anillo, 0.55);
      ctx.fill();
      ctx.beginPath();
      ctx.arc(u, sd * v, r, 0, TAU);
      ctx.fillStyle = pal.ojo ?? "rgba(0,0,0,0)";
      if (pal.ojo) ctx.fill();
      else {
        ctx.lineWidth = 0.05;
        ctx.strokeStyle = pal.borde;
        ctx.stroke();
      }
      if (pal.ojo) {
        ctx.beginPath();
        ctx.arc(u + hl[0] * r * 0.4, sd * v + hl[1] * r * 0.4, r * 0.32, 0, TAU);
        ctx.fillStyle = "rgba(255,250,240,0.85)";
        ctx.fill();
      }
    }
  }
  // Brillo especular del caparazón
  g = ctx.createRadialGradient(hl[0] * 1.1, hl[1] * 1.1, 0.05, hl[0] * 1.1, hl[1] * 1.1, 1.6);
  g.addColorStop(0, "rgba(255,245,225,0.22)");
  g.addColorStop(1, "rgba(255,245,225,0)");
  ctx.fillStyle = g;
  contornoSimetrico(ctx, PROSOMA);
  ctx.fill();
  if (e.tapa) {
    ctx.strokeStyle = pal.borde;
    ctx.lineWidth = 0.1;
    ctx.stroke();
  }
  ctx.restore();
}

/**
 * Araña completa: sombras, patas (en pantalla, desde las articulaciones 3D) y cuerpo
 * (en el plano local del cuerpo). o: { luz: [lx, ly] dirección de la sombra por mm de altura, sombra }
 */
function dibujarArana(ctx, cam, e, pal, o = {}) {
  const [lx, ly] = o.luz ?? [0.35, -0.45], sombra = o.sombra ?? 0.3;
  const det = cam.proyectar(e.x, e.y, e.z).s * e.esc;
  ctx.save();
  ctx.globalAlpha = pal.alfa;
  if (sombra > 0) {
    const h = e.z - e.zs;
    ctx.setTransform(...marcoLocal(cam, e.x + lx * h, e.y + ly * h, e.zs, e.rumbo));
    ctx.scale(e.esc, e.esc);
    ctx.fillStyle = `rgba(8,5,3,${sombra * 0.5})`;
    contornoSimetrico(ctx, PROSOMA);
    ctx.fill();
    trazoAbdomen(ctx, e.abd);
    ctx.fill();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.strokeStyle = `rgba(8,5,3,${sombra * 0.4})`;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    const sp = (p) => cam.proyectar(p[0] + lx * (p[2] - e.zs), p[1] + ly * (p[2] - e.zs), e.zs);
    for (const g of e.patas) {
      const a = sp(g.raiz), b = sp(g.rod), c = sp(g.tob), d = sp(g.pie);
      ctx.lineWidth = Math.max(0.8, 0.4 * e.esc * a.s);
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.lineTo(c.x, c.y);
      ctx.lineTo(d.x, d.y);
      ctx.stroke();
    }
  }
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  e.patas.forEach((g, i) => dibujarPata(ctx, cam, g, e.esc, pal, i, det));
  ctx.setTransform(...marcoLocal(cam, e.x, e.y, e.z, e.rumbo));
  ctx.scale(e.esc, e.esc);
  // Dirección de la luz en coordenadas locales: los brillos no giran con el cuerpo.
  const n = Math.hypot(lx, ly) || 1, c = Math.cos(e.rumbo), s = Math.sin(e.rumbo);
  const hl = [(-c * lx - s * ly) / n, (s * lx - c * ly) / n];
  cuerpo(ctx, e, pal, det, hl);
  ctx.restore();
}

/** Punto local del cuerpo (u, v) a pantalla, para anclar rótulos. */
function puntoCuerpo(cam, e, u, v) {
  const [x, y] = aMundo(e.x, e.y, e.rumbo, u * e.esc, v * e.esc);
  return cam.proyectar(x, y, e.z);
}

// ─────────────────────────────────────────────────────────────────────────────
// 6. Ooteca, pececillo de plata y tela
// ─────────────────────────────────────────────────────────────────────────────

const OOTECAS = new Map();
function datosOoteca(semilla, r) {
  const k = semilla + ":" + r;
  if (OOTECAS.has(k)) return OOTECAS.get(k);
  const a = azar(semilla), borde = [], fibras = [], anclas = [];
  for (let i = 0; i < 30; i++) {
    const th = (i / 30) * TAU, rr = r * (0.86 + 0.2 * a());
    borde.push([Math.cos(th) * rr, Math.sin(th) * rr * 0.9]);
  }
  for (let i = 0; i < 900; i++) {
    const rr = r * Math.sqrt(a()) * 1.04, th = a() * TAU;
    fibras.push([Math.cos(th) * rr, Math.sin(th) * rr * 0.9, th + Math.PI / 2 + (a() - 0.5) * 2.2, 0.4 + a() * 1.5, (a() - 0.5) * 1.2]);
  }
  for (let i = 0; i < 46; i++) {
    const th = a() * TAU, r1 = r * (1.12 + a() * 0.7), d = (a() - 0.5) * 0.4;
    anclas.push([Math.cos(th) * r * 0.85, Math.sin(th) * r * 0.8, Math.cos(th + d) * r1, Math.sin(th + d) * r1 * 0.9]);
  }
  const o = { borde, fibras, anclas };
  OOTECAS.set(k, o);
  return o;
}

/** Saco de huevos de seda algodonosa, aplanado y pegado al sustrato. `abertura` 0..1 abre la salida. */
function dibujarOoteca(ctx, cam, cx, cy, r, semilla, abertura) {
  const o = datosOoteca(semilla, r);
  ctx.save();
  ctx.setTransform(...marcoLocal(cam, cx, cy, 0, 0));
  // Sombra de contacto
  let g = ctx.createRadialGradient(0.4, -0.5, r * 0.6, 0.4, -0.5, r * 1.25);
  g.addColorStop(0, "rgba(15,8,3,0.45)");
  g.addColorStop(1, "rgba(15,8,3,0)");
  ctx.fillStyle = g;
  ctx.fillRect(-r * 2, -r * 2, r * 4, r * 4);
  // Hilos de anclaje
  ctx.strokeStyle = "rgba(236,226,206,0.32)";
  ctx.lineWidth = 0.035;
  ctx.beginPath();
  for (const [x0, y0, x1, y1] of o.anclas) {
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1, y1);
  }
  ctx.stroke();
  // Cuerpo de seda: luz arriba a la izquierda, sin brillo propio
  curvaCerrada(ctx, o.borde);
  g = ctx.createRadialGradient(-0.35 * r, 0.35 * r, 0.1 * r, 0, 0, r * 1.05);
  g.addColorStop(0, "#e6dcc7");
  g.addColorStop(0.55, "#cfc1a2");
  g.addColorStop(1, "#9c8a6a");
  ctx.fillStyle = g;
  ctx.fill();
  // Fibras: claras del lado iluminado, sombreadas del otro
  for (const [claro, col] of [[false, "rgba(110,95,72,0.28)"], [true, "rgba(250,244,230,0.30)"]]) {
    ctx.strokeStyle = col;
    ctx.lineWidth = 0.05;
    ctx.beginPath();
    for (const [x, y, d, l, cv] of o.fibras) {
      if ((y - x > -0.2 * r) !== claro) continue;
      const ex = x + Math.cos(d) * l, ey = y + Math.sin(d) * l;
      ctx.moveTo(x, y);
      ctx.quadraticCurveTo((x + ex) / 2 - Math.sin(d) * cv, (y + ey) / 2 + Math.cos(d) * cv, ex, ey);
    }
    ctx.stroke();
  }
  // Abertura por donde salen los juveniles
  if (abertura > 0) {
    const hx = 0.3 * r, hy = -0.12 * r, hr = abertura * 0.3 * r, pts = [];
    for (let i = 0; i < 14; i++) {
      const th = (i / 14) * TAU, rr = hr * (0.75 + 0.45 * hash(i, semilla));
      pts.push([hx + Math.cos(th) * rr, hy + Math.sin(th) * rr * 0.85]);
    }
    curvaCerrada(ctx, pts);
    g = ctx.createRadialGradient(hx, hy, 0, hx, hy, hr * 1.1);
    g.addColorStop(0, "#1b130c");
    g.addColorStop(0.7, "#3a2c1d");
    g.addColorStop(1, "#7d6a4f");
    ctx.fillStyle = g;
    ctx.fill();
    ctx.strokeStyle = "rgba(245,236,216,0.5)";
    ctx.lineWidth = 0.05;
    ctx.beginPath();
    for (let i = 0; i < 40; i++) {
      const th = (i / 40) * TAU + hash(i, 5) * 0.3, r0 = hr * 0.85, r1 = hr * (1.05 + hash(i, 6) * 0.5);
      ctx.moveTo(hx + Math.cos(th) * r0, hy + Math.sin(th) * r0 * 0.85);
      ctx.lineTo(hx + Math.cos(th + 0.2) * r1, hy + Math.sin(th + 0.2) * r1 * 0.85);
    }
    ctx.stroke();
  }
  ctx.restore();
}

/**
 * Pececillo de plata (Lepisma saccharina): cuerpo en zanahoria cubierto de escamas plateadas,
 * antenas largas y tres filamentos caudales. o: { avance, lucha, veneno, mordida:[u,v], osc }
 */
function dibujarLepisma(ctx, cam, x, y, rumbo, t, o = {}) {
  const avance = o.avance ?? 0, lucha = o.lucha ?? 0, veneno = o.veneno ?? 0, osc = o.osc ?? 0;
  const c = (hex) => mezcla(hex, NOCHE, osc * 0.85);
  ctx.save();
  ctx.setTransform(...marcoLocal(cam, x, y, 0.6, rumbo));
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  const A = 0.15 + 0.7 * lucha, fase = t * (5 + 18 * lucha) + avance * 0.9;
  const ancho = (q) => (q < 0.2 ? lerp(0.9, 1.5, smooth(0, 0.2, q)) : 1.5 * (1 - 0.8 * Math.pow((q - 0.2) / 0.8, 1.2)));
  const esp = [];
  for (let i = 0; i <= 20; i++) {
    const q = i / 20;
    esp.push([lerp(5.2, -6.2, q), A * Math.sin(q * 5 - fase) * q, ancho(q)]);
  }
  // Sombra
  ctx.fillStyle = "rgba(5,4,3,0.35)";
  curvaCerrada(ctx, [...esp.map(([u, v, w]) => [u - 0.3, v - 0.4 + w * 1.1]), ...esp.slice().reverse().map(([u, v, w]) => [u - 0.3, v - 0.4 - w * 1.1])]);
  ctx.fill();
  // Patas: tres pares cortos bajo el tórax
  ctx.strokeStyle = c("#868a90");
  ctx.lineWidth = 0.16;
  ctx.beginPath();
  [3, 4, 5].forEach((ie, par) => {
    const [u, v, w] = esp[ie];
    for (const sd of [1, -1]) {
      const sw = (veneno > 0.9 ? 0 : 0.5) * Math.sin(avance * 2.4 + par * 2.1 + (sd > 0 ? 0 : Math.PI) + lucha * t * 20);
      ctx.moveTo(u, v + sd * w * 0.8);
      ctx.lineTo(u - 0.4 + sw * 0.5, v + sd * (w + 1.0));
      ctx.lineTo(u - 1.1 + sw, v + sd * (w + 1.9));
    }
  });
  ctx.stroke();
  // Antenas y filamentos caudales
  const vivo = 1 - veneno * 0.9;
  ctx.strokeStyle = c("#9a9ea4");
  ctx.lineWidth = 0.08;
  ctx.beginPath();
  for (const sd of [1, -1]) {
    let ang = sd * 0.32, p = [esp[0][0] + 0.1, esp[0][1] + sd * 0.35];
    ctx.moveTo(p[0], p[1]);
    for (let k = 0; k < 14; k++) {
      ang += sd * 0.05 + 0.13 * Math.sin(t * 4 + k * 0.4 + sd) * vivo;
      p = [p[0] + Math.cos(ang) * 0.65, p[1] + Math.sin(ang) * 0.65];
      ctx.lineTo(p[0], p[1]);
    }
  }
  const [cu, cv] = esp[20];
  for (const base of [Math.PI + 0.42, Math.PI, Math.PI - 0.42]) {
    let ang = base, p = [cu, cv];
    ctx.moveTo(p[0], p[1]);
    for (let k = 0; k < 10; k++) {
      ang += 0.06 * Math.sin(t * 3 + k * 0.5 + base) * vivo + (base - Math.PI) * 0.01;
      p = [p[0] + Math.cos(ang) * 0.7, p[1] + Math.sin(ang) * 0.7];
      ctx.lineTo(p[0], p[1]);
    }
  }
  ctx.stroke();
  // Cuerpo plateado
  const contorno = () => curvaCerrada(ctx, [[5.65, esp[0][1]], ...esp.map(([u, v, w]) => [u, v + w]), [-6.35, esp[20][1]], ...esp.slice().reverse().map(([u, v, w]) => [u, v - w])]);
  contorno();
  const g = ctx.createLinearGradient(0, -1.6, 0, 1.6);
  g.addColorStop(0, c(mezcla("#565c63", "#5e4d3c", veneno)));
  g.addColorStop(0.55, c(mezcla("#cdd2d7", "#a29079", veneno)));
  g.addColorStop(1, c(mezcla("#6d737a", "#6b5946", veneno)));
  ctx.fillStyle = g;
  ctx.fill();
  ctx.save();
  ctx.clip();
  // Segmentos y reflejo metálico de las escamas
  ctx.strokeStyle = "rgba(30,32,36,0.35)";
  ctx.lineWidth = 0.06;
  ctx.beginPath();
  for (let i = 2; i < 20; i += 1.5) {
    const [u, v, w] = esp[Math.floor(i)];
    ctx.moveTo(u, v - w);
    ctx.quadraticCurveTo(u - 0.25, v, u, v + w);
  }
  ctx.stroke();
  ctx.strokeStyle = `rgba(235,245,255,${0.45 * (1 - veneno * 0.6) * (1 - osc * 0.6)})`;
  ctx.lineWidth = 0.32;
  ctx.beginPath();
  esp.slice(1, 17).forEach(([u, v, w], i) => (i ? ctx.lineTo(u, v + w * 0.22) : ctx.moveTo(u, v + w * 0.22)));
  ctx.stroke();
  // Veneno difundiéndose desde la mordida
  if (o.mordida && veneno > 0) {
    const [mu, mv] = o.mordida, rr = 1.2 + veneno * 7;
    const gv = ctx.createRadialGradient(mu, mv, 0, mu, mv, rr);
    gv.addColorStop(0, `rgba(255,150,60,${0.55 * (1 - veneno * 0.4)})`);
    gv.addColorStop(1, "rgba(255,120,40,0)");
    ctx.fillStyle = gv;
    ctx.fillRect(-8, -4, 16, 8);
  }
  ctx.restore();
  // Ojos compuestos
  ctx.fillStyle = "#121314";
  ctx.beginPath();
  ctx.ellipse(4.75, esp[1][1] + 0.62, 0.22, 0.16, 0, 0, TAU);
  ctx.ellipse(4.75, esp[1][1] - 0.62, 0.22, 0.16, 0, 0, TAU);
  ctx.fill();
  ctx.restore();
}

// Tela en hamaca: lámina irregular, horizontal y baja, tendida en el rincón y anclada a los zócalos y al suelo.
const ZOCALO = 12; // espesor del zócalo: el rincón útil empieza en (12, 12)
const radioTela = (th) => 72 + 9 * Math.sin(th * 3 + 0.7) + 6 * Math.sin(th * 7 + 2);
/** Altura de la lámina: colgada de los zócalos (~22 mm), combada al medio y bajada al piso en el borde. */
function alturaTela(x, y) {
  const X = x - ZOCALO, Y = y - ZOCALO, r = Math.hypot(X, Y);
  const R = radioTela(Math.atan2(Math.max(Y, 0.01), Math.max(X, 0.01)));
  const z = 5 + 17 * Math.exp(-Math.max(0, Math.min(X, Y)) / 13) - 2 * Math.sin(Math.PI * clamp(r / R));
  return z * smooth(R + 3, R - 16, r);
}
const TELA = (() => {
  const a = azar(4242), hilos = [], motas = [], anclas = [];
  const puntoTela = (rmax = 1) => {
    const th = 0.04 + a() * (Math.PI / 2 - 0.08), r = Math.sqrt(a()) * radioTela(th) * 0.97 * rmax;
    return [ZOCALO + 0.5 + Math.cos(th) * r, ZOCALO + 0.5 + Math.sin(th) * r];
  };
  const hilo = (p, l) => {
    const ang = a() * TAU;
    const q = [Math.max(ZOCALO + 0.3, p[0] + Math.cos(ang) * l), Math.max(ZOCALO + 0.3, p[1] + Math.sin(ang) * l)];
    const pts = [];
    for (let k = 0; k <= 4; k++) {
      const x = lerp(p[0], q[0], k / 4), y = lerp(p[1], q[1], k / 4);
      pts.push([x, y, alturaTela(x, y) + (a() - 0.5) * 1.5]);
    }
    return pts;
  };
  for (let i = 0; i < 520; i++) hilos.push({ pts: hilo(puntoTela(), 3 + a() * 16), g: Math.floor(a() * 3) });
  for (let i = 0; i < 260; i++) hilos.push({ pts: hilo(puntoTela(0.4), 2 + a() * 9), g: Math.floor(a() * 3) });
  for (let i = 0; i < 230; i++) {
    const p = puntoTela(i < 90 ? 0.45 : 1);
    motas.push([p[0], p[1], alturaTela(p[0], p[1]) + 0.4, 1.2 + a() * 2.8, a()]);
  }
  for (let i = 0; i < 70; i++) {
    const th = 0.05 + a() * (Math.PI / 2 - 0.1), R = radioTela(th), r0 = R * (0.7 + a() * 0.22), r1 = R + 3 + a() * 18;
    const x0 = ZOCALO + Math.cos(th) * r0, y0 = ZOCALO + Math.sin(th) * r0;
    anclas.push([x0, y0, alturaTela(x0, y0), ZOCALO + Math.cos(th) * r1, ZOCALO + Math.sin(th) * r1, 0]);
  }
  for (let i = 0; i < 22; i++) {
    const enX = i % 2 === 0, d = 4 + a() * 55, x0 = enX ? ZOCALO + 1 + a() * 4 : ZOCALO + d, y0 = enX ? ZOCALO + d : ZOCALO + 1 + a() * 4;
    const z0 = alturaTela(x0, y0);
    anclas.push([x0, y0, z0, enX ? ZOCALO : x0 + (a() - 0.5) * 10, enX ? y0 + (a() - 0.5) * 10 : ZOCALO, z0 + 4 + a() * 12]);
  }
  return { hilos, motas, anclas };
})();

// ─────────────────────────────────────────────────────────────────────────────
// 7. Texturas (se generan una vez, con semilla fija)
// ─────────────────────────────────────────────────────────────────────────────

// Lienzos en CPU: Chrome sin GPU rasteriza el canvas acelerado con SwiftShader y cada captura tarda segundos.
const CPU = { willReadFrequently: true };
function lienzo(w, h) {
  if (typeof OffscreenCanvas !== "undefined") return new OffscreenCanvas(w, h);
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  return c;
}

// Madera sin cepillar (parte trasera de un mueble): área de 96 × 80 mm a 40 px/mm (cubre la cámara girada).
const MADERA = { x0: -48, y1: 40, ppm: 40, ancho: 96, alto: 80 };
let TEX = null;
function texturas() {
  if (TEX) return TEX;
  // Madera
  const mw = MADERA.ancho * MADERA.ppm, mh = MADERA.alto * MADERA.ppm, madera = lienzo(mw, mh), g = madera.getContext("2d", CPU);
  const r = azar(11);
  const base = g.createLinearGradient(0, 0, 0, mh);
  base.addColorStop(0, "#7a5636");
  base.addColorStop(0.5, "#6a4a2e");
  base.addColorStop(1, "#5c3f27");
  g.fillStyle = base;
  g.fillRect(0, 0, mw, mh);
  for (let i = 0; i < 1900; i++) {
    const y = r() * mh, claro = r() < 0.45, al = 0.04 + r() * 0.12, amp = 4 + r() * 16, fr = 0.002 + r() * 0.004, fa = r() * TAU;
    g.strokeStyle = claro ? `rgba(200,156,104,${al})` : `rgba(38,22,10,${al})`;
    g.lineWidth = 0.6 + r() * 3.4;
    g.beginPath();
    for (let x = -24; x <= mw + 24; x += 24) {
      const yy = y + Math.sin(x * fr + fa) * amp + (ruido(x * 0.004, y * 0.02, 1 << 20, 3) - 0.5) * 34;
      x < 0 ? g.moveTo(x, yy) : g.lineTo(x, yy);
    }
    g.stroke();
  }
  for (const [col, n] of [["rgba(28,15,6,0.32)", 19400], ["rgba(214,176,128,0.16)", 7400]]) {
    g.strokeStyle = col;
    g.lineWidth = 1.2;
    g.beginPath();
    for (let i = 0; i < n; i++) {
      const x = r() * mw, y = r() * mh, l = 4 + r() * 26;
      g.moveTo(x, y);
      g.lineTo(x + l, y + (r() - 0.5) * 2.5);
    }
    g.stroke();
  }
  // Yeso (pared): ruido periódico en gris, se mezcla con "overlay"
  const n = 512, yeso = lienzo(n, n), gy = yeso.getContext("2d", CPU), img = gy.createImageData(n, n);
  const grano = lienzo(256, 256), gg = grano.getContext("2d", CPU), img2 = gg.createImageData(256, 256);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const v = 0.5 * ruido(x / 64, y / 64, 8, 1) + 0.3 * ruido(x / 12, y / 12, 512 / 12 | 0, 2) + 0.2 * hash(x, y, 4);
      const k = (y * n + x) * 4, l = 70 + v * 120;
      img.data[k] = img.data[k + 1] = img.data[k + 2] = l;
      img.data[k + 3] = 255;
      if (x < 256 && y < 256) {
        const k2 = (y * 256 + x) * 4, l2 = 128 + (hash(x, y, 8) - 0.5) * 120;
        img2.data[k2] = img2.data[k2 + 1] = img2.data[k2 + 2] = l2;
        img2.data[k2 + 3] = 255;
      }
    }
  }
  gy.putImageData(img, 0, 0);
  gg.putImageData(img2, 0, 0);
  // Mota de seda difusa (sprite)
  const mota = lienzo(64, 64), gm = mota.getContext("2d", CPU), gr = gm.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, "rgba(225,232,245,0.55)");
  gr.addColorStop(0.5, "rgba(215,225,240,0.2)");
  gr.addColorStop(1, "rgba(210,220,240,0)");
  gm.fillStyle = gr;
  gm.fillRect(0, 0, 64, 64);
  TEX = { madera, yeso, grano, mota };
  return TEX;
}

// ─────────────────────────────────────────────────────────────────────────────
// 8. Rótulos y lámina
// ─────────────────────────────────────────────────────────────────────────────

/** Rótulo con línea guía que crece desde el punto anclado. `lado` 1: texto a la derecha; -1: a la izquierda. */
function rotulo(ctx, ancla, lx, ly, lado, titulo, detalle, a) {
  a *= ROT;
  if (a <= 0.01 || !ancla) return;
  const { x: ax, y: ay } = ancla;
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  const p = smooth(0, 0.6, a), q = smooth(0.45, 1, a);
  ctx.strokeStyle = `rgba(239,228,204,${0.9 * p})`;
  ctx.fillStyle = `rgba(239,228,204,${0.95 * p})`;
  ctx.lineWidth = 1.5;
  ctx.shadowColor = "rgba(0,0,0,0.8)";
  ctx.shadowBlur = 4;
  ctx.beginPath();
  ctx.arc(ax, ay, 5, 0, TAU);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(ax, ay, 1.8, 0, TAU);
  ctx.fill();
  const l1 = Math.hypot(lx - ax, ly - ay) || 1, cola = 30, hasta = (l1 + cola) * p;
  ctx.beginPath();
  ctx.moveTo(ax + ((lx - ax) / l1) * 6, ay + ((ly - ay) / l1) * 6);
  if (hasta <= l1) ctx.lineTo(ax + ((lx - ax) * hasta) / l1, ay + ((ly - ay) * hasta) / l1);
  else {
    ctx.lineTo(lx, ly);
    ctx.lineTo(lx + lado * (hasta - l1), ly);
  }
  ctx.stroke();
  ctx.globalAlpha = q;
  ctx.textAlign = lado > 0 ? "left" : "right";
  ctx.shadowBlur = 10;
  const tx = lx + lado * (cola + 10);
  ctx.fillStyle = CREMA;
  ctx.font = `600 28px ${SERIF}`;
  ctx.fillText(titulo, tx, ly + 9);
  if (detalle) {
    ctx.font = `italic 21px ${SERIF}`;
    ctx.fillStyle = "rgba(239,228,204,0.8)";
    ctx.fillText(detalle, tx, ly + 37);
  }
  ctx.restore();
}

const FASES = [
  { ini: 0, fin: 9, num: "I", titulo: "Eclosión y juveniles", corto: "Eclosión" },
  { ini: 9, fin: 19, num: "II", titulo: "Hábitat lucífugo", corto: "Hábitat" },
  { ini: 19, fin: 29.5, num: "III", titulo: "Tela y desplazamiento", corto: "Movimiento" },
  { ini: 29.5, fin: 40, num: "IV", titulo: "Caza y veneno", corto: "Caza" },
];

function textoAjustado(ctx, texto, x, y, ancho, alto) {
  const palabras = texto.split(" ");
  let linea = "", yy = y;
  const lineas = [];
  for (const p of palabras) {
    const prueba = linea ? linea + " " + p : p;
    if (ctx.measureText(prueba).width > ancho && linea) {
      lineas.push(linea);
      linea = p;
    } else linea = prueba;
  }
  lineas.push(linea);
  yy -= (lineas.length - 1) * alto;
  for (const l of lineas) {
    ctx.fillText(l, x, yy);
    yy += alto;
  }
}

/** Marco editorial: título, lámina, leyenda, barra de escala, línea de tiempo y grano. */
function lamina(ctx, t, cuadro, leyenda, escala) {
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  const fase = FASES.findIndex((f) => t < f.fin) === -1 ? 3 : FASES.findIndex((f) => t < f.fin), F = FASES[fase];
  // Viñeta y bandas de lectura
  let g = ctx.createRadialGradient(W / 2, H / 2, H * 0.4, W / 2, H / 2, H * 1.05);
  g.addColorStop(0, "rgba(0,0,0,0)");
  g.addColorStop(1, "rgba(0,0,0,0.6)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
  g = ctx.createLinearGradient(0, 0, 0, 170);
  g.addColorStop(0, "rgba(6,5,4,0.7)");
  g.addColorStop(1, "rgba(6,5,4,0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, 170);
  g = ctx.createLinearGradient(0, H - 210, 0, H);
  g.addColorStop(0, "rgba(6,5,4,0)");
  g.addColorStop(1, "rgba(6,5,4,0.82)");
  ctx.fillStyle = g;
  ctx.fillRect(0, H - 210, W, 210);
  // Grano de película (el desfase sale del número de cuadro)
  const tx = texturas();
  const pat = ctx.createPattern(tx.grano, "repeat");
  pat.setTransform(new DOMMatrix().translate(Math.floor(hash(cuadro, 1) * 256), Math.floor(hash(cuadro, 2) * 256)));
  ctx.globalCompositeOperation = "overlay";
  ctx.globalAlpha = 0.12;
  ctx.fillStyle = pat;
  ctx.fillRect(0, 0, W, H);
  ctx.globalCompositeOperation = "source-over";
  ctx.globalAlpha = 1;
  ctx.shadowColor = "rgba(0,0,0,0.7)";
  ctx.shadowBlur = 8;
  // Título
  ctx.textAlign = "left";
  ctx.fillStyle = CREMA;
  ctx.font = `italic 600 46px ${SERIF}`;
  ctx.fillText("Loxosceles laeta", 72, 88);
  const ancho = ctx.measureText("Loxosceles laeta").width;
  ctx.font = `26px ${SERIF}`;
  ctx.fillStyle = "rgba(239,228,204,0.75)";
  ctx.fillText("(Nicolet, 1849)", 72 + ancho + 16, 88);
  ctx.font = `600 15px ${SANS}`;
  ctx.letterSpacing = "3px";
  ctx.fillStyle = "rgba(224,164,88,0.95)";
  ctx.fillText("ARAÑA DE RINCÓN CHILENA  ·  SICARIIDAE", 74, 120);
  // Lámina
  ctx.textAlign = "right";
  ctx.fillText(`LÁMINA ${F.num} / IV`, W - 72, 64);
  ctx.letterSpacing = "0px";
  ctx.font = `600 34px ${SERIF}`;
  ctx.fillStyle = CREMA;
  ctx.fillText(F.titulo, W - 72, 104);
  // Leyenda
  ctx.textAlign = "left";
  ctx.font = `italic 27px ${SERIF}`;
  ctx.fillStyle = "rgba(239,228,204,0.92)";
  textoAjustado(ctx, leyenda, 72, 978, 1280, 34);
  // Barra de escala (válida en el plano enfocado)
  if (escala) {
    const [px, txt] = escala, x1 = W - 72, x0 = x1 - px, y = 968;
    ctx.strokeStyle = CREMA;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(x0, y - 7);
    ctx.lineTo(x0, y + 7);
    ctx.moveTo(x0, y);
    ctx.lineTo(x1, y);
    ctx.moveTo(x1, y - 7);
    ctx.lineTo(x1, y + 7);
    ctx.stroke();
    ctx.textAlign = "center";
    ctx.font = `20px ${SANS}`;
    ctx.fillStyle = CREMA;
    ctx.fillText(txt, (x0 + x1) / 2, y - 14);
  }
  // Línea de tiempo por fases
  const x0 = 72, x1 = W - 72, total = CONFIG.segundos, yl = 1038;
  ctx.shadowBlur = 0;
  FASES.forEach((f, i) => {
    const a = x0 + ((x1 - x0) * f.ini) / total + (i ? 6 : 0), b = x0 + ((x1 - x0) * f.fin) / total - (i < 3 ? 6 : 0);
    const activa = i === fase, lleno = clamp((t - f.ini) / (f.fin - f.ini));
    ctx.strokeStyle = "rgba(239,228,204,0.22)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(a, yl);
    ctx.lineTo(b, yl);
    ctx.stroke();
    if (lleno > 0) {
      ctx.strokeStyle = activa ? "rgba(224,164,88,0.95)" : "rgba(239,228,204,0.55)";
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(a, yl);
      ctx.lineTo(lerp(a, b, lleno), yl);
      ctx.stroke();
    }
    ctx.textAlign = "left";
    ctx.font = `600 13px ${SANS}`;
    ctx.letterSpacing = "2px";
    ctx.fillStyle = activa ? "rgba(239,228,204,0.95)" : "rgba(239,228,204,0.45)";
    ctx.fillText(`${f.num}  ${f.corto.toUpperCase()}`, a, yl - 10);
    ctx.letterSpacing = "0px";
  });
  // Rótulo de apertura de cada fase
  const tf = t - F.ini, ap = ventana(tf, 0.1, 1.5, 0.35);
  if (ap > 0) {
    ctx.globalAlpha = ap;
    ctx.fillStyle = "rgba(6,5,4,0.4)";
    ctx.fillRect(0, 0, W, H);
    ctx.textAlign = "center";
    ctx.shadowBlur = 16;
    ctx.fillStyle = "rgba(224,164,88,0.95)";
    ctx.font = `italic 120px ${SERIF}`;
    ctx.fillText(F.num, W / 2, H / 2 - 30);
    ctx.fillStyle = CREMA;
    ctx.font = `600 58px ${SERIF}`;
    ctx.fillText(F.titulo, W / 2, H / 2 + 60);
  }
  ctx.restore();
}

// ─────────────────────────────────────────────────────────────────────────────
// 9. Fase I — Eclosión, juveniles y muda (0–9 s), macro sobre madera
// ─────────────────────────────────────────────────────────────────────────────

const HUECO = [-6.5, 0.6];
const JUVENILES = [
  { te: 1.2, pts: [HUECO, [-4.6, 2.6], [-2.8, 4.0], [-1.2, 5.0]] },
  { te: 2.2, pts: [HUECO, [-4.0, -1.6], [-1.5, -2.6], [1.0, -4.2]] },
  { te: 3.1, pts: [HUECO, [-4.6, 0.9], [-3.6, 0.4]] },
  { te: 3.9, pts: [HUECO, [-5.4, -2.4], [-6.4, -5.2], [-5.6, -7.2]] },
  { te: 4.8, pts: [HUECO, [-3.4, 1.8], [-0.6, 2.2]] },
].map((j) => ({
  ...j,
  mov: movimiento(j.pts, [[j.te, 0], [j.te + 0.5, 0.22], [j.te + 0.95, 0.22], [j.te + 1.45, 0.55], [j.te + 2.2, 0.55], [j.te + 2.75, 1]]),
}));
// Juvenil recién mudado junto a su exuvia: algo mayor y más pálido.
const MUDADO = movimiento([[5.0, -2.4], [3.8, -1.6]], [[6.2, 0], [6.7, 0.5], [7.0, 0.5], [7.4, 1]]);

function faseEclosion(ctx, t, cam) {
  const tx = texturas();
  // Madera
  ctx.save();
  ctx.fillStyle = "#3e2a19";
  ctx.fillRect(0, 0, W, H);
  ctx.setTransform(...marcoLocal(cam, MADERA.x0, MADERA.y1, 0, 0));
  ctx.scale(1 / MADERA.ppm, -1 / MADERA.ppm);
  ctx.drawImage(tx.madera, 0, 0);
  ctx.restore();
  // Luz cálida y tenue desde arriba a la izquierda
  ctx.save();
  let g = ctx.createRadialGradient(W * 0.25, H * 0.15, 80, W * 0.4, H * 0.4, W * 0.85);
  g.addColorStop(0, "rgba(255,214,160,0.16)");
  g.addColorStop(0.5, "rgba(0,0,0,0)");
  g.addColorStop(1, "rgba(0,0,0,0.45)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
  ctx.restore();

  const luz = { luz: [0.3, -0.4], sombra: 0.35 };
  dibujarOoteca(ctx, cam, -16.5, -6.5, 4.4, 57, 0);
  dibujarOoteca(ctx, cam, -8.0, 1.2, 5.0, 31, 0.55 + 0.45 * smooth(0.4, 2.2, t));
  // Exuvia pegada a la madera, con unos hilos de seda
  const ex = exuvia(9.0, -1.0, -2.4, 0.155);
  ctx.save();
  ctx.setTransform(...marcoLocal(cam, 9.0, -1.0, 0, 0));
  ctx.strokeStyle = "rgba(240,230,210,0.35)";
  ctx.lineWidth = 0.03;
  ctx.beginPath();
  for (let i = 0; i < 14; i++) {
    const a = hash(i, 4) * TAU, r0 = 0.6 + hash(i, 5), r1 = 2.5 + hash(i, 6) * 3;
    ctx.moveTo(Math.cos(a) * r0, Math.sin(a) * r0);
    ctx.lineTo(Math.cos(a + 0.2) * r1, Math.sin(a + 0.2) * r1);
  }
  ctx.stroke();
  ctx.restore();
  dibujarArana(ctx, cam, ex, paleta("exuvia"), { ...luz, sombra: 0.12 });
  const mud = arana({ mov: MUDADO, t, esc: 0.185, abd: 0.8, tantear: 1 });
  dibujarArana(ctx, cam, mud, paleta("juvenil"), luz);
  // Juveniles emergiendo
  let primero = null;
  for (const j of JUVENILES) {
    if (t < j.te - 0.25) continue;
    const a = arana({ mov: j.mov, t, esc: 0.15, abd: 0.78, tantear: 1 });
    const pal = { ...paleta("juvenil") };
    pal.alfa *= smooth(j.te - 0.25, j.te + 0.45, t);
    dibujarArana(ctx, cam, a, pal, luz);
    primero ??= a;
  }
  // Rótulos
  rotulo(ctx, cam.proyectar(-11.2, 4.0), 240, 205, 1, "Ooteca", "seda algodonosa pegada al sustrato", ventana(t, 1.0, 8.6, 0.6));
  if (primero) rotulo(ctx, puntoCuerpo(cam, primero, -1, 0), 1100, 230, 1, "Juvenil recién emergido", "≈ 2 mm · cutícula pálida y translúcida", ventana(t, 2.6, 8.6, 0.6));
  rotulo(ctx, cam.proyectar(9.0, -1.0), 1490, 420, 1, "Exuvia", "muda pegada a la madera", ventana(t, 4.6, 8.6, 0.6));
  return {
    leyenda: "Las crías salen de la ooteca con unos 2 mm, pálidas y translúcidas, y crecen mudando el exoesqueleto.",
    escala: [2 * cam.proyectar(0, 0).s, "2 mm"],
  };
}

// ─────────────────────────────────────────────────────────────────────────────
// 10. Fase II — Hábitat lucífugo (9–19 s): pared y marco de un cuadro; día → noche; anatomía
// ─────────────────────────────────────────────────────────────────────────────

// La pared es el plano: x a la derecha, y hacia arriba (mm). El marco ocupa x < 0.
const SALIDA = movimiento(
  [[-8, 12], [4, 10], [18, 6], [34, 8], [46, 16], [52, 27], [53, 34]],
  [[5.0, 0], [5.55, 0.2], [5.85, 0.2], [6.35, 0.47], [6.6, 0.47], [7.15, 0.8], [7.35, 0.8], [7.6, 1]],
);

function dibujarPared(ctx, cam, dia, tx) {
  // Yeso
  ctx.fillStyle = "#998f7d";
  ctx.fillRect(0, 0, W, H);
  ctx.save();
  const pat = ctx.createPattern(tx.yeso, "repeat");
  pat.setTransform(new DOMMatrix(marcoLocal(cam, 0, 0, 0, 0)).scale(1 / 6, -1 / 6));
  ctx.globalCompositeOperation = "overlay";
  ctx.globalAlpha = 0.5;
  ctx.fillStyle = pat;
  ctx.fillRect(0, 0, W, H);
  ctx.restore();
  // Luz de ventana sobre la pared, con la sombra del travesaño
  if (dia > 0.01) {
    ctx.save();
    const ventanaPts = [[18, -48], [112, -36], [134, 70], [40, 58]];
    for (let i = 5; i >= 0; i--) {
      const c = [76, 11], f = 1 + i * 0.035;
      cam.poligono(ctx, ventanaPts.map(([x, y]) => [c[0] + (x - c[0]) * f, c[1] + (y - c[1]) * f]));
      ctx.fillStyle = `rgba(255,222,165,${0.12 * dia})`;
      ctx.fill();
    }
    ctx.fillStyle = `rgba(60,45,30,${0.18 * dia})`;
    cam.poligono(ctx, [[70, -42], [76, -41], [92, 64], [86, 63]]);
    ctx.fill();
    cam.poligono(ctx, [[27, 4], [124, 18], [124.6, 22], [27.6, 8]]);
    ctx.fill();
    ctx.restore();
  }
}

// El marco ocupa de z = HUECO_MARCO a z = ZM: con la cámara rasante se ve el hueco donde se esconde la araña.
const ZM = 12, HUECO_MARCO = 5;

function dibujarCuadro(ctx, pared) {
  ctx.save();
  // Cantos del marco (solo se ven con la cámara inclinada)
  ctx.fillStyle = "#1e130a";
  pared.poligono(ctx, [[0, -40, HUECO_MARCO], [0, 300, HUECO_MARCO], [0, 300, ZM], [0, -40, ZM]]);
  ctx.fill();
  pared.poligono(ctx, [[-300, -40, HUECO_MARCO], [0, -40, HUECO_MARCO], [0, -40, ZM], [-300, -40, ZM]]);
  ctx.fill();
  // Todo lo demás está en el frente del marco, a z = ZM
  const cam = {
    proyectar: (x, y, z = ZM) => pared.proyectar(x, y, z),
    poligono: (c, pts) => pared.poligono(c, pts.map((p) => [p[0], p[1], p[2] ?? ZM])),
  };
  // Pintura al óleo vieja y oscura (dentro del marco)
  cam.poligono(ctx, [[-300, -12], [-28, -12], [-28, 300], [-300, 300]]);
  ctx.save();
  ctx.clip();
  const p0 = cam.proyectar(-28, 60), p1 = cam.proyectar(-28, -12);
  let g = ctx.createLinearGradient(p0.x, p0.y, p1.x, p1.y);
  g.addColorStop(0, "#4a3c2a");
  g.addColorStop(0.55, "#6b5536");
  g.addColorStop(0.62, "#2f2a1f");
  g.addColorStop(1, "#231c14");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
  ctx.strokeStyle = "rgba(15,10,6,0.2)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let i = 0; i < 160; i++) {
    let x = -120 + hash(i, 1) * 92, y = -12 + hash(i, 2) * 90;
    let q = cam.proyectar(x, y);
    ctx.moveTo(q.x, q.y);
    for (let k = 0; k < 3; k++) {
      x += (hash(i, k + 3) - 0.5) * 7;
      y += (hash(i, k + 7) - 0.5) * 7;
      q = cam.proyectar(x, y);
      ctx.lineTo(q.x, q.y);
    }
  }
  ctx.stroke();
  ctx.restore();
  // Marco de nogal con molduras: barra vertical y barra inferior unidas a inglete
  const barra = (pts, a, b) => {
    cam.poligono(ctx, pts);
    const A = cam.proyectar(...a), B = cam.proyectar(...b);
    const gr = ctx.createLinearGradient(A.x, A.y, B.x, B.y);
    [[0, "#1d120a"], [0.12, "#5e4128"], [0.3, "#8a6440"], [0.42, "#4a311d"], [0.62, "#6d4a2c"], [0.86, "#3a2616"], [1, "#24170d"]].forEach(([s, c]) => gr.addColorStop(s, c));
    ctx.fillStyle = gr;
    ctx.fill();
  };
  barra([[-28, -12], [0, -40], [0, 300], [-28, 300]], [0, 0], [-28, 0]);
  barra([[-300, -40], [0, -40], [-28, -12], [-300, -12]], [0, -40], [0, -12]);
  // Vetas del marco
  ctx.strokeStyle = "rgba(20,12,6,0.35)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let i = 0; i < 26; i++) {
    const x = -27 + hash(i, 11) * 26, q = cam.proyectar(x, -12 - (x + 28)); // arranca en el inglete
    ctx.moveTo(q.x, q.y);
    const q2 = cam.proyectar(x + (hash(i, 12) - 0.5) * 2, 300);
    ctx.lineTo(q2.x, q2.y);
  }
  ctx.stroke();
  // Polvo acumulado: en el canto superior de la barra inferior y salpicado en la moldura
  ctx.fillStyle = "rgba(200,190,170,0.55)";
  ctx.beginPath();
  for (let i = 0; i < 420; i++) {
    const enCanto = i < 260, x = enCanto ? -300 + hash(i, 21) * 272 : -28 + hash(i, 22) * 28;
    const y = enCanto ? -13.5 - Math.pow(hash(i, 23), 2) * 5 : -40 + hash(i, 24) * 200;
    const q = cam.proyectar(x, y), r = (0.12 + hash(i, 25) * 0.25) * q.s;
    ctx.moveTo(q.x + r, q.y);
    ctx.arc(q.x, q.y, r, 0, TAU);
  }
  ctx.fill();
  // Hebras viejas de tela entre el marco y la pared
  ctx.strokeStyle = "rgba(210,205,195,0.35)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let i = 0; i < 9; i++) {
    const a = cam.proyectar(-1, -30 + hash(i, 31) * 120), b = cam.proyectar(4 + hash(i, 32) * 10, -30 + hash(i, 33) * 120, 0);
    ctx.moveTo(a.x, a.y);
    ctx.quadraticCurveTo((a.x + b.x) / 2, Math.max(a.y, b.y) + 12, b.x, b.y);
  }
  ctx.stroke();
  ctx.restore();
}

function faseHabitat(ctx, t, cam) {
  const tau = t - 9, tx = texturas();
  const dia = 1 - smooth(2.4, 5.0, tau), noche = smooth(2.6, 5.2, tau), anat = smooth(7.4, 8.4, tau);
  dibujarPared(ctx, cam, dia, tx);
  // Sombra del marco sobre la pared: el hueco donde se esconde
  ctx.save();
  const q0 = cam.proyectar(0, 0), q1 = cam.proyectar(9, 0);
  let g = ctx.createLinearGradient(q0.x, q0.y, q1.x, q1.y);
  g.addColorStop(0, "rgba(20,14,8,0.6)");
  g.addColorStop(1, "rgba(20,14,8,0)");
  ctx.fillStyle = g;
  cam.poligono(ctx, [[0, -400], [9, -400], [9, 400], [0, 400]]);
  ctx.fill();
  ctx.restore();
  // Polvo flotando en el haz de luz
  if (dia > 0.02) {
    ctx.fillStyle = `rgba(255,240,210,${0.5 * dia})`;
    ctx.beginPath();
    for (let i = 0; i < 70; i++) {
      const x = 30 + hash(i, 41) * 90 + Math.sin(tau * 0.4 + i) * 4 + tau * 1.5, y = -40 + ((hash(i, 42) * 100 - tau * 2.5 + 400) % 100);
      const q = cam.proyectar(x, y), r = 1 + hash(i, 43) * 1.6;
      ctx.moveTo(q.x + r, q.y);
      ctx.arc(q.x, q.y, r, 0, TAU);
    }
    ctx.fill();
  }
  // Noche sobre la pared
  ctx.fillStyle = `rgba(8,12,24,${0.74 * noche})`;
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = `rgba(0,0,0,${0.45 * anat})`;
  ctx.fillRect(0, 0, W, H);

  const a = arana({ mov: SALIDA, t: tau, tantear: 1 - noche * 0.6, palpar: 1 - smooth(4.8, 5.2, tau) });
  const osc = Math.max(0.5 * noche, 0.6 * (1 - smooth(4.9, 5.6, tau))) * (1 - anat);
  dibujarArana(ctx, cam, a, paleta("adulta", osc), { luz: [0.25, -0.35], sombra: 0.35 * (1 - noche * 0.5) });
  // El marco tapa a la araña mientras está detrás
  dibujarCuadro(ctx, cam);
  ctx.save();
  cam.poligono(ctx, [[-300, -40, ZM], [0, -40, ZM], [0, 300, ZM], [-300, 300, ZM]]);
  ctx.fillStyle = `rgba(8,12,24,${0.74 * noche + 0.45 * anat})`;
  ctx.fill();
  ctx.restore();

  // Indicador de luz ambiente
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1 - anat;
  ctx.font = `600 13px ${SANS}`;
  ctx.letterSpacing = "2px";
  ctx.textAlign = "right";
  ctx.fillStyle = "rgba(239,228,204,0.8)";
  ctx.fillText(dia > 0.5 ? "LUZ DIURNA" : dia > 0.05 ? "ATARDECER" : "NOCHE", W - 72, 150);
  ctx.letterSpacing = "0px";
  ctx.fillStyle = "rgba(239,228,204,0.2)";
  ctx.fillRect(W - 272, 162, 200, 4);
  ctx.fillStyle = "rgba(224,164,88,0.9)";
  ctx.fillRect(W - 272, 162, 200 * dia, 4);
  ctx.restore();

  // Lupa de los ojos
  const lupa = smooth(8.2, 8.8, tau);
  if (lupa > 0) {
    const [ox, oy] = aMundo(a.x, a.y, a.rumbo, 1.9, 0), cx = 1600, cy = 420, R = 200;
    const camL = camaraOrto(ox, oy, 120, cx, cy);
    ctx.save();
    ctx.globalAlpha = lupa;
    const ojo = cam.proyectar(ox, oy);
    ctx.strokeStyle = "rgba(239,228,204,0.6)";
    ctx.setLineDash([6, 6]);
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(ojo.x, ojo.y);
    const ang = Math.atan2(ojo.y - cy, ojo.x - cx);
    ctx.lineTo(cx + Math.cos(ang) * R, cy + Math.sin(ang) * R);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.arc(cx, cy, R, 0, TAU);
    ctx.fillStyle = "#16110c";
    ctx.fill();
    ctx.save();
    ctx.clip();
    dibujarArana(ctx, camL, a, paleta("adulta"), { sombra: 0 });
    ctx.restore();
    ctx.beginPath();
    ctx.arc(cx, cy, R, 0, TAU);
    ctx.lineWidth = 3;
    ctx.strokeStyle = "rgba(239,228,204,0.85)";
    ctx.stroke();
    ctx.restore();
    const pm = puntoCuerpo(camL, a, 2.45, 0.2), pl = puntoCuerpo(camL, a, 1.95, 0.92);
    rotulo(ctx, pm, cx - R - 40, cy - 150, -1, "Díada mediana", "par frontal, algo mayor", ventana(tau, 8.6, 10.6, 0.5));
    rotulo(ctx, pl, cx - R - 40, cy + 110, -1, "Díada lateral", "una a cada lado", ventana(tau, 8.9, 10.6, 0.5));
    ctx.save();
    ctx.globalAlpha = lupa;
    ctx.font = `600 15px ${SANS}`;
    ctx.letterSpacing = "2px";
    ctx.textAlign = "center";
    ctx.fillStyle = "rgba(224,164,88,0.95)";
    ctx.fillText("6 OJOS EN 3 DÍADAS  ·  ×5", cx, cy + R + 34);
    ctx.restore();
  }
  // Rótulos anatómicos
  const ra = (t0) => ventana(tau, t0, 10.6, 0.5);
  rotulo(ctx, puntoCuerpo(cam, a, -0.6, 0), 300, 560, -1, "Mancha en violín", "cuello hacia el abdomen", ra(8.4));
  rotulo(ctx, puntoCuerpo(cam, a, 5.6, 2.3), 360, 330, -1, "Pedipalpo", "largo y fino (hembra)", ra(8.7));
  rotulo(ctx, puntoCuerpo(cam, a, 3.9, -0.6), 1250, 760, 1, "Quelíceros", "con uñas inoculadoras", ra(9.0));
  rotulo(ctx, puntoCuerpo(cam, a, -8.5, -1.8), 1250, 880, 1, "Opistosoma", "oval, con pilosidad aterciopelada", ra(9.3));
  const t2 = a.patas[1].tob;
  rotulo(ctx, cam.proyectar(lerp(a.patas[1].rod[0], t2[0], 0.5), lerp(a.patas[1].rod[1], t2[1], 0.5)), 330, 790, -1, "Patas finas y largas", "con sedas táctiles", ra(9.6));
  // Rótulos de la etapa diurna
  rotulo(ctx, cam.proyectar(6.5, 23.5), 1060, 250, 1, "Refugio tras el marco", "de día se queda oculta", ventana(tau, 0.8, 4.6, 0.5));
  return {
    leyenda: anat > 0.5
      ? "Hembra adulta: violín oscuro en el prosoma, seis ojos en tres díadas y un opistosoma voluminoso."
      : "Lucífuga: de día permanece oculta tras cuadros y muebles; al oscurecer sale a recorrer las paredes.",
    escala: anat > 0.5 ? [5 * cam.proyectar(0, 0).s, "5 mm"] : [20 * cam.proyectar(0, 0).s, "20 mm"],
  };
}

// ─────────────────────────────────────────────────────────────────────────────
// 11. Rincón en perspectiva (fases III y IV)
// ─────────────────────────────────────────────────────────────────────────────

// Polvo y pelusas junto a los zócalos, fijos.
const POLVO = (() => {
  const a = azar(606), out = [];
  for (let i = 0; i < 700; i++) {
    const junto = i < 450, enX = a() < 0.5, d = 1 + Math.pow(a(), 2.2) * (junto ? 14 : 160), l = a() * 260;
    out.push([enX ? ZOCALO + d : ZOCALO + l, enX ? ZOCALO + l : ZOCALO + d, 0.05 + a() * 0.16, a()]);
  }
  return out;
})();

function dibujarRincon(ctx, cam, lampara, tx) {
  // Piso base (cubre todo; las tablas van encima)
  ctx.fillStyle = "#3a2919";
  ctx.fillRect(0, 0, W, H);
  // Tablas de madera paralelas a la pared y = 0
  const tonos = ["#4a3423", "#422e1f", "#4d3726", "#3f2c1e", "#463222"];
  for (let n = 0; n < 5; n++) {
    const y0 = ZOCALO + n * 80, y1 = y0 + 80;
    cam.poligono(ctx, [[ZOCALO, y0, 0], [420, y0, 0], [420, y1, 0], [ZOCALO, y1, 0]]);
    ctx.fillStyle = tonos[n];
    ctx.fill();
  }
  ctx.lineCap = "round";
  // Vetas y juntas
  const linea = (pts) => {
    let pen = false;
    for (const p of pts) {
      const q = cam.proyectar(p[0], p[1], p[2] ?? 0);
      if (!q.ok) {
        pen = false;
        continue;
      }
      pen ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y);
      pen = true;
    }
  };
  ctx.strokeStyle = "rgba(15,9,5,0.35)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let n = 0; n < 5; n++) {
    for (let k = 0; k < 9; k++) {
      const yb = ZOCALO + n * 80 + 6 + hash(n, k, 1) * 68, pts = [];
      for (let x = ZOCALO; x <= 420; x += 20) pts.push([x, yb + Math.sin(x * 0.02 + k) * 2 + (ruido(x * 0.03, k, 1 << 20, n) - 0.5) * 4, 0]);
      linea(pts);
    }
  }
  ctx.stroke();
  ctx.strokeStyle = "rgba(8,5,3,0.85)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  for (let n = 1; n < 5; n++) linea(Array.from({ length: 21 }, (_, i) => [ZOCALO + i * 20.4, ZOCALO + n * 80, 0]));
  for (let n = 0; n < 5; n++) {
    const xj = 60 + hash(n, 9) * 240;
    linea([[xj, ZOCALO + n * 80, 0], [xj, ZOCALO + n * 80 + 80, 0]]);
  }
  ctx.stroke();
  // Paredes de yeso, más oscuras hacia el rincón
  const pared = (pts, lejos) => {
    cam.poligono(ctx, pts);
    const a = cam.proyectar(0, 0, 60), b = cam.proyectar(...lejos);
    const g = ctx.createLinearGradient(a.x, a.y, b.x, b.y);
    g.addColorStop(0, "#3d3b39");
    g.addColorStop(1, "#77726a");
    ctx.fillStyle = g;
    ctx.fill();
  };
  pared([[0, 0, 0], [420, 0, 0], [420, 0, 500], [0, 0, 500]], [300, 0, 60]);
  pared([[0, 0, 0], [0, 420, 0], [0, 420, 500], [0, 0, 500]], [0, 300, 60]);
  ctx.save();
  const pat = ctx.createPattern(tx.yeso, "repeat");
  ctx.globalCompositeOperation = "overlay";
  ctx.globalAlpha = 0.3;
  ctx.fillStyle = pat;
  cam.poligono(ctx, [[0, 0, 0], [420, 0, 0], [420, 0, 500], [0, 0, 500]]);
  ctx.fill();
  cam.poligono(ctx, [[0, 0, 0], [0, 420, 0], [0, 420, 500], [0, 0, 500]]);
  ctx.fill();
  ctx.restore();
  // Zócalos de madera: cara frontal y canto superior
  const H0 = 70;
  for (const [frente, canto] of [
    [[[ZOCALO, ZOCALO, 0], [420, ZOCALO, 0], [420, ZOCALO, H0], [ZOCALO, ZOCALO, H0]], [[0, 0, H0], [420, 0, H0], [420, ZOCALO, H0], [ZOCALO, ZOCALO, H0]]],
    [[[ZOCALO, ZOCALO, 0], [ZOCALO, 420, 0], [ZOCALO, 420, H0], [ZOCALO, ZOCALO, H0]], [[0, 0, H0], [0, 420, H0], [ZOCALO, 420, H0], [ZOCALO, ZOCALO, H0]]],
  ]) {
    cam.poligono(ctx, frente);
    const a = cam.proyectar(ZOCALO, ZOCALO, H0), b = cam.proyectar(ZOCALO, ZOCALO, 0);
    const g = ctx.createLinearGradient(a.x, a.y, b.x, b.y);
    g.addColorStop(0, "#a69b85");
    g.addColorStop(0.1, "#8c8270");
    g.addColorStop(1, "#5e5749");
    ctx.fillStyle = g;
    ctx.fill();
    cam.poligono(ctx, canto);
    ctx.fillStyle = "#b8ad97";
    ctx.fill();
  }
  // Línea de contacto zócalo–piso
  ctx.strokeStyle = "rgba(0,0,0,0.6)";
  ctx.lineWidth = 3;
  ctx.beginPath();
  linea([[420, ZOCALO, 0], [ZOCALO, ZOCALO, 0], [ZOCALO, 420, 0]]);
  ctx.stroke();
  // Polvo y pelusa en el piso
  ctx.fillStyle = "rgba(180,170,152,0.45)";
  ctx.beginPath();
  for (const [x, y, r] of POLVO) {
    const q = cam.proyectar(x, y, 0);
    if (!q.ok) continue;
    const rr = Math.max(0.45, r * q.s);
    ctx.moveTo(q.x + rr, q.y);
    ctx.arc(q.x, q.y, rr, 0, TAU);
  }
  ctx.fill();
  // Luz cálida y baja de una lámpara fuera de cuadro
  const g = ctx.createRadialGradient(W * 0.1, H * 1.05, 50, W * 0.1, H * 1.05, W * 0.9);
  g.addColorStop(0, `rgba(255,196,130,${0.22 * lampara})`);
  g.addColorStop(1, "rgba(255,196,130,0)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
}

/** Tela: hilos de la lámina, motas algodonosas y anclajes; `vib(x, y)` desplaza los anclajes que vibran. */
function dibujarTela(ctx, cam, tx, t, vib) {
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.lineCap = "round";
  // Seda en cinta, levemente azulada
  for (let gr = 0; gr < 3; gr++) {
    ctx.strokeStyle = `rgba(200,214,236,${[0.16, 0.26, 0.38][gr]})`;
    ctx.lineWidth = [0.8, 1.0, 1.2][gr];
    ctx.beginPath();
    for (const h of TELA.hilos) {
      if (h.g !== gr) continue;
      h.pts.forEach((p, i) => {
        const q = cam.proyectar(p[0], p[1], p[2]);
        i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y);
      });
    }
    ctx.stroke();
  }
  // Motas algodonosas
  for (const [x, y, z, r, al] of TELA.motas) {
    const q = cam.proyectar(x, y, z), s = r * q.s;
    ctx.globalAlpha = 0.18 + al * 0.3;
    ctx.drawImage(tx.mota, q.x - s, q.y - s * 0.6, s * 2, s * 1.2);
  }
  ctx.globalAlpha = 1;
  // Anclajes
  ctx.strokeStyle = "rgba(205,218,238,0.3)";
  ctx.lineWidth = 0.9;
  ctx.beginPath();
  TELA.anclas.forEach(([x0, y0, z0, x1, y1, z1], i) => {
    const a = cam.proyectar(x0, y0, z0), b = cam.proyectar(x1, y1, z1);
    const d = vib ? vib(x1, y1) * Math.sin(t * 42 + i * 1.7) : 0;
    ctx.moveTo(a.x, a.y);
    ctx.quadraticCurveTo((a.x + b.x) / 2 + d * 6, (a.y + b.y) / 2 + d * 4, b.x, b.y);
  });
  ctx.stroke();
  ctx.restore();
}

// ─────────────────────────────────────────────────────────────────────────────
// 12. Fase III — Tela en hamaca, ráfagas y salto de escape (19–29,5 s)
// ─────────────────────────────────────────────────────────────────────────────

const CARRERA = movimiento(
  [[182, 96], [160, 88], [138, 80], [118, 70], [104, 64], [92, 60], [72, 50], [52, 40], [36, 31], [27, 25]],
  [[0, 0], [1.1, 0], [1.45, 0.11], [1.9, 0.11], [2.2, 0.2], [2.9, 0.2], [3.25, 0.32], [4.95, 0.32], [5.17, 0.41], [5.35, 0.41], [6.2, 0.83], [6.5, 0.83], [6.9, 1]],
);
const SALTO = (tau) => (tau > 4.95 && tau < 5.17 ? 3.4 * Math.sin((Math.PI * (tau - 4.95)) / 0.22) : 0);

function faseTela(ctx, t, cam) {
  const tau = t - 19, tx = texturas();
  dibujarRincon(ctx, cam, 1, tx);
  // Linterna: estímulo luminoso
  const linterna = smooth(4.72, 4.8, tau) * (1 - smooth(6.0, 7.0, tau));
  if (linterna > 0) {
    ctx.save();
    const c = [112, 70], R = 42, pts = [];
    for (let i = 0; i < 40; i++) pts.push([c[0] + Math.cos((i / 40) * TAU) * R, c[1] + Math.sin((i / 40) * TAU) * R * 0.9, 0]);
    cam.poligono(ctx, pts);
    const q = cam.proyectar(c[0], c[1], 0), rr = R * q.s;
    const g = ctx.createRadialGradient(q.x, q.y, 0, q.x, q.y, rr * 1.1);
    g.addColorStop(0, `rgba(255,236,200,${0.5 * linterna})`);
    g.addColorStop(0.7, `rgba(255,226,180,${0.22 * linterna})`);
    g.addColorStop(1, "rgba(255,220,170,0)");
    ctx.globalCompositeOperation = "screen";
    ctx.fillStyle = g;
    ctx.fill();
    ctx.restore();
  }
  dibujarTela(ctx, cam, tx, t, null);
  // Cronofotografía: un punto cada 0,1 s (la separación muestra las ráfagas)
  ctx.save();
  for (let tk = 0.8; tk <= tau; tk += 0.1) {
    const s = CARRERA.s(tk), [x, y] = CARRERA.r.punto(s), q = cam.proyectar(x, y, alturaTela(x, y) + 0.3);
    ctx.fillStyle = `rgba(224,164,88,${0.8 * clamp(1 - (tau - tk) / 7)})`;
    ctx.beginPath();
    ctx.arc(q.x, q.y, 3.2, 0, TAU);
    ctx.fill();
  }
  ctx.restore();
  const a = arana({ mov: CARRERA, t: tau, altura: alturaTela, salto: SALTO(tau), tantear: 0.6 });
  dibujarArana(ctx, cam, a, paleta("adulta", 0.12), { luz: [0.3, -0.25], sombra: 0.3 + 0.3 * linterna });
  // Rótulos
  rotulo(ctx, cam.proyectar(48, 44, alturaTela(48, 44)), 560, 300, -1, "Tela en hamaca", "irregular, densa, algodonosa y horizontal", ventana(tau, 2.6, 10.3, 0.6));
  rotulo(ctx, puntoCuerpo(cam, a, -6, 0), 1180, 300, 1, "Carrera en ráfagas", "un punto cada 0,1 s", ventana(tau, 2.0, 4.9, 0.5));
  rotulo(ctx, cam.proyectar(112, 70, 0), 1250, 820, 1, "Estímulo luminoso", "salto corto de escape", ventana(tau, 4.85, 7.4, 0.4));
  rotulo(ctx, cam.proyectar(26, 24, alturaTela(26, 24)), 520, 640, -1, "Refugio en el rincón", "ángulo de 90° junto al zócalo", ventana(tau, 7.0, 10.3, 0.6));
  const q = cam.proyectar(60, 50, 0);
  return {
    leyenda: tau < 4.8
      ? "Su tela no es geométrica: es una hamaca baja, irregular y algodonosa, tendida en un rincón."
      : "Ante la luz huye: salto corto de escape y carrera en ráfagas hasta su refugio.",
    escala: [20 * q.s, "≈ 20 mm"],
  };
}

// ─────────────────────────────────────────────────────────────────────────────
// 13. Fase IV — Caza de un pececillo de plata (29,5–40 s)
// ─────────────────────────────────────────────────────────────────────────────

const PRESA = movimiento([[150, 44], [126, 52], [104, 57], [88, 61], [84, 62]], [[0, 0], [1.2, 0.36], [1.5, 0.42], [2.6, 0.8], [3.0, 0.88], [4.2, 1]]);
// Postura de mordida: la araña llega por el costado y clava los quelíceros en el tórax de la presa.
const MORDIDA = (() => {
  const s = PRESA.r.largo, [px, py] = PRESA.r.punto(s), hp = PRESA.r.rumbo(s);
  const torax = aMundo(px, py, hp, 2.6, 0);
  const desde = [62, 51], d = Math.atan2(torax[1] - desde[1], torax[0] - desde[0]);
  const fin = [torax[0] - Math.cos(d) * 4.1, torax[1] - Math.sin(d) * 4.1];
  return { torax, presa: [px, py, hp], fin };
})();
const ACECHO = movimiento(
  [[34, 33], [44, 40], [53, 46], [62, 51], MORDIDA.fin],
  [[0, 0], [3.4, 0], [3.9, 0.17], [4.5, 0.17], [4.9, 0.33], [5.5, 0.33], [5.8, 0.6], [5.95, 0.6], [6.15, 1]],
);

function faseCaza(ctx, t, cam) {
  const tau = t - 29.5, tx = texturas();
  dibujarRincon(ctx, cam, 1, tx);
  const lucha = 0.25 * smooth(2.6, 3.0, tau) * (1 - smooth(6.1, 6.3, tau)) + smooth(6.15, 6.4, tau) * (1 - smooth(6.6, 8.8, tau));
  const veneno = smooth(6.3, 8.6, tau);
  const vibra = smooth(2.6, 2.9, tau) * (0.3 + lucha);
  const [px, py, hp] = MORDIDA.presa;
  dibujarTela(ctx, cam, tx, t, (x, y) => vibra * Math.exp(-Math.hypot(x - px, y - py) / 30));
  // Presa
  const sp = PRESA.s(tau), [lx, ly] = PRESA.r.punto(sp), lh = PRESA.r.rumbo(sp);
  dibujarLepisma(ctx, cam, lx, ly, lh, tau, { avance: sp, lucha, veneno, mordida: [2.6, -0.8], osc: 0.12 });
  // Araña: patas I sujetan a la presa después de morder
  const sujeta = smooth(6.1, 6.4, tau);
  const quel = smooth(5.85, 6.1, tau) * (1 - 0.65 * smooth(6.15, 6.3, tau));
  const a = arana({
    mov: ACECHO,
    t: tau,
    altura: alturaTela,
    quel,
    tantear: ventana(tau, 2.8, 5.6, 0.3),
    palpar: ventana(tau, 2.8, 6.0, 0.3),
    pie: (i, pie) => {
      if (i % 4 !== 0 || sujeta <= 0) return pie;
      const sd = i < 4 ? 1 : -1, obj = aMundo(px, py, hp, 2.6 + sd * 2.2, sd * 1.4);
      return [lerp(pie[0], obj[0], sujeta), lerp(pie[1], obj[1], sujeta), lerp(pie[2], 1.2, sujeta)];
    },
  });
  dibujarArana(ctx, cam, a, paleta("adulta", 0.1), { luz: [0.3, -0.25], sombra: 0.32 });
  // Gotas de veneno en las uñas
  if (veneno > 0 && veneno < 1) {
    const q = puntoCuerpo(cam, a, 4.3, 0);
    ctx.save();
    ctx.globalCompositeOperation = "screen";
    const g = ctx.createRadialGradient(q.x, q.y, 0, q.x, q.y, 40);
    g.addColorStop(0, `rgba(255,170,80,${0.5 * (1 - veneno)})`);
    g.addColorStop(1, "rgba(255,170,80,0)");
    ctx.fillStyle = g;
    ctx.fillRect(q.x - 40, q.y - 40, 80, 80);
    ctx.restore();
  }
  // Rótulos
  rotulo(ctx, cam.proyectar(lx, ly, 0.6), 1300, 300, 1, "Pececillo de plata", "Lepisma saccharina, presa frecuente", ventana(tau, 0.9, 5.6, 0.5));
  rotulo(ctx, puntoCuerpo(cam, a, 6, 2), 560, 300, -1, "Percibe la vibración", "de la seda con las patas y palpos", ventana(tau, 3.0, 5.8, 0.5));
  rotulo(ctx, puntoCuerpo(cam, a, 4.0, 0), 560, 760, -1, "Mordida", "quelíceros y uñas inoculadoras", ventana(tau, 6.1, 8.7, 0.4));
  rotulo(ctx, cam.proyectar(px, py, 0.6), 1300, 760, 1, "Esfingomielinasa D", "toxina dermonecrótica del veneno", ventana(tau, 6.6, 8.7, 0.4));
  // Cierre
  const cierre = smooth(8.6, 9.3, tau);
  if (cierre > 0) {
    ctx.save();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = `rgba(8,6,4,${0.82 * cierre})`;
    ctx.fillRect(0, 0, W, H);
    ctx.globalAlpha = cierre;
    ctx.textAlign = "center";
    ctx.shadowColor = "rgba(0,0,0,0.8)";
    ctx.shadowBlur = 10;
    ctx.fillStyle = CREMA;
    ctx.font = `italic 600 64px ${SERIF}`;
    ctx.fillText("Loxosceles laeta", W / 2, 330);
    ctx.font = `600 16px ${SANS}`;
    ctx.letterSpacing = "3px";
    ctx.fillStyle = "rgba(224,164,88,0.95)";
    ctx.fillText("ARAÑA DE RINCÓN  ·  HEMBRA ADULTA 8–15 MM DE CUERPO", W / 2, 378);
    ctx.letterSpacing = "0px";
    ctx.font = `30px ${SERIF}`;
    ctx.fillStyle = CREMA;
    [
      "Seis ojos en tres díadas y un violín oscuro en el prosoma.",
      "Lucífuga y nocturna; teje una hamaca irregular en los rincones.",
      "Su veneno contiene esfingomielinasa D, causa del loxoscelismo.",
      "Ante una mordedura, busca atención médica de inmediato.",
    ].forEach((l, i) => {
      ctx.globalAlpha = cierre * smooth(8.9 + i * 0.25, 9.3 + i * 0.25, tau);
      ctx.fillText(l, W / 2, 470 + i * 56);
    });
    ctx.restore();
  }
  const q = cam.proyectar(px, py, 0);
  return {
    leyenda: cierre > 0.3 ? "" : tau < 6.1
      ? "Acecha sin tela de captura: la vibración en la seda le avisa y se acerca en pasos cortos y pausas."
      : "Muerde con los quelíceros; el veneno, rico en esfingomielinasa D, inmoviliza a la presa.",
    escala: cierre > 0.5 ? null : [10 * q.s, "≈ 10 mm"],
  };
}

// ─────────────────────────────────────────────────────────────────────────────
// 14. Montaje: planos, transiciones y sacudidas. La música (musica.ts) lee esta misma lista.
// ─────────────────────────────────────────────────────────────────────────────

// Cada plano: t de inicio (s), transición de entrada y cam(u, t) → parámetros (u = segundos dentro del plano).
// Ortográfica: { cx, cy, k, az, inc, roll }. Perspectiva: { mira, az, el, dist, focal, roll }.
// `rot`: el plano deja leer los rótulos (encuadres calmos, parecidos a los de la lámina fija).
const ir = (a, b, u, d) => lerp(a, b, smooth(0, d, u));
const sobre = (mov, t) => {
  const s = mov.s(t);
  return [...mov.r.punto(s), mov.r.rumbo(s)];
};
/** Sigue al sujeto con algo de retraso, como un camarógrafo. */
const seguir = (mov, t, r = 0.2) => {
  const a = sobre(mov, t), b = sobre(mov, t - r);
  return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, a[2]];
};
const J0 = JUVENILES[0].mov, J3 = JUVENILES[3].mov;
const PRESA_EN = (t) => sobre(PRESA, t - 29.5);
const ARANA_IV = (t) => seguir(ACECHO, t - 29.5);
const [BX, BY] = MORDIDA.torax;

// Encuadres de la lámina fija (los rótulos están compuestos para ellos)
const FIJO1 = (t) => {
  const e = smooth(0, 9, t);
  return { cx: lerp(-2.5, 0.5, e), cy: lerp(0.4, 0.8, e), k: lerp(58, 68, e) };
};
const FIJO3 = (tau) => {
  const e = smooth(0.5, 9, tau);
  return { mira: [lerp(120, 50, e), lerp(82, 42, e), 12], az: lerp(0.95, 0.82, e), el: 0.5, dist: lerp(165, 215, e) };
};
const FIJO4 = (tau) => {
  const e = smooth(0, 7, tau);
  return { mira: [lerp(78, 70, e), lerp(54, 55, e), 6], az: lerp(1.0, 0.92, e), el: lerp(0.55, 0.62, e), dist: lerp(165, 130, e) };
};
/** Golpe de zoom: arranca más cerca y vuelve en ~0,3 s. */
const golpe = (u, f = 0.4) => 1 + f * Math.exp(-u * 9);

const PLANOS = [
  // I — Eclosión (0–9 s)
  { t: 0, tr: "fundido", cam: (u) => ({ cx: lerp(-6.6, -6.2, u / 2), cy: lerp(0.5, 1.4, u / 2), k: ir(270, 140, u, 2), roll: ir(0.6, 0.1, u, 2) }) },
  { t: 2, tr: "corte", cam: (u, t) => { const [x, y] = seguir(J0, t); return { cx: x, cy: y, k: 210, az: lerp(-0.6, 0.25, u), inc: 0.95 }; } },
  { t: 3, tr: "barrido", rot: 1, cam: (u, t) => ({ ...FIJO1(t), roll: lerp(-0.05, 0.03, u / 1.5) }) },
  { t: 4.5, tr: "corte", cam: (u, t) => { const [x, y, h] = seguir(J3, t); return { cx: x, cy: y, k: lerp(190, 240, u), az: h - Math.PI / 2 + 0.25 * Math.sin(u * 3) }; } },
  { t: 5.5, tr: "corte", cam: (u) => ({ cx: 7.4, cy: -1.5, k: lerp(140, 175, u), az: lerp(2.3, 3.05, u), inc: 1.0 }) },
  { t: 6.5, tr: "golpe", rot: 1, cam: (u, t) => { const o = FIJO1(t); return { ...o, k: o.k * golpe(u), roll: 0.03 }; } },
  { t: 7.5, tr: "barrido", cam: (u) => { const e = smooth(0, 1.5, u); return { cx: lerp(3.8, -4, e), cy: lerp(-1.6, -0.5, e), k: 200 * Math.pow(48 / 200, e), az: lerp(0, 1.6, e), inc: lerp(0, 0.6, e) }; } },
  // II — Hábitat (9–19 s)
  { t: 9, tr: "fundido", rot: 1, cam: (u) => ({ cx: 16 + u * 0.4, cy: 6, k: lerp(8.8, 9.6, u / 2), roll: lerp(-0.05, 0, u / 2) }) },
  { t: 11, tr: "corte", cam: (u) => ({ cx: -4, cy: lerp(10.5, 13, u), k: 56, az: lerp(1.42, 1.75, u), inc: 1.3 }) },
  { t: 12, tr: "corte", cam: (u) => ({ cx: 70, cy: 10, k: lerp(6.4, 7.4, u * 2), roll: lerp(0.12, 0.05, u * 2) }) },
  { t: 12.5, tr: "corte", cam: (u) => ({ cx: -12, cy: -26, k: 16, az: 0.35, inc: 0.6, roll: lerp(-0.1, 0.05, u * 2) }) },
  { t: 13, tr: "barrido", cam: (u) => ({ cx: lerp(6, 2, u), cy: 12, k: ir(16, 30, u, 1), az: lerp(1.2, 1.35, u), inc: 0.75 }) },
  { t: 14, tr: "golpe", cam: (u, t) => { const [x, y, h] = seguir(SALIDA, t - 9); return { cx: x + 9 * Math.cos(h), cy: y + 9 * Math.sin(h), k: 46 * golpe(u, 0.3), az: h - Math.PI / 2 + 0.3, inc: 0.2 }; } },
  { t: 14.85, tr: "barrido", cam: (u, t) => { const [x, y] = seguir(SALIDA, t - 9, 0.3); return { cx: x, cy: y, k: 20, az: -0.3, inc: 0.4, roll: 0.18 * Math.sin(u * 5) }; } },
  { t: 15.6, tr: "corte", cam: (u) => ({ cx: lerp(30, 36, u / 0.7), cy: 16, k: 9, az: 0.5, inc: 1.0, roll: -0.06 }) },
  { t: 16.3, tr: "golpe", rot: 1, cam: (u) => ({ cx: 61, cy: 30, k: 24 * golpe(u, 0.5) * (1 + 0.035 * u), roll: lerp(0.025, -0.01, u / 2.7) }) },
  // III — Tela y desplazamiento (19–29,5 s)
  { t: 19, tr: "fundido", cam: (u) => ({ mira: [110, 75, 10], az: ir(0.3, 0.9, u, 1), el: ir(1.25, 0.55, u, 1), dist: ir(280, 190, u, 1) }) },
  { t: 20, tr: "corte", cam: (u, t) => { const [x, y] = seguir(CARRERA, t - 19); return { mira: [x, y, 3], az: 0.5, el: 0.1, dist: 60, focal: 1300, roll: 0.08 }; } },
  { t: 20.5, tr: "corte", cam: (u, t) => { const [x, y] = seguir(CARRERA, t - 19); return { mira: [x, y, 2], az: lerp(0.6, 1.7, u * 2), el: 1.4, dist: 120 }; } },
  { t: 21, tr: "barrido", cam: (u, t) => { const [x, y] = seguir(CARRERA, t - 19, 0.3); return { mira: [x, y, 4], az: 0.75, el: 0.35, dist: 95, roll: lerp(-0.12, 0.1, u) }; } },
  { t: 22, tr: "corte", rot: 1, cam: (u, t) => FIJO3(t - 19) },
  { t: 23, tr: "corte", cam: (u, t) => { const [x, y] = seguir(CARRERA, t - 19); return { mira: [x, y, 3], az: 0.95, el: 0.4, dist: ir(95, 60, u, 0.72) }; } },
  // Efecto vértigo: la cámara se aleja mientras el foco se alarga; la araña conserva su tamaño y el fondo se deforma.
  { t: 23.72, tr: "golpe", cam: (u, t) => { const [x, y] = sobre(CARRERA, t - 19), d = ir(55, 240, u, 0.63); return { mira: [x, y, 3], az: 0.85, el: 0.42, dist: d, focal: (1500 / 90) * d }; } },
  { t: 24.35, tr: "barrido", cam: (u, t) => { const [x, y] = seguir(CARRERA, t - 19, 0.25); return { mira: [x, y, 3], az: 0.3, el: 0.16, dist: 70, focal: 1400, roll: lerp(0.16, -0.08, u / 0.85) }; } },
  { t: 25.2, tr: "corte", cam: (u) => ({ mira: [36, 31, 8], az: lerp(0.8, 2.1, u / 0.8), el: 1.32, dist: lerp(150, 105, u / 0.8) }) },
  { t: 26, tr: "golpe", rot: 1, cam: (u, t) => { const o = FIJO3(t - 19); return { ...o, dist: o.dist / golpe(u, 0.35) }; } },
  { t: 27.5, tr: "corte", cam: (u) => ({ mira: [27, 25, 7], az: lerp(0.65, 1.05, u), el: lerp(0.32, 0.22, u), dist: lerp(75, 60, u) }) },
  { t: 28.5, tr: "barrido", cam: (u) => ({ mira: [40, 36, 10], az: lerp(1.15, 0.5, u), el: lerp(0.45, 0.7, u), dist: ir(90, 230, u, 1) }) },
  // IV — Caza y veneno (29,5–40 s)
  { t: 29.5, tr: "fundido", cam: (u, t) => { const [x, y] = PRESA_EN(t); return { mira: [x, y, 1.5], az: lerp(0.3, 0.45, u / 1.5), el: 0.09, dist: 48, focal: 1400 }; } },
  { t: 31, tr: "corte", cam: (u) => ({ mira: [36, 34, 5], az: 0.85, el: 0.28, dist: lerp(60, 45, u), roll: 0.05 }) },
  { t: 32, tr: "barrido", cam: (u, t) => { const [x, y] = PRESA_EN(t); return { mira: [x, y, 1], az: lerp(0.5, 1.4, u * 2), el: 1.35, dist: 85 }; } },
  { t: 32.5, tr: "corte", rot: 1, cam: (u, t) => FIJO4(t - 29.5) },
  { t: 34, tr: "corte", cam: (u, t) => { const [x, y] = ARANA_IV(t); return { mira: [x, y, 4], az: 1.15, el: 0.3, dist: 48 }; } },
  { t: 34.5, tr: "corte", cam: (u, t) => { const [x, y] = PRESA_EN(t); return { mira: [x, y, 1.5], az: 0.55, el: 0.2, dist: 40 }; } },
  { t: 35, tr: "corte", cam: (u, t) => { const [x, y] = ARANA_IV(t), d = ir(40, 120, u, 0.45); return { mira: [x, y, 4], az: 0.95, el: 0.35, dist: d, focal: (1500 / 48) * d }; } },
  // La presa espera; la araña entra al cuadro de un salto y el golpe cae en el contacto
  { t: 35.45, tr: "corte", cam: (u) => ({ mira: [BX - 1, BY - 0.5, 1.5], az: 1.15, el: 0.4, dist: lerp(46, 40, u / 0.2) }) },
  { t: 35.65, tr: "golpe", rot: 1, cam: (u) => ({ mira: [BX - 3, BY - 2, 3], az: ir(0.95, 1.5, u, 1.55), el: 0.62, dist: lerp(50, 68, u / 1.55) / golpe(u, 0.3) }) },
  { t: 37.2, tr: "corte", rot: 1, cam: (u) => ({ mira: [BX - 2, BY - 1, 2], az: lerp(1.9, 2.3, u / 0.9), el: 1.15, dist: 75 }) },
  { t: 38.1, tr: "corte", cam: (u) => ({ mira: [60, 48, 5], az: lerp(1.0, 1.35, u / 1.9), el: lerp(0.85, 1.2, u / 1.9), dist: ir(150, 280, u, 1.9) }) },
];

// Sacudidas de cámara (s, intensidad): luz, salto, aterrizaje, llegada, mordida, forcejeo
const SACUDIDAS = [
  { t: 14, a: 0.35 },
  { t: 23.72, a: 0.8 },
  { t: 23.95, a: 0.5 },
  { t: 24.17, a: 0.9 },
  { t: 25.9, a: 0.45 },
  { t: 35.65, a: 1.2 },
  { t: 35.95, a: 0.6 },
];

function indicePlano(t) {
  let i = 0;
  while (i + 1 < PLANOS.length && PLANOS[i + 1].t <= t) i++;
  return i;
}

/** Cámara del cuadro: plano vigente + cámara en mano + sacudidas. */
function camaraMontaje(t) {
  const p = PLANOS[indicePlano(t)], u = t - p.t, c = { roll: 0, az: 0, ...p.cam(u, t) };
  let sac = 0;
  for (const e of SACUDIDAS) if (t >= e.t) sac += e.a * Math.exp(-(t - e.t) * 7);
  if (p.tr === "golpe") sac += 0.5 * Math.exp(-u * 8);
  const n = (i, f) => ruido(t * f, i * 3.7, 1 << 20, 70 + i) - 0.5;
  const m = [0, 1, 2].map((i) => 0.6 * n(i, 1.3) + 9 * sac * n(i + 3, 26));
  if (c.mira) {
    c.az += m[0] * 0.012;
    c.el = clamp(c.el + m[1] * 0.01, 0.04, 1.45);
    c.roll += m[2] * 0.02;
    return camaraOrbita(c.mira, c.az, c.el, c.dist, c.focal ?? 1500, c.roll);
  }
  return camaraOrto(c.cx + (m[0] * 14) / c.k, c.cy + (m[1] * 14) / c.k, c.k, W / 2, H / 2, { az: c.az, inc: c.inc ?? 0, roll: c.roll + m[2] * 0.02 });
}

/** Factor de rótulos del plano vigente: entran en 0,3 s. */
function rotulosPlano(t) {
  const p = PLANOS[indicePlano(t)];
  return p.rot ? smooth(0, 0.3, t - p.t) : 0;
}

let AUX = null;
/** Transiciones sobre el cuadro ya pintado: barrido (desenfoque lateral), golpe (zoom radial y destello). */
function transiciones(ctx, t) {
  let barr = 0, zoom = 0, flash = 0;
  for (const p of PLANOS) {
    const d = t - p.t;
    if (p.tr === "barrido" && Math.abs(d) < 0.1) barr = Math.max(barr, 1 - Math.abs(d) / 0.1);
    if (p.tr === "golpe" && d >= 0 && d < 0.12) zoom = Math.max(zoom, 1 - d / 0.12);
    if (p.tr === "golpe" && d >= 0) flash = Math.max(flash, 0.35 * Math.exp(-d * 18));
  }
  if (barr > 0 || zoom > 0) {
    AUX ??= lienzo(W, H);
    const g = AUX.getContext("2d", CPU);
    g.globalCompositeOperation = "copy";
    g.drawImage(ctx.canvas, 0, 0);
    ctx.save();
    const n = 9;
    for (let i = 1; i < n; i++) {
      const f = i / (n - 1) - 0.5, sc = 1 + zoom * 0.14 * (i / (n - 1));
      ctx.globalAlpha = 1 / (i + 1); // promedio acumulado de las n copias
      ctx.setTransform(sc, 0, 0, sc, (W / 2) * (1 - sc) + f * 260 * barr, (H / 2) * (1 - sc));
      ctx.drawImage(AUX, 0, 0);
    }
    ctx.restore();
  }
  if (flash > 0.005) {
    ctx.fillStyle = `rgba(255,246,228,${flash})`;
    ctx.fillRect(0, 0, W, H);
  }
}

/** Para la música: velocidades de la cámara dentro del plano (sin sacudidas). */
export function ritmoCamara(t) {
  const p = PLANOS[indicePlano(t)], u = t - p.t, d = 1 / 120;
  const a = { roll: 0, az: 0, inc: 0, focal: 1500, ...p.cam(u, t) }, b = { roll: 0, az: 0, inc: 0, focal: 1500, ...p.cam(u + d, t + d) };
  const giro = (b.az - a.az + b.roll - a.roll + b.inc - a.inc + (b.el ?? 0) - (a.el ?? 0)) / d;
  if (a.mira) {
    const pan = Math.hypot(b.mira[0] - a.mira[0], b.mira[1] - a.mira[1]) * (a.focal / a.dist);
    return { zoom: Math.log((b.focal / b.dist) / (a.focal / a.dist)) / d, giro, paneo: pan / d / W, vertigo: Math.log(b.dist / a.dist) / d };
  }
  return { zoom: Math.log(b.k / a.k) / d, giro, paneo: (Math.hypot(b.cx - a.cx, b.cy - a.cy) * a.k) / d / W, vertigo: 0 };
}
export const MONTAJE = { planos: PLANOS.map(({ t, tr }) => ({ t, tr })), sacudidas: SACUDIDAS, fases: FASES.map((f) => f.ini) };

// ─────────────────────────────────────────────────────────────────────────────
// 15. Cuadro completo
// ─────────────────────────────────────────────────────────────────────────────

let LIENZO_BASE = null;
let ROT = 1; // factor de rótulos del cuadro en curso (lo fija pintar() antes de dibujar)

/**
 * Dibuja el cuadro `frameNumber` de `totalFrames`. Depende solo de esos dos números.
 * Pinta a 1920 × 1080 en un lienzo de CPU y lo copia (escalado si el destino es de otro tamaño).
 */
export function drawFrame(ctx, frameNumber, totalFrames = CONFIG.fps * CONFIG.segundos) {
  LIENZO_BASE ??= lienzo(W, H);
  pintar(LIENZO_BASE.getContext("2d", CPU), frameNumber, totalFrames);
  ctx.drawImage(LIENZO_BASE, 0, 0, ctx.canvas?.width ?? W, ctx.canvas?.height ?? H);
}

function pintar(ctx, frameNumber, totalFrames) {
  const t = (clamp(frameNumber, 0, totalFrames - 1) * CONFIG.segundos) / totalFrames;
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ctx.fillStyle = CONFIG.fondo;
  ctx.fillRect(0, 0, W, H);
  const cam = camaraMontaje(t);
  ROT = rotulosPlano(t);
  const info = t < 9 ? faseEclosion(ctx, t, cam) : t < 19 ? faseHabitat(ctx, t, cam) : t < 29.5 ? faseTela(ctx, t, cam) : faseCaza(ctx, t, cam);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ROT = 1;
  transiciones(ctx, t);
  // Fundido a negro en los cortes entre fases y al empezar
  let negro = 1 - smooth(0, 0.6, t);
  for (const c of [9, 19, 29.5]) negro = Math.max(negro, 1 - smooth(0, 0.2, Math.abs(t - c)));
  if (negro > 0.001) {
    ctx.fillStyle = `rgba(6,5,4,${negro})`;
    ctx.fillRect(0, 0, W, H);
  }
  lamina(ctx, t, Math.round(frameNumber), info.leyenda, info.escala);
  ctx.restore();
}

/** Adaptador del motor web del repo: draw(ctx, frameNumber, progress, config). */
export function draw(ctx, frameNumber, _progress, config) {
  drawFrame(ctx, frameNumber, Math.round((config?.fps ?? CONFIG.fps) * (config?.segundos ?? CONFIG.segundos)));
}
