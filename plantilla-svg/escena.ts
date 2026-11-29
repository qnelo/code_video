/**
 * Plantilla de video generado por código con SVG vectorial.
 *
 * Copia esta carpeta a proyectos/<nombre> y edita draw(). Se renderiza con:
 *   ./preview.sh proyectos/<nombre>                   -> vista previa en vivo
 *   ./render.sh proyectos/<nombre> --cuadro 0,45,90   -> render/cuadro-0.png, ...
 *   ./render.sh proyectos/<nombre>                    -> render/video.mp4
 */
const NS = "http://www.w3.org/2000/svg";

export const CONFIG = {
  modo: "svg" as const,
  fps: 30,
  segundos: 4,
  ancho: 1920,
  alto: 1080,
  formato: "mp4" as const,
  fondo: "#0f172a",
};

function el<K extends keyof SVGElementTagNameMap>(
  tag: K,
  attrs: Record<string, string | number>,
): SVGElementTagNameMap[K] {
  const nodo = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    nodo.setAttribute(k, String(v));
  }
  return nodo;
}

export function draw(
  svg: SVGSVGElement,
  _frameNumber: number,
  progress: number,
) {
  svg.replaceChildren();
  const cx = CONFIG.ancho / 2;
  const cy = CONFIG.alto / 2 - 40;
  const angulo = progress * 360;

  // Fondo
  svg.appendChild(
    el("rect", { width: CONFIG.ancho, height: CONFIG.alto, fill: CONFIG.fondo }),
  );

  // Pétalos vectoriales simétricos
  const grupo = el("g", { transform: `translate(${cx}, ${cy}) rotate(${angulo})` });
  const total = 12;
  for (let i = 0; i < total; i++) {
    const rot = (360 / total) * i;
    const escala = 0.85 + 0.25 * Math.sin(progress * Math.PI * 2 + i);
    grupo.appendChild(
      el("ellipse", {
        cx: 150,
        cy: 0,
        rx: 120 * escala,
        ry: 34,
        fill: `hsla(${170 + i * 12}, 80%, 60%, 0.35)`,
        stroke: `hsl(${170 + i * 12}, 90%, 72%)`,
        "stroke-width": 3,
        transform: `rotate(${rot})`,
      }),
    );
  }
  grupo.appendChild(
    el("circle", { cx: 0, cy: 0, r: 44, fill: "#f8fafc" }),
  );
  svg.appendChild(grupo);

  const texto = el("text", {
    x: cx,
    y: CONFIG.alto - 130,
    fill: "#f8fafc",
    "font-size": 54,
    "font-weight": 600,
    "font-family": "ui-sans-serif, system-ui, sans-serif",
    "text-anchor": "middle",
  });
  texto.textContent = "Hola desde código (SVG)";
  svg.appendChild(texto);
}
