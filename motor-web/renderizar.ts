import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium, type Browser } from "playwright";
import { iniciarServidorProyecto } from "./servidor";
import { CONFIG_DEFECTO, type ConfigNormalizada, type FormatoVideo } from "./tipos";

interface OpcionesCli {
  rutaProyecto: string;
  cuadros?: number[];
  desde?: number;
  hasta?: number;
  fps?: number;
  formato?: FormatoVideo;
  conservarFrames: boolean;
}

function parsearArgs(argv: string[]): OpcionesCli {
  const [rutaProyecto, ...resto] = argv;
  if (!rutaProyecto) {
    console.error(
      "Uso: bun run motor-web/renderizar.ts <carpeta-proyecto> [--cuadro 0,30,90] [--desde N] [--hasta N] [--fps N] [--formato mp4|webm] [--conservar-frames]",
    );
    process.exit(1);
  }

  const opts: OpcionesCli = { rutaProyecto, conservarFrames: false };
  for (let i = 0; i < resto.length; i++) {
    const arg = resto[i];
    if (arg === "--cuadro") {
      const val = resto[++i];
      if (!val) throw new Error("Falta lista de cuadros después de --cuadro");
      opts.cuadros = val.split(",").map((n) => Number(n.trim()));
    } else if (arg === "--desde") {
      opts.desde = Number(resto[++i]);
    } else if (arg === "--hasta") {
      opts.hasta = Number(resto[++i]);
    } else if (arg === "--fps") {
      opts.fps = Number(resto[++i]);
    } else if (arg === "--formato") {
      const fmt = resto[++i];
      if (fmt !== "mp4" && fmt !== "webm") {
        throw new Error(`Formato inválido: ${fmt}. Usa mp4 o webm.`);
      }
      opts.formato = fmt;
    } else if (arg === "--conservar-frames") {
      opts.conservarFrames = true;
    } else {
      throw new Error(`Argumento desconocido: ${arg}`);
    }
  }
  return opts;
}

function buscarEjecutablesChrome(): string[] {
  const candidatos: string[] = [];
  for (const bin of ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]) {
    if (fs.existsSync(bin)) candidatos.push(bin);
  }

  const cachePlaywright = path.join(os.homedir(), ".cache", "ms-playwright");
  if (fs.existsSync(cachePlaywright)) {
    const dirs = fs.readdirSync(cachePlaywright).sort().reverse();
    for (const dir of dirs) {
      if (dir.startsWith("chromium_headless_shell-")) {
        const exe = path.join(cachePlaywright, dir, "chrome-headless-shell-linux64", "chrome-headless-shell");
        if (fs.existsSync(exe)) candidatos.push(exe);
      } else if (dir.startsWith("chromium-")) {
        const exe = path.join(cachePlaywright, dir, "chrome-linux64", "chrome");
        if (fs.existsSync(exe)) candidatos.push(exe);
      }
    }
  }
  return candidatos;
}

async function lanzarNavegador(): Promise<Browser> {
  const args = [
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    "--use-gl=angle",
    "--use-angle=swiftshader",
  ];

  // Reutiliza Chrome/Chromium local antes que depender de descarga de Playwright.
  for (const executablePath of buscarEjecutablesChrome()) {
    try {
      return await chromium.launch({ headless: true, executablePath, args });
    } catch {
      // Intenta el siguiente candidato.
    }
  }
  return chromium.launch({ headless: true, args });
}

function ejecutarFfmpeg(ffmpegArgs: string[]) {
  const tieneFfmpegNativo = spawnSync("which", ["ffmpeg"], { stdio: "ignore" }).status === 0;
  const cmd = tieneFfmpegNativo ? "ffmpeg" : "flatpak";
  const args = tieneFfmpegNativo
    ? ffmpegArgs
    : ["run", "--command=ffmpeg", "org.blender.Blender", ...ffmpegArgs];

  const res = spawnSync(cmd, args, { stdio: "inherit" });
  if (res.status !== 0) {
    throw new Error(`FFmpeg falló con código ${res.status ?? "desconocido"}`);
  }
}

function compilarVideo(
  framesDir: string,
  salida: string,
  config: ConfigNormalizada,
  audioPath?: string,
) {
  const entradaPatron = path.join(framesDir, "frame_%04d.png");
  const args: string[] = [
    "-loglevel",
    "error",
    "-y",
    "-framerate",
    String(config.fps),
    "-i",
    entradaPatron,
  ];

  if (audioPath) {
    args.push("-i", audioPath);
  }

  if (config.formato === "webm") {
    args.push("-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-crf", String(config.crf), "-b:v", "0");
    if (audioPath) args.push("-c:a", "libopus", "-shortest");
  } else {
    args.push(
      "-c:v",
      "libx264",
      "-pix_fmt",
      "yuv420p",
      "-crf",
      String(config.crf),
      "-movflags",
      "+faststart",
    );
    if (audioPath) args.push("-c:a", "aac", "-shortest");
  }

  args.push(salida);
  ejecutarFfmpeg(args);
}

async function main() {
  const opts = parsearArgs(process.argv.slice(2));
  const { server, url, proyecto } = await iniciarServidorProyecto(opts.rutaProyecto, 0);
  let browser: Browser | undefined;

  try {
    browser = await lanzarNavegador();
    const context = await browser.newContext({
      viewport: { width: CONFIG_DEFECTO.ancho, height: CONFIG_DEFECTO.alto },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();

    const errores: string[] = [];
    page.on("pageerror", (err) => errores.push(err.message));
    page.on("response", (res) => {
      if (res.status() >= 400) {
        errores.push(`HTTP ${res.status()} en ${res.url()}`);
      }
    });
    page.on("console", (msg) => {
      if (msg.type() === "error" && !msg.text().startsWith("Failed to load resource:")) {
        errores.push(msg.text());
      }
    });

    await page.goto(`${url}?render=1`, { waitUntil: "networkidle" });

    const config: ConfigNormalizada = await page.evaluate(() => {
      const win = window as unknown as { __obtenerConfig?: () => ConfigNormalizada };
      return win.__obtenerConfig ? win.__obtenerConfig() : null;
    }) ?? { ...CONFIG_DEFECTO };

    if (opts.fps) config.fps = opts.fps;
    if (opts.formato) config.formato = opts.formato;

    await page.setViewportSize({ width: config.ancho, height: config.alto });

    const renderDir = path.join(proyecto.proyectoDir, "render");
    fs.mkdirSync(renderDir, { recursive: true });

    const renderizarCuadro = async (cuadro: number, destinoPng: string) => {
      await page.evaluate(async (n) => {
        const win = window as unknown as {
          __renderFrame?: (frame: number) => Promise<unknown>;
        };
        if (!win.__renderFrame) {
          throw new Error("La página no expone window.__renderFrame(frameNumber).");
        }
        await win.__renderFrame(n);
      }, cuadro);
      await page.screenshot({ path: destinoPng, type: "png" });
      if (errores.length > 0) {
        throw new Error(`Errores en navegador al renderizar cuadro ${cuadro}:\n${errores.join("\n")}`);
      }
    };

    if (opts.cuadros && opts.cuadros.length > 0) {
      for (const n of opts.cuadros) {
        const destino = path.join(renderDir, `cuadro-${n}.png`);
        await renderizarCuadro(n, destino);
        console.log(`Guardado ${path.relative(process.cwd(), destino)}`);
      }
      return;
    }

    const totalFrames = Math.max(1, Math.round(config.fps * config.segundos));
    const desde = Math.max(0, opts.desde ?? 0);
    const hasta = Math.min(totalFrames - 1, opts.hasta ?? totalFrames - 1);

    const framesDir = path.join(renderDir, "frames");
    fs.rmSync(framesDir, { recursive: true, force: true });
    fs.mkdirSync(framesDir, { recursive: true });

    let idx = 1;
    for (let f = desde; f <= hasta; f++) {
      const archivo = path.join(framesDir, `frame_${String(idx).padStart(4, "0")}.png`);
      await renderizarCuadro(f, archivo);
      idx++;
    }

    const audioPath = config.audio
      ? path.resolve(proyecto.proyectoDir, config.audio)
      : undefined;
    if (audioPath && !fs.existsSync(audioPath)) {
      throw new Error(`No existe el archivo de audio configurado: ${audioPath}`);
    }

    const salida = path.join(renderDir, `video.${config.formato}`);
    compilarVideo(framesDir, salida, config, audioPath);

    if (!opts.conservarFrames) {
      fs.rmSync(framesDir, { recursive: true, force: true });
    }
    console.log(`Video generado: ${path.relative(process.cwd(), salida)}`);
  } finally {
    await browser?.close();
    await server.close();
  }
}

main().catch((err) => {
  console.error(err instanceof Error ? err.message : err);
  process.exit(1);
});
