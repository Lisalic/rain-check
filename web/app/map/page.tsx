"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { DatePicker, Segments, Select } from "@/components/controls";
import { Bars, PLACES, Wait, ahead, answer, coords, day, money, pct } from "@/components/lib";
import { Key, RainMap, at, grid, type Cells, type Spot } from "@/components/rain-map";

const PARTS: [string, string, string][] = [["expected_payout", "Average payout", "var(--ink)"], ["model_uncertainty", "Uncertainty in the rain estimate", "var(--limits)"], ["distance", "Distance to the station", "var(--storms)"], ["capital", "Money held back for storms", "var(--model)"], ["crowding", "Busy day in this area", "var(--bad)"], ["expenses", "Expenses", "var(--axis)"]];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const plain = (s: string) => s.replace(/\bFld\b/, "Field").replace(/\bIntl\b/, "International").replace(/\bAp$/, "Airport");
const FIRST = 14, LAST = 540, yearDay = (iso: string) => Math.min(365, Math.round((Date.UTC(2025, +iso.slice(5, 7) - 1, +iso.slice(8, 10)) - Date.UTC(2025, 0, 0)) / 864e5));
/** The next date with this day of the year that can still be insured. */
const next = (n: number) => { const y = +ahead(FIRST).slice(0, 4), md = new Date(Date.UTC(2025, 0, n)).toISOString().slice(4, 10), a = `${y}${md}`; return a >= ahead(FIRST) ? a : `${y + 1}${md}`; };
const post = async (path: string, body: object) => answer(await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }));

export default function MapPage() {
  // The first date depends on today, so it is set in the browser and not in the built page.
  const [date, setDate] = useState(""), [spot, setSpot] = useState<Spot>({ place: "0", lat: PLACES[0][1], lon: PLACES[0][2] }), [rain, setRain] = useState("0.10"), [text, setText] = useState("20,000");
  const [all, setAll] = useState<Record<number, Cells>>({}), [mapError, setMapError] = useState(""), [playing, setPlaying] = useState(false);
  const [q, setQ] = useState<any>(null), [no, setNo] = useState(""), [busy, setBusy] = useState(true), [bought, setBought] = useState(""), [refused, setRefused] = useState("");
  const asked = useRef(new Set<number>()), last = useRef<Cells>(undefined), turn = useRef(0), first = useRef(true);
  useEffect(() => {
    const u = new URLSearchParams(location.search), lat = Number(u.get("lat")), lon = Number(u.get("lon")), d = u.get("date") ?? "";
    if (lat && lon) { const i = PLACES.findIndex((p) => p[1] === lat && p[2] === lon); setSpot({ place: i < 0 ? "other" : String(i), lat, lon }); }
    setDate(d >= ahead(FIRST) && d <= ahead(LAST) ? d : ahead(60));
  }, []);
  const n = date ? yearDay(date) : 0, bin = Math.min(Math.floor((n - 1) / 5), 72), have = all[bin];
  if (have) last.current = have;
  const cells = have ?? last.current, g = useMemo(() => (cells ? grid(cells)[0] : null), [cells]), amount = +text.replace(/,/g, "") || 0;
  useEffect(() => {
    if (!date || asked.current.has(bin)) return;
    const id = setTimeout(() => { asked.current.add(bin); fetch(`/api/map?day=${bin * 5 + 1}`).then(answer).then((d) => { setAll((a) => ({ ...a, [bin]: d.cells })); setMapError(""); }, (e) => { asked.current.delete(bin); setPlaying(false); setMapError(e.message); }); }, asked.current.size && !playing ? 70 : 0);
    return () => clearTimeout(id);
  }, [bin, playing, date]);
  useEffect(() => { if (!playing || !have) return; const id = setTimeout(() => setDate(next(n + 5 > 365 ? 1 : n + 5)), 130); return () => clearTimeout(id); }, [playing, have, n]);
  useEffect(() => {
    if (!date) return;
    const mine = ++turn.current; setBusy(true); setBought(""); setRefused("");
    if (playing) return;
    const id = setTimeout(async () => {
      try { const r = await post("/api/quote", { lat: spot.lat, lon: spot.lon, event_date: date, payout_cents: Math.round(amount * 100), threshold: rain }); if (mine === turn.current) { setQ(r); setNo(""); } }
      catch (e) { if (mine === turn.current) { setQ(null); setNo((e as Error).message); } }
      if (mine === turn.current) setBusy(false);
    }, first.current ? 0 : 320);
    first.current = false;
    return () => clearTimeout(id);
  }, [date, spot, amount, rain, playing]);
  async function buy() { setRefused(""); const mine = turn.current; try { const { policy_id } = await post("/api/buy", { quote_id: q.id }); if (mine === turn.current) setBought(policy_id); } catch (e) { if (mine === turn.current) setRefused((e as Error).message); } }
  if (!cells || !g) return <Wait error={mapError} />;
  const where = PLACES[+spot.place]?.[0] ?? coords(spot.lat, spot.lon), name = day(date, { month: "long", day: "numeric" }), wet = q ? Math.round(100 * q.p) : 0, station = q ? plain(q.station_name) : "";
  return (
    <>
      <h1 className="slim">Rain coverage calculator</h1>
      <section className={bought ? "ticket paper plan torn" : "ticket paper plan"} aria-label="Map and price" aria-busy={busy}>
        <div className="main">
          <div className="find">
            <Select name="Place" value={spot.place} options={[...PLACES.map((x, i) => [String(i), x[0]] as [string, string]), ...(spot.place === "other" ? [["other", where] as [string, string]] : [])]} onChange={(v) => { const x = PLACES[+v]; if (x) setSpot({ place: v, lat: x[1], lon: x[2] }); }} />
            <DatePicker name="Day" value={date} min={ahead(FIRST)} max={ahead(LAST)} note="14 to 540 days ahead" onChange={(d) => { setPlaying(false); setDate(d); }} />
          </div>
          <RainMap cells={cells} g={g} spot={spot} label={`Map of the chance of rain around ${name}. ${where}: ${pct(at(g, spot.lat, spot.lon))}.`} onPick={(lat, lon) => setSpot({ place: "other", lat, lon })} />
          <div className="when"><button type="button" className="round" aria-label={playing ? "Pause" : "Play the year"} onClick={() => setPlaying(!playing)}><svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><path d={playing ? "M5 3h3.500v14H5zM11.500 3H15v14h-3.500z" : "M6 3l11 7-11 7z"} fill="currentColor" /></svg></button>
            <div><input type="range" aria-label="Day of the year" aria-valuetext={name} min={1} max={365} value={n} style={{ "--at": `${(n - 1) / 3.64}%` } as React.CSSProperties} onChange={(e) => { setPlaying(false); setDate(next(+e.target.value)); }} /><div className="months" aria-hidden="true">{MONTHS.map((m) => <span key={m}>{m}</span>)}</div></div></div>
          <div className="under"><Key /><p className="fine">0.10 inch days, {name}</p></div>
          {mapError && <p className="error" role="alert">{mapError}</p>}
        </div>
        <div className="stub">
          <label className="label" htmlFor="amount">If it rains, you get</label>
          <div className="cash"><span>$</span><input id="amount" inputMode="numeric" autoComplete="off" value={text} onChange={(e) => setText(e.target.value.replace(/[^\d,]/g, "").slice(0, 7))} onBlur={() => amount && setText(amount.toLocaleString("en-US"))} /></div>
          <Segments name="Rain, inches" value={rain} options={[["0.10", "0.10"], ["0.25", "0.25"], ["0.50", "0.50"]]} onChange={setRain} />
          <div className="price" aria-live="polite"><span className="label">You pay</span>
            {no ? <p role="alert" className="refusal">{no}</p> : <div className="fresh"><output className="big">{q ? money(q.price_cents) : "\u00a0"}</output><Bars total={100} hits={wet} height={44} label={`${wet} of 100 bars are long`} /><p>{q && <><b>{wet} of 100 days</b><br />{station}, {q.km.toFixed(0)} km</>}</p></div>}</div>
          <div className="bottom">{bought ? <p role="status"><b>Policy added</b></p> : <button className="btn" style={{ width: "100%" }} disabled={!q || busy || !!no} onClick={buy}>Add simulated policy</button>}{refused && <p role="alert" style={{ marginTop: 10, fontWeight: 600 }}>{refused}</p>}</div>
        </div>
      </section>
      {q && <details className="why"><summary>Price details</summary><div className="breakdown">
        <div className="breakdown-main">
          <div className="split" aria-hidden="true">{PARTS.filter(([k]) => q.parts[k]).map(([k, , c]) => <i key={k} style={{ flex: q.parts[k], background: c }} />)}</div>
          <table className="sum"><tbody>{PARTS.filter(([k]) => q.parts[k]).map(([k, l, c]) => <tr key={k}><td><i style={{ background: c }} />{l}</td><td className="share">{pct(q.parts[k] / q.price_cents)}</td><td>{money(q.parts[k], 2)}</td></tr>)}<tr><td>Price</td><td className="share">100%</td><td>{money(q.price_cents, 2)}</td></tr></tbody></table>
        </div>
        <div className="breakdown-side">
          <span className="label">Chance of rain</span>
          <strong className="range">{pct(q.p_low)}–{pct(q.p_high)}</strong>
          <div className="chance-bar" aria-hidden="true">
            <div className="chance-track"><i style={{ left: `${q.p_low * 100}%`, width: `${Math.max((q.p_high - q.p_low) * 100, 1.5)}%` }} /></div>
            <div className="chance-ticks"><span>0%</span><span>50%</span><span>100%</span></div>
          </div>
        </div>
      </div></details>}
    </>
  );
}
