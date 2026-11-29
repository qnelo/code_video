/**
 * Plantilla de video generado por código con HTML5 Canvas 2D.
 *
 * Copia esta carpeta a proyectos/<nombre> y edita draw(). Se renderiza con:
 *   ./preview.sh proyectos/<nombre>                   -> vista previa en vivo
 *   ./render.sh proyectos/<nombre> --cuadro 0,45,90   -> render/cuadro-0.png, ...
 *   ./render.sh proyectos/<nombre>                    -> render/video.mp4
 */
export const CONFIG = {
  modo: "canvas" as const,
  fps: 30,
  segundos: 4,
  ancho: 1920,
  alto: 1080,
  formato: "mp4" as const,
  fondo: "#0b1020",
};

export function draw(
  ctx: CanvasRenderingContext2D,
  _frameNumber: number,
  progress: number,
) {
  const { ancho, alto } = CONFIG;
  const cx = ancho / 2;
  const cy = alto / 2 - 40;

  // Fondo con gradiente radial sutil
  const bg = ctx.createRadialGradient(cx, cy, 40, cx, cy, 900);
  bg.addColorStop(0, "#172554");
  bg.addColorStop(1, CONFIG.fondo);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, ancho, alto);

  // Anillos orbitales deterministas según progress (0..1)
  const angulo = progress * Math.PI * 2;
  ctx.save();
  ctx.translate(cx, cy);
  for (let i = 0; i < 6; i++) {
    const radio = 180 + i * 28;
    const fase = angulo * (i % 2 === 0 ? 1 : -1) + i * 0.6;
    ctx.strokeStyle = `hsla(${200 + i * 16}, 85%, 65%, 0.45)`;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.arc(0, 0, radio, fase, fase + Math.PI * 1.25);
    ctx.stroke();
  }

  // Rombo central rotando
  ctx.rotate(angulo);
  const lado = 170;
  ctx.fillStyle = "#38bdf8";
  ctx.shadowColor = "rgba(56, 189, 248, 0.55)";
  ctx.shadowBlur = 32;
  ctx.fillRect(-lado / 2, -lado / 2, lado, lado);
  ctx.restore();

  // Texto inferior
  ctx.fillStyle = "#f8fafc";
  ctx.font = "600 54px ui-sans-serif, system-ui, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText("Hola desde código (Canvas 2D)", cx, alto - 130);
}
