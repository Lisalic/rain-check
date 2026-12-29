// Walks every page in headless Chrome. The API and the pages must be running. It adds quotes and a policy, so give the API a copy of data/ (RAINCHECK_DATA).
// PW=<folder of playwright-core> [API_PID=<pid to stop for the last part>] [SHOTS=<folder>] node web/scripts/walk.mjs
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)(process.env.PW), base = process.env.BASE ?? "http://127.0.0.1:3300", browser = await chromium.launch({ channel: "chrome" });
let bad = 0, down = false; const problems = [], outside = new Set();
const check = (name, ok, more = "") => { bad += !ok; console.log(ok ? "ok  " : "BAD ", name, ok ? "" : more); };
const open = async (o = {}) => {
  const p = await (await browser.newContext({ viewport: { width: 1440, height: 900 }, ...o })).newPage();
  p.on("pageerror", (e) => problems.push(String(e))); p.on("console", (m) => ["error", "warning"].includes(m.type()) && !/status of (409|422)/.test(m.text()) && !(down && /status of 50\d/.test(m.text())) && !/willReadFrequently/.test(m.text()) && problems.push(m.text()));
  p.on("request", (r) => { if (!r.url().startsWith(base) && !/^(data|blob):/.test(r.url())) outside.add(r.url()); });
  return p;
};
const sees = (p, name, text) => p.getByText(text).first().waitFor({ timeout: 15000 }).then(() => check(name, true), () => check(name, false));
const settled = (p) => p.waitForFunction(() => document.querySelector(".ticket")?.getAttribute("aria-busy") === "false", null, { timeout: 15000 });
const price = async (p) => { await p.waitForTimeout(380); await settled(p); return +(await p.locator("output").innerText()).replace(/[$,]/g, ""); };
const pick = async (p, name, option) => { await p.getByRole("combobox", { name }).click(); await p.getByRole("option", { name: option }).click(); };

async function map() {
  const p = await open(); await p.goto(`${base}/map`, { waitUntil: "networkidle" });
  const first = await price(p), amount = p.getByLabel("If it rains, you get"), text = () => p.locator(".stub").innerText(); check("map: a price is there on opening", first > 0);
  check("map: station and chance are named", /Austin-Camp Mabry, \d+ km/.test(await text()) && /\d+ of 100 days/.test(await text()));
  await p.getByText("Price details").click(); const parts = (await p.locator(".sum td:last-child").allInnerTexts()).map((x) => Math.round(+x.replace(/[$,]/g, "") * 100)); check("map: the parts add up to the price", parts.slice(0, -1).reduce((a, b) => a + b) === parts.at(-1) && Math.round(parts.at(-1) / 100) === first, parts.join());
  await p.getByText("0.25", { exact: true }).click(); const mid = await price(p); await p.getByText("0.50", { exact: true }).click(); const high = await price(p); check(`map: more rain needed, lower price: ${first} > ${mid} > ${high}`, first > mid && mid > high);
  await amount.fill("40000"); check("map: double the amount, double the price", Math.abs((await price(p)) / high - 2) < 0.01);
  await pick(p, /Place/, "Seattle, WA"); await price(p); check("map: the list moves the pin and the price", /Seattle/.test(await text()), await text());
  const land = () => p.evaluate(() => { const c = document.querySelector("canvas"), d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; let n = 0, h = 0; for (let i = 0; i < d.length; i += 4) { if (d[i + 3]) n++; h = (h * 31 + d[i]) | 0; } return [n, h]; });
  const a = await land(), day = () => p.getByRole("button", { name: /^Day/ }).innerText(), was = await day(); check("map: painted", a[0] > 500000, a);
  await p.getByLabel("Day of the year").fill("250"); await price(p); check("map: the slider changes the date and the picture", (await day()) !== was && /Sep 7/.test(await day()) && (await land())[1] !== a[1], await day());
  await p.getByRole("button", { name: /^Day/ }).click(); await p.getByRole("button", { name: "Later month" }).click(); await p.locator(".days button").nth(9).click(); await price(p); check("map: the calendar moves the slider", +(await p.getByLabel("Day of the year").inputValue()) === 283, await p.getByLabel("Day of the year").inputValue());
  const box = await p.locator(".map").boundingBox(); await p.mouse.click(box.x + box.width * 0.45, box.y + box.height * 0.3); await price(p); check("map: a click prices that point", !/Seattle/.test(await text()) && /° N/.test(await p.getByRole("combobox").innerText()));
  await p.getByRole("button", { name: "Play the year" }).click(); await p.waitForTimeout(900); const moved = await p.getByLabel("Day of the year").inputValue(); await p.getByRole("button", { name: "Pause" }).click(); check("map: the year plays and stops", +moved > 283, moved); await price(p);
  await p.getByRole("button", { name: "Add simulated policy" }).click(); await sees(p, "map: a policy is booked", "Policy added");
  await amount.fill("99999"); await sees(p, "map: refuses too large an amount", /between \$100 and \$50000/); await amount.fill(""); await p.waitForTimeout(700); check("map: refuses an empty amount", await p.getByText(/between \$100 and \$50000/).isVisible());
  await p.goto(`${base}/map?lat=41.5&lon=-67.5`, { waitUntil: "networkidle" }); await sees(p, "map: refuses a place far from any station", /too far to settle/);
  await p.goto(`${base}/map?lat=39.74&lon=-104.99`, { waitUntil: "networkidle" }); await price(p); check("map: a link opens a place", /Denver/.test(await p.getByRole("combobox").innerText()));
}
async function keyboard() {
  const p = await open({ reducedMotion: "reduce" }); await p.goto(`${base}/map`, { waitUntil: "networkidle" }); await price(p); const place = () => p.getByRole("combobox").innerText(), stub = () => p.locator(".stub").innerText();
  await p.getByRole("combobox").focus(); await p.keyboard.press("Enter"); await p.keyboard.press("ArrowDown"); await p.keyboard.press("ArrowDown"); await p.keyboard.press("Enter"); await price(p); check("keyboard: place", /Los Angeles/.test(await place()));
  await p.keyboard.type("bos"); await p.keyboard.press("Enter"); await price(p); check("keyboard: typing finds a place", /Boston/.test(await place()));
  const day = p.getByRole("button", { name: /^Day/ }), old = await day.innerText(); await p.keyboard.press("Tab"); await p.keyboard.press("Enter"); await p.keyboard.press("PageDown"); await p.keyboard.press("ArrowRight"); await p.keyboard.press("Enter"); await price(p); check("keyboard: date", (await day.innerText()) !== old);
  check("keyboard: focus returns to the date", await p.evaluate(() => document.activeElement.getAttribute("aria-haspopup") === "dialog"));
  await p.keyboard.press("Enter"); await p.keyboard.press("Escape"); check("keyboard: Escape closes the calendar", !(await p.getByRole("dialog").isVisible()));
  const was = await stub(); await p.keyboard.press("Tab"); check("keyboard: the map is next", await p.evaluate(() => document.activeElement.getAttribute("role") === "application")); for (let i = 0; i < 12; i++) await p.keyboard.press("ArrowLeft"); await price(p); check("keyboard: the pin moves the price", (await stub()) !== was);
  await p.locator("input[type=radio]:checked").focus(); await p.keyboard.press("ArrowRight"); await price(p); check("keyboard: rain amount", await p.locator("input[value='0.25']").isChecked());
  await p.keyboard.press("Tab"); await p.keyboard.press("Enter"); await sees(p, "keyboard: buys", "Policy added");
  check("reduced motion: nothing animates", await p.evaluate(() => document.getAnimations().length === 0));
  await p.goto(`${base}/data#odds`, { waitUntil: "networkidle" }); await p.locator(".chart svg").focus(); await p.keyboard.press("ArrowRight"); check("keyboard: chart reads out", await p.locator(".chart .tip").isVisible());
}
async function rest() {
  const p = await open(), main = async () => (await p.locator("main").innerText()), usd = (c) => (c / 100).toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  await p.goto(`${base}/data`, { waitUntil: "networkidle" }); for (const x of ["99.46%", "survival rate", "5 failures per 1,000 years"]) check(`storms: ${x}`, (await main()).includes(x));
  await p.getByText("Survival by decade", { exact: true }).click(); check("storms: shows all periods", (await main()).includes("All periods"));
  await p.getByRole("link", { name: "1985–2025 replay" }).click(); await sees(p, "years: heading", "1985–2025 replay"); await p.locator(".lows > div").first().waitFor(); check("years: shows avg cash on hand", (await p.locator(".stub").innerText()).includes("$1.2M"));
  await p.getByText("0.50 in").click(); await p.waitForTimeout(1500); check("years: the rain amount updates stats", (await p.locator(".stub").innerText()).includes("$694k"));
  await p.locator(".lows > div").first().hover(); check("years: a year reads out", await p.locator(".lows > div").first().locator(".tip").isVisible());
  const book = await (await p.request.get(`${base}/api/dashboard`)).json(); await p.getByRole("link", { name: "Example model run" }).click(); await sees(p, "book: heading", "Model ran on real rain data from 2025"); for (const s of await p.locator("summary").all()) await s.click(); let t = await main(); for (const c of [book.totals.payouts, book.expected_payouts, book.regions[0].exposure, book.worst_days[0].paid]) check(`book: ${usd(c)}`, t.includes(usd(c)));
  await p.locator(".cols > div").nth(4).hover(); check("book: a month reads out", await p.locator(".cols > div").nth(4).locator(".tip").isVisible());
  await p.getByRole("link", { name: "Model accuracy" }).click(); await sees(p, "odds: heading", "Predicted and actual rain"); await p.getByText("Model vs. historical average").click(); t = await main(); for (const x of ["+5%", "1.07%", "0.21%", "0.79%", "Rained 5% more than predicted", "Rained 25% more than predicted", "Rained 28% less than predicted"]) check(`odds: ${x}`, t.includes(x));
  for (const [from, to] of [["quote", "/map"], ["insurer", "/data"], ["replay", "/data#years"], ["model", "/data#odds"], ["info", "/data"]]) { await p.goto(`${base}/${from}`); check(`old address /${from} leads to ${to}`, p.url() === base + to, p.url()); }
}
const seat = (p, shift, count = 10) => p.goto(`${base}/?shift=${shift}&count=${count}`, { waitUntil: "networkidle" });
const deals = async (p, shift, count = 12) => (await (await p.request.get(`${base}/api/game?shift=${shift}&count=${count}`)).json()).contracts.slice(0, 10);
const cash = (t) => +t.replace("−", "-").replace(/[$,+]/g, "");
/** Plays a whole shift through the page and adds up the money again from the API. */
async function game() {
  const p = await open(), shift = 4242; await seat(p, shift); const cards = await deals(p, shift);
  const intro = await p.locator("main").innerText(); check("game: a shift starts with a way to win", /Beat the model/i.test(intro));
  await p.getByRole("button", { name: "Open the desk" }).click(); let you = 0, model = 0, signed = 0;
  for (const [i, c] of cards.entries()) {
    await p.getByRole("heading", { name: c.event, exact: true }).waitFor();
    if (i === 0) {
      const t = await p.locator("main").innerText(); check("game: the contract shows its terms", t.includes(c.station) && t.includes(`$${c.premium.toLocaleString("en-US")}`) && t.includes(c.says));
      await p.locator("#offer").fill(""); check("game: an empty offer says so", await p.getByText("Enter an amount").isVisible()); await p.getByRole("button", { name: "Make offer" }).click(); await sees(p, "game: an empty offer is refused", /\$100 to \$9,999,900/);
      await p.getByRole("button", { name: "Call weather office (3 left)" }).click(); await sees(p, "game: the weather office answers", /Weather office:/);
      await p.locator("#offer").fill("5000"); await p.getByRole("button", { name: "More" }).click(); const now = cash(await p.locator("#offer").inputValue()); check("game: plus raises the offer", now > 5000, now);
      const room = Math.min(70, Math.floor((70 * c.premium) / now)); check("game: it says how much rain an offer can take", (await p.locator(".room").innerText()).includes(`Break-even: ${room} wet day`), room);
    }
    const middle = Math.round(Math.sqrt(c.low * c.high) / 100) * 100, offers = i === 1 ? [100] : i === 2 ? [] : i % 2 ? [c.high] : [100, middle], away = i === 1 || i === 2;
    for (const [n, o] of offers.entries()) { await p.locator("#offer").fill(String(o)); await p.locator("#offer").press("Enter"); if (offers[n + 1] || away) await p.getByRole("button", { name: "Make last offer" }).waitFor(); }
    if (i === 1) { await p.locator("#offer").fill("100"); await p.getByRole("button", { name: "Make last offer" }).click(); await sees(p, "game: a second offer must be higher", /Must be above/); }
    if (away) await p.getByRole("button", { name: "Send away" }).click();
    const r = await (await p.request.post(`${base}/api/game/offer`, { data: { shift, contract: i, count: 12, offers, away } })).json(); you += r.you; model += r.model; signed += r.signed > 0;
    await p.locator(".verdict").waitFor();
    if (i === 3) { await p.waitForTimeout(500); check("game: the years play", /^20\d\d$/.test((await p.locator(".verdict .label").innerText()).trim())); if (process.env.SHOTS) await p.screenshot({ path: `${process.env.SHOTS}/years.png` }); }
    const skip = p.getByRole("button", { name: "Skip" }); if (i === 5) { await skip.click(); check("game: skip shows the result", await p.locator(".outcome .mid").isVisible()); } await p.locator(".outcome .mid").waitFor();
    const wet = r.wet.reduce((x, y) => x + y), room = r.signed ? Math.min(70, Math.floor((70 * c.premium) / r.signed + 1e-9)) : 70, red = await p.locator(".ticket.over").count(); check(`game: the counter ends at ${wet}${r.signed ? `, limit ${room}` : ""}, ${red ? "red" : "yellow"}`, (await p.locator(".gauge strong").innerText()) === String(wet) && !!red === (r.signed > 0 && wet > room) && (!r.signed || !!red === r.you < 0));
    const told = await p.locator(".outcome .mid").innerText(); check(`game: contract ${i + 1} tells what the service says (${told})`, r.signed ? cash(told) === r.you : told === "No contract", r.you);
    if (i === 4) { await p.goto(`${base}/map`); await p.goto(base, { waitUntil: "networkidle" }); check("game: leaving and returning keeps the shift", (await p.getByRole("heading", { name: c.event, exact: true }).isVisible()) && (await p.locator(".verdict").isVisible())); }
    await p.getByRole("button", { name: /Next customer|See the result/ }).click();
  }
  await p.locator(".pairs").waitFor(); const [a, b] = await p.locator(".pairs .big").allInnerTexts(); check(`game: totals add up (${a} and ${b})`, cash(a) === you && cash(b) === model, `${you} ${model}`);
  const h = await p.locator("h1").innerText(); check(`game: the verdict follows the rules (${h})`, (h === "You beat the model") === (you > model)); check("game: ten contracts in the list", (await p.locator(".ledger li").count()) === 10);
  await p.getByRole("button", { name: "Play again" }).click(); await p.getByRole("heading").first().waitFor(); check("game: play again opens a new shift", await p.locator("#offer").isVisible());
  const q = await open({ reducedMotion: "reduce", viewport: { width: 390, height: 844 } }), focused = () => q.evaluate(() => document.activeElement.id === "offer"); await seat(q, 9); await q.getByRole("button", { name: "Open the desk" }).focus(); await q.keyboard.press("Enter"); await q.locator("#offer").waitFor(); await q.waitForTimeout(200);
  for (let i = 0; i < 9 && !(await focused()); i++) await q.keyboard.press("Tab");
  check("game: keyboard reaches the offer", await focused()); await q.keyboard.press("ControlOrMeta+a"); await q.keyboard.type("9000000"); await q.keyboard.press("Enter"); await q.locator(".outcome .mid").waitFor(); check("game: reduced motion shows the result at once", (await q.evaluate(() => document.getAnimations().length === 0)) && !(await q.getByRole("button", { name: "Skip" }).isVisible()));
  const wide = await q.evaluate(() => document.documentElement.scrollWidth - innerWidth); check("game: a contract fits a phone", wide <= 0, wide);
}
async function sizes() {
  await Promise.all([[390, "light"], [390, "dark"], [768, "light"], [1440, "dark"], [320, "light"]].map(async ([width, colorScheme]) => {
    const p = await open({ viewport: { width, height: 844 }, colorScheme });
    for (const path of ["/", "/map", "/data", "/data#years", "/data#book", "/data#odds"]) { await p.goto("about:blank"); await p.goto(base + path, { waitUntil: "networkidle" }); for (const s of await p.locator("summary").all()) await s.click(); const w = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); check(`${path} at ${width} ${colorScheme}: no sideways scroll`, w <= 0, w); }
    await p.goto(`${base}/map`, { waitUntil: "networkidle" }); await price(p); await p.getByRole("button", { name: /^Day/ }).click(); const b = await p.getByRole("dialog").boundingBox(); check(`calendar fits at ${width}`, b.x >= 0 && b.x + b.width <= width, JSON.stringify(b));
  }));
}
await Promise.all([game(), map(), keyboard(), rest(), sizes()].map((x) => x.catch((e) => check("walk", false, String(e).slice(0, 700)))));
if (process.env.API_PID) {
  down = true; process.kill(+process.env.API_PID); const p = await open(); await p.waitForTimeout(1500);
  for (const path of ["/", "/map", "/data", "/data#years", "/data#book", "/data#odds"]) { await p.goto("about:blank"); await p.goto(base + path); await sees(p, `${path} says when the service is down`, /not answering/); }
}
check("no requests to other servers", outside.size === 0, [...outside].join(" ")); check("no script errors", problems.length === 0, problems.slice(0, 5).join(" | ").slice(0, 900));
await browser.close(); console.log(bad ? `${bad} checks failed` : "every check passed"); process.exit(bad ? 1 : 0);
