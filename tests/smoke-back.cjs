// Page check in a real browser the size of a phone: the Back button goes one step back and never out of the app before the
// first page, in English and Spanish, with no signal, after a reload, and the place looked up is in no address, history entry or request.
// Run: PLAYWRIGHT_PATH=.../node_modules/playwright node tests/smoke-back.cjs http://127.0.0.1:8775/   (out/ served there; localhost, so a state can be saved)
const { chromium, devices } = require(process.env.PLAYWRIGHT_PATH || "playwright");
const BASE = process.argv[2] || "http://127.0.0.1:8775/", ZIP = "76528", SPOT = /31\.4\d|-97\.7\d/;
let bad = 0;
const check = (who, what, ok, more = "") => {
  if (!ok) bad++;
  console.log(`${ok ? "ok  " : "FAIL"} ${who}: ${what}${ok ? "" : " " + more}`);
};
async function phone(browser, lang, who, opts = {}) {
  const ctx = await browser.newContext({ ...devices["Pixel 7"], locale: lang === "es" ? "es-US" : "en-US", ...opts });
  const p = await ctx.newPage(), asked = [], errs = [];
  ctx.on("request", (r) => asked.push(r.url() + (r.postData() || "")));
  p.on("pageerror", (e) => errs.push(e.message.slice(0, 200)));
  await p.goto(BASE);
  await p.getByRole("button", { name: "OK", exact: true }).click();
  const at = () => p.evaluate(() => ({ y: Math.round(scrollY), path: location.pathname + location.search, n: navigation.currentEntry.index, report: !!document.getElementById("gt-report"), ok: document.documentElement.hasAttribute("data-opening"), open: document.querySelectorAll("#gt-report details[open]").length, zip: document.getElementById("zip")?.value, state: JSON.stringify(Object.entries(history.state || {}).filter(([k]) => !k.startsWith("__"))) + location.href }));
  // Waits until the page has stopped moving.
  const rest = async () => {
    let was = "", same = 0;
    for (let i = 0; i < 80 && same < 6; i++) {
      await p.waitForTimeout(100);
      const s = JSON.stringify(await at().catch(() => i));
      same = s === was ? same + 1 : 0;
      was = s;
    }
    const s = await at();
    check(who, `no ZIP in the address or history at step ${s.n}`, !s.state.includes(ZIP) && !SPOT.test(s.state), s.state);
    return s;
  };
  const back = async () => (await p.evaluate(() => history.back()), rest());
  const lookUp = async () => {
    await p.fill("#zip", ZIP);
    await p.press("#zip", "Enter");
    await p.waitForSelector("#gt-report");
    return rest();
  };
  // Opens the water section and brings a linked name to the middle of the screen.
  const toTerm = async () => {
    await p.locator("#sec-water summary").first().click();
    const a = p.locator("#sec-water a.term:visible").first();
    await a.waitFor();
    await a.evaluate((el) => el.scrollIntoView({ block: "center" }));
    await rest();
    return a;
  };
  const top = (a) => a.evaluate((el) => Math.round(el.getBoundingClientRect().top));
  const end = async () => {
    const told = asked.filter((u) => u.includes(ZIP) || SPOT.test(u));
    check(who, "the place was in no request", !told.length, told[0]);
    check(who, "no page errors", !errs.length, errs.join(" / "));
    await ctx.close();
  };
  return { p, ctx, at, rest, back, lookUp, toTerm, top, end };
}
const near = (a, b) => Math.abs(a - b) <= 3;

async function steps(b, lang, who, opts, before) {
  const h = await phone(b, lang, who, opts), { p } = h;
  if (before) await before(h);
  const first = await h.rest();
  check(who, "starts at the first page, where Back closes the app", first.n === 0 && !first.report);
  const r = await h.lookUp();
  check(who, "a report is one step", r.n === 1 && r.report && r.y === 0, JSON.stringify(r));
  const a = await h.toTerm(), t0 = await h.top(a), s0 = await h.at();
  await a.click();
  const card = await h.rest();
  check(who, "a science card is another step", card.n === 2 && card.open > s0.open && !near(card.y, s0.y), JSON.stringify(card));
  const s1 = await h.back();
  check(who, "Back from the card: the line they were reading, sections still open", s1.n === 1 && near(await h.top(a), t0) && s1.open >= s0.open, `${t0} ${await h.top(a)} ${JSON.stringify(s1)}`);
  await p.locator('header a[href="/about/"]').click();
  await p.waitForURL("**/about/");
  await h.rest();
  const s2 = await h.back();
  check(who, "Back from About: the same report, same cards open", s2.report && s2.path === "/" && s2.open === s1.open, JSON.stringify([s1, s2]));
  const sum = (await p.locator("#gt-report h1").textContent()) || "";
  check(who, "it is still that place", sum.includes(ZIP), sum);
  check(who, "no opening screen", !s2.ok);
  const s3 = await h.back();
  check(who, "Back from the report: the first page, with the ZIP still typed", !s3.report && s3.n === 0 && s3.zip === ZIP && !s3.ok, JSON.stringify(s3));
  await h.end();
}

/** From deep in a report to About, a science card and back: the scroll too. */
async function place(b, who) {
  const h = await phone(b, "en", who), { p } = h;
  await h.lookUp();
  const a = await h.toTerm(), t0 = await h.top(a), s0 = await h.at();
  // The header is far up, so press its link without scrolling there.
  for (const [link, url] of [['header a[href="/about/"]', "**/about/"], ['header a[href="/science/"]', "**/science/"]]) {
    await p.locator(link).evaluate((el) => el.click());
    await p.waitForURL(url);
    await h.rest();
    if (url.includes("science")) {
      await p.locator('main a[href="/science/lead/"]').click();
      await p.waitForURL("**/science/lead/");
      await h.rest();
      const term = p.locator("#gt-card a.term").first();
      if (await term.count()) {
        await term.click();
        await p.waitForURL((u) => !u.pathname.includes("/lead/"));
        await h.rest();
        check(who, "Back from a card to the card before it", (await h.back()).path === "/science/lead/");
      }
      check(who, "Back from a card to the list", (await h.back()).path === "/science/");
    }
    const s = await h.back(), t = await h.top(p.locator("#sec-water a.term:visible").first());
    check(who, `Back to the same line from ${url.slice(3)}`, near(t, t0) && s.open === s0.open, `${t0} ${t} ${JSON.stringify([s0, s])}`);
  }
  // The menu at the top, then "Look up another place": one press leads to the first page, and no step is left behind it.
  await p.evaluate(() => scrollTo(0, 0));
  await p.locator("#gt-report ~ details summary, details[data-no-read] > summary").first().click();
  await p.locator('nav a[href="#sec-air"]:visible').click();
  check(who, "the menu is a step", (await h.rest()).n === 2);
  await p.locator("header a[lang=en]", { hasText: "Ground Truth" }).evaluate((el) => el.click());
  const home = await h.rest();
  check(who, "the site's name leads to the first page", !home.report && home.n === 0 && home.y === 0, JSON.stringify(home));
  await p.evaluate(() => history.forward());
  check(who, "Forward opens the report again", (await h.rest()).report);
  await h.back();
  await h.end();
}

/** Picking a town, then Back from its report: the county, the town, the map and the scroll. */
async function town(b, who) {
  const h = await phone(b, "en", who), { p } = h;
  await h.lookUp();
  await h.back();
  await p.selectOption("#gt-county", "Coryell");
  const key = await p.locator("#gt-town option", { hasText: /^Gatesville$/ }).getAttribute("value");
  await p.selectOption("#gt-town", key);
  await h.rest();
  const map = () => p.locator("#gt-map svg > g").first().getAttribute("transform");
  const go = p.getByRole("button", { name: /middle of Gatesville/ });
  await go.evaluate((el) => el.scrollIntoView({ block: "center" }));
  const s0 = await h.rest(), t0 = await h.top(go), m0 = await map();
  await go.click();
  await p.waitForSelector("#gt-report");
  check(who, "a town's report is a step", (await h.rest()).n === 1);
  const s1 = await h.back();
  check(who, "Back: the town is still picked, at the same spot", (await p.inputValue("#gt-town")) === key && near(await h.top(go), t0), JSON.stringify([s0, s1]));
  check(who, "Back: the map is still zoomed in there", (await map()) === m0 && /scale\(12\)/.test(m0), `${m0} ${await map()}`);
  await h.end();
}

/** Loading the page again forgets the report, by design. Back must not be left with steps that do nothing. */
async function reload(b, who) {
  const h = await phone(b, "en", who), { p } = h;
  await h.lookUp();
  const a = await h.toTerm();
  await a.click();
  await h.rest();
  await p.reload();
  const s = await h.rest();
  check(who, "after a reload: the first page, with nothing behind it", !s.report && s.n === 0 && !s.ok, JSON.stringify(s));
  check(who, "and a lookup works as before", (await h.lookUp()).n === 1 && !(await h.back()).report);
  await h.end();
}

/** With Texas saved and no signal at all. */
async function noSignal(h) {
  const { p, ctx } = h;
  await h.lookUp();
  await p.locator("#gt-save-top button").click();
  await p.waitForSelector("#gt-save", { timeout: 60000 });
  await p.evaluate(() => navigator.serviceWorker.ready);
  await h.rest();
  await ctx.setOffline(true);
  await p.goto(BASE);
  await p.waitForSelector("#zip");
  // A new tab, so its history starts here, as when the app is opened.
  const q = await ctx.newPage();
  await p.close();
  await q.goto(BASE);
  return q;
}
async function offline(b, lang, who) {
  const h0 = await phone(b, lang, who), q = await noSignal(h0);
  const at = () => q.evaluate(() => ({ n: navigation.currentEntry.index, path: location.pathname, report: !!document.getElementById("gt-report"), ok: document.documentElement.hasAttribute("data-opening"), open: document.querySelectorAll("#gt-report details[open]").length, y: Math.round(scrollY) }));
  const back = async () => (await q.evaluate(() => history.back()), await q.waitForTimeout(1500), at());
  const list = await q.locator("section", { hasText: lang === "es" ? "Guardado en este aparato" : "Saved on this device" }).last().textContent();
  check(who, "the saved list says a copy can miss new notices", list.includes(lang === "es" ? "pueden faltar avisos nuevos" : "can miss new notices"), list);
  await q.fill("#zip", ZIP);
  await q.press("#zip", "Enter");
  await q.waitForSelector("#gt-saved-copy", { timeout: 20000 });
  check(who, "the report says notices may be newer", (await q.locator("#gt-saved-copy").textContent()).includes(lang === "es" ? "hervir el agua" : "boil your water"));
  await q.locator("#sec-water summary").first().click();
  await q.waitForTimeout(1200);
  const s0 = await at();
  for (const [x, url] of [["about", "**/about/"], ["science", "**/science/"]]) {
    await q.locator(`header a[href="/${x}/"]`).click();
    await q.waitForURL(url);
    await q.waitForTimeout(800);
    if (x === "science") {
      await q.locator('main a[href="/science/lead/"]').click();
      await q.waitForURL("**/science/lead/");
      check(who, "a card never opened before opens", (await q.locator("#gt-card h1").count()) === 1);
      await back();
    }
    const s = await back();
    check(who, `Back from ${x} to the report`, s.report && s.n === 1 && s.open === s0.open && !s.ok, JSON.stringify([s0, s]));
  }
  const s = await back();
  check(who, "Back to the first page", !s.report && s.n === 0 && !s.ok, JSON.stringify(s));
  await h0.ctx.close();
}

/** Before OK: About, then Back, asks again. After OK it never does. */
async function opening(b, who) {
  const ctx = await b.newContext({ ...devices["Pixel 7"] }), p = await ctx.newPage();
  await p.goto(BASE);
  await p.locator("#gt-opening a").click();
  await p.waitForURL("**/about/#limits");
  await p.waitForTimeout(800);
  await p.evaluate(() => history.back());
  await p.waitForTimeout(1000);
  const up = () => p.evaluate(() => document.documentElement.hasAttribute("data-opening"));
  check(who, "before OK the opening screen is still there", await up());
  await p.getByRole("button", { name: "OK", exact: true }).click();
  await p.locator('header a[href="/about/"]').click();
  await p.waitForURL("**/about/");
  await p.waitForTimeout(500);
  await p.evaluate(() => history.back());
  await p.waitForTimeout(1000);
  check(who, "after OK it stays away", !(await up()));
  await ctx.close();
}

(async () => {
  const b = await chromium.launch(), only = process.argv[3];
  const all = {
    english: (w) => steps(b, "en", w),
    spanish: (w) => steps(b, "es", w),
    computer: (w) => steps(b, "en", w, { viewport: { width: 1400, height: 900 }, isMobile: false, hasTouch: false }),
    place: (w) => place(b, w),
    town: (w) => town(b, w),
    reload: (w) => reload(b, w),
    "no signal": (w) => offline(b, "en", w),
    "no signal, Spanish": (w) => offline(b, "es", w),
    opening: (w) => opening(b, w),
  };
  await Promise.all(Object.entries(all).filter(([k]) => !only || k === only).map(([k, f]) => f(k).catch((e) => check(k, "ran to the end", false, e.message.slice(0, 600)))));
  await b.close();
  console.log(bad ? `${bad} FAILED` : "all good");
  process.exit(bad ? 1 : 0);
})();
