// Genera Informe-Tecnico-Sudoku-Grupo4.pdf a partir de informe.html con Chrome sin interfaz.
// Uso (desde la raíz del repositorio):  node docs/informe/generar_pdf.mjs
// Si se agrega docs/informe/logo-uth.png, basta con volver a ejecutarlo.
import { spawn } from "node:child_process";
import { writeFileSync, mkdtempSync, existsSync, rmSync } from "node:fs";
import { join, dirname } from "node:path";
import { tmpdir } from "node:os";
import { pathToFileURL, fileURLToPath } from "node:url";

const dir = dirname(fileURLToPath(import.meta.url));
const salida = join(dir, "Informe-Tecnico-Sudoku-Grupo4.pdf");
const candidatos = [
  process.env.CHROME,
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
].filter(Boolean);
const ejecutable = candidatos.find((c) => existsSync(c));
if (!ejecutable) throw new Error("No se encontró Chrome/Edge; defina la variable CHROME");

const PUERTO = 9335;
const perfil = mkdtempSync(join(tmpdir(), "informe-"));
const chrome = spawn(ejecutable, [
  "--headless=new", `--remote-debugging-port=${PUERTO}`, "--no-first-run",
  "--allow-file-access-from-files", `--user-data-dir=${perfil}`, "about:blank",
], { stdio: "ignore" });
const esperar = (ms) => new Promise((r) => setTimeout(r, ms));

let pagina;
for (let i = 0; i < 60 && !pagina; i++) {
  try { pagina = (await (await fetch(`http://127.0.0.1:${PUERTO}/json`)).json()).find((x) => x.type === "page"); }
  catch { await esperar(250); }
}
const ws = new WebSocket(pagina.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r));
let id = 0; const pendientes = new Map();
ws.addEventListener("message", (e) => {
  const m = JSON.parse(e.data);
  if (pendientes.has(m.id)) { pendientes.get(m.id)(m); pendientes.delete(m.id); }
});
const cdp = (method, params = {}) => new Promise((r) => {
  const n = ++id; pendientes.set(n, r); ws.send(JSON.stringify({ id: n, method, params }));
});

await cdp("Page.enable");
await cdp("Page.navigate", { url: pathToFileURL(join(dir, "informe.html")).href });
await esperar(2500); // imágenes y fuentes locales

const pie = `<div style="width:100%;font:8px Georgia,serif;color:#666;padding:0 20mm;display:flex;justify-content:space-between">
  <span>Proyecto 4 · Sudoku web · Grupo 4 · UTH</span>
  <span>Página <span class="pageNumber"></span> de <span class="totalPages"></span></span></div>`;
const r = await cdp("Page.printToPDF", {
  printBackground: true,
  preferCSSPageSize: true,
  displayHeaderFooter: true,
  headerTemplate: "<span></span>",
  footerTemplate: pie,
});
if (!r.result) throw new Error(JSON.stringify(r.error));
writeFileSync(salida, Buffer.from(r.result.data, "base64"));
ws.close(); chrome.kill();
await esperar(500);
try { rmSync(perfil, { recursive: true, force: true }); } catch {}
console.log("PDF generado:", salida);
process.exit(0);
