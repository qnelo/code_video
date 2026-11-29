import * as THREE from "three";
import * as proyecto from "@proyecto";
import {
  normalizarConfig,
  type ConfigNormalizada,
  type ConfigProyecto,
  type ModoEscena,
} from "./tipos";

interface ModuloEscena {
  CONFIG?: ConfigProyecto;
  setup?: (target: unknown, config: ConfigNormalizada) => unknown | Promise<unknown>;
  draw?: (
    target: unknown,
    frameNumber: number,
    progress: number,
    config: ConfigNormalizada,
  ) => void | Promise<void>;
}

interface AdaptadorMotor {
  montar: (
    contenedor: HTMLElement,
    config: ConfigNormalizada,
    modulo: ModuloEscena,
  ) => Promise<(frameNumber: number, progress: number) => Promise<void>>;
}

const MOTORES: Record<ModoEscena, AdaptadorMotor> = {
  canvas: {
    async montar(contenedor, config, modulo) {
      const canvas = document.createElement("canvas");
      canvas.width = config.ancho;
      canvas.height = config.alto;
      contenedor.appendChild(canvas);
      const ctx = canvas.getContext("2d");
      if (!ctx) throw new Error("No se pudo inicializar el contexto 2D.");
      await modulo.setup?.(ctx, config);
      return async (frameNumber, progress) => {
        await modulo.draw?.(ctx, frameNumber, progress, config);
      };
    },
  },
  svg: {
    async montar(contenedor, config, modulo) {
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", `0 0 ${config.ancho} ${config.alto}`);
      svg.setAttribute("width", String(config.ancho));
      svg.setAttribute("height", String(config.alto));
      contenedor.appendChild(svg);
      await modulo.setup?.(svg, config);
      return async (frameNumber, progress) => {
        await modulo.draw?.(svg, frameNumber, progress, config);
      };
    },
  },
  three: {
    async montar(contenedor, config, modulo) {
      const canvas = document.createElement("canvas");
      canvas.width = config.ancho;
      canvas.height = config.alto;
      contenedor.appendChild(canvas);
      const renderer = new THREE.WebGLRenderer({
        canvas,
        antialias: true,
        preserveDrawingBuffer: true,
        alpha: true,
      });
      renderer.setPixelRatio(1);
      renderer.setSize(config.ancho, config.alto, false);
      const estado = await modulo.setup?.(
        { renderer, canvas, ancho: config.ancho, alto: config.alto, THREE },
        config,
      );
      return async (frameNumber, progress) => {
        await modulo.draw?.(estado, frameNumber, progress, config);
      };
    },
  },
};

function siguientePintado(): Promise<void> {
  return new Promise((resolve) => {
    requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
  });
}

function ajustarTamanoPreview(escenario: HTMLElement, config: ConfigNormalizada) {
  const area = document.getElementById("area-lienzo")!;
  const rect = area.getBoundingClientRect();
  const dispAncho = Math.max(200, rect.width - 32);
  const dispAlto = Math.max(200, rect.height - 32);
  const escala = Math.min(dispAncho / config.ancho, dispAlto / config.alto, 1);
  escenario.style.width = `${Math.round(config.ancho * escala)}px`;
  escenario.style.height = `${Math.round(config.alto * escala)}px`;
}

async function iniciar() {
  const modulo = proyecto as unknown as ModuloEscena;
  const config = normalizarConfig(modulo.CONFIG);
  const totalFrames = Math.max(1, Math.round(config.fps * config.segundos));
  const params = new URLSearchParams(window.location.search);
  const esRender = params.get("render") === "1";

  document.body.classList.add(esRender ? "modo-render" : "modo-preview");

  const escenario = document.getElementById("escenario")!;
  escenario.style.background = config.fondo;

  const motor = MOTORES[config.modo];
  if (!motor) {
    throw new Error(`Modo de escena desconocido: ${String(config.modo)}`);
  }

  const dibujarCuadro = await motor.montar(escenario, config, modulo);

  const renderFrame = async (frameNumber: number) => {
    const cuadro = Math.max(0, Math.min(totalFrames - 1, Math.round(frameNumber)));
    const progress = totalFrames <= 1 ? 0 : cuadro / (totalFrames - 1);
    await dibujarCuadro(cuadro, progress);
    await document.fonts.ready;
    await siguientePintado();
    return { cuadro, progress };
  };

  const win = window as unknown as {
    __obtenerConfig?: () => ConfigNormalizada;
    __renderFrame?: (n: number) => Promise<{ cuadro: number; progress: number }>;
  };
  win.__obtenerConfig = () => config;
  win.__renderFrame = renderFrame;

  if (esRender) {
    escenario.style.width = `${config.ancho}px`;
    escenario.style.height = `${config.alto}px`;
    await renderFrame(0);
    return;
  }

  // Modo preview interactivo
  ajustarTamanoPreview(escenario, config);
  window.addEventListener("resize", () => ajustarTamanoPreview(escenario, config));

  const btnPlay = document.getElementById("btn-play") as HTMLButtonElement;
  const btnPrev = document.getElementById("btn-prev") as HTMLButtonElement;
  const btnNext = document.getElementById("btn-next") as HTMLButtonElement;
  const scrubber = document.getElementById("scrubber") as HTMLInputElement;
  const telemetria = document.getElementById("telemetria")!;
  scrubber.max = String(totalFrames - 1);

  let reproduciendo = true;
  let cuadroActual = 0;
  let ultimoTimestamp = performance.now();
  let acumuladoMs = 0;

  const pintarYActualizar = async (cuadro: number) => {
    cuadroActual = ((cuadro % totalFrames) + totalFrames) % totalFrames;
    const { progress } = await renderFrame(cuadroActual);
    scrubber.value = String(cuadroActual);
    const segundos = (cuadroActual / config.fps).toFixed(2);
    telemetria.textContent = `Cuadro ${String(cuadroActual).padStart(3, "0")}/${totalFrames - 1} · ${segundos}s · p=${progress.toFixed(3)} · ${config.fps}fps · ${config.modo}`;
  };

  const alternarPlay = () => {
    reproduciendo = !reproduciendo;
    btnPlay.textContent = reproduciendo ? "Pausar" : "Reproducir";
    ultimoTimestamp = performance.now();
  };

  btnPlay.addEventListener("click", alternarPlay);
  btnPrev.addEventListener("click", () => {
    reproduciendo = false;
    btnPlay.textContent = "Reproducir";
    void pintarYActualizar(cuadroActual - 1);
  });
  btnNext.addEventListener("click", () => {
    reproduciendo = false;
    btnPlay.textContent = "Reproducir";
    void pintarYActualizar(cuadroActual + 1);
  });
  scrubber.addEventListener("input", () => {
    reproduciendo = false;
    btnPlay.textContent = "Reproducir";
    void pintarYActualizar(Number(scrubber.value));
  });
  window.addEventListener("keydown", (e) => {
    if (e.code === "Space") {
      e.preventDefault();
      alternarPlay();
    } else if (e.code === "ArrowLeft") {
      reproduciendo = false;
      btnPlay.textContent = "Reproducir";
      void pintarYActualizar(cuadroActual - 1);
    } else if (e.code === "ArrowRight") {
      reproduciendo = false;
      btnPlay.textContent = "Reproducir";
      void pintarYActualizar(cuadroActual + 1);
    }
  });

  await pintarYActualizar(0);
  const msPorCuadro = 1000 / config.fps;
  let ocupado = false;
  const ciclo = async (ahora: number) => {
    if (reproduciendo && !ocupado) {
      acumuladoMs += ahora - ultimoTimestamp;
      if (acumuladoMs >= msPorCuadro) {
        const pasos = Math.floor(acumuladoMs / msPorCuadro);
        acumuladoMs %= msPorCuadro;
        ocupado = true;
        try {
          await pintarYActualizar(cuadroActual + pasos);
        } finally {
          ocupado = false;
        }
      }
    }
    ultimoTimestamp = ahora;
    requestAnimationFrame((t) => void ciclo(t));
  };
  requestAnimationFrame((t) => void ciclo(t));
}

void iniciar();
