/**
 * Música de «Loxosceles laeta»: síntesis determinista a 48 kHz, 120 BPM, en La menor.
 * Lee el montaje de escena.js, así que cada corte, barrido o golpe de cámara tiene su sonido, y los
 * zooms, giros y paneos mueven una capa de aire filtrado. Si cambias los planos, vuelve a generarla.
 *
 *   bun proyectos/loxosceles-laeta-claude/musica.ts   → musica.wav junto a este archivo
 */
import { MONTAJE, ritmoCamara } from "./escena.js";

const SR = 48000, DUR = 40, N = SR * DUR, TAU = Math.PI * 2;
const OUT = [new Float32Array(N), new Float32Array(N)];
const REV = [new Float32Array(N), new Float32Array(N)];

function azar(semilla: number) {
  let a = semilla >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rnd = azar(2024);
const nota = (n: number) => 440 * 2 ** ((n - 69) / 12);
const clamp = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x));
const sierra = (ciclos: number) => 2 * (ciclos - Math.floor(ciclos)) - 1;
/** El corte se ve en el primer cuadro con t ≥ corte: el golpe suena ahí. */
const enCuadro = (t: number) => Math.ceil(t * 60 - 1e-6) / 60;

/** Filtro de estado variable (TPT): deja lp, bp y hp. */
class Filtro {
  ic1 = 0; ic2 = 0; lp = 0; bp = 0; hp = 0;
  run(v0: number, fc: number, q = 0.707) {
    const g = Math.tan((Math.PI * clamp(fc, 20, SR * 0.45)) / SR), k = 1 / q;
    const a1 = 1 / (1 + g * (g + k)), a2 = g * a1, a3 = g * a2;
    const v3 = v0 - this.ic2, v1 = a1 * this.ic1 + a2 * v3, v2 = this.ic2 + a2 * this.ic1 + a3 * v3;
    this.ic1 = 2 * v1 - this.ic1;
    this.ic2 = 2 * v2 - this.ic2;
    this.lp = v2; this.bp = v1; this.hp = v0 - k * v1 - v2;
  }
}

type Opc = { pan?: number | ((tt: number) => number); rev?: number };
/** Suma una voz: f(tt) da la muestra en tt segundos desde t0. Paneo de potencia constante. */
function voz(t0: number, dur: number, f: (tt: number) => number, o: Opc = {}) {
  const i0 = Math.max(0, Math.round(t0 * SR)), i1 = Math.min(N, Math.round((t0 + dur) * SR)), rev = o.rev ?? 0.15;
  for (let i = i0; i < i1; i++) {
    const tt = i / SR - t0, v = f(tt);
    const p = typeof o.pan === "function" ? o.pan(tt) : o.pan ?? 0, a = ((clamp(p, -1, 1) + 1) * Math.PI) / 4;
    const l = v * Math.cos(a), r = v * Math.sin(a);
    OUT[0][i] += l; OUT[1][i] += r;
    REV[0][i] += l * rev; REV[1][i] += r * rev;
  }
}

// ── Instrumentos ─────────────────────────────────────────────────────────────

function bombo(t0: number, a = 1, f0 = 140, f1 = 46, dec = 0.3) {
  let ph = 0;
  voz(t0, dec * 4, (tt) => {
    ph += (f1 + (f0 - f1) * Math.exp(-tt * 28)) / SR;
    return (Math.sin(TAU * ph) * Math.exp(-tt / dec) + (tt < 0.003 ? (rnd() - 0.5) * 0.5 : 0)) * a;
  }, { rev: 0.04 });
}
function caja(t0: number, a = 1) {
  const fl = new Filtro();
  let ph = 0;
  voz(t0, 0.4, (tt) => {
    fl.run(rnd() * 2 - 1, 1900, 0.8);
    ph += 185 / SR;
    return (fl.bp * 1.6 * Math.exp(-tt / 0.13) + Math.sin(TAU * ph) * 0.5 * Math.exp(-tt / 0.05)) * a;
  }, { rev: 0.25 });
}
function platillo(t0: number, a = 1, dec = 0.04, pan = 0) {
  const fl = new Filtro();
  voz(t0, dec * 5, (tt) => {
    fl.run(rnd() * 2 - 1, 7500, 0.7);
    return fl.hp * Math.exp(-tt / dec) * a;
  }, { pan, rev: 0.1 });
}
function bajo(t0: number, dur: number, n: number, a = 1, brillo = 1) {
  const fl = new Filtro(), f = nota(n);
  let p1 = 0, p2 = 0.3;
  voz(t0, dur + 0.03, (tt) => {
    p1 += f / SR;
    p2 += (f * 1.006) / SR;
    const env = Math.min(1, tt / 0.004) * Math.exp(-tt / (dur * 1.2)) * (tt > dur ? Math.exp(-(tt - dur) / 0.006) : 1);
    fl.run((sierra(p1) + sierra(p2)) * 0.5, 110 + 1700 * brillo * Math.exp(-tt / 0.07), 1.2);
    return (fl.lp + Math.sin(TAU * p1) * 0.6) * env * a;
  }, { rev: 0.03 });
}
/** Cuerda pulsada (Karplus-Strong): la «cajita» de las crías. */
function pulsado(t0: number, n: number, a = 0.3, pan = 0, dec = 2.2) {
  const f = nota(n), L = Math.max(2, Math.round(SR / f)), buf = new Float32Array(L);
  for (let i = 0; i < L; i++) buf[i] = rnd() * 2 - 1;
  const amort = Math.pow(0.001, 1 / (dec * f));
  let k = 0;
  voz(t0, dec, () => {
    const v = buf[k], sig = buf[(k + 1) % L];
    buf[k] = (v + sig) * 0.5 * amort;
    k = (k + 1) % L;
    return v * a;
  }, { pan, rev: 0.35 });
}
/** Colchón de sierras desafinadas por un pasabajos; `corte` y `trem` pueden variar en el tiempo. */
function colchon(t0: number, dur: number, notas: number[], a: number, corte: (tt: number) => number, ataque = 1, caida = 1.5, trem?: (tt: number) => number) {
  notas.forEach((n, j) => {
    for (const det of [-0.08, 0, 0.07]) {
      const f = nota(n + det), fl = new Filtro();
      let ph = rnd();
      voz(t0, dur + caida, (tt) => {
        ph += f / SR;
        const env = Math.min(1, tt / ataque) * (tt > dur ? Math.exp(-(tt - dur) / (caida / 3)) : 1);
        fl.run(sierra(ph), corte(tt), 0.9);
        return fl.lp * env * a * (trem ? trem(tt) : 1);
      }, { pan: (j % 2 ? 0.35 : -0.35) + det * 3, rev: 0.45 });
    }
  });
}
function acorde(t0: number, notas: number[], a = 0.12) {
  for (const n of notas) {
    const fl = new Filtro(), f = nota(n);
    let ph = rnd();
    voz(t0, 0.45, (tt) => {
      ph += f / SR;
      fl.run(sierra(ph), 300 + 4200 * Math.exp(-tt / 0.06), 1);
      return fl.lp * Math.exp(-tt / 0.14) * a;
    }, { pan: rnd() - 0.5, rev: 0.35 });
  }
}
/** Golpe cinematográfico: bombo profundo, ráfaga de ruido y un «braam» de sierras saturadas. */
function impacto(t0: number, a = 1) {
  bombo(t0, 1.1 * a, 95, 27, 0.9);
  const fl = new Filtro();
  voz(t0, 1.2, (tt) => {
    fl.run(rnd() * 2 - 1, 300 + 3000 * Math.exp(-tt / 0.05), 0.7);
    return fl.lp * Math.exp(-tt / 0.35) * 0.9 * a;
  }, { rev: 0.5 });
  for (const [n, pan] of [[33, -0.4], [33.12, 0.4], [40, 0]]) {
    const fl2 = new Filtro(), f = nota(n);
    let ph = rnd();
    voz(t0, 2.2, (tt) => {
      ph += f / SR;
      fl2.run(Math.tanh(sierra(ph) * 2.5), 180 + 2200 * Math.exp(-tt / 0.25), 1.1);
      return fl2.lp * Math.exp(-tt / 0.7) * 0.35 * a;
    }, { pan, rev: 0.4 });
  }
}
/** Soplido: ruido por un pasabanda que barre de fA a fB mientras panea de pA a pB. */
function soplido(t0: number, dur: number, fA: number, fB: number, pA: number, pB: number, a = 0.5) {
  const fl = new Filtro();
  voz(t0, dur, (tt) => {
    const x = tt / dur;
    fl.run(rnd() * 2 - 1, fA * (fB / fA) ** x, 1.6);
    return fl.bp * Math.max(0, Math.sin(Math.PI * x)) ** 1.5 * a; // x puede pasar de 1 al redondear
  }, { pan: (tt) => pA + (pB - pA) * (tt / dur), rev: 0.3 });
}
/** Subida que termina en `fin`: ruido que se abre y un tono que sube tres octavas. */
function subida(fin: number, dur: number, a = 0.35) {
  const fl = new Filtro();
  let ph = 0;
  voz(fin - dur, dur, (tt) => {
    const x = tt / dur;
    fl.run(rnd() * 2 - 1, 400 * 20 ** x, 1.2);
    ph += (220 * 8 ** x) / SR;
    return (fl.bp * 0.8 + Math.sin(TAU * ph) * 0.2) * x * x * a;
  }, { rev: 0.35 });
}
/** Platillo al revés que muere en `fin`. */
function reverso(fin: number, dur: number, a = 0.3) {
  const fl = new Filtro();
  voz(fin - dur, dur, (tt) => {
    fl.run(rnd() * 2 - 1, 5000, 0.7);
    return fl.hp * (tt / dur) ** 3 * a;
  }, { rev: 0.2 });
}
/** Caída de subgrave: el piso que tiembla. */
function caida(t0: number, a = 0.5) {
  let ph = 0;
  voz(t0, 1.4, (tt) => {
    ph += (28 + 50 * Math.exp(-tt / 0.35)) / SR;
    return Math.sin(TAU * ph) * Math.exp(-tt / 0.6) * a;
  }, { rev: 0.05 });
}
function tic(t0: number, f = 3200, a = 0.12, pan = 0) {
  let ph = 0;
  voz(t0, 0.12, (tt) => {
    ph += f / SR;
    return Math.sin(TAU * ph) * Math.exp(-tt / 0.02) * a;
  }, { pan, rev: 0.3 });
}
function latido(t0: number, a = 0.4) {
  bombo(t0, a, 90, 40, 0.16);
  bombo(t0 + 0.16, a * 0.6, 80, 38, 0.14);
}
/** Recorre la grilla [a, b) con paso `p` (en segundos). */
function grilla(a: number, b: number, p: number, f: (t: number, i: number) => void) {
  for (let i = 0, t = a; t < b - 1e-9; i++, t = a + i * p) f(t, i);
}

// Acordes (MIDI) — Am, F, Dm, E
const AM = [69, 72, 76, 81], FA = [65, 69, 72, 77], RE = [62, 65, 69, 74], MI = [64, 68, 71, 76];
/** Arpegio de cajita en corcheas: patrón 0-2-1-2-3-2-1-2 sobre las notas del acorde. */
function arpegio(a: number, b: number, notas: number[], vel: number, densidad: number) {
  const pat = [0, 2, 1, 2, 3, 2, 1, 2];
  grilla(a, b, 0.25, (t, i) => {
    if (i % 8 === 0 || rnd() < densidad) pulsado(t, notas[pat[i % 8]], vel * (i % 2 ? 0.75 : 1), (i % 2 ? 0.4 : -0.4) * rnd());
  });
}

// ── I · Eclosión (0–9 s): pedal grave, cajita y crujidos de la seda ─────────────
colchon(0, 9, [33, 40, 45], 0.035, (tt) => 250 + 700 * Math.min(1, tt / 8), 2.5, 1.5);
colchon(0.5, 8.5, [76, 81], 0.012, () => 3000, 3, 1.2, (tt) => 0.6 + 0.4 * Math.sin(TAU * 0.5 * tt));
for (let i = 0; i < 46; i++) tic(0.4 + rnd() * 2.2, 2000 + rnd() * 5000, 0.03 + rnd() * 0.05, rnd() * 1.6 - 0.8);
arpegio(1, 3, AM, 0.16, 0.35);
arpegio(3, 5, FA, 0.17, 0.5);
arpegio(5, 7, RE, 0.18, 0.6);
arpegio(7, 8.75, MI, 0.2, 0.75);
subida(9, 1.5, 0.3);
reverso(9, 1.0, 0.3);

// ── II · Hábitat (9–19 s): día cálido → atardecer con latido → salida de noche → anatomía ──
colchon(9, 2.6, [57, 64, 71, 72], 0.04, () => 1400, 0.4, 1.2);
arpegio(9, 11, AM, 0.12, 0.3);
arpegio(11, 12.5, FA, 0.1, 0.25);
colchon(11.4, 2.6, [45, 52, 57, 60], 0.05, (tt) => 1200 - 900 * Math.min(1, tt / 2.6), 0.8, 0.8);
grilla(11.5, 14, 0.5, (t) => latido(t, 0.18 + 0.2 * ((t - 11.5) / 2.5)));
const BAJO8 = [33, 33, 45, 33, 31, 33, 36, 33];
grilla(14, 16.3, 0.25, (t, i) => bajo(t, 0.22, BAJO8[i % 8], 0.32, 0.4 + 0.5 * ((t - 14) / 2.3)));
grilla(14, 16.3, 0.5, (t) => bombo(t, 0.75));
grilla(14, 15, 0.25, (t, i) => platillo(t, i % 2 ? 0.12 : 0.2));
grilla(15, 16.3, 0.125, (t, i) => platillo(t, i % 2 ? 0.1 : 0.2, 0.03, 0.3 * Math.sin(i)));
colchon(16.3, 2.7, [45, 52, 57, 60, 64], 0.035, (tt) => 600 + 500 * Math.min(1, tt / 2.7), 0.3, 1);
grilla(16.5, 19, 1, (t) => bombo(t, 0.55));
grilla(17, 19, 1, (t) => caja(t, 0.25));
grilla(16.5, 19, 0.25, (t, i) => platillo(t, i % 2 ? 0.06 : 0.1));
// Cada rótulo anatómico entra con una nota (inicio de su ventana + lo que tarda en aparecer el texto)
[[8.2, 81], [8.4, 84], [8.6, 86], [8.7, 88], [8.9, 91], [9.0, 93], [9.3, 96], [9.6, 98]].forEach(([tau, n], i) =>
  pulsado(9 + tau + 0.3, n, 0.16, i % 2 ? 0.5 : -0.5, 1.4));
subida(19, 1.0, 0.35);
reverso(19, 0.8, 0.3);

// ── III · Tela y desplazamiento (19–29,5 s): ritmo pleno, luz, salto y carrera ──
const BAJO16 = [0, 0, 12, 0, 0, 10, 0, 12, 0, 0, 12, 0, 3, 0, -2, 0];
const ostinato = (a: number, b: number, raiz: number, vol: number, brillo: number) =>
  grilla(a, b, 0.125, (t, i) => bajo(t, 0.11, raiz + BAJO16[i % 16], vol * (i % 4 === 0 ? 1 : 0.7), brillo));
ostinato(19, 21, 33, 0.3, 0.6);
ostinato(21, 23, 29, 0.3, 0.75);
ostinato(23, 23.72, 26, 0.3, 0.9);
grilla(19, 23.5, 0.5, (t) => bombo(t, 0.8));
grilla(19.5, 23, 1, (t) => caja(t, 0.45));
grilla(19, 23.72, 0.125, (t, i) => platillo(t, i % 4 === 2 ? 0.2 : 0.09, 0.03, i % 2 ? 0.25 : -0.25));
grilla(23, 23.72, 0.0625, (t) => caja(t, 0.08 + 0.45 * ((t - 23) / 0.72))); // redoble hacia la luz
subida(23.72, 0.9, 0.4);
soplido(23.9, 0.3, 400, 5000, -0.3, 0.3, 0.4); // despegue
caida(enCuadro(24.17), 0.55); // aterrizaje
bombo(enCuadro(24.17), 0.7, 120, 40, 0.2);
// Carrera: doble tiempo
ostinato(24.5, 25.25, 28, 0.32, 1);
ostinato(25.25, 26, 33, 0.32, 1);
grilla(24.5, 26, 0.25, (t) => bombo(t, 0.75));
grilla(24.5, 26, 0.5, (t) => caja(t, 0.4));
grilla(24.5, 26, 0.0625, (t, i) => platillo(t, i % 2 ? 0.08 : 0.15, 0.025, 0.4 * Math.sin(i * 0.7)));
// En el refugio: medio tiempo
colchon(26, 3.5, [45, 52, 57, 60, 64], 0.035, (tt) => 700 + 800 * Math.min(1, tt / 3.5), 0.3, 1);
grilla(26, 29.5, 2, (t) => bajo(t, 1.9, 33, 0.3, 0.3));
grilla(27, 29.5, 1, (t) => bombo(t, 0.6));
grilla(27.5, 29.5, 2, (t) => caja(t, 0.35));
grilla(26, 29.5, 0.25, (t, i) => platillo(t, i % 2 ? 0.05 : 0.1));
subida(29.5, 1.0, 0.35);

// ── IV · Caza y veneno (29,5–40 s): reloj, trémolo de la vibración, mordida, veneno y cierre ──
colchon(29.5, 5.85, [45, 46, 52], 0.045, (tt) => 400 + 600 * Math.min(1, tt / 5.85), 1.2, 0.4);
grilla(29.5, 34, 0.25, (t, i) => tic(t, i % 2 ? 2300 : 2700, 0.07, i % 2 ? 0.3 : -0.3));
grilla(34, 35.4, 0.125, (t, i) => tic(t, i % 2 ? 2300 : 2900, 0.06 + 0.06 * ((t - 34) / 1.1), i % 2 ? 0.3 : -0.3));
grilla(30, 34, 0.5, (t) => bombo(t, 0.35, 70, 38, 0.22));
grilla(34, 35.4, 0.25, (t) => bombo(t, 0.4, 75, 38, 0.18));
colchon(32.1, 3.25, [76, 77], 0.022, () => 3500, 0.6, 0.1, (tt) => 0.5 + 0.5 * Math.sign(Math.sin(TAU * 8 * tt)));
subida(enCuadro(35.65), 1.3, 0.45);
reverso(enCuadro(35.65), 0.7, 0.35);
caida(enCuadro(35.65), 0.7);
impacto(enCuadro(35.95), 0.4); // forcejeo
// Veneno: racimo disonante que se desliza una octava hacia abajo
for (const [n, pan] of [[69, -0.4], [70, 0.4], [76, 0]]) {
  const fl = new Filtro();
  let ph = rnd();
  voz(36.0, 2.3, (tt) => {
    ph += nota(n - 12 * Math.min(1, tt / 2.4)) / SR;
    fl.run(sierra(ph), 2200 - 1700 * Math.min(1, tt / 2.4), 0.9);
    return fl.lp * Math.min(1, tt / 0.3) * Math.exp(-Math.max(0, tt - 2.2) / 0.15) * 0.045;
  }, { pan, rev: 0.5 });
}
[36.2, 37.0, 37.95].forEach((t, i) => latido(t, 0.32 - i * 0.07));
// Cierre: La menor con novena y la cajita del comienzo
colchon(38.1, 1.6, [45, 52, 57, 59, 60, 64], 0.03, () => 1300, 0.4, 1.5);
[[38.1, 69], [38.35, 72], [38.6, 76], [38.85, 81], [39.25, 83], [39.5, 76]].forEach(([t, n], i) => pulsado(t, n, 0.2 - i * 0.015, i % 2 ? 0.4 : -0.4, 2));

// ── Sonidos de cámara, leídos del montaje ─────────────────────────────────────
const seccion = (t: number) => (t < 9 ? 0 : t < 19 ? 1 : t < 29.5 ? 2 : 3);
const ACORDES_III = (t: number) => (t < 21 ? [57, 60, 64] : t < 23 ? [53, 57, 60] : t < 25.25 ? [52, 56, 59] : [57, 60, 64]);
const FUERZA_GOLPE: Record<string, number> = { "23.72": 1.0, "35.65": 1.15 };
for (const p of MONTAJE.planos) {
  if (p.t === 0) continue;
  const t = enCuadro(p.t), sec = seccion(p.t), g = [0.35, 0.45, 0.6, 0.5][sec];
  if (p.tr === "fundido") impacto(t, [0, 0.55, 0.8, 0.5][sec]);
  if (p.tr === "corte") {
    bombo(t, g, 120, 50, 0.1);
    platillo(t, 0.22 * g, 0.02);
    if (sec === 2) acorde(t, ACORDES_III(p.t), 0.1);
    if (sec !== 2) pulsado(t, 45, 0.25 * g, 0, 1.2);
  }
  if (p.tr === "barrido") soplido(t - 0.2, 0.32, 350, 4200, -0.85, 0.85, 0.5);
  if (p.tr === "golpe") {
    subida(t, 0.4, 0.25);
    impacto(t, FUERZA_GOLPE[String(p.t)] ?? 0.55);
  }
}
for (const s of MONTAJE.sacudidas) if (!MONTAJE.planos.some((p) => Math.abs(p.t - s.t) < 0.05)) caida(enCuadro(s.t), 0.3 * s.a);

// ── Capa de cámara: aire filtrado que sigue zooms (brillo), giros (paneo) y paneos (volumen) ──
{
  const paso = 240, M = Math.ceil(N / paso) + 2;
  const inten = new Float32Array(M), brillo = new Float32Array(M), lado = new Float32Array(M), vert = new Float32Array(M);
  for (let j = 0; j < M; j++) {
    const r = ritmoCamara(Math.min(DUR - 1e-4, (j * paso) / SR));
    inten[j] = Math.tanh(Math.abs(r.zoom) * 0.35 + Math.abs(r.giro) * 0.35 + r.paneo * 0.6 + Math.abs(r.vertigo) * 0.3);
    brillo[j] = clamp(r.zoom, -4, 4);
    lado[j] = Math.tanh(r.giro * 0.7);
    vert[j] = Math.min(1, Math.abs(r.vertigo) * 0.5);
  }
  const fl = [new Filtro(), new Filtro()];
  let si = 0, sb = 0, sl = 0, sv = 0, fase = 0, lfo = 0;
  for (let i = 0; i < N; i++) {
    const j = Math.floor(i / paso), x = i / paso - j, en = (A: Float32Array) => A[j] + (A[j + 1] - A[j]) * x;
    si += (en(inten) - si) * 0.0015;
    sb += (en(brillo) - sb) * 0.0015;
    sl += (en(lado) - sl) * 0.0015;
    sv += (en(vert) - sv) * 0.0015;
    const fc = clamp(700 * 2 ** (sb * 0.9), 120, 7000);
    lfo += (0.5 + Math.abs(sl) * 3) / SR;
    const pan = clamp(sl * 0.7 + Math.sin(TAU * lfo) * Math.abs(sl) * 0.5, -1, 1), ang = ((pan + 1) * Math.PI) / 4;
    fl[0].run(rnd() * 2 - 1, fc * 0.94, 1.4);
    fl[1].run(rnd() * 2 - 1, fc * 1.07, 1.4);
    fase += (38 + 20 * sv) / SR;
    const a = si * 0.3, grave = Math.sin(TAU * fase) * sv * 0.3;
    const l = fl[0].bp * a * Math.cos(ang) * 1.41, r = fl[1].bp * a * Math.sin(ang) * 1.41;
    OUT[0][i] += l + grave;
    OUT[1][i] += r + grave;
    REV[0][i] += l * 0.25;
    REV[1][i] += r * 0.25;
  }
}

// ── Reverberación (Freeverb simplificado) y masterización ─────────────────────
for (let c = 0; c < 2; c++) {
  const ext = c ? 23 : 0;
  const peines = [1557, 1617, 1491, 1422, 1277, 1356, 1188, 1116].map((d) => ({ b: new Float32Array(Math.round((d * SR) / 44100) + ext), k: 0, f: 0 }));
  const pasatodos = [556, 441, 341, 225].map((d) => ({ b: new Float32Array(Math.round((d * SR) / 44100) + ext), k: 0 }));
  const src = REV[c], dst = OUT[c];
  for (let i = 0; i < N; i++) {
    const x = src[i] * 0.03;
    let y = 0;
    for (const p of peines) {
      const o = p.b[p.k];
      p.f = o * 0.75 + p.f * 0.25;
      p.b[p.k] = x + p.f * 0.84;
      p.k = (p.k + 1) % p.b.length;
      y += o;
    }
    for (const p of pasatodos) {
      const o = p.b[p.k], v = o - y;
      p.b[p.k] = y + o * 0.5;
      p.k = (p.k + 1) % p.b.length;
      y = v;
    }
    dst[i] += y;
  }
}
// Pasaaltos a 35 Hz (fuera el subgrave que solo embarra) y saturación suave: el pico entra a tanh(1,4)
let pico = 0;
for (const ch of OUT) {
  const hp = new Filtro();
  for (let i = 0; i < N; i++) {
    hp.run(ch[i], 35);
    ch[i] = hp.hp;
    pico = Math.max(pico, Math.abs(ch[i]));
  }
}
const drive = 1.4 / pico;
pico = 0;
for (let i = 0; i < N; i++) {
  const t = i / SR, env = Math.min(1, t / 0.05) * Math.min(1, (DUR - t) / 1.2);
  for (const ch of OUT) {
    ch[i] = Math.tanh(ch[i] * drive) * env;
    pico = Math.max(pico, Math.abs(ch[i]));
  }
}
const gan = 0.89 / pico;

// WAV PCM 16 bits estéreo
const datos = Buffer.alloc(44 + N * 4);
datos.write("RIFF", 0);
datos.writeUInt32LE(36 + N * 4, 4);
datos.write("WAVEfmt ", 8);
datos.writeUInt32LE(16, 16);
datos.writeUInt16LE(1, 20);
datos.writeUInt16LE(2, 22);
datos.writeUInt32LE(SR, 24);
datos.writeUInt32LE(SR * 4, 28);
datos.writeUInt16LE(4, 32);
datos.writeUInt16LE(16, 34);
datos.write("data", 36);
datos.writeUInt32LE(N * 4, 40);
let rms = 0;
for (let i = 0; i < N; i++) {
  for (let c = 0; c < 2; c++) {
    const v = OUT[c][i] * gan;
    rms += v * v;
    datos.writeInt16LE(Math.round(clamp(v, -1, 1) * 32767), 44 + i * 4 + c * 2);
  }
}
const destino = new URL("./musica.wav", import.meta.url).pathname;
await Bun.write(destino, datos);
console.log(`musica.wav: ${DUR} s, pico previo ${pico.toFixed(2)}, RMS ${(20 * Math.log10(Math.sqrt(rms / (2 * N)))).toFixed(1)} dBFS`);
