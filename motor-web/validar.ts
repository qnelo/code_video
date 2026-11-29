import Anthropic from "@anthropic-ai/sdk";
import { GoogleGenAI } from "@google/genai";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { REPO_ROOT } from "./servidor";

type Proveedor = "auto" | "anthropic" | "gemini" | "agy";

interface OpcionesValidar {
  rutaProyecto: string;
  objetivo: string;
  imagen?: string;
  proveedor: Proveedor;
  modelo?: string;
}

interface ResultadoValidacion {
  aprobado: boolean;
  resumen: string;
  problemas: string[];
  sugerencias: string[];
}

function parsearArgs(argv: string[]): OpcionesValidar {
  const [rutaProyecto, ...resto] = argv;
  if (!rutaProyecto) {
    console.error(
      'Uso: bun run validar <carpeta-proyecto> --objetivo "Descripción visual esperada" [--imagen render/hoja.png] [--proveedor auto|anthropic|gemini|agy] [--modelo ID]',
    );
    process.exit(1);
  }

  let objetivo = "";
  let imagen: string | undefined;
  let proveedor: Proveedor = "auto";
  let modelo: string | undefined;

  for (let i = 0; i < resto.length; i++) {
    const arg = resto[i];
    if (arg === "--objetivo") objetivo = resto[++i] ?? "";
    else if (arg === "--imagen") imagen = resto[++i];
    else if (arg === "--proveedor") proveedor = (resto[++i] as Proveedor) ?? "auto";
    else if (arg === "--modelo") modelo = resto[++i];
    else throw new Error(`Argumento desconocido: ${arg}`);
  }

  if (!objetivo) {
    throw new Error('Debes indicar qué validar con --objetivo "..."');
  }
  return { rutaProyecto, objetivo, imagen, proveedor, modelo };
}

function resolverImagen(proyectoDir: string, imagenOpt?: string): string {
  if (imagenOpt) {
    const abs = path.isAbsolute(imagenOpt) ? imagenOpt : path.resolve(proyectoDir, imagenOpt);
    if (!fs.existsSync(abs)) throw new Error(`No existe la imagen: ${abs}`);
    return abs;
  }

  const renderDir = path.join(proyectoDir, "render");
  const hoja = path.join(renderDir, "hoja.png");
  if (fs.existsSync(hoja)) return hoja;

  const cuadros = fs.existsSync(renderDir)
    ? fs
        .readdirSync(renderDir)
        .filter((f) => /^cuadro-\d+\.png$/.test(f))
        .sort((a, b) => Number(a.match(/\d+/)![0]) - Number(b.match(/\d+/)![0]))
        .map((f) => path.join(renderDir, f))
    : [];

  if (cuadros.length === 0) {
    throw new Error(
      `No hay hoja.png ni cuadro-*.png en ${renderDir}. Genera cuadros primero con ./render.sh ... --cuadro 0,30,60,90`,
    );
  }
  if (cuadros.length === 1) return cuadros[0];

  const hojaScript = path.join(REPO_ROOT, "hoja.sh");
  const res = spawnSync(hojaScript, [hoja, ...cuadros], { stdio: "inherit" });
  if (res.status !== 0) throw new Error("Falló ./hoja.sh al armar la hoja de contacto.");
  return hoja;
}

function resolverProveedor(solicitado: Proveedor): Exclude<Proveedor, "auto"> {
  if (solicitado !== "auto") return solicitado;
  if (process.env.ANTHROPIC_API_KEY) return "anthropic";
  if (process.env.GEMINI_API_KEY || process.env.GOOGLE_API_KEY) return "gemini";
  if (spawnSync("which", ["agy"], { stdio: "ignore" }).status === 0) return "agy";
  throw new Error(
    "No hay proveedor disponible: define ANTHROPIC_API_KEY, GEMINI_API_KEY/GOOGLE_API_KEY, o instala agy.",
  );
}

function construirPrompt(objetivo: string): string {
  return [
    "Eres un revisor visual de animaciones generadas por código.",
    `Objetivo visual esperado: ${objetivo}`,
    "Inspecciona la imagen (puede ser un cuadro único o una hoja de contacto de 3 columnas en orden cronológico).",
    "Responde ÚNICAMENTE con JSON válido con esta forma exacta:",
    '{"aprobado": boolean, "resumen": string, "problemas": string[], "sugerencias": string[]}',
  ].join("\n");
}

function extraerJson(texto: string): ResultadoValidacion {
  const limpio = texto.trim().replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "");
  const inicio = limpio.indexOf("{");
  const fin = limpio.lastIndexOf("}");
  if (inicio === -1 || fin === -1) {
    throw new Error(`El modelo no devolvió JSON:\n${texto}`);
  }
  return JSON.parse(limpio.slice(inicio, fin + 1)) as ResultadoValidacion;
}

async function validarConAnthropic(
  imagenPath: string,
  prompt: string,
  modelo = "claude-sonnet-4-20250514",
): Promise<string> {
  const client = new Anthropic();
  const base64 = fs.readFileSync(imagenPath).toString("base64");
  const msg = await client.messages.create({
    model: modelo,
    max_tokens: 1024,
    messages: [
      {
        role: "user",
        content: [
          {
            type: "image",
            source: { type: "base64", media_type: "image/png", data: base64 },
          },
          { type: "text", text: prompt },
        ],
      },
    ],
  });
  return msg.content
    .filter((b) => b.type === "text")
    .map((b) => b.text)
    .join("\n");
}

async function validarConGemini(
  imagenPath: string,
  prompt: string,
  modelo = "gemini-2.5-flash",
): Promise<string> {
  const apiKey = process.env.GEMINI_API_KEY ?? process.env.GOOGLE_API_KEY;
  if (!apiKey) throw new Error("Falta GEMINI_API_KEY o GOOGLE_API_KEY.");
  const ai = new GoogleGenAI({ apiKey });
  const base64 = fs.readFileSync(imagenPath).toString("base64");
  const res = await ai.models.generateContent({
    model: modelo,
    contents: [
      { inlineData: { mimeType: "image/png", data: base64 } },
      prompt,
    ],
  });
  return res.text ?? "";
}

function validarConAgy(imagenPath: string, prompt: string, modelo?: string): string {
  const args = [
    "--print",
    "--output-format",
    "text",
    ...(modelo ? ["--model", modelo] : []),
    `${prompt}\n\nLee y evalúa el archivo de imagen en: ${imagenPath}`,
  ];
  const res = spawnSync("agy", args, { encoding: "utf8" });
  if (res.status !== 0) {
    throw new Error(`agy falló (${res.status}): ${res.stderr || res.stdout}`);
  }
  return res.stdout;
}

async function main() {
  const opts = parsearArgs(process.argv.slice(2));
  const proyectoDir = path.resolve(opts.rutaProyecto);
  const imagenPath = resolverImagen(proyectoDir, opts.imagen);
  const proveedor = resolverProveedor(opts.proveedor);
  const prompt = construirPrompt(opts.objetivo);

  let salidaCruda: string;
  if (proveedor === "anthropic") {
    salidaCruda = await validarConAnthropic(imagenPath, prompt, opts.modelo);
  } else if (proveedor === "gemini") {
    salidaCruda = await validarConGemini(imagenPath, prompt, opts.modelo);
  } else {
    salidaCruda = validarConAgy(imagenPath, prompt, opts.modelo);
  }

  const resultado = extraerJson(salidaCruda);
  console.log(JSON.stringify({ proveedor, imagen: imagenPath, ...resultado }, null, 2));
  if (!resultado.aprobado) process.exit(2);
}

main().catch((err) => {
  console.error(err instanceof Error ? err.message : err);
  process.exit(1);
});
