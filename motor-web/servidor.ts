import fs from "node:fs";
import path from "node:path";
import { createServer, type ViteDevServer } from "vite";

export const MOTOR_DIR = path.dirname(new URL(import.meta.url).pathname);
export const REPO_ROOT = path.resolve(MOTOR_DIR, "..");

export interface ProyectoResuelto {
  proyectoDir: string;
  entradaEscena?: string;
  tieneIndexHtml: boolean;
}

export interface ServidorProyecto {
  server: ViteDevServer;
  url: string;
  proyecto: ProyectoResuelto;
}

/** Localiza la entrada de un proyecto web (escena.ts, escena.js o index.html). */
export function resolverProyectoWeb(rutaProyecto: string): ProyectoResuelto {
  const proyectoDir = path.resolve(rutaProyecto);
  if (!fs.existsSync(proyectoDir) || !fs.statSync(proyectoDir).isDirectory()) {
    throw new Error(`No existe la carpeta del proyecto: ${proyectoDir}`);
  }

  const candidatos = ["escena.ts", "escena.js", "escena.mts", "escena.mjs"];
  const entradaEscena = candidatos
    .map((nombre) => path.join(proyectoDir, nombre))
    .find((ruta) => fs.existsSync(ruta));

  const tieneIndexHtml = fs.existsSync(path.join(proyectoDir, "index.html"));

  if (!entradaEscena && !tieneIndexHtml) {
    throw new Error(
      `El proyecto ${proyectoDir} no tiene escena.ts, escena.js ni index.html`,
    );
  }

  return { proyectoDir, entradaEscena, tieneIndexHtml };
}

/** Inicia un servidor Vite configurado para servir el visor compartido o el index.html propio del proyecto. */
export async function iniciarServidorProyecto(
  rutaProyecto: string,
  puerto = 0,
  host = "127.0.0.1",
): Promise<ServidorProyecto> {
  const proyecto = resolverProyectoWeb(rutaProyecto);
  const alias: Record<string, string> = {};
  if (proyecto.entradaEscena) {
    alias["@proyecto"] = proyecto.entradaEscena;
  }

  const server = await createServer({
    configFile: false,
    root: proyecto.tieneIndexHtml ? proyecto.proyectoDir : MOTOR_DIR,
    resolve: { alias },
    server: {
      port: puerto,
      strictPort: false,
      host,
      allowedHosts: host === "127.0.0.1" ? undefined : true,
      fs: {
        allow: [REPO_ROOT, proyecto.proyectoDir],
      },
    },
    optimizeDeps: {
      include: ["three"],
    },
    logLevel: "silent",
  });

  await server.listen();
  const address = server.httpServer?.address();
  const portReal =
    typeof address === "object" && address !== null ? address.port : puerto;
  const pagina = proyecto.tieneIndexHtml ? "" : "/visor.html";
  const displayHost = host === "0.0.0.0" ? "127.0.0.1" : host;
  const url = `http://${displayHost}:${portReal}${pagina}`;

  return { server, url, proyecto };
}
