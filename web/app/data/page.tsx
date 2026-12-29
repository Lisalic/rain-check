"use client";
import { useEffect, useMemo, useState } from "react";
import { Segments } from "@/components/controls";
import { Bars, Exact, Lines, Rows, Wait, day, money, pct, short, useApi } from "@/components/lib";

const VIEWS = [["storms", "Stress test"], ["years", "1985–2025 replay"], ["book", "Example model run"], ["odds", "Model accuracy"]] as const;
type View = (typeof VIEWS)[number][0];
const nice = (iso: string) => day(iso, { month: "short", day: "numeric", year: "numeric" });

function Storms() {
  const { data: d, error } = useApi<any>("/api/dashboard");
  if (!d) return <Wait error={error} />;
  const left = (rule: string, test: string) => d.left_out?.rows.find((r: any) => r.threshold === "0.10" && r.strategy === "limits" && r.rule === rule && r.test === test);
  const fair = left("all storms", "all five parts");
  if (!fair) return <p className="lead">No simulations yet</p>;
  const parts = [...d.left_out.parts, "all five parts"], named = (p: string) => (p === "all five parts" ? "All periods" : p.replace("-", " to "));
  const failedPer1000 = Math.round(1000 * (1 - fair.survival));
  return (
    <>
      <h1>Simulated insurer survival</h1>
      <section className="ticket" aria-label="Main result">
        <div className="main pairbars">
          <div><div className="count"><b>Our model</b><span>~{failedPer1000} failures per 1,000 years</span></div><Bars total={1000} hits={failedPer1000} height={38} label={`${failedPer1000} of 1,000 bars are long`} /></div>
        </div>
        <div className="stub"><span className="label">Our model</span><strong className="mid">{pct(fair.survival, 2)}</strong><p style={{ marginTop: 14 }}>survival rate</p></div>
      </section>
      <div className="more"><details><summary>Survival by decade</summary>
          <Rows from={0.98} to={1} ticks={[0.98, 0.99, 1]} format={(v) => pct(v)} rows={parts.map((p: string) => { const b = left("all storms", p).survival; return { name: named(p), value: pct(b, 2), strong: p === "all five parts", dots: [{ at: b, color: "var(--limits)" }] }; })} /></details></div>
    </>
  );
}

function Years() {
  const [rain, setRain] = useState("0.10"), { data, error } = useApi<any>(`/api/replay?threshold=${rain}`);
  const rows = useMemo(() => (data?.years ?? []).filter((y: any) => y.strategy === "limits").sort((a: any, b: any) => a.year - b.year), [data]);
  if (!data) return <Wait error={error} />;
  if (!rows.length) return <p className="lead">No replay yet</p>;
  const hi = Math.max(...rows.map((y: any) => Math.max(y.end, 0)), 1), lo = Math.min(...rows.map((y: any) => y.end), 0);
  const span = Math.max(hi - lo, 1), zero = (100 * hi) / span, size = (v: number) => (100 * Math.abs(v)) / span;
  const totalPrem = rows.reduce((a: number, y: any) => a + y.premium, 0), totalPaid = rows.reduce((a: number, y: any) => a + y.paid, 0);
  const avgCash = rows.reduce((a: number, y: any) => a + y.end, 0) / rows.length;
  const lowYear = rows.reduce((a: any, y: any) => (y.end < a.end ? y : a), rows[0]);
  const highYear = rows.reduce((a: any, y: any) => (y.end > a.end ? y : a), rows[0]);
  const worstDay = rows.reduce((a: any, y: any) => (y.worst_day_paid > a.worst_day_paid ? y : a), rows[0]);
  const labelYear = (yr: number, i: number) => i === 0 || i === rows.length - 1 || yr % 10 === 5;
  return (
    <>
      <h1>1985–2025 replay</h1>
      <section className="ticket paper" aria-label="Total cash on hand for every year from 1985 to 2025">
        <div className="main"><div className="bar"><p className="fine">Total cash on hand</p><Segments name="Rain that makes it pay" value={rain} options={data.offered.map((t: string) => [t, `${t} in`])} onChange={setRain} /></div>
          {error && <p className="error" role="alert">{error}</p>}
          <div className="lows" role="img" aria-label={`Total cash on hand from ${rows[0].year} to ${rows.at(-1).year}. Lowest: ${lowYear.year} at ${short(lowYear.end / 100)}. Highest: ${highYear.year} at ${short(highYear.end / 100)}.`}><b style={{ top: `${zero}%` }} />
            {rows.map((y: any, i: number) => <div key={y.year} className={labelYear(y.year, i) ? "tick" : undefined}><i className="limits" style={{ width: "76%", left: "12%", opacity: 0.85, height: `${size(y.end)}%`, top: y.end < 0 ? `${zero}%` : `${zero - size(y.end)}%` }} /><div className="tip">{y.year}<div><i style={{ background: "var(--limits)" }} />Cash on hand<b>{short(y.end / 100)}</b></div><div><i style={{ background: "currentColor" }} />Premiums<b>{short(y.premium / 100)}</b></div><div><i style={{ background: "var(--model)" }} />Paid out<b>{short(y.paid / 100)}</b></div></div><span>{y.year}</span></div>)}</div></div>
        <div className="stub replay-stub">
          <div><span className="label">Avg cash on hand</span><strong className="mid">{short(avgCash / 100)}</strong></div>
          <dl className="replay-stats">
            <div><dt>Premiums</dt><dd>{short(totalPrem / 100)}</dd></div>
            <div><dt>Paid out</dt><dd>{short(totalPaid / 100)}</dd></div>
            <div><dt>Peak year</dt><dd>{highYear.year} · {short(highYear.end / 100)}</dd></div>
            <div><dt>Lowest year</dt><dd>{lowYear.year} · {short(lowYear.end / 100)}</dd></div>
            <div><dt>Worst day</dt><dd>{day(worstDay.worst_day, { month: "short", day: "numeric", year: "numeric" })} · {short(worstDay.worst_day_paid / 100)}</dd></div>
          </dl>
        </div>
      </section>
      <div className="more"><Exact name="Year by year" min={760}><div className="tall"><table><thead><tr><th>Year</th><th>Cash on hand</th><th>Policies</th><th>Premiums</th><th>Paid</th><th>Money set aside</th><th>Worst day</th></tr></thead><tbody>{rows.slice().reverse().map((y: any) => <tr key={y.year}><td>{y.year}</td><td><b>{money(y.end)}</b></td><td>{y.policies.toLocaleString()}</td><td>{money(y.premium)}</td><td>{money(y.paid)}</td><td>{money(y.capital)}</td><td>{day(y.worst_day, { month: "short", day: "numeric" })}, {money(y.worst_day_paid)}</td></tr>)}</tbody></table></div></Exact></div>
    </>
  );
}

function Book() {
  const { data: d, error } = useApi<any>("/api/dashboard");
  if (!d) return <Wait error={error} />;
  const t = d.totals, refunded = d.outcomes.find((o: any) => o.outcome === "refunded")?.cents ?? 0, top = Math.max(1, ...d.by_month.flatMap((m: any) => [m.premiums, m.paid])), exposure = d.regions.reduce((a: number, r: any) => a + r.exposure, 0);
  if (!t.policies) return <p className="lead">No policies yet</p>;
  return (
    <>
      <h1>{d.demo ? "Model ran on real rain data from 2025" : "The book so far"}</h1>
      <section className="ticket paper" aria-label="Premiums and payouts by month">
        <div className="main"><div className="bar"><div className="legend"><span><i className="sq" style={{ background: "var(--ink)" }} />Premiums</span><span><i className="sq" style={{ background: "var(--limits)" }} />Paid out</span></div><span className="fine">Highest month: {short(top / 100)}</span></div>
          <div className="cols">{d.by_month.map((m: any) => <div key={m.month} tabIndex={0} role="img" aria-label={`${day(`${m.month}-01`, { month: "long", year: "numeric" })}: premiums ${money(m.premiums)}, paid out ${money(m.paid)}`}><i style={{ height: pct(m.premiums / top, 1), background: "var(--ink)" }} /><i style={{ height: pct(m.paid / top, 1), background: "var(--limits)" }} /><div className="tip">{day(`${m.month}-01`, { month: "long", year: "numeric" })}<div><i style={{ background: "currentColor" }} />Premiums<b>{money(m.premiums)}</b></div><div><i style={{ background: "var(--limits)" }} />Paid out<b>{money(m.paid)}</b></div></div></div>)}</div>
          <div className="names" aria-hidden="true">{d.by_month.map((m: any) => <span key={m.month}>{day(`${m.month}-01`, { month: "short" })}</span>)}</div></div>
        <div className="stub"><span className="label">Paid out</span><strong className="mid">{short(t.payouts / 100)}</strong><p style={{ marginTop: 10 }}>Expected {short(d.expected_payouts / 100)}</p><span className="label" style={{ marginTop: 26 }}>Premiums</span><strong className="mid">{short(t.premiums / 100)}</strong><p className="bottom">{t.policies.toLocaleString()} policies{d.demo ? ", invented" : ""}</p></div>
      </section>
      <div className="more"><Exact name="Financial summary"><table><tbody><tr><td>Premiums</td><td>{money(t.premiums)}</td></tr><tr><td>Paid out</td><td>{money(t.payouts)}</td></tr><tr><td>Payouts the model expected</td><td>{money(d.expected_payouts)}</td></tr><tr><td>Refunded</td><td>{money(refunded)}</td></tr><tr><td>Left, before expenses</td><td>{money(t.balance)}</td></tr></tbody></table></Exact>
        <Exact name="Most expensive days"><table><thead><tr><th>Day</th><th>Policies paid</th><th>Total</th></tr></thead><tbody>{d.worst_days.map((r: any) => <tr key={r.event_date}><td>{nice(r.event_date)}</td><td>{r.policies}</td><td>{money(r.paid)}</td></tr>)}</tbody></table></Exact>
        <Exact name="Region by region" min={560}><table><thead><tr><th>Region</th><th>Policies</th><th>Insured</th><th>Share</th><th>Premiums</th><th>Paid</th></tr></thead><tbody>{d.regions.map((r: any) => <tr key={r.region}><td>{r.region}</td><td>{r.policies}</td><td>{money(r.exposure)}</td><td>{pct(r.exposure / exposure)}</td><td>{money(r.premiums)}</td><td>{money(r.paid)}</td></tr>)}</tbody></table></Exact>
        <Exact name="Month by month"><table><thead><tr><th>Month</th><th>Premiums</th><th>Paid out</th></tr></thead><tbody>{d.by_month.map((m: any) => <tr key={m.month}><td>{m.month}</td><td>{money(m.premiums)}</td><td>{money(m.paid)}</td></tr>)}</tbody></table></Exact></div>
    </>
  );
}

const GROUPS: [string, string, string][] = [["known stations", "Known stations", "var(--limits)"], ["unseen stations", "New stations", "var(--model)"]];
function Odds() {
  const { data: d, error } = useApi<any>("/api/model");
  if (!d) return <Wait error={error} />;
  const e = d.evaluation, cal = (g: string) => d.calibration.filter((c: any) => c.method === "model" && c.group === g && c.days > 500), overall = e.calibration_ratio?.find((c: any) => c.method === "model" && c.group === "known stations"), diff = overall ? Math.round((overall.ratio - 1) * 100) : 0;
  const off = (x: number) => `Rained ${pct(Math.abs(x - 1))} ${x > 1 ? "more" : "less"} than predicted`, slices = (e.by_region_season ?? []).filter((c: any) => c.method === "model").sort((a: any, b: any) => a.ratio - b.ratio);
  const tests = [["0.10", e], ...Object.entries<any>(d.others ?? {})] as [string, any][];
  return (
    <>
      <h1>Predicted and actual rain</h1>
      <section className="ticket paper" aria-label="Predicted and observed rain">
        <div className="main"><div className="bar"><div className="legend">{GROUPS.map(([g, name, c]) => <span key={g}><i style={{ background: c }} />{name}</span>)}<span>Dashed: perfect</span></div></div><p className="fine">Actual</p>
          <Lines label="Predicted against observed chance of rain" diagonal zero height={360} x={(v) => pct(v)} y={(v) => pct(v)} series={GROUPS.map(([g, name, color]) => ({ name, color, points: cal(g).map((c: any) => [c.predicted, c.observed]), dots: true }))} /><p className="fine" style={{ textAlign: "right", maxWidth: "none" }}>Predicted</p></div>
        <div className="stub"><span className="label">Actual vs. predicted</span><strong className="big">{diff > 0 ? `+${diff}%` : `${diff}%`}</strong><p style={{ marginTop: 12 }}>{diff === 0 ? "matches predicted rain" : `${diff > 0 ? "more" : "fewer"} rainy days than predicted`}</p><p className="bottom">Tested {e.test.join(" to ")}</p></div>
      </section>
      <section className="part two" style={{ marginTop: 40 }}><h2>Actual rain vs. predicted</h2>
        <ul className="steps">{overall && <li><b>Overall</b><span>{off(overall.ratio)}</span></li>}{slices.length > 1 && [slices.at(-1), slices[0]].map((x: any) => <li key={x.region + x.season}><b>{x.region}, {x.season}</b><span>{off(x.ratio)}</span></li>)}{d.freshness?.calibration_ratio && <li><b>Recent data</b><span>{off(d.freshness.calibration_ratio)}</span></li>}</ul></section>
      <div className="more"><Exact name="Model vs. historical average" min={680}><table><thead><tr><th>Rain</th><th style={{ textAlign: "left" }}>Test</th><th>Improvement</th><th>95% range</th><th>Model error</th><th>Average error</th><th>Calibration error</th></tr></thead><tbody>{tests.flatMap(([t, o]) => o.improvement_over_baseline.map((i: any) => { const b = (m: string) => o.overall.find((x: any) => x.method === m && x.group === i.group).brier.toFixed(4); return <tr key={t + i.group}><td>{t}&nbsp;in</td><td style={{ textAlign: "left" }}>{i.group}</td><td><b>{pct(i.improvement, 2)}</b></td><td>{pct(i.lo, 2)} to {pct(i.hi, 2)}</td><td>{b("model")}</td><td>{b("baseline")}</td><td>{pct(o.calibration_error.find((c: any) => c.method === "model" && c.group === i.group).ece, 2)}</td></tr>; }))}</tbody></table></Exact>
        <Exact name="Calibration data"><table><thead><tr><th>Stations</th><th>Model said</th><th>It rained</th><th>Days</th></tr></thead><tbody>{GROUPS.flatMap(([g, name]) => cal(g).map((c: any) => <tr key={g + c.bucket}><td>{name}</td><td>{pct(c.predicted, 1)}</td><td>{pct(c.observed, 1)}</td><td>{c.days.toLocaleString()}</td></tr>))}</tbody></table></Exact></div>
    </>
  );
}

const PAGES = { storms: Storms, years: Years, book: Book, odds: Odds };
export default function Data() {
  const [view, setView] = useState<View>("storms");
  useEffect(() => { const f = () => { const h = location.hash.slice(1); setView(h in PAGES ? (h as View) : "storms"); }; f(); addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []);
  const Page = PAGES[view];
  return <div className="data"><nav className="views" aria-label="Charts">{VIEWS.map(([k, name]) => <a key={k} href={`#${k}`} aria-current={k === view ? "true" : undefined} onClick={(e) => { e.preventDefault(); history.replaceState(null, "", `#${k}`); setView(k); }}>{name}</a>)}</nav><Page key={view} /></div>;
}
