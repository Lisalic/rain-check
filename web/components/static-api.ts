/** Client-side adapter: uses the real FastAPI endpoints locally, or precomputed static assets on GitHub Pages. */

const STATIC = process.env.NEXT_PUBLIC_STATIC_MODE === "1";
const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
const POL_KEY = "rain-check-static-policies";
const YEARS = 10, WEEK = 7, TRIES = 2, STEP = 100, MOST = 9_999_900;

export async function readAnswer(r: Response) {
  const j = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof j?.detail === "string" ? j.detail : r.status >= 500 ? "Service not answering" : r.status === 422 ? "Contiguous US only" : `error ${r.status}`);
  return j;
}

type MapData = { step: number; p_scale: number; coords: [number, number][]; bin: DataView };
type QuoteMeta = {
  model: string;
  thresholds: string[];
  p_scale: number;
  se_scale: number;
  rules: { min_days_ahead: number; max_days_ahead: number; max_station_km: number; backup_station_km: number; min_payout_cents: number; max_payout_cents: number };
  pricing: { expense_ratio: number; uncertainty_z: number; distance_load_per_km: number; capital_cost: number; min_price_share: number; default_capital_ratio: number };
  limits: { station_day: number; region_day: number; total_day: number; crowding_start: number; crowding_max_load: number };
  capital: Record<string, number>;
  stations: [string, string, string, string, number, number][];
  probs: DataView;
};
type RawContract = {
  event: string; who: string; scene: string; says: string; customer: string; station: string; state: string;
  lat: number; lon: number; day: number; threshold: string; premium: number; low: number; high: number; months: number[];
  h: { least: number; model: number; wet: number[]; days: number[][]; record: number };
};
type GameData = {
  quota: number; calls: number; tries: number; reach: Record<string, number>;
  shifts: { shift: number; contracts: RawContract[] }[];
};
type StoredPolicy = { id: string; event_date: string; station: string; region: string; payout_cents: number };
type StoredQuote = {
  id: string; today: string; event_date: string; station: string; region: string; payout_cents: number; crowding: number;
};

let mapPromise: Promise<MapData> | null = null;
let quotePromise: Promise<QuoteMeta> | null = null;
let gamePromise: Promise<GameData> | null = null;
const quotes = new Map<string, StoredQuote>();

const loadJson = async <T>(rel: string): Promise<T> => readAnswer(await fetch(`${BASE}/static/${rel}`));
const loadBin = async (rel: string): Promise<DataView> => {
  const r = await fetch(`${BASE}/static/${rel}`);
  if (!r.ok) throw new Error(`Failed to load ${rel} (${r.status})`);
  return new DataView(await r.arrayBuffer());
};

const getMapData = () => (mapPromise ??= Promise.all([loadJson<Omit<MapData, "bin">>("map-grid.json"), loadBin("map-grid.bin")]).then(([m, bin]) => ({ ...m, bin })));
const getQuoteMeta = () => (quotePromise ??= Promise.all([loadJson<Omit<QuoteMeta, "probs">>("quote-meta.json"), loadBin("quote-probs.bin")]).then(([m, probs]) => ({ ...m, probs })));
const getGameData = () => (gamePromise ??= loadJson<GameData>("game-shifts.json"));

const kmBetween = (lat1: number, lon1: number, lat2: number, lon2: number) => {
  const r = Math.PI / 180;
  const a = Math.sin(((lat2 - lat1) * r) / 2) ** 2 + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin(((lon2 - lon1) * r) / 2) ** 2;
  return 2 * 6371.0 * Math.asin(Math.sqrt(a));
};

const binOf = (iso: string) => {
  const [yy, mm, dd] = iso.split("-").map(Number);
  const yday = Math.round((Date.UTC(yy, mm - 1, dd) - Date.UTC(yy, 0, 0)) / 864e5);
  return Math.min(Math.floor((yday - 1) / 5), 72);
};

const todayIso = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

const loadPolicies = (): StoredPolicy[] => {
  try { return JSON.parse(localStorage.getItem(POL_KEY) ?? "[]"); } catch { return []; }
};
const savePolicies = (list: StoredPolicy[]) => {
  try { localStorage.setItem(POL_KEY, JSON.stringify(list)); } catch { /* ignore */ }
};

function crowding(meta: QuoteMeta, eventDate: string, station: string, region: string, payout: number) {
  const list = loadPolicies().filter((p) => p.event_date === eventDate);
  const used = [
    list.filter((p) => p.station === station).reduce((s, p) => s + p.payout_cents, 0),
    list.filter((p) => p.region === region).reduce((s, p) => s + p.payout_cents, 0),
    list.reduce((s, p) => s + p.payout_cents, 0),
  ];
  const lim = meta.limits;
  const keys = [lim.station_day, lim.region_day, lim.total_day];
  let load = 0, fits = true;
  for (let i = 0; i < 3; i++) {
    const use = (used[i] + payout) / keys[i];
    const extra = Math.min(1, Math.max(0, (use - lim.crowding_start) / (1 - lim.crowding_start))) * lim.crowding_max_load;
    load = Math.max(load, extra);
    fits = fits && use <= 1;
  }
  return { load: Math.round(load * 1e6) / 1e6, fits };
}

function makeQuote(meta: QuoteMeta, body: { lat: number; lon: number; event_date: string; payout_cents: number; threshold?: string }) {
  const { lat, lon, event_date, payout_cents } = body;
  const threshold = body.threshold ?? "0.10";
  const ti = meta.thresholds.indexOf(threshold);
  if (ti < 0) throw new Error("That rain amount is not offered.");
  if (lat < 24 || lat > 50 || lon < -125 || lon > -66) throw new Error("Contiguous US only");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(event_date)) throw new Error("The date is not valid.");
  const [yy, mm, dd] = event_date.split("-").map(Number);
  const now = new Date();
  const ahead = Math.round((Date.UTC(yy, mm - 1, dd) - Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())) / 864e5);
  const rules = meta.rules;
  if (ahead < rules.min_days_ahead) throw new Error(`Cover must be bought at least ${rules.min_days_ahead} days ahead, before weather forecasts become useful.`);
  if (ahead > rules.max_days_ahead) throw new Error(`Cover is offered up to ${rules.max_days_ahead} days ahead.`);
  if (payout_cents < rules.min_payout_cents || payout_cents > rules.max_payout_cents) {
    throw new Error(`The amount must be between $${rules.min_payout_cents / 100} and $${rules.max_payout_cents / 100}.`);
  }
  let best = 0, bestKm = Infinity, second = -1, secondKm = Infinity;
  for (let i = 0; i < meta.stations.length; i++) {
    const [, , , , slat, slon] = meta.stations[i];
    const d = kmBetween(lat, lon, slat, slon);
    if (d < bestKm) { second = best; secondKm = bestKm; best = i; bestKm = d; }
    else if (d < secondKm) { second = i; secondKm = d; }
  }
  if (bestKm > rules.max_station_km) throw new Error(`The nearest weather station is ${bestKm.toFixed(0)} km away. That is too far to settle fairly.`);
  const [sid, sname, sstate, sregion] = meta.stations[best];
  const km = Math.round(bestKm * 100) / 100;
  const { load, fits } = crowding(meta, event_date, sid, sregion, payout_cents);
  if (!fits) throw new Error("We already hold as much risk as we allow for that day and area.");
  const b = binOf(event_date);
  const nSt = meta.stations.length;
  const off = ((ti * nSt + best) * 73 + b) * 4;
  const p = meta.probs.getUint16(off, true) / meta.p_scale;
  const se = meta.probs.getUint16(off + 2, true) / meta.se_scale;
  const c = meta.pricing;
  const capRatio = meta.capital[threshold] ?? c.default_capital_ratio;
  const expected = payout_cents * p;
  const uncertainty = payout_cents * (c.uncertainty_z * se);
  const distance = expected * c.distance_load_per_km * km;
  const capital = payout_cents * c.capital_cost * capRatio;
  const crowd = expected * load;
  const net = expected + uncertainty + distance + capital + crowd;
  const total = Math.ceil(Math.round(Math.max(net / (1 - c.expense_ratio), payout_cents * c.min_price_share) * 1e6) / 1e6);
  const parts = {
    expected_payout: Math.round(expected),
    model_uncertainty: Math.round(uncertainty),
    distance: Math.round(distance),
    capital: Math.round(capital),
    crowding: Math.round(crowd),
    expenses: 0,
  };
  parts.expenses = total - (parts.expected_payout + parts.model_uncertainty + parts.distance + parts.capital + parts.crowding);
  const id = (typeof crypto !== "undefined" && crypto.randomUUID) ? crypto.randomUUID() : `q-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  const today = todayIso();
  quotes.set(id, { id, today, event_date, station: sid, region: sregion, payout_cents, crowding: load });
  const backup = second >= 0 && secondKm <= rules.backup_station_km ? meta.stations[second] : null;
  return {
    id, lat, lon, event_date, payout_cents, threshold, station: sid, km, backup: backup?.[0] ?? null, region: sregion,
    capital_ratio: capRatio, crowding: load, model: meta.model, today,
    price_cents: total, parts, p, p_low: Math.max(p - 1.96 * se, 0), p_high: Math.min(p + 1.96 * se, 1),
    station_name: sname, station_state: sstate, backup_name: backup?.[1] ?? null,
    ms: 0,
  };
}

function getShift(data: GameData, seed: number) {
  const n = data.shifts.length;
  return data.shifts[((seed % n) + n) % n];
}

export async function apiGet<T = any>(path: string): Promise<T> {
  if (!STATIC) return readAnswer(await fetch(path));
  const u = new URL(path, "http://static.local");
  if (u.pathname === "/api/dashboard") return loadJson<T>("dashboard.json");
  if (u.pathname === "/api/model") return loadJson<T>("model.json");
  if (u.pathname === "/api/replay") {
    const t = u.searchParams.get("threshold") ?? "0.10";
    if (!["0.10", "0.25", "0.50"].includes(t)) throw new Error("no replay for that rain amount");
    return loadJson<T>(`replay-${t}.json`);
  }
  if (u.pathname === "/api/map") {
    const day = Number(u.searchParams.get("day") ?? 1);
    const b = Math.min(Math.floor((day - 1) / 5), 72);
    const m = await getMapData();
    const n = m.coords.length;
    const cells: [number, number, number, number][] = new Array(n);
    for (let i = 0; i < n; i++) {
      const p = m.bin.getUint16((b * n + i) * 2, true) / m.p_scale;
      cells[i] = [m.coords[i][0], m.coords[i][1], p, 0];
    }
    return { day, step: m.step, cells } as T;
  }
  if (u.pathname === "/api/game") {
    const data = await getGameData();
    const seed = Number(u.searchParams.get("shift") ?? 0);
    const s = getShift(data, seed);
    return {
      shift: s.shift,
      contracts: s.contracts.map(({ h: _h, ...shown }) => shown),
      quota: data.quota,
      calls: data.calls,
      tries: data.tries,
      reach: data.reach,
    } as T;
  }
  if (u.pathname === "/api/game/record") {
    const data = await getGameData();
    const seed = Number(u.searchParams.get("shift") ?? 0);
    const contract = Number(u.searchParams.get("contract") ?? 0);
    const s = getShift(data, seed);
    const c = s.contracts[contract];
    if (!c) throw new Error("Unknown contract.");
    return { record: c.h.record } as T;
  }
  throw new Error(`Unknown path: ${u.pathname}`);
}

export async function apiPost<T = any>(path: string, body: any): Promise<T> {
  if (!STATIC) return readAnswer(await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }));
  if (path === "/api/quote") {
    const meta = await getQuoteMeta();
    return makeQuote(meta, body) as T;
  }
  if (path === "/api/buy") {
    const meta = await getQuoteMeta();
    const q = quotes.get(body.quote_id);
    if (!q) throw new Error("Unknown quote.");
    if (q.today !== todayIso()) throw new Error("This quote is from another day. Ask for a new one.");
    const { load, fits } = crowding(meta, q.event_date, q.station, q.region, q.payout_cents);
    if (!fits) throw new Error("That day filled up while you were deciding.");
    if (load > q.crowding) throw new Error("Others bought cover for that day while you were deciding, so the price went up. Ask for a new price.");
    const id = (typeof crypto !== "undefined" && crypto.randomUUID) ? crypto.randomUUID() : `p-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const list = loadPolicies();
    list.push({ id, event_date: q.event_date, station: q.station, region: q.region, payout_cents: q.payout_cents });
    savePolicies(list);
    return { policy_id: id } as T;
  }
  if (path === "/api/game/offer") {
    const data = await getGameData();
    const s = getShift(data, Number(body.shift ?? 0));
    const c = s.contracts[Number(body.contract ?? 0)];
    if (!c) throw new Error("Unknown contract.");
    const offers: number[] = body.offers ?? [];
    const away = Boolean(body.away);
    if (offers.some((x) => x < STEP || x > MOST) || offers.some((x, i) => i > 0 && x <= offers[i - 1]) || !(offers.length || away)) {
      throw new Error(`An offer is between $${STEP} and $${MOST.toLocaleString("en-US")}, and a second one must be higher.`);
    }
    const h = c.h;
    const wetTotal = h.wet.reduce((a, b) => a + b, 0);
    const profit = (paid: number) => (paid ? Math.round(c.premium * YEARS - (paid * wetTotal) / WEEK) : 0);
    const signed = offers.slice(0, TRIES).find((x) => x >= h.least) ?? 0;
    const modelSigned = h.model >= h.least ? h.model : 0;
    if (!signed && !away && offers.length < TRIES) return { closed: false } as T;
    return {
      closed: true, signed, you: profit(signed), model_signed: modelSigned, model: profit(modelSigned),
      least: h.least, offer: h.model, wet: h.wet, days: h.days, record: h.record,
    } as T;
  }
  throw new Error(`Unknown path: ${path}`);
}
