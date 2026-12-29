// Makes components/us-shapes.json: the outline and inner state borders of the lower 48, as SVG paths.
// node make-us-shapes.mjs <us-atlas 3.0.1 folder> <topojson-client 3.1.0 folder>
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
const [atlas, client] = process.argv.slice(2), { merge, mesh } = createRequire(import.meta.url)(`${client}/dist/topojson-client.js`);
const us = JSON.parse(readFileSync(`${atlas}/states-albers-10m.json`)), all = us.objects.states;
const states = { ...all, geometries: all.geometries.filter((s) => +s.id <= 56 && s.id !== "02" && s.id !== "15") };
const line = (points, close) => { let last = ""; const out = []; for (const [x, y] of points) { const p = `${+x.toFixed(1)},${+y.toFixed(1)}`; if (p !== last) out.push(p); last = p; } return `M${out.join("L")}${close ? "Z" : ""}`; };
const outline = merge(us, states.geometries).coordinates.flat().map((r) => line(r, true)).join("");
const borders = mesh(us, states, (a, b) => a !== b).coordinates.map((r) => line(r)).join("");
writeFileSync(new URL("../components/us-shapes.json", import.meta.url), JSON.stringify({ width: 975, height: 610, outline, borders }));
console.log(states.geometries.length, "states,", outline.length + borders.length, "characters");
