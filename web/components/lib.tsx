"use client";
import { useEffect, useRef, useState } from "react";

export const money = (cents: number, digits = 0) => (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: digits, minimumFractionDigits: digits });
export const short = (dollars: number) => { const a = Math.abs(dollars); const s = a >= 1e9 ? `${(a / 1e9).toFixed(1)}B` : a >= 1e6 ? `${(a / 1e6).toFixed(a >= 1e7 ? 0 : 1)}M` : a >= 1e3 ? `${Math.round(a / 1e3)}k` : `${Math.round(a)}`; return `${dollars < 0 ? "-" : ""}$${s}`; };
export const pct = (x: number, d = 0) => `${(100 * x).toFixed(d)}%`;
export const day = (iso: string, o: Intl.DateTimeFormatOptions = { weekday: "short", month: "short", day: "numeric", year: "numeric" }) => new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", { ...o, timeZone: "UTC" });
/** The date on this computer, some days from now. */
export const ahead = (days: number) => { const d = new Date(); d.setDate(d.getDate() + days); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
export const PLACES: [string, number, number][] = [["Austin, TX", 30.27, -97.74], ["New York, NY", 40.71, -74.0], ["Los Angeles, CA", 34.05, -118.24], ["Chicago, IL", 41.88, -87.63], ["Miami, FL", 25.76, -80.19], ["Seattle, WA", 47.61, -122.33], ["Denver, CO", 39.74, -104.99], ["Atlanta, GA", 33.75, -84.39], ["Boston, MA", 42.36, -71.06], ["Nashville, TN", 36.16, -86.78], ["Phoenix, AZ", 33.45, -112.07], ["Minneapolis, MN", 44.98, -93.27]];
export const coords = (lat: number, lon: number) => `${Math.abs(lat).toFixed(2)}° ${lat < 0 ? "S" : "N"}, ${Math.abs(lon).toFixed(2)}° ${lon < 0 ? "W" : "E"}`;

/** Reads an answer. If the quote service is down, the web server answers with something that is not JSON. */
export async function answer(r: Response) {
  const j = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof j?.detail === "string" ? j.detail : r.status >= 500 ? "Service not answering" : r.status === 422 ? "Contiguous US only" : `error ${r.status}`);
  return j;
}

export function useApi<T>(path: string): { data?: T; error?: string } {
  const [state, set] = useState<{ data?: T; error?: string }>({});
  useEffect(() => {
    let on = true;
    fetch(path).then(answer)
      .then((data) => on && set({ data }), (e) => on && set((s) => ({ ...s, error: String(e.message ?? e) })));
    return () => { on = false; };
  }, [path]);
  return state;
}

export const Wait = ({ error }: { error?: string }) => <div className="wait">{error ? <p className="error" role="alert">{error}</p> : <p className="fine" role="status">Loading</p>}</div>;
export const Head = ({ title, children }: { title: string; children?: React.ReactNode }) => <div className="head"><h1>{title}</h1>{children && <p className="lead">{children}</p>}</div>;
export const Exact = ({ name = "Exact numbers", min, children }: { name?: string; min?: number; children: React.ReactNode }) => <details><summary>{name}</summary><div className="scroll" tabIndex={0} role="region" aria-label={name} style={{ "--min": min ? `${min}px` : undefined } as React.CSSProperties}>{children}</div></details>;

/** A fixed shuffle, so that long bars are scattered and stay in place when their number changes. */
const shuffled = (n: number) => { const a = Array.from({ length: n }, (_, i) => i); let s = 7; for (let i = n - 1; i > 0; i--) { s = (s * 16807) % 2147483647; const j = s % (i + 1); [a[i], a[j]] = [a[j], a[i]]; } const rank: number[] = []; a.forEach((v, i) => { rank[v] = i; }); return rank; };
const RANKS: Record<number, number[]> = {};
/** The barcode made of rain: `total` hanging bars, `hits` of them long. A part of a hit is a bar of part length. `long` names the long ones instead. */
export function Bars({ total, hits = 0, long, label, height = 46, extra }: { total: number; hits?: number; long?: boolean[]; label: string; height?: number; extra?: boolean }) {
  const rank = extra ? Array.from({ length: total }, (_, i) => total - 1 - i) : (RANKS[total] ??= shuffled(total)), rows = Math.ceil(total / 100), per = Math.min(total, 100);
  const size = rows > 1 ? 100 : per;
  return (
    <div className={rows > 1 && !extra ? "bars wide" : "bars"} role="img" aria-label={label} style={{ "--h": `${height}px` } as React.CSSProperties}>
      {(rows > 1 && !extra ? Array.from({ length: rows }, (_, r) => r) : [0]).map((r) => (
        <svg key={r} viewBox={`0 0 ${(extra ? total : size) * 3} 10`} preserveAspectRatio="none" aria-hidden="true">
          {Array.from({ length: extra ? total : size }, (_, i) => { const k = r * 100 + i, h = long ? +!!long[k] : Math.min(Math.max(hits - rank[k], 0), 1); return <rect key={i} x={i * 3 + (total < 60 ? 1 : 0.6)} width={total < 60 ? 1 : 1.8} height={10} fill="currentColor" opacity={h ? 1 : 0.34} style={{ transform: `scaleY(${0.38 + 0.62 * h})`, "--d": `${(i % 23) * 9}ms` } as React.CSSProperties} />; })}
        </svg>
      ))}
    </div>
  );
}

export type Mark = { at: number; color: string; ring?: boolean };
/** Rows of dots or bars on one shared scale, with an optional named line. */
export function Rows({ rows, from, to, refAt, refName, ticks, format }: { rows: { name: string; value: string; strong?: boolean; bar?: Mark; dots?: Mark[]; span?: [number, number, string] }[]; from: number; to: number; refAt?: number; refName?: string; ticks: number[]; format: (v: number) => string }) {
  const x = (v: number) => `${(100 * (v - from)) / (to - from)}%`;
  return (
    <div>
      <div className="scale" aria-hidden="true"><i /><div className="track">{ticks.map((t) => <span key={t} style={{ left: x(t) }}>{format(t)}</span>)}{refName && refAt !== undefined && <span className="named" style={{ left: x(refAt) }}>{refName}</span>}</div></div>
      <div className="rows">{rows.map((r) => (
        <div className={r.strong ? "row strong" : "row"} key={r.name}><span>{r.name}</span>
          <div className="track" aria-hidden="true">
            {r.bar && <i className="bar" style={{ width: x(r.bar.at), background: r.bar.color }} />}
            {refAt !== undefined && <i className="ref" style={{ left: x(refAt) }} />}
            {r.span && <i className="span" style={{ left: x(r.span[0]), width: `calc(${x(r.span[1])} - ${x(r.span[0])})`, background: r.span[2] }} />}
            {r.dots?.map((d, i) => <i key={i} className={d.ring ? "dot ring" : "dot"} style={{ left: x(d.at), background: d.ring ? undefined : d.color, borderColor: d.color }} />)}
          </div><span className="val">{r.value}</span></div>
      ))}</div>
    </div>
  );
}

export type Series = { name: string; color: string; points: [number, number][]; dots?: boolean };
/** Line chart with one axis. Pointing at it, or the arrow keys, read out every series. */
export function Lines({ series, x, y, height = 320, zero, diagonal, label, below, long }: { series: Series[]; x: (v: number) => string; y: (v: number) => string; height?: number; zero?: boolean; diagonal?: boolean; label: string; below?: string; long?: boolean }) {
  const [at, setAt] = useState<number | null>(null), [W, setW] = useState(960), box = useRef<HTMLDivElement>(null);
  useEffect(() => { const watch = new ResizeObserver(([e]) => setW(long && e.contentRect.width < 560 ? 900 : e.contentRect.width)); if (box.current) watch.observe(box.current); return () => watch.disconnect(); }, []);
  const L = 58, R = 12, T = 12, B = 30, H = height, all = series.flatMap((s) => s.points);
  if (!all.length) return <p className="fine">Choose at least one insurer.</p>;
  const xs = [...new Set(all.map((p) => p[0]))].sort((a, b) => a - b), x0 = diagonal ? 0 : xs[0], x1 = xs[xs.length - 1] || 1;
  let lo = Math.min(...all.map((p) => p[1])), hi = Math.max(...all.map((p) => p[1]));
  if (zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
  if (hi === lo) hi = lo + 1;
  const step = [1, 2, 2.5, 5, 10].map((m) => m * 10 ** Math.floor(Math.log10((hi - lo) / 4))).find((s) => (hi - lo) / s <= 5) ?? (hi - lo) / 4;
  lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
  const px = (v: number) => L + ((v - x0) / (x1 - x0 || 1)) * (W - L - R), py = (v: number) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  const ticks = Array.from({ length: Math.round((hi - lo) / step) + 1 }, (_, i) => lo + i * step);
  const near = (v: number) => xs.reduce((a, c) => (Math.abs(c - v) < Math.abs(a - v) ? c : a), xs[0]);
  const read = (v: number) => series.map((s) => ({ s, p: s.points.find((q) => q[0] === v) })).filter((r) => r.p);
  const move = (e: React.KeyboardEvent) => {
    const i = at === null ? -1 : xs.indexOf(near(at)), far = Math.max(1, Math.round(xs.length / 40));
    const to = e.key === "ArrowRight" ? i + far : e.key === "ArrowLeft" ? (i < 0 ? xs.length : i) - far : e.key === "Home" ? 0 : e.key === "End" ? xs.length - 1 : null;
    if (e.key === "Escape") setAt(null);
    if (to !== null) { e.preventDefault(); setAt(xs[Math.min(Math.max(to, 0), xs.length - 1)]); }
  };
  const seen = at === null ? [] : read(near(at)), spot = at === null ? 0 : px(near(at));
  return (
    <figure className={long ? "chart long" : "chart"} ref={box}>
      <svg height={H} role="img" aria-label={`${label}. Use the arrow keys to read values.`} tabIndex={0} onKeyDown={move} onBlur={() => setAt(null)} onPointerLeave={() => setAt(null)}
        onPointerMove={(e) => { const b = e.currentTarget.getBoundingClientRect(); setAt(near(x0 + ((e.clientX - b.left - L) / (W - L - R)) * (x1 - x0))); }}>
        {ticks.map((t) => <g key={t}><line x1={L} x2={W - R} y1={py(t)} y2={py(t)} stroke={Math.abs(t) < step / 1e6 ? "var(--ink)" : "var(--line)"} /><text x={L - 10} y={py(t) + 4} textAnchor="end">{y(t)}</text></g>)}
        {below && lo < 0 && <text x={L + 8} y={py(lo) - 9}>{below}</text>}
        {(diagonal ? ticks.filter((t) => t <= x1).map((t) => t / x1) : W < 560 ? [0, 0.5, 1] : [0, 0.25, 0.5, 0.75, 1]).map((f) => <text key={f} x={L + f * (W - L - R)} y={H - 7} textAnchor={f === 0 ? "start" : f === 1 ? "end" : "middle"}>{x(x0 + f * (x1 - x0))}</text>)}
        {diagonal && <line x1={px(Math.max(x0, lo))} y1={py(Math.max(x0, lo))} x2={px(Math.min(x1, hi))} y2={py(Math.min(x1, hi))} stroke="var(--ink-2)" strokeWidth={1.5} strokeDasharray="6 4" />}
        {series.map((s) => <g key={s.name}><polyline fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" points={s.points.map((p) => `${px(p[0]).toFixed(1)},${py(p[1]).toFixed(1)}`).join(" ")} />{s.dots && s.points.map((p) => <circle key={p[0]} cx={px(p[0])} cy={py(p[1])} r={5} fill={s.color} stroke="var(--ground)" strokeWidth={2} />)}</g>)}
        {at !== null && <line x1={spot} x2={spot} y1={T} y2={H - B} stroke="var(--ink)" />}
      </svg>
      {seen.length > 0 && <div className="tip" role="status" style={{ top: T, ...(spot > W / 2 ? { right: W - spot + 12 } : { left: spot + 12 }) }}>{x(near(at!))}{seen.map(({ s, p }) => <div key={s.name}><i style={{ background: s.color }} />{s.name}<b>{y(p![1])}</b></div>)}</div>}
    </figure>
  );
}
