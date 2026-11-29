/**
 * ============================================================================
 * Loxosceles laeta (Araña de rincón chilena) — Infografía Científica Animada
 * ============================================================================
 * Script autocontenido en HTML5 Canvas 2D puro (sin URLs ni activos externos).
 * Compatible con:
 *   1) Motor web de este repositorio (Vite + Playwright + FFmpeg):
 *        ./preview.sh proyectos/loxosceles-laeta
 *        ./render.sh proyectos/loxosceles-laeta --cuadro 0,360,900,1320,1920
 *        ./render.sh proyectos/loxosceles-laeta
 *   2) Node.js / Puppeteer / Vite standalone mediante:
 *        drawFrame(ctx, frameNumber, totalFrames)
 *
 * Rigor anatómico (hembra adulta):
 *   - Prosoma pardo-parduzco con mancha dorsal en forma de violín cuyo cuello
 *     apunta posteriormente hacia el pedicelo/abdomen.
 *   - Exactamente 6 ojos en 3 díadas (1 par mediano frontal prominente + 2 pares
 *     laterales más pequeños en arco recurvado).
 *   - Opistosoma ovalado/oblongo robusto (dimorfismo sexual femenino) cubierto
 *     de fina pilosidad aterciopelada.
 *   - Quelíceros con uñas inoculadoras articuladas, pedipalpos largos y finos
 *     (sin bulbo copulador masculino), y 4 pares de patas con fórmula de longitud
 *     característica (IV > II > I > III), sedas táctiles y cinemática inversa 2D.
 * ============================================================================
 */

export const CONFIG = {
  modo: "canvas",
  fps: 60,
  segundos: 36,
  ancho: 1920,
  alto: 1080,
  formato: "mp4",
  fondo: "#110e0b",
};

const TOTAL_FRAMES_DEFECTO = CONFIG.fps * CONFIG.segundos; // 2160 cuadros (36 s @ 60 fps)

// ============================================================================
// 1. UTILIDADES MATEMÁTICAS Y GENERADOR PSEUDOALEATORIO DETERMINISTA
// ============================================================================

const clamp = (v, min, max) => (v < min ? min : v > max ? max : v);
const lerp = (a, b, t) => a + (b - a) * t;
const smoothstep = (e0, e1, x) => {
  const t = clamp((x - e0) / (e1 - e0 || 1), 0, 1);
  return t * t * (3 - 2 * t);
};
const easeInOutCubic = (t) => {
  const x = clamp(t, 0, 1);
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
};
const easeOutQuart = (t) => 1 - Math.pow(1 - clamp(t, 0, 1), 4);
const easeInQuad = (t) => clamp(t, 0, 1) * clamp(t, 0, 1);
const angleDiff = (a, b) => Math.atan2(Math.sin(b - a), Math.cos(b - a));
const lerpAngle = (a, b, t) => a + angleDiff(a, b) * t;

/** PRNG determinista (Mulberry32) para texturas, polvo, telarañas y pilosidad. */
function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Hash determinista rápido para ruido de valor 2D sin estado compartido. */
function hash2D(ix, iy, seed = 1337) {
  let n = Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041);
  n = (n ^ (n >>> 13)) >>> 0;
  n = Math.imul(n, 1274126177) >>> 0;
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
}

/** Traza un rectángulo con esquinas redondeadas compatible con navegador y Node.js. */
function roundedRectPath(ctx, x, y, w, h, r) {
  const rad = Math.min(r, w * 0.5, h * 0.5);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.lineTo(x + w - rad, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
  ctx.lineTo(x + w, y + h - rad);
  ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
  ctx.lineTo(x + rad, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
  ctx.lineTo(x, y + rad);
  ctx.quadraticCurveTo(x, y, x + rad, y);
  ctx.closePath();
}

// ============================================================================
// 2. CACHÉ PORTÁTIL DE TEXTURAS PROCEDURALES DETERMINISTAS
// ============================================================================
// Se generan una sola vez por clave + semilla fija; nunca dependen del cuadro.

const TEXTURE_CACHE = new Map();

function createSurface(width, height) {
  if (typeof OffscreenCanvas !== "undefined") {
    const c = new OffscreenCanvas(width, height);
    return { canvas: c, ctx: c.getContext("2d") };
  }
  if (typeof document !== "undefined" && typeof document.createElement === "function") {
    const c = document.createElement("canvas");
    c.width = width;
    c.height = height;
    return { canvas: c, ctx: c.getContext("2d") };
  }
  return null;
}

function getCachedTexture(key, width, height, painter) {
  const fullKey = `${key}:${width}x${height}`;
  if (TEXTURE_CACHE.has(fullKey)) return TEXTURE_CACHE.get(fullKey);
  const surf = createSurface(width, height);
  if (!surf || !surf.ctx) return null;
  painter(surf.ctx, width, height);
  TEXTURE_CACHE.set(fullKey, surf.canvas);
  return surf.canvas;
}

/** Genera textura procedural de madera envejecida con vetas y micro-poros. */
function getWoodTexture(width, height, seed = 101, baseHue = "warm") {
  return getCachedTexture(`wood-${seed}-${baseHue}`, width, height, (g, w, h) => {
    const rand = mulberry32(seed);
    const grad = g.createLinearGradient(0, 0, w, h);
    if (baseHue === "dark") {
      grad.addColorStop(0, "#241911");
      grad.addColorStop(0.5, "#2d1f15");
      grad.addColorStop(1, "#1c130d");
    } else {
      grad.addColorStop(0, "#4e3826");
      grad.addColorStop(0.45, "#5a412c");
      grad.addColorStop(1, "#3f2c1d");
    }
    g.fillStyle = grad;
    g.fillRect(0, 0, w, h);

    // Vetas longitudinales onduladas
    for (let i = 0; i < 160; i++) {
      const y0 = rand() * h;
      const amp = 6 + rand() * 24;
      const freq = 0.002 + rand() * 0.005;
      const phase = rand() * Math.PI * 2;
      const alpha = 0.04 + rand() * 0.1;
      g.strokeStyle =
        rand() > 0.45 ? `rgba(22, 13, 8, ${alpha})` : `rgba(145, 108, 72, ${alpha * 0.65})`;
      g.lineWidth = 0.8 + rand() * 3.4;
      g.beginPath();
      for (let x = 0; x <= w; x += 24) {
        const y = y0 + Math.sin(x * freq + phase) * amp + Math.cos(x * freq * 2.3) * (amp * 0.3);
        if (x === 0) g.moveTo(x, y);
        else g.lineTo(x, y);
      }
      g.stroke();
    }

    // Nudo sutil de madera
    const kx = w * (0.28 + rand() * 0.45);
    const ky = h * (0.25 + rand() * 0.5);
    for (let r = 8; r < 85; r += 7) {
      g.strokeStyle = `rgba(25, 15, 9, ${0.14 * (1 - r / 90)})`;
      g.lineWidth = 1.6;
      g.beginPath();
      g.ellipse(kx, ky, r * 2.4, r * 0.72, 0.08, 0, Math.PI * 2);
      g.stroke();
    }

    // Poros y motas minerales
    for (let i = 0; i < 1400; i++) {
      const x = rand() * w;
      const y = rand() * h;
      const len = 3 + rand() * 14;
      g.fillStyle = rand() > 0.5 ? "rgba(18, 11, 6, 0.14)" : "rgba(180, 146, 108, 0.06)";
      g.fillRect(x, y, len, 1);
    }
  });
}

/** Genera textura procedural de hormigón / yeso mate con grano mineral. */
function getPlasterTexture(width, height, seed = 202) {
  return getCachedTexture(`plaster-${seed}`, width, height, (g, w, h) => {
    const rand = mulberry32(seed);
    const bg = g.createLinearGradient(0, 0, 0, h);
    bg.addColorStop(0, "#3a352f");
    bg.addColorStop(0.6, "#302b26");
    bg.addColorStop(1, "#221e1a");
    g.fillStyle = bg;
    g.fillRect(0, 0, w, h);

    // Manchas sutiles de humedad y textura mineral
    for (let i = 0; i < 90; i++) {
      const x = rand() * w;
      const y = rand() * h;
      const r = 30 + rand() * 160;
      const rg = g.createRadialGradient(x, y, 0, x, y, r);
      const tone = rand() > 0.5 ? "rgba(95, 86, 75, 0.06)" : "rgba(15, 12, 10, 0.08)";
      rg.addColorStop(0, tone);
      rg.addColorStop(1, "rgba(0, 0, 0, 0)");
      g.fillStyle = rg;
      g.beginPath();
      g.arc(x, y, r, 0, Math.PI * 2);
      g.fill();
    }

    // Grano fino
    for (let i = 0; i < 4500; i++) {
      const x = rand() * w;
      const y = rand() * h;
      const s = 0.8 + rand() * 1.8;
      g.fillStyle = rand() > 0.5 ? "rgba(215, 200, 180, 0.045)" : "rgba(12, 10, 8, 0.09)";
      g.fillRect(x, y, s, s);
    }

    // Microfisuras finas
    for (let i = 0; i < 14; i++) {
      let cx = rand() * w;
      let cy = rand() * h;
      let ang = rand() * Math.PI * 2;
      g.strokeStyle = "rgba(15, 12, 9, 0.18)";
      g.lineWidth = 0.9;
      g.beginPath();
      g.moveTo(cx, cy);
      for (let s = 0; s < 14; s++) {
        ang += (rand() - 0.5) * 0.8;
        cx += Math.cos(ang) * (8 + rand() * 16);
        cy += Math.sin(ang) * (8 + rand() * 16);
        g.lineTo(cx, cy);
      }
      g.stroke();
    }
  });
}

// ============================================================================
// 3. MOTOR DE TRAYECTORIA ANALÍTICA Y MARCHA TETRÁPODA (100% DETERMINISTA)
// ============================================================================

/**
 * Evalúa una trayectoria definida por keyframes [{t, x, y, z?}] de forma pura.
 * Devuelve posición, ángulo de orientación, velocidad instantánea y distancia
 * acumulada hasta el instante `t` para sincronizar la cinemática de patas.
 */
function sampleTrajectory(keyframes, t) {
  if (keyframes.length === 0) {
    return { x: 0, y: 0, z: 0, angle: 0, speed: 0, dist: 0 };
  }
  const first = keyframes[0];
  const last = keyframes[keyframes.length - 1];
  if (t <= first.t) {
    const next = keyframes[1] ?? first;
    const ang =
      first.angle !== undefined
        ? first.angle
        : Math.atan2(next.y - first.y, next.x - first.x);
    return { x: first.x, y: first.y, z: first.z ?? 0, angle: ang, speed: 0, dist: 0 };
  }

  let dist = 0;
  let prevX = first.x;
  let prevY = first.y;
  let curX = last.x;
  let curY = last.y;
  let curZ = last.z ?? 0;
  let curSpeed = 0;
  let curAngle = last.angle ?? 0;

  const SAMPLES_PER_SEG = 14;
  for (let i = 0; i < keyframes.length - 1; i++) {
    const a = keyframes[i];
    const b = keyframes[i + 1];
    const segDur = Math.max(1e-5, b.t - a.t);

    if (t >= b.t) {
      // Acumulamos longitud de arco del segmento completo
      for (let s = 1; s <= SAMPLES_PER_SEG; s++) {
        const u = s / SAMPLES_PER_SEG;
        const eu = a.linear ? u : easeInOutCubic(u);
        const sx = lerp(a.x, b.x, eu);
        const sy = lerp(a.y, b.y, eu);
        dist += Math.hypot(sx - prevX, sy - prevY);
        prevX = sx;
        prevY = sy;
      }
      continue;
    }

    // Dentro del segmento activo
    const u = clamp((t - a.t) / segDur, 0, 1);
    const steps = Math.max(1, Math.ceil(u * SAMPLES_PER_SEG));
    for (let s = 1; s <= steps; s++) {
      const su = (s / steps) * u;
      const eu = a.linear ? su : easeInOutCubic(su);
      const sx = lerp(a.x, b.x, eu);
      const sy = lerp(a.y, b.y, eu);
      dist += Math.hypot(sx - prevX, sy - prevY);
      prevX = sx;
      prevY = sy;
    }

    const eu = a.linear ? u : easeInOutCubic(u);
    curX = lerp(a.x, b.x, eu);
    curY = lerp(a.y, b.y, eu);

    // Arco parabólico opcional para saltos de escape (jumpHeight)
    const jumpH = b.jumpHeight ?? 0;
    curZ = lerp(a.z ?? 0, b.z ?? 0, u) + (jumpH > 0 ? 4 * jumpH * u * (1 - u) : 0);

    // Derivada de la posición para velocidad y dirección tangente
    const du = 0.004;
    const uNext = clamp(u + du, 0, 1);
    const uPrev = clamp(u - du, 0, 1);
    const euN = a.linear ? uNext : easeInOutCubic(uNext);
    const euP = a.linear ? uPrev : easeInOutCubic(uPrev);
    const dx = lerp(a.x, b.x, euN) - lerp(a.x, b.x, euP);
    const dy = lerp(a.y, b.y, euN) - lerp(a.y, b.y, euP);
    const dtReal = Math.max(1e-5, (uNext - uPrev) * segDur);
    curSpeed = Math.hypot(dx, dy) / dtReal;

    const segDist = Math.hypot(b.x - a.x, b.y - a.y);
    if (segDist > 1.5) {
      const moveAngle = Math.atan2(b.y - a.y, b.x - a.x);
      const startAng = a.angle ?? moveAngle;
      const endAng = b.angle ?? moveAngle;
      curAngle =
        a.angle !== undefined && b.angle !== undefined
          ? lerpAngle(startAng, endAng, eu)
          : moveAngle;
    } else if (a.angle !== undefined || b.angle !== undefined) {
      curAngle = lerpAngle(a.angle ?? 0, b.angle ?? a.angle ?? 0, eu);
    }
    break;
  }

  return { x: curX, y: curY, z: curZ, angle: curAngle, speed: curSpeed, dist };
}

// ============================================================================
// 4. MODELO ANATÓMICO PROCEDURAL DE LOXOSCELES LAETA (RIG + IK + SHADING)
// ============================================================================

/**
 * Definición morfológica de los 4 pares de patas de Loxosceles laeta (hembra).
 * Fórmula de longitud realista: IV (más larga) > II > I > III.
 * Cada pata se define en el espacio local del prosoma (+X = anterior/cabeza).
 */
const LEG_SPECS = [
  // Par I (anterior, explorador)
  { id: "I-L", side: -1, pair: 0, coxaX: 11, coxaY: -8, restX: 62, restY: -54, l1: 42, l2: 52, phase: 0.0 },
  { id: "I-R", side: 1, pair: 0, coxaX: 11, coxaY: 8, restX: 62, restY: 54, l1: 42, l2: 52, phase: 0.5 },
  // Par II (muy largo, sensitivo lateral-anterior)
  { id: "II-L", side: -1, pair: 1, coxaX: 4, coxaY: -12, restX: 34, restY: -78, l1: 48, l2: 60, phase: 0.54 },
  { id: "II-R", side: 1, pair: 1, coxaX: 4, coxaY: 12, restX: 34, restY: 78, l1: 48, l2: 60, phase: 0.04 },
  // Par III (más corto, estabilizador medio-posterior)
  { id: "III-L", side: -1, pair: 2, coxaX: -4, coxaY: -12, restX: -28, restY: -72, l1: 38, l2: 47, phase: 0.06 },
  { id: "III-R", side: 1, pair: 2, coxaX: -4, coxaY: 12, restX: -28, restY: 72, l1: 38, l2: 47, phase: 0.56 },
  // Par IV (el más largo en hembra de L. laeta, impulsor de carrera y salto)
  { id: "IV-L", side: -1, pair: 3, coxaX: -12, coxaY: -9, restX: -76, restY: -56, l1: 50, l2: 65, phase: 0.52 },
  { id: "IV-R", side: 1, pair: 3, coxaX: -12, coxaY: 9, restX: -76, restY: 56, l1: 50, l2: 65, phase: 0.02 },
];

/**
 * Precalcula las micro-setas del opistosoma (pilosidad aterciopelada) de forma
 * determinista para evitar crear arreglos en cada cuadro.
 */
const ABDOMEN_HAIRS = (() => {
  const rand = mulberry32(7711);
  const hairs = [];
  for (let i = 0; i < 240; i++) {
    // Coordenadas normalizadas en disco elíptico [-1, 1]
    const angle = rand() * Math.PI * 2;
    const radius = Math.sqrt(rand()) * 0.94;
    const nx = Math.cos(angle) * radius;
    const ny = Math.sin(angle) * radius;
    const len = 3.2 + rand() * 3.8;
    const light = rand();
    hairs.push({ nx, ny, len, light, jitter: (rand() - 0.5) * 0.25 });
  }
  return hairs;
})();

/**
 * Resuelve cinemática inversa 2D (fémur + tibia/metatarso) proyectando un arco
 * dorsal natural para la rodilla (patela), característico de las patas finas
 * de Loxosceles.
 */
function solveLegIK(rootX, rootY, footX, footY, l1, l2, side, liftHeight) {
  const dx = footX - rootX;
  const dy = footY - rootY;
  const rawDist = Math.hypot(dx, dy);
  const maxReach = (l1 + l2) * 0.96;
  const minReach = Math.abs(l1 - l2) + 4;
  const d = clamp(rawDist, minReach, maxReach);
  const dirAngle = Math.atan2(dy, dx);

  // Ley de cosenos para el ángulo del fémur respecto a la línea coxa->tarso
  const cosA = clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1);
  const bendAngle = Math.acos(cosA);

  // Arqueamiento anatómico: la patela sobresale lateralmente y hacia arriba en vista 2.5D
  const kneeAngle = dirAngle + side * bendAngle * 0.85;
  const kneeX = rootX + Math.cos(kneeAngle) * l1;
  const kneeY = rootY + Math.sin(kneeAngle) * l1 - liftHeight * 0.45 - 6;

  // Punto intermedio en fémur y metatarso-tarso para curvatura orgánica
  const tibiaMidX = lerp(kneeX, footX, 0.56) + side * 2.5;
  const tibiaMidY = lerp(kneeY, footY, 0.56) - liftHeight * 0.2;

  return { kneeX, kneeY, tibiaMidX, tibiaMidY };
}

/**
 * Dibuja una pata articulada completa (coxa, trocánter, fémur, patela, tibia,
 * metatarso y tarso) con sombreado cilíndrico, anillos articulares y sedas táctiles.
 */
function drawSpiderLeg(ctx, spec, rootX, rootY, footX, footY, liftHeight, bodyZ, opts) {
  const { translucency = 0, shadeMult = 1, detailLevel = 1 } = opts;
  const scale = opts.legReachScale ?? 1;
  const l1 = spec.l1 * scale;
  const l2 = spec.l2 * scale;

  // El levantamiento visual del tarso reduce la distancia aparente al suelo
  const visFootX = footX;
  const visFootY = footY - liftHeight;
  const ik = solveLegIK(rootX, rootY, visFootX, visFootY, l1, l2, spec.side, liftHeight);

  // Sombra proyectada sobre el sustrato (se separa en saltos y pasos altos)
  const shadowOffsetX = 6 + (bodyZ + liftHeight) * 0.35;
  const shadowOffsetY = 9 + (bodyZ + liftHeight) * 0.52;
  ctx.save();
  ctx.strokeStyle = `rgba(8, 6, 4, ${clamp(0.32 - (bodyZ + liftHeight) * 0.005, 0.08, 0.34)})`;
  ctx.lineCap = "round";
  ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.moveTo(rootX + shadowOffsetX * 0.4, rootY + shadowOffsetY * 0.4);
  ctx.quadraticCurveTo(
    ik.kneeX + shadowOffsetX * 0.75,
    ik.kneeY + shadowOffsetY * 0.75,
    footX + shadowOffsetX * 0.25,
    footY + shadowOffsetY * 0.25,
  );
  ctx.stroke();
  ctx.restore();

  // Paleta cromática (juvenil translúcido vs hembra adulta pardo-ochre)
  const femurColor =
    translucency > 0.3
      ? `rgba(198, 158, 108, ${1 - translucency * 0.42})`
      : `rgb(${Math.round(138 * shadeMult)}, ${Math.round(98 * shadeMult)}, ${Math.round(58 * shadeMult)})`;
  const tibiaColor =
    translucency > 0.3
      ? `rgba(182, 142, 95, ${1 - translucency * 0.48})`
      : `rgb(${Math.round(118 * shadeMult)}, ${Math.round(81 * shadeMult)}, ${Math.round(47 * shadeMult)})`;
  const highlightColor =
    translucency > 0.3
      ? "rgba(248, 224, 186, 0.45)"
      : `rgba(218, 178, 128, ${0.34 * shadeMult})`;

  // 1) Coxa y trocánter
  ctx.fillStyle = `rgb(${Math.round(112 * shadeMult)}, ${Math.round(78 * shadeMult)}, ${Math.round(46 * shadeMult)})`;
  ctx.beginPath();
  ctx.ellipse(rootX, rootY, 4.4, 3.1, Math.atan2(ik.kneeY - rootY, ik.kneeX - rootX), 0, Math.PI * 2);
  ctx.fill();

  // 2) Fémur (segmento proximal robusto)
  ctx.lineCap = "round";
  ctx.strokeStyle = "#2b190d";
  ctx.lineWidth = 5.0;
  ctx.beginPath();
  ctx.moveTo(rootX, rootY);
  ctx.quadraticCurveTo(
    lerp(rootX, ik.kneeX, 0.5) + spec.side * 1.6,
    lerp(rootY, ik.kneeY, 0.5) - 2.0,
    ik.kneeX,
    ik.kneeY,
  );
  ctx.stroke();

  ctx.strokeStyle = femurColor;
  ctx.lineWidth = 3.6;
  ctx.stroke();

  // Brillo dorsal del fémur
  ctx.strokeStyle = highlightColor;
  ctx.lineWidth = 1.1;
  ctx.beginPath();
  ctx.moveTo(rootX, rootY - 0.7);
  ctx.quadraticCurveTo(
    lerp(rootX, ik.kneeX, 0.5) + spec.side * 1.4,
    lerp(rootY, ik.kneeY, 0.5) - 2.7,
    ik.kneeX,
    ik.kneeY - 0.7,
  );
  ctx.stroke();

  // 3) Patela (articulación de la rodilla ligeramente oscurecida)
  ctx.fillStyle = `rgb(${Math.round(86 * shadeMult)}, ${Math.round(56 * shadeMult)}, ${Math.round(32 * shadeMult)})`;
  ctx.beginPath();
  ctx.arc(ik.kneeX, ik.kneeY, 2.3, 0, Math.PI * 2);
  ctx.fill();

  // 4) Tibia + Metatarso + Tarso (curva Bézier continua con afinamiento distal)
  // Segmento tibia -> metatarso
  ctx.strokeStyle = "#24140a";
  ctx.lineWidth = 3.6;
  ctx.beginPath();
  ctx.moveTo(ik.kneeX, ik.kneeY);
  ctx.lineTo(ik.tibiaMidX, ik.tibiaMidY);
  ctx.stroke();

  ctx.strokeStyle = tibiaColor;
  ctx.lineWidth = 2.5;
  ctx.stroke();

  // Metatarso -> tarso (muy fino)
  ctx.strokeStyle = "#1f1108";
  ctx.lineWidth = 2.4;
  ctx.beginPath();
  ctx.moveTo(ik.tibiaMidX, ik.tibiaMidY);
  ctx.lineTo(visFootX, visFootY);
  ctx.stroke();

  ctx.strokeStyle = tibiaColor;
  ctx.lineWidth = 1.6;
  ctx.stroke();

  // Punta tarsal oscura (uñuelas)
  const tipAngle = Math.atan2(visFootY - ik.tibiaMidY, visFootX - ik.tibiaMidX);
  ctx.strokeStyle = "#1a0e07";
  ctx.lineWidth = 1.1;
  ctx.beginPath();
  ctx.moveTo(visFootX, visFootY);
  ctx.lineTo(visFootX + Math.cos(tipAngle + 0.25) * 3.2, visFootY + Math.sin(tipAngle + 0.25) * 3.2);
  ctx.moveTo(visFootX, visFootY);
  ctx.lineTo(visFootX + Math.cos(tipAngle - 0.25) * 3.2, visFootY + Math.sin(tipAngle - 0.25) * 3.2);
  ctx.stroke();

  // 5) Sedas táctiles finas (tricobotrias / espinas sensoriales)
  if (detailLevel > 0.4) {
    const fAng = Math.atan2(ik.kneeY - rootY, ik.kneeX - rootX);
    const tAng = Math.atan2(visFootY - ik.kneeY, visFootX - ik.kneeX);
    ctx.strokeStyle =
      translucency > 0.3 ? "rgba(235, 205, 165, 0.45)" : `rgba(60, 38, 22, ${0.72 * shadeMult})`;
    ctx.lineWidth = 0.7;

    // Sedas sobre el fémur
    for (let s = 0.28; s <= 0.78; s += 0.25) {
      const sx = lerp(rootX, ik.kneeX, s);
      const sy = lerp(rootY, ik.kneeY, s);
      const bAng = fAng + spec.side * 0.85;
      ctx.beginPath();
      ctx.moveTo(sx, sy);
      ctx.lineTo(sx + Math.cos(bAng) * 4.5, sy + Math.sin(bAng) * 4.5);
      ctx.stroke();
    }
    // Sedas sobre tibia y metatarso
    for (let s = 0.22; s <= 0.85; s += 0.21) {
      const sx = lerp(ik.kneeX, visFootX, s);
      const sy = lerp(ik.kneeY, visFootY, s);
      const sideSign = ((Math.round(s * 10) % 2 === 0 ? 1 : -1) * spec.side);
      const bAng = tAng + sideSign * 0.72;
      ctx.beginPath();
      ctx.moveTo(sx, sy);
      ctx.lineTo(sx + Math.cos(bAng) * 4.0, sy + Math.sin(bAng) * 4.0);
      ctx.stroke();
    }
  }
}

/**
 * Dibuja los 6 ojos de Loxosceles laeta en 3 díadas características:
 * - 1 par mediano frontal más prominente (AME)
 * - 2 pares laterales más pequeños desplazados posteriormente en arco recurvado
 */
function drawSixEyesThreeDyads(ctx, translucency = 0) {
  // Coordenadas locales en la región cefálica anterior (prosoma apunta a +X)
  const dyads = [
    // Par mediano frontal (más grande y prominente)
    { x: 15.2, y: -1.45, r: 1.35 },
    { x: 15.2, y: 1.45, r: 1.35 },
    // Par lateral izquierdo (2 ojos contiguos en díada, ligeramente menores)
    { x: 13.0, y: -4.9, r: 1.05 },
    { x: 11.4, y: -5.85, r: 0.98 },
    // Par lateral derecho (2 ojos contiguos en díada, ligeramente menores)
    { x: 13.0, y: 4.9, r: 1.05 },
    { x: 11.4, y: 5.85, r: 0.98 },
  ];

  // Sombra periocular oscura para contraste anatómico
  for (const eye of dyads) {
    ctx.fillStyle = translucency > 0.3 ? "rgba(48, 28, 16, 0.55)" : "rgba(22, 11, 5, 0.88)";
    ctx.beginPath();
    ctx.arc(eye.x, eye.y, eye.r + 0.55, 0, Math.PI * 2);
    ctx.fill();

    // Globo ocular nacarado / ámbar reflectivo (típico tapetum/córnea pálida de Loxosceles)
    const eg = ctx.createRadialGradient(
      eye.x - eye.r * 0.25,
      eye.y - eye.r * 0.25,
      0.1,
      eye.x,
      eye.y,
      eye.r,
    );
    eg.addColorStop(0, "#fff8e8");
    eg.addColorStop(0.55, "#e2c38f");
    eg.addColorStop(1, "#7c5832");
    ctx.fillStyle = eg;
    ctx.beginPath();
    ctx.arc(eye.x, eye.y, eye.r, 0, Math.PI * 2);
    ctx.fill();

    // Destello especular diminuto
    ctx.fillStyle = "rgba(255, 255, 255, 0.92)";
    ctx.beginPath();
    ctx.arc(eye.x + eye.r * 0.22, eye.y - eye.r * 0.28, eye.r * 0.3, 0, Math.PI * 2);
    ctx.fill();
  }
}

/**
 * Dibuja el espécimen completo de Loxosceles laeta con rigor anatómico:
 *   posX, posY: posición en el mundo (coordenadas canvas del sustrato)
 *   posZ: altura sobre el sustrato (para saltos)
 *   angle: orientación del prosoma (radianes, 0 = mirando hacia +X)
 *   dist: distancia recorrida acumulada (controla la marcha tetrápoda)
 *   t: tiempo global en segundos (para respiración, palpado, movimiento de quelíceros)
 */
function drawLoxosceles(ctx, state) {
  const {
    x,
    y,
    z = 0,
    angle = 0,
    dist = 0,
    t = 0,
    scale = 1,
    translucency = 0, // 0 = hembra adulta opaca, 0.65 = juvenil recién eclosionado
    femaleFullness = 1.0, // 1.0 = hembra adulta robusta, 0.72 = juvenil delgado
    fangOpen = 0, // 0..1 apertura de quelíceros y uñas inoculadoras
    palpActivity = 0.25, // movimiento exploratorio de pedipalpos
    shadeMult = 1.0, // ajuste de luz ambiental / nocturna
    rimLight = 0.35, // iluminación de contorno oscuro (dark-field)
    legTuck = 0, // 0..1 encogimiento de patas en el aire durante salto
    detailLevel = 1,
  } = state;

  ctx.save();
  // Trasladamos al centro del cuerpo elevado por `z`
  ctx.translate(x, y - z);
  ctx.scale(scale, scale);

  // Sombra principal del cuerpo proyectada sobre el sustrato
  ctx.save();
  ctx.translate(6 + z * 0.45, 9 + z * 0.65);
  ctx.rotate(angle);
  const bodyShadowAlpha = clamp(0.45 - z * 0.006, 0.12, 0.48);
  const shGrad = ctx.createRadialGradient(-10, 0, 6, -10, 0, 56);
  shGrad.addColorStop(0, `rgba(5, 3, 2, ${bodyShadowAlpha})`);
  shGrad.addColorStop(1, "rgba(5, 3, 2, 0)");
  ctx.fillStyle = shGrad;
  ctx.beginPath();
  ctx.ellipse(-8, 0, 52, 32, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  ctx.rotate(angle);

  // --------------------------------------------------------------------------
  // A. PATAS (4 pares en marcha alternante tetrápoda)
  // --------------------------------------------------------------------------
  const strideLen = 44;
  const reachScale = 1 - legTuck * 0.22;
  for (let i = 0; i < LEG_SPECS.length; i++) {
    const spec = LEG_SPECS[i];
    const phase = (dist / strideLen + spec.phase) % 1;
    let stepOffset = 0;
    let lift = 0;
    if (phase < 0.56) {
      // Fase de apoyo (stance): el tarso se desliza hacia atrás respecto al cuerpo
      const u = phase / 0.56;
      stepOffset = lerp(0.5, -0.5, u) * strideLen * 0.42;
      lift = 0;
    } else {
      // Fase de balanceo (swing): la pata avanza elevada en arco
      const u = (phase - 0.56) / 0.44;
      stepOffset = lerp(-0.5, 0.5, smoothstep(0, 1, u)) * strideLen * 0.42;
      lift = Math.sin(u * Math.PI) * 11;
    }
    // Micro-ajuste orgánico cuando está quieta
    const idleWiggle = Math.sin(t * 2.1 + i * 1.3) * 0.9;
    const footX = spec.restX * reachScale + stepOffset + idleWiggle;
    const footY = spec.restY * reachScale + spec.side * (legTuck * 8);
    drawSpiderLeg(
      ctx,
      spec,
      spec.coxaX,
      spec.coxaY,
      footX,
      footY,
      lift + legTuck * 9,
      z / scale,
      { translucency, shadeMult, detailLevel, legReachScale: reachScale },
    );
  }

  // --------------------------------------------------------------------------
  // B. PEDIPALPOS LARGOS Y DELGADOS (sin bulbo masculino -> morfología hembra)
  // --------------------------------------------------------------------------
  for (const side of [-1, 1]) {
    const sway = Math.sin(t * 5.2 + side * 1.1) * (1.8 + palpActivity * 3.2);
    const p0x = 16.5;
    const p0y = side * 4.5;
    const p1x = 27.5;
    const p1y = side * (9.2 + sway * 0.5);
    const p2x = 37.5;
    const p2y = side * (6.2 + sway);

    ctx.lineCap = "round";
    ctx.strokeStyle = "#26150a";
    ctx.lineWidth = 3.1;
    ctx.beginPath();
    ctx.moveTo(p0x, p0y);
    ctx.quadraticCurveTo(p1x, p1y, p2x, p2y);
    ctx.stroke();

    ctx.strokeStyle =
      translucency > 0.3
        ? "rgba(205, 165, 114, 0.72)"
        : `rgb(${Math.round(145 * shadeMult)}, ${Math.round(104 * shadeMult)}, ${Math.round(62 * shadeMult)})`;
    ctx.lineWidth = 2.0;
    ctx.stroke();

    // Tarso fino del pedipalpo (diagnóstico femenino)
    ctx.fillStyle = "#3a2213";
    ctx.beginPath();
    ctx.arc(p2x, p2y, 1.1, 0, Math.PI * 2);
    ctx.fill();
  }

  // --------------------------------------------------------------------------
  // C. QUELÍCEROS Y UÑAS INOCULADORAS DE VENENO
  // --------------------------------------------------------------------------
  for (const side of [-1, 1]) {
    const openAngle = side * (0.08 + fangOpen * 0.45);
    ctx.save();
    ctx.translate(17.5, side * 2.5);
    ctx.rotate(openAngle);

    // Artejo basal (paturón)
    ctx.fillStyle = `rgb(${Math.round(92 * shadeMult)}, ${Math.round(54 * shadeMult)}, ${Math.round(30 * shadeMult)})`;
    ctx.strokeStyle = "#211007";
    ctx.lineWidth = 0.9;
    ctx.beginPath();
    ctx.ellipse(2.8, 0, 3.8, 1.85, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    // Uña inoculadora curva (colmillo quitinoso oscuro)
    const fangSweep = side * (-0.55 - fangOpen * 0.7);
    ctx.strokeStyle = "#160a05";
    ctx.lineWidth = 1.45;
    ctx.beginPath();
    ctx.moveTo(5.8, side * 0.4);
    ctx.quadraticCurveTo(
      9.2,
      side * (1.2 + fangOpen * 1.8),
      8.0 + Math.cos(fangSweep) * 2.4,
      side * (-1.3) + Math.sin(fangSweep) * 1.5,
    );
    ctx.stroke();
    ctx.restore();
  }

  // --------------------------------------------------------------------------
  // D. OPISTOSOMA (ABDOMEN) OVALADO/OBLONGO CON PILOSIDAD ATERCIOPELADA
  // --------------------------------------------------------------------------
  const abdBreath = 1 + Math.sin(t * 2.4) * 0.012;
  const abdLen = 25.5 * femaleFullness * abdBreath;
  const abdWid = 16.5 * femaleFullness * abdBreath;
  const abdCenterX = -32.5 - (femaleFullness - 1) * 5;

  // Pedicelo (unión estrecha entre prosoma y opistosoma)
  ctx.fillStyle = `rgb(${Math.round(95 * shadeMult)}, ${Math.round(68 * shadeMult)}, ${Math.round(44 * shadeMult)})`;
  ctx.beginPath();
  ctx.ellipse(-12.5, 0, 5.5, 3.3, 0, 0, Math.PI * 2);
  ctx.fill();

  // Silueta ovalada-oblonga del opistosoma
  ctx.save();
  ctx.translate(abdCenterX, 0);

  const abdGrad = ctx.createRadialGradient(-3, -4, 3, 0, 0, abdLen * 1.15);
  if (translucency > 0.3) {
    abdGrad.addColorStop(0, `rgba(214, 178, 130, ${0.82 - translucency * 0.32})`);
    abdGrad.addColorStop(0.6, `rgba(164, 128, 88, ${0.86 - translucency * 0.35})`);
    abdGrad.addColorStop(1, `rgba(110, 82, 54, ${0.88 - translucency * 0.3})`);
  } else {
    abdGrad.addColorStop(
      0,
      `rgb(${Math.round(138 * shadeMult)}, ${Math.round(112 * shadeMult)}, ${Math.round(86 * shadeMult)})`,
    );
    abdGrad.addColorStop(
      0.55,
      `rgb(${Math.round(96 * shadeMult)}, ${Math.round(77 * shadeMult)}, ${Math.round(59 * shadeMult)})`,
    );
    abdGrad.addColorStop(
      1,
      `rgb(${Math.round(52 * shadeMult)}, ${Math.round(41 * shadeMult)}, ${Math.round(31 * shadeMult)})`,
    );
  }

  ctx.fillStyle = abdGrad;
  ctx.strokeStyle = `rgba(24, 17, 12, ${0.85 - translucency * 0.4})`;
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.ellipse(0, 0, abdLen, abdWid, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Sutil marca cardíaca dorsal y sombreado aterciopelado
  ctx.fillStyle = `rgba(48, 36, 26, ${0.28 * (1 - translucency)})`;
  ctx.beginPath();
  ctx.ellipse(4, 0, abdLen * 0.45, abdWid * 0.25, 0, 0, Math.PI * 2);
  ctx.fill();

  // Pilosidad aterciopelada direccional (pelos orientados hacia atrás)
  if (detailLevel > 0.35) {
    ctx.lineCap = "round";
    for (let i = 0; i < ABDOMEN_HAIRS.length; i++) {
      const h = ABDOMEN_HAIRS[i];
      const hx = h.nx * abdLen * 0.9;
      const hy = h.ny * abdWid * 0.9;
      // Flujo piloso: hacia posterior (-X) abriéndose suavemente desde la línea media
      const flowAngle = Math.PI + h.ny * 0.38 + h.jitter;
      ctx.strokeStyle =
        h.light > 0.55
          ? `rgba(${Math.round(198 * shadeMult)}, ${Math.round(170 * shadeMult)}, ${Math.round(136 * shadeMult)}, ${0.42 * (1 - translucency * 0.5)})`
          : `rgba(34, 24, 17, ${0.52 * (1 - translucency * 0.5)})`;
      ctx.lineWidth = 0.65;
      ctx.beginPath();
      ctx.moveTo(hx, hy);
      ctx.lineTo(hx + Math.cos(flowAngle) * h.len, hy + Math.sin(flowAngle) * h.len);
      ctx.stroke();
    }
  }

  // Luz de contorno nocturna (rim light) para separación en escenas oscuras
  if (rimLight > 0.02) {
    ctx.strokeStyle = `rgba(195, 208, 232, ${rimLight * 0.42})`;
    ctx.lineWidth = 1.3;
    ctx.beginPath();
    ctx.ellipse(0, 0, abdLen - 0.6, abdWid - 0.6, 0, -Math.PI * 0.88, -Math.PI * 0.12);
    ctx.stroke();
  }
  ctx.restore();

  // --------------------------------------------------------------------------
  // E. PROSOMA (CEFALOTÓRAX) PIRIFORME + MANCHA DEL VIOLÍN + 6 OJOS
  // --------------------------------------------------------------------------
  ctx.save();
  // Contorno piriforme real: ancho atrás (región torácica), estrecho adelante (región cefálica)
  ctx.beginPath();
  ctx.moveTo(18.5, 0); // Clípeo anterior
  ctx.bezierCurveTo(18.2, -5.8, 12.0, -7.8, 6.2, -9.4);
  ctx.bezierCurveTo(-1.0, -13.6, -10.8, -12.6, -13.5, -5.8);
  ctx.bezierCurveTo(-15.0, -2.2, -15.0, 2.2, -13.5, 5.8);
  ctx.bezierCurveTo(-10.8, 12.6, -1.0, 13.6, 6.2, 9.4);
  ctx.bezierCurveTo(12.0, 7.8, 18.2, 5.8, 18.5, 0);
  ctx.closePath();

  const proGrad = ctx.createRadialGradient(2, -3, 2, -2, 0, 20);
  if (translucency > 0.3) {
    proGrad.addColorStop(0, `rgba(225, 186, 134, ${0.9 - translucency * 0.3})`);
    proGrad.addColorStop(1, `rgba(170, 128, 82, ${0.88 - translucency * 0.32})`);
  } else {
    proGrad.addColorStop(
      0,
      `rgb(${Math.round(176 * shadeMult)}, ${Math.round(132 * shadeMult)}, ${Math.round(82 * shadeMult)})`,
    );
    proGrad.addColorStop(
      0.65,
      `rgb(${Math.round(142 * shadeMult)}, ${Math.round(101 * shadeMult)}, ${Math.round(58 * shadeMult)})`,
    );
    proGrad.addColorStop(
      1,
      `rgb(${Math.round(88 * shadeMult)}, ${Math.round(58 * shadeMult)}, ${Math.round(32 * shadeMult)})`,
    );
  }
  ctx.fillStyle = proGrad;
  ctx.fill();

  ctx.strokeStyle = `rgba(38, 22, 11, ${0.88 - translucency * 0.45})`;
  ctx.lineWidth = 1.1;
  ctx.stroke();

  // Surcos torácicos radiales sutiles hacia las coxas
  if (detailLevel > 0.4) {
    ctx.strokeStyle = `rgba(74, 44, 22, ${0.28 * (1 - translucency)})`;
    ctx.lineWidth = 0.8;
    for (const side of [-1, 1]) {
      for (const ang of [0.42, 0.88, 1.38]) {
        ctx.beginPath();
        ctx.moveTo(-2, side * 1.4);
        ctx.lineTo(-2 + Math.cos(ang) * 9, side * (1.8 + Math.sin(ang) * 9.5));
        ctx.stroke();
      }
    }
  }

  // MANCHA OSCURA EN FORMA DE VIOLÍN (DIAGNÓSTICA DE LOXOSCELES)
  // Caja del violín sobre la región cefálica (detrás de los ojos),
  // cuello estrecho apuntando hacia atrás (hacia el pedicelo/opistosoma).
  const violinAlpha = translucency > 0.3 ? 0.34 : 0.92;
  ctx.save();
  ctx.beginPath();
  // Inicio delante (base de la caja del violín detrás del campo ocular)
  ctx.moveTo(10.8, 0);
  // Lóbulo anterior izquierdo de la caja
  ctx.bezierCurveTo(10.6, -5.4, 6.2, -6.5, 4.2, -4.6);
  // Cintura del violín (c-bout)
  ctx.bezierCurveTo(2.9, -3.5, 2.2, -5.2, 0.2, -5.6);
  // Lóbulo posterior izquierdo de la caja -> transición al cuello posterior
  ctx.bezierCurveTo(-2.2, -6.0, -3.6, -2.5, -5.2, -1.7);
  // Cuello estrecho apuntando hacia el abdomen (-X)
  ctx.lineTo(-12.6, -1.05);
  ctx.quadraticCurveTo(-13.6, 0, -12.6, 1.05);
  // Lado derecho simétrico del cuello -> caja posterior -> cintura -> caja anterior
  ctx.lineTo(-5.2, 1.7);
  ctx.bezierCurveTo(-3.6, 2.5, -2.2, 6.0, 0.2, 5.6);
  ctx.bezierCurveTo(2.2, 5.2, 2.9, 3.5, 4.2, 4.6);
  ctx.bezierCurveTo(6.2, 6.5, 10.6, 5.4, 10.8, 0);
  ctx.closePath();

  const vGrad = ctx.createLinearGradient(11, 0, -13, 0);
  vGrad.addColorStop(
    0,
    `rgba(${Math.round(62 * shadeMult)}, ${Math.round(33 * shadeMult)}, ${Math.round(16 * shadeMult)}, ${violinAlpha})`,
  );
  vGrad.addColorStop(
    0.55,
    `rgba(${Math.round(46 * shadeMult)}, ${Math.round(24 * shadeMult)}, ${Math.round(11 * shadeMult)}, ${violinAlpha})`,
  );
  vGrad.addColorStop(
    1,
    `rgba(${Math.round(54 * shadeMult)}, ${Math.round(28 * shadeMult)}, ${Math.round(13 * shadeMult)}, ${violinAlpha * 0.9})`,
  );
  ctx.fillStyle = vGrad;
  ctx.fill();

  // Sutil halo pigmentario para bordes orgánicos de cutícula
  ctx.strokeStyle = `rgba(68, 36, 18, ${violinAlpha * 0.45})`;
  ctx.lineWidth = 1.1;
  ctx.stroke();

  // Fóvea dorsal longitudinal en el cuello del violín
  ctx.strokeStyle = `rgba(22, 10, 4, ${violinAlpha * 0.7})`;
  ctx.lineWidth = 0.85;
  ctx.beginPath();
  ctx.moveTo(-1.8, 0);
  ctx.lineTo(-11.2, 0);
  ctx.stroke();
  ctx.restore();

  // Brillo especular sutil de la cutícula del prosoma (encima de la mancha)
  const specGrad = ctx.createLinearGradient(10, -8, -8, 6);
  specGrad.addColorStop(0, "rgba(255, 240, 214, 0.22)");
  specGrad.addColorStop(0.5, "rgba(255, 240, 214, 0.04)");
  specGrad.addColorStop(1, "rgba(0, 0, 0, 0)");
  ctx.fillStyle = specGrad;
  ctx.beginPath();
  ctx.ellipse(2, -2.5, 11, 5.5, -0.15, 0, Math.PI * 2);
  ctx.fill();

  // 6 OJOS EN 3 DÍADAS
  drawSixEyesThreeDyads(ctx, translucency);

  // Rim light en prosoma
  if (rimLight > 0.02) {
    ctx.strokeStyle = `rgba(205, 218, 242, ${rimLight * 0.48})`;
    ctx.lineWidth = 1.1;
    ctx.beginPath();
    ctx.moveTo(16.5, -4);
    ctx.bezierCurveTo(8, -9.5, -2, -13, -12, -6);
    ctx.stroke();
  }

  ctx.restore();
  ctx.restore();
}

// ============================================================================
// 5. ELEMENTOS BIOLÓGICOS Y AMBIENTALES DE LAS 4 FASES
// ============================================================================

/**
 * Dibuja una ooteca (saco de huevos) irregular, denso y algodonoso de Loxosceles.
 */
function drawEggSac(ctx, cx, cy, rx, ry, seed, tearAmount = 0) {
  const rand = mulberry32(seed);
  ctx.save();
  ctx.translate(cx, cy);

  // Hilos de anclaje exteriores
  ctx.strokeStyle = "rgba(232, 224, 210, 0.34)";
  ctx.lineWidth = 0.85;
  for (let i = 0; i < 26; i++) {
    const a = rand() * Math.PI * 2;
    const len = 1.25 + rand() * 0.95;
    ctx.beginPath();
    ctx.moveTo(Math.cos(a) * rx * 0.65, Math.sin(a) * ry * 0.65);
    ctx.lineTo(Math.cos(a + (rand() - 0.5) * 0.25) * rx * len, Math.sin(a + (rand() - 0.5) * 0.25) * ry * len);
    ctx.stroke();
  }

  // Sombra suave bajo el saco (escalado elíptico para borde 100% difuso)
  ctx.save();
  ctx.translate(8, 12);
  ctx.scale(rx * 1.45, ry * 1.35);
  const sh = ctx.createRadialGradient(0, 0, 0.15, 0, 0, 1);
  sh.addColorStop(0, "rgba(8, 6, 4, 0.60)");
  sh.addColorStop(0.55, "rgba(8, 6, 4, 0.25)");
  sh.addColorStop(1, "rgba(8, 6, 4, 0)");
  ctx.fillStyle = sh;
  ctx.beginPath();
  ctx.arc(0, 0, 1, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  // Masa algodonosa de múltiples capas translúcidas
  for (let i = 0; i < 18; i++) {
    const ox = (rand() - 0.5) * rx * 0.55;
    const oy = (rand() - 0.5) * ry * 0.55;
    const r = rx * (0.45 + rand() * 0.45);
    const g = ctx.createRadialGradient(ox - r * 0.2, oy - r * 0.2, 2, ox, oy, r);
    g.addColorStop(0, "rgba(244, 238, 224, 0.24)");
    g.addColorStop(0.6, "rgba(218, 208, 190, 0.16)");
    g.addColorStop(1, "rgba(180, 168, 148, 0)");
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(ox, oy, r, 0, Math.PI * 2);
    ctx.fill();
  }

  // Enmarañado denso de filamentos algodonosos
  for (let i = 0; i < 110; i++) {
    const a1 = rand() * Math.PI * 2;
    const a2 = a1 + (rand() - 0.5) * 2.4;
    const r1 = (0.2 + rand() * 0.78) * rx;
    const r2 = (0.2 + rand() * 0.78) * ry;
    ctx.strokeStyle = `rgba(245, 240, 228, ${0.12 + rand() * 0.26})`;
    ctx.lineWidth = 0.6 + rand() * 1.1;
    ctx.beginPath();
    ctx.moveTo(Math.cos(a1) * r1, Math.sin(a1) * r2);
    ctx.quadraticCurveTo(
      (rand() - 0.5) * rx * 0.8,
      (rand() - 0.5) * ry * 0.8,
      Math.cos(a2) * r1,
      Math.sin(a2) * r2,
    );
    ctx.stroke();
  }

  // Abertura / fisura de eclosión cuando emergen juveniles
  if (tearAmount > 0.02) {
    ctx.fillStyle = `rgba(22, 16, 12, ${0.72 * tearAmount})`;
    ctx.beginPath();
    ctx.ellipse(rx * 0.36, ry * 0.14, 18 * tearAmount, 10 * tearAmount, 0.35, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

/**
 * Dibuja una exuvia (exoesqueleto abandonado tras la muda) adherida al sustrato:
 * cutícula ámbar vacía y translúcida, caparazón dorsal abierto/hendido y patas
 * ligeramente retraídas.
 */
function drawExuvia(ctx, x, y, angle, scale = 0.72) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  ctx.scale(scale, scale);

  // Sombra tenue
  ctx.fillStyle = "rgba(8, 6, 4, 0.35)";
  ctx.beginPath();
  ctx.ellipse(4, 7, 42, 24, 0, 0, Math.PI * 2);
  ctx.fill();

  // Patas huecas translúcidas ligeramente crispadas
  for (let i = 0; i < LEG_SPECS.length; i++) {
    const s = LEG_SPECS[i];
    const curl = 0.72 + (i % 2) * 0.08;
    const fx = s.restX * curl + (i < 4 ? -6 : 6);
    const fy = s.restY * curl;
    const ik = solveLegIK(s.coxaX, s.coxaY, fx, fy, s.l1 * 0.9, s.l2 * 0.9, s.side, 4);

    ctx.strokeStyle = "rgba(218, 184, 130, 0.45)";
    ctx.lineWidth = 2.6;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(s.coxaX, s.coxaY);
    ctx.lineTo(ik.kneeX, ik.kneeY);
    ctx.lineTo(fx, fy);
    ctx.stroke();

    ctx.strokeStyle = "rgba(255, 236, 198, 0.35)";
    ctx.lineWidth = 0.9;
    ctx.stroke();
  }

  // Piel abdominal arrugada y colapsada
  ctx.fillStyle = "rgba(190, 152, 102, 0.36)";
  ctx.strokeStyle = "rgba(232, 198, 146, 0.55)";
  ctx.lineWidth = 1.1;
  ctx.beginPath();
  ctx.moveTo(-14, 0);
  ctx.bezierCurveTo(-22, -11, -36, -10, -45, -2);
  ctx.bezierCurveTo(-48, 3, -34, 11, -14, 0);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Pliegues internos del tegumento mudado
  ctx.strokeStyle = "rgba(130, 96, 56, 0.45)";
  ctx.lineWidth = 0.8;
  for (let k = -22; k >= -40; k -= 6) {
    ctx.beginPath();
    ctx.moveTo(k, -5);
    ctx.quadraticCurveTo(k - 3, 0, k + 1, 5);
    ctx.stroke();
  }

  // Caparazón del prosoma vacío y hendido dorsalmente (línea de ecdisis)
  ctx.fillStyle = "rgba(212, 174, 118, 0.42)";
  ctx.strokeStyle = "rgba(246, 218, 168, 0.65)";
  ctx.beginPath();
  ctx.ellipse(2, -4, 14, 7, -0.18, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  // Tapa dorsal desplazada tras la ecdisis
  ctx.fillStyle = "rgba(225, 190, 134, 0.32)";
  ctx.beginPath();
  ctx.ellipse(4, 5, 13, 6.2, 0.25, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();

  ctx.restore();
}

/**
 * Dibuja una telaraña irregular, densa y algodonosa en forma de "hamaca" corta
 * en una esquina (en contraste explícito con telas orbiculares geométricas).
 */
function drawHammockWeb(ctx, cx, cy, width, height, seed, pulseTime = -1, pulseOrigin = null) {
  const rand = mulberry32(seed);
  ctx.save();

  // Resplandor algodonoso difuso en el centro de la hamaca (sin recorte de borde)
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(-0.12);
  ctx.scale(width * 0.54, height * 0.50);
  const sheetGrad = ctx.createRadialGradient(0, 0, 0.05, 0, 0, 1);
  sheetGrad.addColorStop(0, "rgba(235, 232, 226, 0.17)");
  sheetGrad.addColorStop(0.5, "rgba(215, 212, 204, 0.08)");
  sheetGrad.addColorStop(1, "rgba(200, 196, 188, 0)");
  ctx.fillStyle = sheetGrad;
  ctx.beginPath();
  ctx.arc(0, 0, 1, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  // Filamentos irregulares entrecruzados (hamaca densa horizontal + hilos de soporte)
  for (let i = 0; i < 240; i++) {
    const a1 = rand() * Math.PI * 2;
    const r1 = (0.1 + rand() * 0.92);
    const x1 = cx + Math.cos(a1) * width * 0.52 * r1;
    const y1 = cy + Math.sin(a1) * height * 0.46 * r1;
    const span = 45 + rand() * 165;
    const dir = (rand() - 0.5) * 1.15 + (i % 5 === 0 ? Math.PI * 0.5 : 0);
    const x2 = x1 + Math.cos(dir) * span;
    const y2 = y1 + Math.sin(dir) * span * 0.62;
    const sag = 8 + rand() * 22;

    const alpha = 0.07 + rand() * 0.24;
    ctx.strokeStyle = `rgba(238, 234, 226, ${alpha})`;
    ctx.lineWidth = 0.5 + rand() * 1.1;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.quadraticCurveTo((x1 + x2) * 0.5, (y1 + y2) * 0.5 + sag, x2, y2);
    ctx.stroke();
  }

  // Copos algodonosos característicos de tela de Loxosceles
  for (let i = 0; i < 36; i++) {
    const fx = cx + (rand() - 0.5) * width * 0.68;
    const fy = cy + (rand() - 0.5) * height * 0.52;
    const fr = 10 + rand() * 26;
    const fg = ctx.createRadialGradient(fx, fy, 1, fx, fy, fr);
    fg.addColorStop(0, "rgba(244, 240, 232, 0.14)");
    fg.addColorStop(1, "rgba(244, 240, 232, 0)");
    ctx.fillStyle = fg;
    ctx.beginPath();
    ctx.arc(fx, fy, fr, 0, Math.PI * 2);
    ctx.fill();
  }

  // Ondas de vibración propagándose por la seda cuando una presa cae en la hamaca
  if (pulseTime >= 0 && pulseOrigin) {
    for (let w = 0; w < 3; w++) {
      const wt = (pulseTime * 1.6 - w * 0.28) % 1;
      if (wt > 0 && wt < 1) {
        const rad = wt * 280;
        ctx.strokeStyle = `rgba(235, 224, 198, ${(1 - wt) * 0.42})`;
        ctx.lineWidth = 1.6;
        ctx.setLineDash([7, 9]);
        ctx.beginPath();
        ctx.ellipse(pulseOrigin.x, pulseOrigin.y, rad, rad * 0.68, -0.1, 0, Math.PI * 2);
        ctx.stroke();
        ctx.setLineDash([]);
      }
    }
  }

  ctx.restore();
}

/**
 * Dibuja la presa típica: Pececillo de plata (Lepisma saccharina) procedural
 * con segmentos metálicos plateados, antenas largas y 3 filamentos caudales.
 */
function drawSilverfish(ctx, x, y, angle, t, struggleAmp = 1, envenomation = 0) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);

  // Sombra
  ctx.fillStyle = "rgba(4, 3, 2, 0.48)";
  ctx.beginPath();
  ctx.ellipse(3, 6, 38, 11, 0, 0, Math.PI * 2);
  ctx.fill();

  const wiggle = Math.sin(t * 22) * 3.5 * struggleAmp;

  // 3 filamentos caudales posteriores (cercos + filamento terminal medio)
  ctx.strokeStyle = "rgba(186, 196, 206, 0.85)";
  ctx.lineWidth = 1.1;
  for (const ang of [-0.42, 0, 0.42]) {
    ctx.beginPath();
    ctx.moveTo(-34, wiggle * 0.35);
    ctx.quadraticCurveTo(
      -52,
      wiggle * 0.7 + Math.sin(ang) * 14,
      -68,
      wiggle * 0.9 + Math.sin(ang) * 26,
    );
    ctx.stroke();
  }

  // Antenas anteriores largas
  for (const side of [-1, 1]) {
    const antWave = Math.sin(t * 15 + side) * 4 * struggleAmp;
    ctx.strokeStyle = "rgba(195, 204, 214, 0.8)";
    ctx.lineWidth = 1.15;
    ctx.beginPath();
    ctx.moveTo(27, side * 3);
    ctx.quadraticCurveTo(45, side * 12 + antWave, 62, side * 19 + antWave * 1.4);
    ctx.stroke();
  }

  // Patas cortas laterales (6 patas de insecto)
  ctx.strokeStyle = "rgba(165, 174, 184, 0.85)";
  ctx.lineWidth = 1.4;
  for (let i = 0; i < 3; i++) {
    const px = 14 - i * 11;
    for (const side of [-1, 1]) {
      const kick = Math.sin(t * 28 + i * 1.8 + side) * 3.8 * struggleAmp;
      ctx.beginPath();
      ctx.moveTo(px, side * 6);
      ctx.lineTo(px - 3 + kick, side * 15);
      ctx.lineTo(px - 7 + kick * 1.2, side * 19);
      ctx.stroke();
    }
  }

  // Cuerpo fusiforme segmentado con brillo escamoso plateado
  const segments = 10;
  for (let i = segments - 1; i >= 0; i--) {
    const u = i / (segments - 1); // 0 = tórax anterior, 1 = cola
    const sx = lerp(21, -33, u);
    const sy = wiggle * u * 0.45;
    const rx = lerp(8.5, 4.2, u);
    const ry = lerp(9.2, 2.8, u);

    const sg = ctx.createLinearGradient(sx, sy - ry, sx, sy + ry);
    // Si está siendo envenenado, el tórax se tiñe sutilmente de halo necrótico
    const venMix = envenomation * (1 - u * 0.6);
    sg.addColorStop(0, venMix > 0.2 ? "#d6c8be" : "#dce3ea");
    sg.addColorStop(0.45, venMix > 0.2 ? "#9a827a" : "#9ba6b2");
    sg.addColorStop(1, "#4c545e");

    ctx.fillStyle = sg;
    ctx.strokeStyle = "rgba(35, 40, 48, 0.72)";
    ctx.lineWidth = 0.8;
    ctx.beginPath();
    ctx.ellipse(sx, sy, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }

  // Cabeza pequeña anterior
  ctx.fillStyle = "#b4bec8";
  ctx.beginPath();
  ctx.ellipse(25, 0, 5.2, 6.2, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.restore();
}

/**
 * Partículas de polvo en suspensión deterministas para realismo atmosférico.
 */
function drawDustMotes(ctx, w, h, t, lightIntensity = 1, count = 48) {
  ctx.save();
  for (let i = 0; i < count; i++) {
    const rx = hash2D(i, 11, 909);
    const ry = hash2D(i, 23, 909);
    const speed = 4 + hash2D(i, 37, 909) * 10;
    const x = ((rx * w + t * speed + Math.sin(t * 0.7 + i) * 18) % (w + 40)) - 20;
    const y = ((ry * h + Math.cos(t * 0.45 + i * 1.7) * 22) % (h + 40)) - 20;
    const r = 1.0 + hash2D(i, 51, 909) * 2.2;
    const alpha = (0.08 + hash2D(i, 73, 909) * 0.22) * lightIntensity;
    ctx.fillStyle = `rgba(235, 220, 192, ${alpha})`;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

// ============================================================================
// 6. ETIQUETAS CIENTÍFICAS E INTERFAZ DE LÁMINA NATURALISTA
// ============================================================================

/** Dibuja un puntero anatómico con punto de anclaje, línea fina y etiqueta legible. */
function drawCallout(ctx, ax, ay, lx, ly, title, subtitle, alpha = 1, align = "left") {
  if (alpha <= 0.02) return;
  ctx.save();
  ctx.globalAlpha = clamp(alpha, 0, 1);

  // Caja semitransparente sutil para garantizar contraste sobre cualquier sustrato
  ctx.font = '600 18px "Georgia", "Times New Roman", serif';
  const w1 = ctx.measureText(title).width;
  ctx.font = '500 14px ui-sans-serif, system-ui, sans-serif';
  const w2 = subtitle ? ctx.measureText(subtitle).width : 0;
  const boxW = Math.max(w1, w2) + 22;
  const boxH = subtitle ? 48 : 30;
  const placeLeft = align === "right";
  const boxX = placeLeft ? lx - boxW : lx;
  const boxY = ly - boxH * 0.5;
  const lineEndX = placeLeft ? boxX + boxW : boxX;
  const elbowX = lerp(ax, lineEndX, 0.55);

  ctx.strokeStyle = "rgba(232, 214, 182, 0.78)";
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.moveTo(ax, ay);
  ctx.lineTo(elbowX, ly);
  ctx.lineTo(lineEndX, ly);
  ctx.stroke();

  // Punto de anclaje sobre la estructura anatómica
  ctx.fillStyle = "#f2dfb8";
  ctx.beginPath();
  ctx.arc(ax, ay, 3.8, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "#1d150e";
  ctx.lineWidth = 1.2;
  ctx.stroke();

  roundedRectPath(ctx, boxX, boxY, boxW, boxH, 6);
  ctx.fillStyle = "rgba(18, 14, 10, 0.82)";
  ctx.fill();
  ctx.strokeStyle = "rgba(205, 178, 134, 0.42)";
  ctx.lineWidth = 1;
  ctx.stroke();

  ctx.textAlign = "left";
  ctx.fillStyle = "#f6ebd4";
  ctx.font = '600 18px "Georgia", "Times New Roman", serif';
  ctx.fillText(title, boxX + 11, boxY + 20);

  if (subtitle) {
    ctx.fillStyle = "#c8b492";
    ctx.font = '500 14px ui-sans-serif, system-ui, sans-serif';
    ctx.fillText(subtitle, boxX + 11, boxY + 39);
  }
  ctx.restore();
}

/** Dibuja el marco museológico/científico, cabecera, pie explicativo y barra de escala. */
function drawScientificPlateChrome(ctx, w, h, info) {
  const { actIndex, actTitle, caption, scaleLabel, scalePx, t, totalSeconds } = info;

  // Viñeta periférica suave para concentrar la atención
  const vig = ctx.createRadialGradient(w * 0.5, h * 0.5, h * 0.35, w * 0.5, h * 0.5, w * 0.68);
  vig.addColorStop(0, "rgba(0, 0, 0, 0)");
  vig.addColorStop(1, "rgba(6, 5, 4, 0.58)");
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, w, h);

  // Scrim superior e inferior para legibilidad editorial
  const topGrad = ctx.createLinearGradient(0, 0, 0, 120);
  topGrad.addColorStop(0, "rgba(14, 11, 8, 0.86)");
  topGrad.addColorStop(1, "rgba(14, 11, 8, 0)");
  ctx.fillStyle = topGrad;
  ctx.fillRect(0, 0, w, 120);

  const botGrad = ctx.createLinearGradient(0, h - 140, 0, h);
  botGrad.addColorStop(0, "rgba(14, 11, 8, 0)");
  botGrad.addColorStop(1, "rgba(14, 11, 8, 0.90)");
  ctx.fillStyle = botGrad;
  ctx.fillRect(0, h - 140, w, 140);

  // Filete fino de lámina naturalista
  ctx.strokeStyle = "rgba(212, 186, 142, 0.28)";
  ctx.lineWidth = 1.2;
  ctx.strokeRect(28, 24, w - 56, h - 48);

  // Cabecera izquierda: taxonomía y fase
  ctx.textAlign = "left";
  ctx.fillStyle = "#f4e7ce";
  ctx.font = 'italic 700 28px "Georgia", "Times New Roman", serif';
  ctx.fillText("Loxosceles laeta", 54, 64);

  const nameW = ctx.measureText("Loxosceles laeta").width;
  ctx.fillStyle = "#bda782";
  ctx.font = '500 18px ui-sans-serif, system-ui, sans-serif';
  ctx.fillText(" (Nicolet, 1849)  ·  Sicariidae  ·  Hembra adulta", 58 + nameW, 64);

  ctx.fillStyle = "#e0c28b";
  ctx.font = '600 15px ui-monospace, "SF Mono", monospace';
  ctx.fillText(`FASE 0${actIndex} / 04  —  ${actTitle.toUpperCase()}`, 54, 92);

  // Cabecera derecha: línea de tiempo y reloj determinista
  const barW = 280;
  const barX = w - 54 - barW;
  const barY = 58;
  ctx.fillStyle = "rgba(235, 218, 188, 0.16)";
  ctx.fillRect(barX, barY, barW, 4);
  ctx.fillStyle = "#d9a85c";
  ctx.fillRect(barX, barY, barW * clamp(t / totalSeconds, 0, 1), 4);

  ctx.textAlign = "right";
  ctx.fillStyle = "#cbb896";
  ctx.font = '500 15px ui-monospace, "SF Mono", monospace';
  ctx.fillText(`t = ${t.toFixed(2)}s / ${totalSeconds.toFixed(0)}s`, w - 54, 84);

  // Pie de lámina: descripción biológica
  ctx.textAlign = "left";
  ctx.fillStyle = "#efe2ca";
  ctx.font = '400 21px "Georgia", "Times New Roman", serif';
  ctx.fillText(caption, 54, h - 52);

  // Barra de escala micrométrica/milimétrica inferior derecha
  const sx = w - 54;
  const sy = h - 54;
  ctx.strokeStyle = "#efe2ca";
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  ctx.moveTo(sx - scalePx, sy);
  ctx.lineTo(sx, sy);
  ctx.moveTo(sx - scalePx, sy - 7);
  ctx.lineTo(sx - scalePx, sy + 7);
  ctx.moveTo(sx, sy - 7);
  ctx.lineTo(sx, sy + 7);
  ctx.stroke();

  ctx.textAlign = "center";
  ctx.fillStyle = "#e6d4b3";
  ctx.font = '600 15px ui-monospace, "SF Mono", monospace';
  ctx.fillText(scaleLabel, sx - scalePx * 0.5, sy - 13);
}

// ============================================================================
// 7. RENDERIZADORES DE CADA ACTO DEL CICLO DE VIDA
// ============================================================================

/** ACTO I (0.0s – 8.5s): Eclosión de ootecas algodonosas, juveniles ~2mm y exuvia. */
function renderAct1(ctx, w, h, t) {
  const localT = t;
  const wood = getWoodTexture(w, h, 101, "warm");
  if (wood) ctx.drawImage(wood, 0, 0);
  else {
    ctx.fillStyle = "#483322";
    ctx.fillRect(0, 0, w, h);
  }

  // Grieta diagonal oscura de madera / hormigón en la esquina izquierda
  ctx.save();
  ctx.fillStyle = "#17110c";
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(740, 0);
  ctx.lineTo(520, h);
  ctx.lineTo(0, h);
  ctx.closePath();
  ctx.fill();

  const plaster = getPlasterTexture(780, h, 202);
  if (plaster) {
    ctx.globalAlpha = 0.85;
    ctx.drawImage(plaster, 0, 0);
    ctx.globalAlpha = 1;
  }
  ctx.restore();

  // Borde astillado de la junta madera-hormigón
  ctx.strokeStyle = "rgba(15, 10, 6, 0.82)";
  ctx.lineWidth = 14;
  ctx.beginPath();
  ctx.moveTo(740, 0);
  ctx.lineTo(520, h);
  ctx.stroke();

  // Luz rasante cálida de estudio naturalista sobre la superficie
  const light = ctx.createRadialGradient(980, 440, 60, 960, 520, 1080);
  light.addColorStop(0, "rgba(255, 232, 194, 0.16)");
  light.addColorStop(1, "rgba(8, 6, 4, 0.55)");
  ctx.fillStyle = light;
  ctx.fillRect(0, 0, w, h);

  // Dos sacos de seda algodonosa (ootecas) en la hendidura
  const tear = smoothstep(0.6, 2.4, localT);
  drawEggSac(ctx, 430, 390, 130, 95, 301, 0);
  drawEggSac(ctx, 560, 580, 165, 118, 302, tear);

  // Juveniles translúcidos de ~2 mm emergiendo de la ooteca principal
  const spiderlings = [
    { startT: 1.1, x1: 790, y1: 420, ang: -0.35, speedMult: 1.0 },
    { startT: 1.8, x1: 860, y1: 540, ang: -0.05, speedMult: 0.9 },
    { startT: 2.5, x1: 810, y1: 685, ang: 0.34, speedMult: 1.1 },
    { startT: 3.1, x1: 710, y1: 760, ang: 0.58, speedMult: 0.85 },
    { startT: 3.9, x1: 930, y1: 615, ang: 0.12, speedMult: 1.15 },
    { startT: 4.6, x1: 745, y1: 505, ang: -0.22, speedMult: 0.95 },
  ];

  for (let i = 0; i < spiderlings.length; i++) {
    const sp = spiderlings[i];
    if (localT < sp.startT) continue;
    const kf = [
      { t: sp.startT, x: 615, y: 590, angle: sp.ang },
      { t: sp.startT + 2.2 / sp.speedMult, x: lerp(615, sp.x1, 0.55), y: lerp(590, sp.y1, 0.55) },
      { t: sp.startT + 4.8 / sp.speedMult, x: sp.x1, y: sp.y1 },
    ];
    const tr = sampleTrajectory(kf, localT);
    const emergeAlpha = smoothstep(sp.startT, sp.startT + 0.5, localT);
    ctx.save();
    ctx.globalAlpha = emergeAlpha;
    drawLoxosceles(ctx, {
      x: tr.x,
      y: tr.y,
      angle: tr.angle,
      dist: tr.dist * 2.2,
      t: localT + i,
      scale: 0.36, // ~2 mm a escala macro
      translucency: 0.68,
      femaleFullness: 0.72,
      shadeMult: 1.12,
      rimLight: 0.2,
      detailLevel: 0.6,
    });
    ctx.restore();
  }

  // Exuvia (muda de exoesqueleto) adherida sobre la madera a la derecha
  drawExuvia(ctx, 1295, 420, -0.42, 0.98);

  // Subadulto recién mudado desplazándose lentamente junto a su exuvia
  const subKf = [
    { t: 0, x: 1350, y: 595, angle: 1.95 },
    { t: 3.2, x: 1350, y: 595, angle: 1.95 },
    { t: 6.2, x: 1445, y: 695, angle: 0.72 },
    { t: 8.5, x: 1475, y: 715, angle: 0.65 },
  ];
  const subTr = sampleTrajectory(subKf, localT);
  drawLoxosceles(ctx, {
    x: subTr.x,
    y: subTr.y,
    angle: subTr.angle,
    dist: subTr.dist * 1.4,
    t: localT,
    scale: 0.82,
    translucency: 0.32,
    femaleFullness: 0.84,
    shadeMult: 1.05,
    rimLight: 0.25,
  });

  // Posición real del juvenil índice 1 para anclar la etiqueta con precisión
  const trackedSpiderling = sampleTrajectory(
    [
      { t: 1.8, x: 615, y: 590, angle: -0.05 },
      { t: 1.8 + 2.2 / 0.9, x: lerp(615, 860, 0.55), y: lerp(590, 540, 0.55) },
      { t: 1.8 + 4.8 / 0.9, x: 860, y: 540 },
    ],
    localT,
  );

  // Etiquetas anatómicas y de ciclo de vida
  drawCallout(
    ctx,
    515,
    540,
    255,
    250,
    "Ooteca algodonosa",
    "Saco irregular de seda densa (20–130 huevos)",
    smoothstep(0.6, 1.4, localT),
    "left",
  );
  drawCallout(
    ctx,
    trackedSpiderling.x,
    trackedSpiderling.y,
    890,
    280,
    "Juveniles (~2 mm)",
    "Cutícula translúcida al eclosionar",
    smoothstep(2.6, 3.5, localT),
    "left",
  );
  drawCallout(
    ctx,
    1295,
    405,
    1420,
    235,
    "Exuvia (ecdisis)",
    "Exoesqueleto vacío adherido a madera",
    smoothstep(1.2, 2.0, localT),
    "left",
  );
}

/** ACTO II (8.5s – 17.5s): Hábitat doméstico lucífugo y lupa anatómica (6 ojos + violín). */
function renderAct2(ctx, w, h, t) {
  const localT = t - 8.5; // 0..9s

  // Fondo de muro doméstico con yeso oscuro
  const plaster = getPlasterTexture(w, h, 404);
  if (plaster) ctx.drawImage(plaster, 0, 0);
  else {
    ctx.fillStyle = "#26221e";
    ctx.fillRect(0, 0, w, h);
  }

  // Ruma oscura de libros antiguos y papeles en la parte inferior derecha
  ctx.save();
  const books = [
    { x: 1090, y: 740, w: 690, h: 95, rot: -0.025, color: "#2d1f19", spine: "#493227" },
    { x: 1130, y: 655, w: 630, h: 86, rot: 0.015, color: "#1d242b", spine: "#2e3942" },
    { x: 1175, y: 580, w: 560, h: 72, rot: -0.01, color: "#352c22", spine: "#544736" },
  ];
  for (const b of books) {
    ctx.save();
    ctx.translate(b.x, b.y);
    ctx.rotate(b.rot);
    ctx.fillStyle = "rgba(5, 4, 3, 0.55)";
    ctx.fillRect(10, 14, b.w, b.h);
    ctx.fillStyle = b.color;
    ctx.fillRect(0, 0, b.w, b.h);
    ctx.fillStyle = b.spine;
    ctx.fillRect(0, 0, 62, b.h);
    // Páginas apiladas
    ctx.fillStyle = "#8a7c66";
    ctx.fillRect(62, 9, b.w - 72, b.h - 18);
    ctx.strokeStyle = "rgba(35, 28, 20, 0.45)";
    ctx.lineWidth = 1;
    for (let py = 15; py < b.h - 12; py += 5) {
      ctx.beginPath();
      ctx.moveTo(64, py);
      ctx.lineTo(b.w - 14, py);
      ctx.stroke();
    }
    ctx.restore();
  }
  ctx.restore();

  // Parte posterior de un cuadro con marco de madera (lado izquierdo-centro)
  ctx.save();
  // Sombra profunda proyectada por el marco sobre la pared (el refugio lucífugo)
  const frameShadow = ctx.createLinearGradient(560, 0, 880, 0);
  frameShadow.addColorStop(0, "rgba(4, 3, 2, 0.85)");
  frameShadow.addColorStop(1, "rgba(4, 3, 2, 0)");
  ctx.fillStyle = frameShadow;
  ctx.fillRect(520, 110, 380, 860);

  // Tablero trasero de madera/cartón del cuadro + bastidor
  const wood = getWoodTexture(700, 860, 505, "dark");
  if (wood) ctx.drawImage(wood, 40, 110);
  else {
    ctx.fillStyle = "#2b1d13";
    ctx.fillRect(40, 110, 700, 860);
  }
  // Listón vertical del marco de madera
  ctx.fillStyle = "#3c281a";
  ctx.fillRect(665, 110, 82, 860);
  ctx.strokeStyle = "#19100a";
  ctx.lineWidth = 3;
  ctx.strokeRect(665, 110, 82, 860);

  // Polvo sutil acumulado en el borde superior y la junta del marco
  for (let i = 0; i < 160; i++) {
    const px = 670 + hash2D(i, 3, 88) * 90;
    const py = 120 + hash2D(i, 7, 88) * 820;
    ctx.fillStyle = `rgba(182, 172, 155, ${0.06 + hash2D(i, 9, 88) * 0.1})`;
    ctx.beginPath();
    ctx.arc(px, py, 1 + hash2D(i, 12, 88) * 2.4, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  // Transición de iluminación diurna tenue (0..4.2s) -> oscuridad nocturna (4.2..9.0s)
  const nightMix = smoothstep(3.0, 5.4, localT);
  const dayAmount = 1 - nightMix;

  // Haz de luz diurna diagonal sobre la pared y libros (desaparece al anochecer)
  if (dayAmount > 0.02) {
    ctx.save();
    const beam = ctx.createLinearGradient(900, 0, 1750, 920);
    beam.addColorStop(0, `rgba(244, 214, 162, ${0.24 * dayAmount})`);
    beam.addColorStop(0.65, `rgba(222, 186, 134, ${0.12 * dayAmount})`);
    beam.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = beam;
    ctx.beginPath();
    ctx.moveTo(760, 0);
    ctx.lineTo(1920, 0);
    ctx.lineTo(1920, 980);
    ctx.lineTo(950, 980);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  // Trayectoria de la hembra adulta: oculta detrás del marco durante el día,
  // sale activamente en la oscuridad nocturna (localT > 4.6s)
  const spiderKf = [
    { t: 0, x: 580, y: 455, angle: 0.12 },
    { t: 4.5, x: 585, y: 455, angle: 0.14 },
    { t: 6.2, x: 755, y: 468, angle: 0.18 },
    { t: 7.8, x: 965, y: 505, angle: 0.12 },
    { t: 9.0, x: 1035, y: 515, angle: 0.05 },
  ];
  const spTr = sampleTrajectory(spiderKf, localT);

  // Velo nocturno general (oscurece el ambiente, manteniendo visibilidad naturalista)
  if (nightMix > 0.01) {
    ctx.fillStyle = `rgba(7, 10, 18, ${0.58 * nightMix})`;
    ctx.fillRect(0, 0, w, h);
  }

  // Dibujo de la hembra adulta
  drawLoxosceles(ctx, {
    x: spTr.x,
    y: spTr.y,
    angle: spTr.angle,
    dist: spTr.dist,
    t,
    scale: 1.35,
    femaleFullness: 1.04,
    palpActivity: nightMix > 0.4 ? 0.65 : 0.1,
    shadeMult: lerp(0.86, 0.72, nightMix),
    rimLight: lerp(0.18, 0.72, nightMix),
  });

  drawDustMotes(ctx, w, h, t, lerp(0.95, 0.3, nightMix), 42);

  // Etiqueta del ambiente lucífugo en la fase diurna
  drawCallout(
    ctx,
    605,
    435,
    240,
    250,
    "Refugio lucífugo (detrás del marco)",
    dayAmount > 0.3 ? "Permanece oculta ante luz diurna" : "Emerge activamente en oscuridad total",
    smoothstep(0.5, 1.4, localT) * (1 - smoothstep(4.2, 4.9, localT)),
    "left",
  );

  // LUPA ANATÓMICA CIENTÍFICA (aparece al salir en la noche: localT 4.8s -> 9.0s)
  const loupeAlpha = smoothstep(4.8, 5.8, localT);
  if (loupeAlpha > 0.02) {
    const lx = 1485;
    const ly = 455;
    const lr = 228;

    ctx.save();
    ctx.globalAlpha = loupeAlpha;

    // Línea conectora hacia el prosoma de la araña
    ctx.strokeStyle = "rgba(232, 206, 158, 0.55)";
    ctx.lineWidth = 1.6;
    ctx.setLineDash([6, 6]);
    ctx.beginPath();
    ctx.moveTo(spTr.x + 15, spTr.y - 6);
    ctx.lineTo(lx - lr * 0.78, ly);
    ctx.stroke();
    ctx.setLineDash([]);

    // Sombra de la lupa
    ctx.fillStyle = "rgba(0, 0, 0, 0.68)";
    ctx.beginPath();
    ctx.arc(lx + 10, ly + 14, lr + 8, 0, Math.PI * 2);
    ctx.fill();

    // Contenido ampliado dentro de la lente (clip circular)
    ctx.save();
    ctx.beginPath();
    ctx.arc(lx, ly, lr, 0, Math.PI * 2);
    ctx.clip();

    const lensBg = ctx.createRadialGradient(lx, ly, 20, lx, ly, lr);
    lensBg.addColorStop(0, "#2b2118");
    lensBg.addColorStop(1, "#140f0b");
    ctx.fillStyle = lensBg;
    ctx.fillRect(lx - lr, ly - lr, lr * 2, lr * 2);

    // Cuadrícula micrométrica muy tenue en la lente
    ctx.strokeStyle = "rgba(218, 192, 146, 0.08)";
    ctx.lineWidth = 1;
    for (let gx = lx - lr; gx <= lx + lr; gx += 38) {
      ctx.beginPath();
      ctx.moveTo(gx, ly - lr);
      ctx.lineTo(gx, ly + lr);
      ctx.stroke();
    }
    for (let gy = ly - lr; gy <= ly + lr; gy += 38) {
      ctx.beginPath();
      ctx.moveTo(lx - lr, gy);
      ctx.lineTo(lx + lr, gy);
      ctx.stroke();
    }

    // Araña ampliada enfocada en el prosoma, violín y 6 ojos (orientada verticalmente hacia arriba para lectura de lámina)
    drawLoxosceles(ctx, {
      x: lx,
      y: ly + 62,
      angle: -Math.PI * 0.5, // Mirando arriba dentro de la lupa
      dist: spTr.dist,
      t,
      scale: 4.9,
      femaleFullness: 1.05,
      palpActivity: 0.45,
      fangOpen: 0.15,
      shadeMult: 1.08,
      rimLight: 0.5,
    });
    ctx.restore();

    // Anillo metálico de la lupa
    ctx.strokeStyle = "#d9bc88";
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.arc(lx, ly, lr, 0, Math.PI * 2);
    ctx.stroke();
    ctx.strokeStyle = "rgba(20, 14, 8, 0.9)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(lx, ly, lr + 3.5, 0, Math.PI * 2);
    ctx.stroke();

    // Título de la lupa
    ctx.textAlign = "center";
    ctx.fillStyle = "#edd7ad";
    ctx.font = '600 16px ui-monospace, "SF Mono", monospace';
    ctx.fillText("LUPA ANATÓMICA · PROSOMA DORSAL (5×)", lx, ly - lr - 16);

    // Punteros diagnósticos sobre la lupa (coordenadas exactas relativas al zoom 4.9× mirando arriba)
    // En ángulo -PI/2: +X local es hacia arriba (-Y canvas), +Y local es hacia la derecha (+X canvas)
    // Ojos medianos frontales en local x=15.2 -> canvas y = (ly+62) - 15.2*4.9 = ly - 12.5
    drawCallout(
      ctx,
      lx + 24,
      ly - 2,
      lx + 150,
      ly - 140,
      "6 ojos en 3 díadas",
      "1 par mediano + 2 pares laterales",
      loupeAlpha,
      "left",
    );
    drawCallout(
      ctx,
      lx,
      ly + 42,
      lx - 155,
      ly - 40,
      "Mancha del violín",
      "Cuello apunta al abdomen",
      loupeAlpha,
      "right",
    );
    drawCallout(
      ctx,
      lx - 26,
      ly - 58,
      lx - 155,
      ly - 158,
      "Pedipalpo femenino",
      "Tarso fino y quelíceros visibles",
      loupeAlpha,
      "right",
    );

    ctx.restore();
  }
}

/** ACTO III (17.5s – 27.0s): Telaraña irregular en hamaca, carreras rápidas y salto de escape. */
function renderAct3(ctx, w, h, t) {
  const localT = t - 17.5; // 0..9.5s

  // Esquina arquitectónica en ángulo recto (90°):
  // Izquierda = listón vertical oscuro de madera; Derecha/Fondo = pared de yeso en ángulo
  const plaster = getPlasterTexture(w, h, 606);
  if (plaster) ctx.drawImage(plaster, 0, 0);

  // Plano izquierdo en perspectiva oblicua formando rincón de 90° en x = 470
  ctx.save();
  const leftWood = getWoodTexture(470, h, 607, "dark");
  if (leftWood) ctx.drawImage(leftWood, 0, 0);
  else {
    ctx.fillStyle = "#221710";
    ctx.fillRect(0, 0, 470, h);
  }
  // Sombra profunda de la esquina en ángulo recto
  const cornerGrad = ctx.createLinearGradient(440, 0, 680, 0);
  cornerGrad.addColorStop(0, "rgba(5, 4, 3, 0.85)");
  cornerGrad.addColorStop(1, "rgba(5, 4, 3, 0)");
  ctx.fillStyle = cornerGrad;
  ctx.fillRect(440, 0, 260, h);
  ctx.restore();

  // Oscuridad nocturna inicial de rincón
  ctx.fillStyle = "rgba(8, 11, 18, 0.52)";
  ctx.fillRect(0, 0, w, h);

  // Telaraña irregular, densa, algodonosa y horizontal en forma de hamaca corta
  drawHammockWeb(ctx, 880, 560, 820, 410, 707);

  // Cinemática de movimiento:
  // 0..3.6s: ráfagas rápidas de patrullaje sobre la hamaca
  // 3.7s: estímulo lumínico súbito (linterna / lámpara)
  // 3.8..5.6s: salto milimétrico de escape + sprint de fuga hacia el refugio oscuro izquierdo
  const spiderKf = [
    { t: 0.0, x: 1120, y: 515, angle: 2.95 },
    { t: 0.7, x: 960, y: 555, angle: 2.85, linear: true }, // ráfaga 1
    { t: 1.5, x: 955, y: 556, angle: 2.35 }, // pausa tensa
    { t: 2.0, x: 825, y: 635, angle: 2.65, linear: true }, // ráfaga 2 rápida
    { t: 2.8, x: 825, y: 635, angle: -2.6 }, // pausa alerta
    { t: 3.4, x: 940, y: 590, angle: -0.45, linear: true }, // giro breve
    { t: 3.85, x: 940, y: 590, angle: -2.85 }, // detecta luz -> orientación escape
    // Salto milimétrico de escape con arco vertical pronunciado (jumpHeight: 115)
    { t: 4.55, x: 650, y: 475, angle: -2.75, jumpHeight: 118, linear: true },
    // Sprint ultrarrápido hacia el rincón oscuro izquierdo
    { t: 5.35, x: 350, y: 390, angle: -2.92, linear: true },
    { t: 9.5, x: 320, y: 385, angle: -2.95 },
  ];
  const spTr = sampleTrajectory(spiderKf, localT);

  // Estímulo lumínico repentino a partir de localT = 3.7s (haz elíptico suave sin bordes duros)
  const flashOn = smoothstep(3.65, 3.88, localT) * (1 - smoothstep(6.6, 8.0, localT));
  if (flashOn > 0.01) {
    ctx.save();
    ctx.translate(1060, 560);
    ctx.rotate(-0.18);
    ctx.scale(820, 420);
    const beam = ctx.createRadialGradient(0.25, -0.05, 0.04, 0, 0, 1);
    beam.addColorStop(0, `rgba(255, 246, 214, ${0.56 * flashOn})`);
    beam.addColorStop(0.45, `rgba(255, 232, 184, ${0.28 * flashOn})`);
    beam.addColorStop(0.8, `rgba(240, 210, 158, ${0.08 * flashOn})`);
    beam.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = beam;
    ctx.beginPath();
    ctx.arc(0, 0, 1, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  // Trazo infográfico punteado del salto de escape (aparece durante y después del salto)
  if (localT > 3.95) {
    const arcAlpha = smoothstep(3.95, 4.4, localT) * (1 - smoothstep(7.2, 8.6, localT));
    if (arcAlpha > 0.02) {
      ctx.save();
      ctx.globalAlpha = arcAlpha;
      ctx.strokeStyle = "rgba(244, 198, 122, 0.78)";
      ctx.lineWidth = 2.2;
      ctx.setLineDash([8, 8]);
      ctx.beginPath();
      ctx.moveTo(940, 590);
      ctx.quadraticCurveTo(795, 395, 650, 475);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.restore();
    }
  }

  const jumpTuck = spTr.z > 8 ? clamp(spTr.z / 118, 0, 1) * 0.75 : 0;

  drawLoxosceles(ctx, {
    x: spTr.x,
    y: spTr.y,
    z: spTr.z,
    angle: spTr.angle,
    dist: spTr.dist * 1.35,
    t,
    scale: 1.48,
    femaleFullness: 1.05,
    palpActivity: 0.7,
    shadeMult: lerp(0.84, 1.12, flashOn),
    rimLight: lerp(0.68, 0.25, flashOn),
    legTuck: jumpTuck,
  });

  drawDustMotes(ctx, w, h, t, lerp(0.35, 1.0, flashOn), 38);

  // Etiquetas científicas de Acto III
  drawCallout(
    ctx,
    1025,
    635,
    1265,
    740,
    "Telaraña irregular en hamaca",
    "Seda densa y algodonosa en esquina (no geométrica)",
    smoothstep(0.4, 1.2, localT),
    "left",
  );
  drawCallout(
    ctx,
    795,
    460,
    780,
    255,
    "Salto milimétrico y ráfaga",
    "Respuesta fotofóbica instantánea al haz de luz",
    smoothstep(4.2, 4.8, localT),
    "left",
  );
}

/** ACTO IV (27.0s – 36.0s): Depredación sobre pececillo de plata y veneno necrosante (SMaseD). */
function renderAct4(ctx, w, h, t) {
  const localT = t - 27.0; // 0..9.0s

  // Sustrato macro oscuro de madera envejecida + borde de tela en hamaca
  const wood = getWoodTexture(w, h, 808, "dark");
  if (wood) ctx.drawImage(wood, 0, 0);
  else {
    ctx.fillStyle = "#1f160f";
    ctx.fillRect(0, 0, w, h);
  }

  // Iluminación nocturna focalizada tipo macro-documental
  ctx.fillStyle = "rgba(7, 10, 16, 0.42)";
  ctx.fillRect(0, 0, w, h);

  const spot = ctx.createRadialGradient(980, 535, 90, 980, 535, 860);
  spot.addColorStop(0, "rgba(225, 206, 178, 0.16)");
  spot.addColorStop(1, "rgba(4, 3, 2, 0.72)");
  ctx.fillStyle = spot;
  ctx.fillRect(0, 0, w, h);

  // Trayectoria de la presa (Lepisma saccharina): camina hacia la seda y queda atrapada en localT ~ 2.2s
  const preyKf = [
    { t: 0.0, x: 1460, y: 635, angle: -2.88 },
    { t: 2.1, x: 1175, y: 545, angle: -2.85, linear: true },
    { t: 4.5, x: 1165, y: 542, angle: -2.82 },
    { t: 9.0, x: 1162, y: 540, angle: -2.82 },
  ];
  const preyTr = sampleTrajectory(preyKf, localT);

  // Vibraciones en la hamaca cuando la presa queda atrapada (2.0..4.4s)
  const webPulseTime = localT >= 2.0 && localT <= 4.6 ? localT - 2.0 : -1;
  drawHammockWeb(ctx, 930, 540, 1280, 580, 909, webPulseTime, { x: preyTr.x, y: preyTr.y });

  // Trayectoria de caza sigilosa -> embestida rápida -> mordida e inoculación
  const spiderKf = [
    { t: 0.0, x: 520, y: 520, angle: 0.05 },
    { t: 1.8, x: 540, y: 522, angle: 0.04 }, // acecho inmóvil
    { t: 3.4, x: 840, y: 536, angle: 0.03 }, // acercamiento sigiloso por vibración
    { t: 4.05, x: 1055, y: 541, angle: 0.01, linear: true }, // embestida rápida
    { t: 9.0, x: 1068, y: 542, angle: 0.0 }, // mordida e inmovilización
  ];
  const spTr = sampleTrajectory(spiderKf, localT);

  // Dinámica de mordida e inoculación de veneno (localT >= 4.0s)
  const bitePhase = smoothstep(3.9, 4.3, localT);
  const envenomation = smoothstep(4.25, 6.2, localT);
  const struggleAmp =
    localT < 2.1
      ? 0.45
      : localT < 4.2
        ? 1.25 // forcejeo al enredarse
        : lerp(1.1, 0.0, smoothstep(4.2, 6.1, localT)); // parálisis progresiva por veneno

  // Dibujo de la presa (pececillo de plata)
  drawSilverfish(ctx, preyTr.x, preyTr.y, preyTr.angle, t, struggleAmp, envenomation);

  // Dibujo de la hembra adulta Loxosceles laeta atacando
  drawLoxosceles(ctx, {
    x: spTr.x,
    y: spTr.y,
    angle: spTr.angle,
    dist: spTr.dist * 1.25,
    t,
    scale: 1.88,
    femaleFullness: 1.08,
    fangOpen: bitePhase * (1 - 0.35 * smoothstep(5.5, 7.2, localT)),
    palpActivity: localT < 4.1 ? 0.85 : 0.25,
    shadeMult: 0.92,
    rimLight: 0.62,
  });

  // Visualización científica de difusión de veneno necrosante (Esfingomielinasa D)
  if (envenomation > 0.02) {
    const biteX = spTr.x + 48;
    const biteY = spTr.y;
    ctx.save();
    const pulse = 0.78 + 0.22 * Math.sin(t * 7);
    const vRad = 22 + envenomation * 68;
    const vg = ctx.createRadialGradient(biteX, biteY, 2, biteX, biteY, vRad);
    vg.addColorStop(0, `rgba(240, 120, 62, ${0.65 * pulse * envenomation})`);
    vg.addColorStop(0.45, `rgba(184, 58, 38, ${0.38 * envenomation})`);
    vg.addColorStop(1, "rgba(120, 28, 18, 0)");
    ctx.fillStyle = vg;
    ctx.beginPath();
    ctx.arc(biteX, biteY, vRad, 0, Math.PI * 2);
    ctx.fill();

    // Anillos concéntricos sutiles de difusión enzimática
    ctx.strokeStyle = `rgba(248, 168, 98, ${0.55 * envenomation})`;
    ctx.lineWidth = 1.4;
    ctx.setLineDash([4, 5]);
    ctx.beginPath();
    ctx.arc(biteX, biteY, 18 + ((t * 28) % 44), 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.restore();
  }

  drawDustMotes(ctx, w, h, t, 0.42, 30);

  // Etiquetas científicas de Acto IV
  drawCallout(
    ctx,
    preyTr.x + 12,
    preyTr.y - 12,
    1325,
    315,
    "Presa: Pececillo de plata",
    "Lepisma sp. detectado por vibración en la seda",
    smoothstep(0.6, 1.5, localT),
    "left",
  );
  drawCallout(
    ctx,
    spTr.x + 44,
    spTr.y - 6,
    1020,
    245,
    "Veneno necrosante (SMaseD)",
    "Esfingomielinasa D inoculada vía quelíceros",
    smoothstep(4.4, 5.2, localT),
    "left",
  );
  drawCallout(
    ctx,
    spTr.x - 52,
    spTr.y - 14,
    460,
    275,
    "Hembra adulta (♀)",
    "Opistosoma robusto con pilosidad aterciopelada",
    smoothstep(2.2, 3.1, localT),
    "right",
  );
}

// ============================================================================
// 8. FUNCIÓN PRINCIPAL DETERMINISTA CUADRO A CUADRO
// ============================================================================

/**
 * Renderiza un fotograma determinista de la secuencia de Loxosceles laeta.
 * Depende exclusivamente de (frameNumber, totalFrames).
 *
 * @param {CanvasRenderingContext2D} ctx Contexto 2D del lienzo destino.
 * @param {number} frameNumber Índice del cuadro (0 .. totalFrames - 1).
 * @param {number} [totalFrames=2160] Total de cuadros de la animación.
 */
export function drawFrame(ctx, frameNumber, totalFrames = TOTAL_FRAMES_DEFECTO) {
  const safeTotal = Math.max(1, totalFrames);
  const clampedFrame = clamp(Math.round(frameNumber), 0, safeTotal - 1);
  const totalSeconds = CONFIG.segundos;
  const t = safeTotal <= 1 ? 0 : (clampedFrame / (safeTotal - 1)) * totalSeconds;

  const w = ctx.canvas?.width || CONFIG.ancho;
  const h = ctx.canvas?.height || CONFIG.alto;

  ctx.save();
  // Escala automática si alguien prueba drawFrame en un lienzo de otra resolución
  if (w !== CONFIG.ancho || h !== CONFIG.alto) {
    ctx.scale(w / CONFIG.ancho, h / CONFIG.alto);
  }

  const W = CONFIG.ancho;
  const H = CONFIG.alto;

  // Limpieza determinista en cada cuadro
  ctx.fillStyle = CONFIG.fondo;
  ctx.fillRect(0, 0, W, H);

  let plateInfo;
  if (t < 8.5) {
    renderAct1(ctx, W, H, t);
    plateInfo = {
      actIndex: 1,
      actTitle: "Eclosión, juveniles y muda",
      caption: "Ootecas algodonosas liberan juveniles translúcidos (~2 mm); la exuvia queda adherida al sustrato.",
      scaleLabel: "2 mm",
      scalePx: 145,
    };
  } else if (t < 17.5) {
    renderAct2(ctx, W, H, t);
    plateInfo = {
      actIndex: 2,
      actTitle: "Hábitat lucífugo y anatomía diagnóstica",
      caption: "Refugiada tras el marco ante luz diurna, emerge de noche exhibiendo su violín dorsal y 6 ojos en 3 díadas.",
      scaleLabel: "5 mm",
      scalePx: 155,
    };
  } else if (t < 27.0) {
    renderAct3(ctx, W, H, t);
    plateInfo = {
      actIndex: 3,
      actTitle: "Telaraña en hamaca y cinemática de escape",
      caption: "Seda irregular algodonosa en rincón de 90°; desplazamiento en ráfagas y salto reflejo ante estímulo lumínico.",
      scaleLabel: "10 mm",
      scalePx: 150,
    };
  } else {
    renderAct4(ctx, W, H, t);
    plateInfo = {
      actIndex: 4,
      actTitle: "Depredación y veneno necrosante",
      caption: "Acecho silencioso sobre la seda e inmovilización mediante esfingomielinasa D inoculada por los quelíceros.",
      scaleLabel: "5 mm",
      scalePx: 185,
    };
  }

  // Transiciones suaves entre escenas (fundidos breves de 0.35s)
  const cuts = [8.5, 17.5, 27.0];
  let transitionDarkness = 0;
  for (const cut of cuts) {
    const distToCut = Math.abs(t - cut);
    if (distToCut < 0.35) {
      transitionDarkness = Math.max(transitionDarkness, 1 - distToCut / 0.35);
    }
  }
  if (t < 0.4) transitionDarkness = Math.max(transitionDarkness, 1 - t / 0.4);
  if (t > totalSeconds - 0.5) {
    transitionDarkness = Math.max(transitionDarkness, (t - (totalSeconds - 0.5)) / 0.5);
  }
  if (transitionDarkness > 0.005) {
    ctx.fillStyle = `rgba(10, 8, 6, ${easeInQuad(transitionDarkness) * 0.92})`;
    ctx.fillRect(0, 0, W, H);
  }

  // Interfaz editorial científica fija por encima del fundido interno de escena
  drawScientificPlateChrome(ctx, W, H, { ...plateInfo, t, totalSeconds });

  ctx.restore();
}

/**
 * Adaptador estándar del motor web de `videos-por-codigo` (Vite + Playwright).
 */
export function draw(ctx, frameNumber, _progress, config) {
  const fps = config?.fps ?? CONFIG.fps;
  const segundos = config?.segundos ?? CONFIG.segundos;
  const totalFrames = Math.max(1, Math.round(fps * segundos));
  drawFrame(ctx, frameNumber, totalFrames);
}
