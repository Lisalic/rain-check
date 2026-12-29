"use client";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { project } from "@/components/geo";
import { answer } from "@/components/lib";
import { Person, Scene, hash, type Mood } from "@/components/scenes";
import us from "@/components/us-shapes.json";

type Contract = { event: string; who: string; scene: string; says: string; customer: string; station: string; state: string; lat: number; lon: number; day: number; threshold: string; premium: number; low: number; high: number; months: number[] };
type Shift = { shift: number; contracts: Contract[]; quota: number; calls: number; reach: Record<string, number> };
type Closed = { closed: true; signed: number; you: number; model_signed: number; model: number; least: number; offer: number; wet: number[]; days: number[][]; record: number };
type Saved = { shift: number; count: number; at: number; done: Closed[]; calls: Record<number, number>; offers: number[]; over: boolean; repeat?: boolean };

const DECK = 12, DEFAULT_MONTHS = 4, SAVE_KEY = "rain-check-shift-3";
const DAYS = 70, YEARS = Array.from({ length: 10 }, (_, i) => 2015 + i), MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const usd = (n: number) => `${n < 0 ? "−" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`, plus = (n: number) => (n > 0 ? "+" : "") + usd(n);
const date = (d: number) => new Date(Date.UTC(2023, 0, d + 1)), md = (d: number) => `${MONTHS[date(d).getUTCMonth()]} ${date(d).getUTCDate()}`, month = (d: number) => date(d + 3).getUTCMonth();
const wetDays = (n: number) => `${n} wet day${n === 1 ? "" : "s"}`, total = (a: number[]) => a.reduce((x, y) => x + y, 0);
const tidy = (x: number) => { const k = 10 ** Math.max(Math.floor(Math.log10(x)) - 1, 2); return Math.max(100, Math.round(x / k) * k); };
const SHARE: Record<string, string> = { "0.25": "6 in 10 reach 0.25 inch", "0.50": "1 in 3 reach 0.50 inch" };
const SAY = { no: ["Is that a joke? Try again.", "Too little. One more chance.", "My umbrella pays better than that.", "Come on. You can do better.", "Hm. No. What else have you got?"], yes: ["Deal. Where do I sign?", "Good. That lets me sleep.", "Done. Shake on it.", "I will take it.", "Fair enough. Give me the pen."], gone: ["No. Good day to you.", "Then I will risk it.", "We are finished here.", "I will buy a tarp instead."], away: ["Fine. I will buy a tarp.", "You are sending me away?", "Your loss. Or mine."] };
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const won = (d: Closed[]) => total(d.map((x) => x.you)) > total(d.map((x) => x.model));
const keep = (k: string, v?: string) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { /* storage is off: the game works without it */ } return null; };

/** Seventy bars, one for each day that counts. Long bars are wet days. `upto`: days shown so far. */
function Seventy({ days, room = 0, upto = DAYS }: { days?: number[][]; room?: number; upto?: number }) {
  const label = days ? `${total(days.flat())} of 70 days were wet: ${YEARS.map((y, i) => `${y}: ${total(days[i])}`).join(", ")}` : `${room} of 70 bars are long`;
  return <div className="seventy" role="img" aria-label={label}>{YEARS.map((y, i) => <div key={y}><span>{Array.from({ length: 7 }, (_, d) => <i key={d} className={(days ? days[i][d] && i * 7 + d < upto : i * 7 + d < room) ? "on" : ""} />)}</span>{days && <small>{`’${y % 100}`}</small>}</div>)}</div>;
}
/** Counts the wet days against the number the signed payout can take. */
const Gauge = ({ n, room }: { n: number; room?: number }) => {
  const end = Math.min(DAYS, Math.max(2 * (room ?? 0), 10, n)), over = room !== undefined && n > room;
  return <div className="gauge"><p><strong key={n}>{n}</strong><span>{n === 1 ? "wet day" : "wet days"}{room !== undefined && <b>{over ? `${n - room} past break-even` : n === room ? "at break-even" : `${room - n} to spare`}</b>}</span></p>
    {room !== undefined && <div className="tank" aria-hidden="true"><i style={{ width: `${(100 * Math.min(n, room)) / end}%` }} />{over && <i className="spill" style={{ left: `${(100 * room) / end}%`, width: `${(100 * (n - room)) / end}%` }} />}<em style={{ left: `${(100 * room) / end}%` }}><span style={{ transform: `translateX(-${(100 * room) / end}%)` }}>{room} break-even</span></em></div>}</div>;
};

const Queue = ({ people, done }: { people: Contract[]; done?: Closed[] }) => {
  const step = people.length > 10 ? Math.floor((1520 - 240) / Math.max(people.length - 1, 1)) : 141;
  const totalW = (people.length - 1) * step + 240;
  const start = (1520 - totalW) / 2;
  return <div className="queue" aria-hidden="true"><svg viewBox="-10 0 1540 300" preserveAspectRatio="xMidYMax meet">{people.map((p, i) => <g key={i} transform={`translate(${start + i * step} ${i % 2 ? 52 : 18}) scale(${i % 2 ? 0.9 : 0.98})`}><Person name={p.customer} who={p.who} scene={p.scene} mood={done ? (done[i].signed ? "yes" : "gone") : "ask"} /></g>)}</svg></div>;
};

function Clues({ c, record, calls, ask, closed }: { c: Contract; record?: number; calls: number; ask: () => void; closed: boolean }) {
  const m = month(c.day), top = Math.max(...c.months, 0.2), [x, y] = project(c.lat, c.lon);
  return (
    <section className="clues" aria-label="What you know about the weather">
      <figure>
        <figcaption><b>Rain in {c.station}</b><span>0.10 inch days, of 70</span></figcaption>
        <div className="year" role="img" aria-label={c.months.map((v, i) => `${LONG[i]} ${Math.round(v * DAYS)}`).join(", ")}>{c.months.map((v, i) => <div key={i} className={i === m ? "now" : ""}><b>{Math.round(v * DAYS)}</b><i style={{ flex: `0 0 calc(${v / top} * (100% - 46px))` }} /><span>{MONTHS[i][0]}<em>{MONTHS[i].slice(1)}</em></span></div>)}</div>
      </figure>
      <div className="tips">
        <svg className="spot" viewBox={`0 0 ${us.width} 620`} role="img" aria-label={`${c.station}, ${c.state} on the map`}><path d={us.outline} /><circle cx={x} cy={y} r={26} /></svg>
        <div>{SHARE[c.threshold] && <p>{SHARE[c.threshold]}</p>}
          {record !== undefined ? <p className="office" role="status"><b>Weather office: {record < 0.5 ? "fewer than 1" : Math.round(record)} of 70 days</b></p>
            : !closed && <button type="button" className="btn quiet" disabled={!calls} onClick={ask}>{calls ? `Call weather office (${calls} left)` : "No calls left"}</button>}</div>
      </div>
    </section>
  );
}

export default function Play() {
  const [g, setG] = useState<Shift | null>(null), [s, setS] = useState<Saved | null>(null), [text, setText] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false), [shown, setShown] = useState(DAYS), [tally, setTally] = useState<[number, number]>([0, 0]), title = useRef<HTMLHeadingElement>(null), field = useRef<HTMLInputElement>(null);
  const load = async (shift: number, old?: Saved, count = DEFAULT_MONTHS) => {
    setBusy(true);
    try { const r: Shift = await fetch(`/api/game?shift=${shift}&count=${DECK}`).then(answer); setG(r); setError(""); const now = old ?? { shift, count, at: -1, done: [], calls: {}, offers: [], over: false }; setS(now); if (now.at >= 0) setText(String(now.offers.at(-1) ?? r.contracts[now.at].low)); setShown(DAYS); return r; }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const fresh = () => Math.floor(Math.random() * 1e6);
  useEffect(() => {
    const asked = new URLSearchParams(location.search).get("shift"), n = asked && /^\d{1,6}$/.test(asked) ? +asked : null;
    const askedN = new URLSearchParams(location.search).get("count"), m = askedN && /^\d{1,2}$/.test(askedN) ? Math.min(DECK, Math.max(1, +askedN)) : DEFAULT_MONTHS;
    let old: Saved | undefined;
    try { old = JSON.parse(sessionStorage.getItem(SAVE_KEY) ?? "null") ?? undefined; } catch { /* start a new one */ }
    const [a, b] = (keep("rain-check-tally") ?? "0,0").split(",").map(Number); if (a >= 0 && b >= a) setTally([a, b]);
    if (old && old.count >= 1 && old.count <= DECK && (n === null || n === old.shift)) load(old.shift, old, old.count); else load(n ?? fresh(), undefined, m);
  }, []);
  useEffect(() => { if (s) try { sessionStorage.setItem(SAVE_KEY, JSON.stringify(s)); } catch { /* not kept */ } }, [s]);
  const at = s?.at ?? -1, deck = g && s ? g.contracts.slice(0, s.count) : [], c = at >= 0 ? deck[at] ?? null : null, result = s && c ? s.done[at] : undefined;
  const wetNow = result && shown < DAYS && result.days[Math.floor(shown / 7)][shown % 7];
  useEffect(() => { if (shown >= DAYS) return; const id = setTimeout(() => setShown(shown + 1), wetNow ? 130 : 22); return () => clearTimeout(id); }, [shown, wetNow]);
  if (!g || !s) return error ? <div className="wait"><p className="error" role="alert">{error}</p><button className="btn" style={{ marginTop: 24 }} disabled={busy} onClick={() => load(fresh())}>Try again</button></div> : <div className="wait"><p className="fine" role="status">Loading</p></div>;

  const put = (k: Partial<Saved>) => setS({ ...s, ...k }), look = () => requestAnimationFrame(() => { title.current?.focus({ preventScroll: true }); scrollTo({ top: 0, behavior: calm() ? "auto" : "smooth" }); });
  const open = (i: number) => { put({ at: i, offers: [] }); setText(String(deck[i].low)); setError(""); look(); };
  const restart = async (startAt: number) => {
    const nextShift = fresh();
    history.replaceState(null, "", location.pathname);
    const loaded = await load(nextShift, { shift: nextShift, count: s.count, at: startAt, done: [], calls: {}, offers: [], over: false }, s.count);
    if (loaded) { if (startAt >= 0) setText(String(loaded.contracts[startAt].low)); look(); }
  };
  const yours = total(s.done.map((d) => d.you)), models = total(s.done.map((d) => d.model)), signed = s.done.filter((d) => d.signed).length;

  if (at < 0) return (
    <div className="hello">
      <h1 ref={title} tabIndex={-1} className="sr-only">Rain Check</h1>
      <Queue people={deck} />
      <div className="ticket"><div className="main"><ol className="rules"><li><b>Read charts</b></li><li><b>Make predictions</b></li><li><b>Price contracts</b></li></ol></div>
        <div className="stub"><p className="goal">Beat the model</p>
          <div className="months-pick">
            <div className="months-head"><label htmlFor="clients">Clients</label><b>{s.count}</b></div>
            <input id="clients" type="range" min={1} max={DECK} value={s.count} style={{ "--at": `${((s.count - 1) / (DECK - 1)) * 100}%` } as React.CSSProperties} onChange={(e) => put({ count: +e.target.value })} />
          </div>
          <div className="bottom"><button className="btn" style={{ width: "100%" }} disabled={busy} onClick={() => open(0)}>Open the desk</button>{tally[1] > 0 && <p className="fine" style={{ marginTop: 12, textAlign: "center" }}>Won {tally[0]} of {tally[1]}</p>}</div></div></div>
    </div>
  );

  if (s.over) {
    const win = won(s.done), top = Math.max(...s.done.flatMap((d) => [Math.abs(d.you), Math.abs(d.model)]), 1);
    const bar = (v: number, who: string) => <i className={`${who} ${v < 0 ? "minus" : ""}`} style={{ width: `${(50 * Math.abs(v)) / top}%` }} />;
    return (
      <div className="hello end">
        <div className="head"><h1 ref={title} tabIndex={-1}>{win ? "You beat the model" : yours === models ? "Tie" : "The model wins"}</h1></div><Queue people={deck} done={s.done} />
        <div className="ticket"><div className="main"><div className="pairs"><div><span className="label">You</span><strong className="big">{usd(yours)}</strong></div><div><span className="label">Model</span><strong className="big">{usd(models)}</strong></div></div></div>
          <div className="stub"><span className="label">Shift {s.shift}</span><p>You signed {signed}<br />Model signed {s.done.filter((d) => d.model_signed).length}</p><p style={{ marginTop: 10 }}>{`Won ${tally[0]} of ${tally[1]}`}</p><div className="bottom" style={{ display: "grid", gap: 10 }}><button className="btn" disabled={busy} onClick={() => restart(0)}>Play again</button><button className="btn line" disabled={busy} onClick={() => restart(-1)}>Home</button></div></div></div>
        {error && <p className="error" role="alert" style={{ marginTop: 14 }}>{error}</p>}
        <section className="part"><h2>{s.count === 1 ? "Your contract" : `All ${s.count} contracts`}</h2><div className="legend" style={{ margin: "14px 0 6px" }}><span><i className="sq" style={{ background: "var(--ink)" }} />You</span><span><i className="sq" style={{ background: "var(--model)" }} />Model</span></div>
          <ul className="ledger">{s.done.map((d, i) => { const k = deck[i]; return <li key={i}><div className="face"><svg viewBox="0 0 240 240" aria-hidden="true"><Person name={k.customer} who={k.who} scene={k.scene} mood={d.signed ? "yes" : "gone"} /></svg></div><div><b>{k.event}</b><span>{k.station}, {k.state}, {wetDays(total(d.wet))}</span></div>
            <div className="deal"><span>{d.signed ? `Signed at ${usd(d.signed)}` : `Minimum ${usd(d.least)}`}</span><span>{d.model_signed ? `Signed at ${usd(d.offer)}` : `Offered ${usd(d.offer)}, refused`}</span></div>
            <div className={d.you || d.model ? "diverge" : "diverge flat"} aria-hidden="true">{bar(d.you, "you")}{bar(d.model, "model")}</div><div className="nums"><b>{d.signed ? plus(d.you) : "0"}</b><span>{d.model_signed ? plus(d.model) : "0"}</span></div></li>; })}</ul></section>
      </div>
    );
  }

  const deal = c!, amount = +text.replace(/,/g, "") || 0, offer = Math.floor(amount / 100) * 100, last = s.offers.at(-1) ?? 0, room = offer ? Math.min(DAYS, Math.floor((DAYS * deal.premium) / offer + 1e-9)) : 0, playing = !!result && shown < DAYS, counted = result ? total(result.days.flat().slice(0, shown)) : 0, limit = result?.signed ? Math.min(DAYS, Math.floor((DAYS * deal.premium) / result.signed + 1e-9)) : undefined, over = limit !== undefined && counted > limit;
  const mood: Mood = result ? (result.signed ? "yes" : "gone") : last ? "no" : "ask", line = (k: keyof typeof SAY) => SAY[k][hash(deal.customer) % SAY[k].length], away = !!result && !result.signed && s.offers.length < 2;
  const says = result ? (result.signed ? line("yes") : away ? line("away") : line("gone")) : last ? line("no") : deal.says;
  const [lo, hi] = [deal.low / 1.6, deal.high * 1.35], pos = (v: number) => Math.min(100, Math.max(0, (100 * Math.log(v / lo)) / Math.log(hi / lo)));
  const nudge = (f: number) => { const n = tidy(amount * f); setText(String(n === offer ? offer + (f > 1 ? 100 : -100) : Math.min(Math.max(n, 100), 9999900))); };
  async function send(leave = false) {
    if (busy || result) return;
    if (!leave && (offer < 100 || offer > 9999900)) return setError("$100 to $9,999,900");
    if (!leave && offer <= last) return setError(`Must be above ${usd(last)}`);
    setBusy(true); setError("");
    const offers = leave ? s!.offers : [...s!.offers, offer];
    try {
      const r = await fetch("/api/game/offer", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ shift: s!.shift, contract: at, count: DECK, offers, away: leave }) }).then(answer);
      if (r.closed) { const done = [...s!.done, r]; if (!calm()) setShown(0); put({ offers, done }); if (done.length === deck.length && !s!.repeat) { const t: [number, number] = [tally[0] + +won(done), tally[1] + 1]; setTally(t); keep("rain-check-tally", t.join()); } }
      else { put({ offers }); setText(String(tidy(offer * 1.25))); requestAnimationFrame(() => field.current?.select()); }
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  async function call() { try { const { record } = await fetch(`/api/game/record?shift=${s!.shift}&contract=${at}&count=${DECK}`).then(answer); put({ calls: { ...s!.calls, [at]: record } }); } catch (e) { setError((e as Error).message); } }
  const shownDone = playing ? s.done.slice(0, -1) : s.done;
  return (
    <div className="desk">
      <div className="score">
        <ol aria-label={`Customer ${at + 1} of ${s.count}`}>{deck.map((_, i) => { const d = shownDone[i]; return <li key={i} className={d ? (d.signed ? (d.you >= 0 ? "good" : "bad") : "sent") : i === at ? "now" : ""} title={d ? (d.signed ? plus(d.you) : "Not signed") : undefined}>{d ? (d.signed ? (d.you >= 0 ? "+" : "−") : "") : i + 1}</li>; })}</ol>
        <dl aria-live="polite"><div><dt>You</dt><dd>{usd(total(shownDone.map((d) => d.you)))}</dd></div><div><dt>Model</dt><dd>{usd(total(shownDone.map((d) => d.model)))}</dd></div></dl>
      </div>
      <section className="window" aria-label="Your customer">
        <Scene name={deal.scene} rain={playing ? Math.min(1, result!.wet[Math.floor(shown / 7)] / 4) : 0} />
        <svg className="who" viewBox="0 0 240 300" aria-hidden="true"><Person name={deal.customer} who={deal.who} scene={deal.scene} mood={mood} /></svg>
        <div className="speech" aria-live="polite" key={says}><p>{says}</p></div>
        <div className="plate"><b>{deal.customer}</b><span>{deal.who}</span></div>
      </section>
      <Clues c={deal} record={s.calls[at]} calls={g.calls - Object.keys(s.calls).length} ask={call} closed={!!result} />
      <form className={result ? (over ? "ticket up done over" : "ticket up done") : "ticket up"} aria-label="Contract" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <div className="main">
          <h1 ref={title} tabIndex={-1}>{deal.event}</h1>
          <p className="terms">{deal.station}, {deal.state}<br />Covers {md(deal.day)}–{md(deal.day + 6)}, 10 years</p>
          <dl className="facts"><div><dt>They pay</dt><dd>{usd(deal.premium)}<small> a year</small></dd></div><div><dt>Payout trigger</dt><dd>{deal.threshold}<small> in+ rain</small></dd></div></dl>
        </div>
        <div className="stub">
          {result ? <div className="verdict">
            <div className="reel"><span className="label">{playing ? YEARS[Math.floor(shown / 7)] : "2015 to 2024"}</span>{playing && <button type="button" onClick={() => setShown(DAYS)}>Skip</button>}</div>
            <Gauge n={counted} room={limit} /><Seventy days={result.days} upto={shown} />
            <div className={playing ? "outcome hold" : "outcome"} aria-live="polite">{!playing && <>
              <strong className="mid">{result.signed ? plus(result.you) : "No contract"}</strong>
              <p>{result.signed ? `Signed at ${usd(result.signed)} (they wanted ${usd(result.least)}+)` : `They wanted ${usd(result.least)}+`}</p>
              <p className="rival"><b>Model: {result.model_signed ? plus(result.model) : "no contract"}</b><br />Offered {usd(result.offer)}{result.model_signed ? "" : ", refused"}</p></>}</div>
            <button type="button" className="btn" style={{ width: "100%" }} disabled={playing} onClick={() => (at === s.count - 1 ? (put({ over: true }), look()) : open(at + 1))}>{at === s.count - 1 ? "See the result" : "Next customer"}</button>
          </div> : <>
            {last > 0 && <p className="reply">“{says}”</p>}<label className="label" htmlFor="offer">{last ? "Last offer" : "Rainy day payout"}</label>
            <div className="dial"><button type="button" aria-label="Less" onClick={() => nudge(0.92)} disabled={offer <= 100}>−</button><div><span>$</span><input id="offer" ref={field} inputMode="numeric" autoComplete="off" value={amount ? amount.toLocaleString("en-US") : ""} onChange={(e) => { setText(e.target.value.replace(/\D/g, "").slice(0, 7)); setError(""); }} /></div><button type="button" aria-label="More" onClick={() => nudge(1.08)}>+</button></div>
            <div className="ruler" aria-hidden="true"><i className="hope" style={{ left: `${pos(deal.low)}%`, right: `${100 - pos(deal.high)}%` }} />{last > 0 && <i className="pin" style={{ left: `${pos(last)}%` }}>no</i>}{offer > 0 && <i className="at" style={{ left: `${pos(offer)}%` }} />}</div>
            <p className="hint">They hope for {usd(deal.low)} to {usd(deal.high)}</p>
            <div className="room"><Seventy room={room} /><p aria-live="polite">{!offer ? "Enter an amount" : room === 0 ? <><b>Break-even: 0 wet days</b><br /><small className="math-hint">{usd(deal.premium * 10)} collected &lt; {usd(offer / 7)}/wet day</small></> : room >= DAYS ? <><b>Cannot lose</b><br /><small className="math-hint">{usd(deal.premium * 10)} collected &ge; {usd(offer * 10)} max payout</small></> : <><b>Break-even: {wetDays(room)} of 70</b><br /><small className="math-hint">{usd(deal.premium * 10)} collected &divide; {usd(offer / 7)}/wet day</small></>}</p></div>
            {error && <p role="alert" style={{ fontWeight: 640 }}>{error}</p>}
            <div className="acts"><button className="btn" disabled={busy}>{last ? "Make last offer" : "Make offer"}</button><button type="button" className="btn line" disabled={busy} onClick={() => send(true)}>Send away</button></div></>}
        </div>
      </form>
    </div>
  );
}
