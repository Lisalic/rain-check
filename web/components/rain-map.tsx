"use client";
import { useEffect, useRef, useState } from "react";
import { project, unproject } from "@/components/geo";
import { PLACES, pct } from "@/components/lib";
import us from "@/components/us-shapes.json";

export type Cells = [number, number, number, number][];
const RAMP = [[238, 243, 236], [196, 220, 238], [148, 190, 230], [98, 156, 217], [51, 118, 197], [27, 80, 160], [15, 45, 107]], EDGE = [0.05, 0.1, 0.15, 0.2, 0.3, 0.4], rgb = (c: number[]) => `rgb(${c})`;
const STEP = 0.75, LON = -124.5, LAT = 25, NX = 78, NY = 33, S = 2, W = us.width, TOP = 8, H = 600, SHOWN = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11"];
const SIDE: Record<string, "end" | "start"> = { "New York, NY": "end", "Boston, MA": "end" };

/** Rain chance and its error on a full grid. Points outside the country take the mean of their neighbours, so the coast has something to blend with. */
export function grid(cells: Cells) {
  const g = [new Float32Array(NX * NY).fill(NaN), new Float32Array(NX * NY).fill(NaN)];
  for (const [lat, lon, p, se] of cells) { const k = Math.round((lat - LAT) / STEP) * NX + Math.round((lon - LON) / STEP); g[0][k] = p; g[1][k] = se; }
  return g.map((a) => { for (let n = 0; n < 5; n++) { const old = a.slice(); for (let y = 0; y < NY; y++) for (let x = 0; x < NX; x++) { if (!Number.isNaN(old[y * NX + x])) continue; let s = 0, c = 0; for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) { const X = x + i, Y = y + j; if (X < 0 || Y < 0 || X >= NX || Y >= NY) continue; const v = old[Y * NX + X]; if (!Number.isNaN(v)) { s += v; c++; } } if (c) a[y * NX + x] = s / c; } } return a; });
}
export function at(g: Float32Array, lat: number, lon: number) {
  const x = Math.min(Math.max((lon - LON) / STEP, 0), NX - 1.001), y = Math.min(Math.max((lat - LAT) / STEP, 0), NY - 1.001), i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, k = j * NX + i;
  return (g[k] * (1 - u) + g[k + 1] * u) * (1 - v) + (g[k + NX] * (1 - u) + g[k + NX + 1] * u) * v;
}


export type Spot = { place: string; lat: number; lon: number };
/** The chance of rain as a picture. A click, a tap or the arrow keys choose a point. */
export function RainMap({ cells, g, spot, label, onPick }: { cells: Cells; g: Float32Array; spot: Spot; label: string; onPick: (lat: number, lon: number) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null), land = useRef<{ px: Uint32Array; k: Uint16Array; w: Float32Array } | null>(null), [wide, setWide] = useState(true);
  const [dragging, setDragging] = useState(false), [kbFocus, setKbFocus] = useState(false);
  const drag = useRef<{ id: number; dx: number; dy: number } | null>(null), usedPointer = useRef(false);
  useEffect(() => { const m = matchMedia("(min-width: 700px)"), f = () => setWide(m.matches); f(); m.addEventListener("change", f); return () => m.removeEventListener("change", f); }, []);
  useEffect(() => {
    const c = canvas.current?.getContext("2d");
    if (!c) return;
    const w = W * S, h = H * S;
    if (!land.current) { // which pixels are land, and how much each of the four nearest grid points counts there
      c.setTransform(S, 0, 0, S, 0, -TOP * S); c.fill(new Path2D(us.outline)); c.setTransform(1, 0, 0, 1, 0, 0);
      const a = c.getImageData(0, 0, w, h).data, px: number[] = [], k: number[] = [], ws: number[] = [];
      for (let i = 0; i < w * h; i++) { if (!a[4 * i + 3]) continue; const [lat, lon] = unproject((i % w) / S, Math.floor(i / w) / S + TOP), x = Math.min(Math.max((lon - LON) / STEP, 0), NX - 1.001), y = Math.min(Math.max((lat - LAT) / STEP, 0), NY - 1.001), I = Math.floor(x), J = Math.floor(y); px.push(i); k.push(J * NX + I); ws.push(x - I, y - J); }
      land.current = { px: Uint32Array.from(px), k: Uint16Array.from(k), w: Float32Array.from(ws) };
    }
    const { px, k, w: q } = land.current, image = c.createImageData(w, h), out = new Uint32Array(image.data.buffer), P = g, packed = RAMP.map(([r, gr, b]) => (255 << 24) | (b << 16) | (gr << 8) | r);
    for (let i = 0; i < px.length; i++) { const n = k[i], u = q[2 * i], v = q[2 * i + 1], p = (P[n] * (1 - u) + P[n + 1] * u) * (1 - v) + (P[n + NX] * (1 - u) + P[n + NX + 1] * u) * v; let b = 0; while (b < 6 && p >= EDGE[b]) b++; out[px[i]] = packed[b]; }
    c.putImageData(image, 0, 0);
  }, [g]);
  const [sx, sy] = project(spot.lat, spot.lon);
  const go = (X: number, Y: number) => { const [lat, lon] = unproject(X, Y); if (cells.some(([a, o]) => Math.abs(a - lat) < STEP && Math.abs(o - lon) < STEP)) onPick(+lat.toFixed(2), +lon.toFixed(2)); };
  const svgPt = (e: React.PointerEvent<SVGSVGElement>) => { const b = e.currentTarget.getBoundingClientRect(); return [((e.clientX - b.left) / b.width) * W, ((e.clientY - b.top) / b.height) * H + TOP] as const; };
  const down = (e: React.PointerEvent<SVGSVGElement>) => {
    if (e.button !== 0 && e.pointerType === "mouse") return;
    usedPointer.current = true;
    setKbFocus(false);
    const [X, Y] = svgPt(e), onPin = !!(e.target as Element).closest?.(".drop");
    const dx = onPin ? sx - X : 0, dy = onPin ? sy - Y : 0;
    drag.current = { id: e.pointerId, dx, dy };
    setDragging(true);
    e.currentTarget.setPointerCapture(e.pointerId);
    if (!onPin) go(X, Y);
  };
  const move = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!drag.current || drag.current.id !== e.pointerId) return;
    const [X, Y] = svgPt(e);
    go(X + drag.current.dx, Y + drag.current.dy);
  };
  const up = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!drag.current || drag.current.id !== e.pointerId) return;
    if (e.currentTarget.hasPointerCapture(e.pointerId)) e.currentTarget.releasePointerCapture(e.pointerId);
    drag.current = null;
    setDragging(false);
  };
  const key = (e: React.KeyboardEvent) => { const d = ({ ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, -12], ArrowDown: [0, 12] } as Record<string, number[]>)[e.key]; if (d) { e.preventDefault(); setKbFocus(true); go(sx + d[0], sy + d[1]); } };
  return (
    <div className="map" style={{ "--halo": "#ffffffd9" } as React.CSSProperties}>
      <canvas ref={canvas} width={W * S} height={H * S} aria-hidden="true" />
      <svg className={`${dragging ? "dragging" : ""} ${kbFocus ? "kb-focus" : ""}`.trim() || undefined} viewBox={`0 ${TOP} ${W} ${H}`} role="application" tabIndex={0} aria-label={`${label} Arrow keys move the pin, or click and drag.`}
        onFocus={() => { if (!usedPointer.current) setKbFocus(true); }} onBlur={() => { usedPointer.current = false; setKbFocus(false); }}
        onKeyDown={key} onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
        style={{ "--t": wide ? "15px" : "29px" } as React.CSSProperties}>
        <path d={us.borders} fill="none" stroke="#0d1a20" strokeOpacity={0.3} strokeWidth={wide ? 0.9 : 1.6} strokeLinejoin="round" /><path d={us.outline} fill="none" stroke="#10232b" strokeWidth={wide ? 1.1 : 2} strokeLinejoin="round" />
        {SHOWN.filter((i) => wide || +i < 7).map((i) => { const [n, lat, lon] = PLACES[+i], [x, y] = project(lat, lon), end = SIDE[n] === "end" || (!wide && (x > 800 || n === "Chicago, IL")), here = spot.place === i, gap = (wide ? 8 : 14) + (here ? (wide ? 6 : 10) : 0); return <g key={i} style={{ "--ink": "#0d1a20" } as React.CSSProperties}>{!here && <circle cx={x} cy={y} r={wide ? 3 : 6} fill="#0d1a20" stroke="#fff" strokeWidth={wide ? 1.2 : 2.4} />}<text x={x + (end ? -1 : 1) * gap} y={y + (wide ? 5 : 10)} textAnchor={end ? "end" : "start"}>{n.split(",")[0]}</text></g>; })}
        <g className={dragging ? "drop dragging" : "drop"} style={{ transform: `translate(${sx}px, ${sy}px) scale(${wide ? 1 : 1.9})` }}><path d="M0 0C-5-12-15-19-15-31a15 15 0 0 1 30 0c0 12-10 19-15 31z" fill="#ffd02e" stroke="#16190c" strokeWidth={2.5} strokeLinejoin="round" /><circle cy={-31} r={5} fill="#16190c" /></g>
      </svg>
    </div>
  );
}
export const Key = () => <div className="key" role="img" aria-label="Colours run from 0% of days, pale, to 40% and more, dark">{RAMP.map((c, i) => <span key={i}><i style={{ background: rgb(c), boxShadow: i ? undefined : "inset 0 0 0 1px var(--axis)" }} />{i === 0 ? "0%" : pct(EDGE[i - 1])}{i === 6 ? "+" : ""}</span>)}</div>;
