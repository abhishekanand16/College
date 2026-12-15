import { mkdir, readFile, writeFile } from "node:fs/promises";

const project = new URL("../", import.meta.url);
const source = new URL("src/", project);
const files = ["index.html", "styles.css", "simulator.js", "app.js"];
const [page, css, simulation, ui] = await Promise.all(files.map(file => readFile(new URL(file, source), "utf8")));

const replacements = [
  ['<link rel="stylesheet" href="styles.css">', "<style>\n" + css + "</style>"],
  ['<script src="simulator.js"></script>', "<script>\n" + simulation + "</script>"],
  ['<script src="app.js"></script>', "<script>\n" + ui + "</script>"],
];

let standalone = page;
for (const [marker, replacement] of replacements) {
  if (!standalone.includes(marker)) throw new Error("Missing build marker " + marker);
  standalone = standalone.replace(marker, () => replacement);
}

await mkdir(new URL("dist/", project), { recursive: true });
await Promise.all([
  writeFile(new URL("dist/index.html", project), standalone),
  writeFile(new URL("Mesh_Failover_Lab.html", project), standalone),
]);
