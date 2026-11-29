import { iniciarServidorProyecto } from "./servidor";

const rutaProyecto = process.argv[2];
if (!rutaProyecto) {
  console.error("Uso: bun run preview <carpeta-proyecto> [puerto] [host]");
  process.exit(1);
}

const puerto = Number(process.argv[3] ?? 5173);
const host = process.argv[4] ?? process.env.HOST ?? "0.0.0.0";
const { server, url, proyecto } = await iniciarServidorProyecto(rutaProyecto, puerto, host);

console.log(`Preview activo para: ${proyecto.proyectoDir}`);
console.log(`Abre en el navegador (local): ${url}`);
const pagina = proyecto.tieneIndexHtml ? "" : "/visor.html";
const urlsRed = (server.resolvedUrls?.network ?? []).map(
  (u) => `${u.replace(/\/$/, "")}${pagina}`,
);
for (const urlRed of urlsRed) {
  console.log(`Abre en el navegador (red):   ${urlRed}`);
}
console.log("Atajos: Espacio = play/pausa · ←/→ = cuadro anterior/siguiente · Ctrl+C para salir");

const cerrar = async () => {
  await server.close();
  process.exit(0);
};

process.on("SIGINT", () => void cerrar());
process.on("SIGTERM", () => void cerrar());
