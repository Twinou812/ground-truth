// Run: npx jiti tests/offline.test.ts
// Saving a state for no signal, run on the site's own sw.js and saved.ts with a pretend browser cache and network.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";
import { loadState } from "../src/lib/data";
import { isOld, siteVersion } from "../src/lib/version";

const SITE = "https://site.test";
const print = (b: string) => createHash("sha256").update(b).digest("hex").slice(0, 12);
const pathOf = (r: unknown) => new URL(typeof r === "string" ? r : (r as { url: string }).url, SITE).pathname;

class FakeCache {
  m = new Map<string, Response>();
  async match(r: unknown) { return this.m.get(pathOf(r))?.clone(); }
  async put(r: unknown, res: Response) { if (room-- <= 0) throw new Error("QuotaExceededError"); this.m.set(pathOf(r), res.clone()); }
  async add(r: unknown) { const res = await net(r); if (!res.ok) throw new Error("no"); await this.put(r, res); }
  async delete(r: unknown) { return this.m.delete(pathOf(r)); }
  async keys() { return [...this.m.keys()].map((p) => ({ url: SITE + p })); }
}
class FakeCaches {
  c = new Map<string, FakeCache>();
  async open(k: string) { if (!this.c.has(k)) this.c.set(k, new FakeCache()); return this.c.get(k)!; }
  async keys() { return [...this.c.keys()]; }
  async delete(k: string) { return this.c.delete(k); }
  async match(r: unknown) { for (const c of this.c.values()) { const x = await c.match(r); if (x) return x; } }
}

let store = new FakeCaches();
let files: Record<string, string> = {};
let signal = true;
let slow = false;
let breaks = false;
let room = Infinity;
let asked: string[] = [];
async function net(r: unknown): Promise<Response> {
  const p = pathOf(r);
  asked.push(p);
  if (slow) await new Promise(() => {});
  if (!signal) throw new TypeError("Failed to fetch");
  if (breaks) return new Response(new ReadableStream({ start(c) { c.enqueue(new Uint8Array(1)); c.error(new TypeError("network error")); } }));
  const res = p in files ? new Response(files[p]) : new Response("", { status: 404 });
  Object.defineProperty(res, "type", { value: "basic" });
  return res;
}

/** A build of the site: its pages, and each state's files with their list, as stamp-sw.mjs makes them. */
function build(states: Record<string, Record<string, string>>) {
  files = { "/": "home", "/about/": "about", "/science/": "science", "/_next/static/a.js": "code" };
  for (const [st, own] of Object.entries(states)) {
    const all: Record<string, string> = { [`/data/${st}/zcta.json`]: "z", [`/data/local/${st}.json`]: "{}", [`/data/cards/all.${st}.en.json`]: "cards", ...own };
    Object.assign(files, all);
    const rows = Object.entries(all).map(([f, x]) => ({ f, h: print(x), b: x.length }));
    files[`/data/local/${st}.files.json`] = JSON.stringify({ state: st, version: print(JSON.stringify(rows)), bytes: rows.reduce((n, r) => n + r.b, 0), sent: 9, files: rows });
  }
}

/** Starts sw.js as a browser would, and answers requests through it. */
function worker(name: string) {
  const on: Record<string, (e: unknown) => void> = {};
  const self = { addEventListener: (k: string, f: (e: unknown) => void) => (on[k] = f), skipWaiting() {}, clients: { claim: async () => {} }, location: { origin: SITE } };
  const src = readFileSync("public/sw.js", "utf8").replace('const BUILD = "dev"', `const BUILD = "${name}"`).replace("const PRECACHE = []", 'const PRECACHE = ["/_next/static/a.js"]').replace("PATIENCE = 6000", "PATIENCE = 30");
  vm.runInNewContext(src, { self, caches: store, fetch: net, URL, Response, Promise, Map, JSON, setTimeout, clearTimeout, console });
  const run = async (k: string) => { const waits: Promise<unknown>[] = []; on[k]({ waitUntil: (p: Promise<unknown>) => waits.push(p) }); await Promise.all(waits); };
  return {
    install: async () => { await run("install"); await run("activate"); },
    get: async (path: string, mode = "cors") => {
      let answer: Promise<Response> | undefined;
      const waits: Promise<unknown>[] = [];
      on.fetch({ request: { url: SITE + path, method: "GET", mode }, respondWith: (p: Promise<Response>) => (answer = p), waitUntil: (p: Promise<unknown>) => waits.push(p) });
      const res = await (answer ?? net(path));
      await Promise.all(waits);
      return res;
    },
  };
}

let sw = worker("one");
Object.assign(globalThis, { window: { caches: store }, caches: store });
Object.defineProperty(globalThis, "navigator", { value: { serviceWorker: {} }, configurable: true });
(globalThis.window as unknown as { caches: unknown }).caches = store;
globalThis.fetch = ((r: string) => sw.get(r)) as typeof fetch;
function fresh() {
  store = new FakeCaches();
  signal = true; slow = false; breaks = false; room = Infinity; asked = [];
  Object.assign(globalThis, { caches: store });
}

let n = 0;
async function t(name: string, fn: () => Promise<void>) { fresh(); await fn(); n++; console.log("ok", name); }
const holds = (part: string) => [...store.c.values()].flatMap((c) => [...c.m.keys()]).filter((p) => p.includes(part));

async function main() {
  const { savedStates, saveSize, saveState, removeState, refreshSaved, keepFromBefore } = await import("../src/lib/saved");

  await t("looking a state up keeps none of its data, and the site's own pages open with no signal", async () => {
    build({ TX: { "/data/TX/water-systems.json": "w" } });
    sw = worker("one"); await sw.install();
    for (const f of ["/data/TX/zcta.json", "/data/TX/water-systems.json", "/data/local/TX.json", "/data/cards/all.TX.en.json"]) assert.equal((await sw.get(f)).status, 200);
    await sw.get("/", "navigate");
    assert.deepEqual(holds("TX"), []);
    assert.deepEqual(await savedStates(), []);
    signal = false;
    assert.equal(await (await sw.get("/", "navigate")).text(), "home");
    assert.equal(await (await sw.get("/_next/static/a.js")).text(), "code");
    await assert.rejects(sw.get("/data/TX/zcta.json"), TypeError);
  });

  await t("a saved state works with no signal, others don't, and removing it leaves nothing", async () => {
    build({ TX: { "/data/TX/water-systems.json": "w" }, LA: {} });
    sw = worker("one"); await sw.install();
    assert.equal((await saveSize("TX"))?.sent, 9);
    const steps: number[] = [];
    await saveState("TX", (x) => steps.push(x));
    assert.equal(steps.at(-1), 1);
    assert.deepEqual((await savedStates()).map((s) => [s.state, s.from]), [["TX", undefined]]);
    signal = false;
    assert.equal(await (await sw.get("/data/TX/water-systems.json")).text(), "w");
    assert.equal(await (await sw.get("/data/local/TX.json")).text(), "{}");
    assert.equal(await (await sw.get("/data/cards/all.TX.en.json")).text(), "cards");
    await assert.rejects(sw.get("/data/LA/zcta.json"), TypeError);
    signal = true;
    await removeState("TX");
    assert.deepEqual(holds("TX"), []);
  });

  await t("a weak signal gives way to the saved copy, and a good one gives the newest", async () => {
    build({ TX: {} });
    sw = worker("one"); await sw.install(); await saveState("TX");
    build({ TX: { "/data/TX/zcta.json": "newer" } });
    assert.equal(await (await sw.get("/data/TX/zcta.json")).text(), "newer");
    slow = true;
    assert.equal(await (await sw.get("/data/TX/zcta.json")).text(), "z");
    // One that breaks off in the middle of the file.
    slow = false; breaks = true;
    assert.equal(await (await sw.get("/data/TX/zcta.json")).text(), "z");
  });

  await t("a full device still shows pages that arrived, and what a closed page left half saved goes away", async () => {
    build({ TX: {} });
    sw = worker("one"); await sw.install();
    room = 0;
    assert.equal(await (await sw.get("/about/", "navigate")).text(), "about");
    await assert.rejects(saveState("TX"));
    room = Infinity;
    const half = await store.open("gt-state-TX-half");
    await half.put("/data/TX/zcta.json", new Response("half"));
    signal = false;
    await assert.rejects(sw.get("/data/TX/zcta.json"), TypeError);
    // One that may still be running in another tab is left alone; an old one isn't.
    await half.put("/saved/started", new Response(String(Date.now())));
    assert.deepEqual(await savedStates(), []);
    assert.equal(holds("TX").length, 1);
    await half.put("/saved/started", new Response("0"));
    await savedStates();
    assert.deepEqual(holds("TX"), []);
  });

  await t("moving an older version's states survives a full device and a stalled signal, and goes on next time", async () => {
    const old = await store.open("gt-oldbuild");
    for (const st of ["TX", "LA"]) for (const f of ["a", "b", "zcta"]) await old.put(`/data/${st}/${f}.json`, new Response(st + f));
    build({ TX: {}, LA: {} });
    sw = worker("two");
    await sw.install.call(null).catch(() => {}); // room for everything
    assert.equal((await savedStates()).length, 2);
    // Again, with room for only a few files.
    fresh();
    const again = await store.open("gt-oldbuild");
    for (const st of ["TX", "LA"]) for (const f of ["a", "b", "zcta"]) await again.put(`/data/${st}/${f}.json`, new Response(st + f));
    sw = worker("two");
    room = 8; // the site's 4 pages, then 4 files
    await sw.install();
    assert.equal(holds("/data/").filter((p) => /(a|b|zcta)\.json$/.test(p)).length, 6, "no file is lost");
    room = Infinity;
    sw = worker("three"); await sw.install();
    assert.deepEqual((await savedStates()).map((s) => s.from), ["before", "before"]);
    assert.ok(!(await store.keys()).includes("gt-oldbuild"));
    signal = false;
    assert.equal(await (await sw.get("/data/LA/b.json")).text(), "LAb");
  });

  await t("a save that breaks off keeps nothing, and never harms the copy from before", async () => {
    build({ TX: { "/data/TX/a.json": "a", "/data/TX/b.json": "b" } });
    sw = worker("one"); await sw.install();
    const whole = files["/data/TX/b.json"];
    delete files["/data/TX/b.json"];
    await assert.rejects(saveState("TX"));
    assert.deepEqual(holds("TX"), []);
    files["/data/TX/b.json"] = whole;
    await saveState("TX");
    // The site changes, and the signal drops before the new copy is done.
    build({ TX: { "/data/TX/a.json": "a2", "/data/TX/b.json": "b2" } });
    files["/data/TX/b.json"] = "not what the list says";
    await refreshSaved("TX");
    signal = false;
    assert.equal(await (await sw.get("/data/TX/a.json")).text(), "a");
    assert.equal(await (await sw.get("/data/TX/b.json")).text(), "b");
    assert.equal((await savedStates()).length, 1);
  });

  await t("bringing a saved state up to date fetches only the files that changed", async () => {
    build({ TX: { "/data/TX/a.json": "a", "/data/TX/b.json": "b" } });
    sw = worker("one"); await sw.install(); await saveState("TX");
    build({ TX: { "/data/TX/a.json": "a", "/data/TX/b.json": "b2" } });
    asked = [];
    await refreshSaved("TX");
    assert.deepEqual(asked, ["/data/local/TX.files.json", "/data/TX/b.json"]);
    assert.equal((await store.keys()).filter((k) => k.startsWith("gt-state-")).length, 1);
    signal = false;
    assert.equal(await (await sw.get("/data/TX/b.json")).text(), "b2");
    // A state nobody saved is never fetched for saving.
    signal = true; asked = [];
    await refreshSaved("LA");
    assert.deepEqual(asked, []);
  });

  await t("states an older version saved by itself stay, are pointed out once, and still work with no signal", async () => {
    const old = await store.open("gt-oldbuild");
    for (const [p, x] of Object.entries({ "/": "old home", "/data/TX/zcta.json": "tx", "/data/LA/zcta.json": "la", "/data/cards/all.en.json": "tx cards", "/data/cards/all.LA.en.json": "la cards" })) await old.put(p, new Response(x));
    build({ TX: {}, LA: {} });
    sw = worker("two"); await sw.install();
    assert.ok(!(await store.keys()).includes("gt-oldbuild"));
    assert.deepEqual((await savedStates()).map((s) => [s.state, s.from]), [["LA", "before"], ["TX", "before"]]);
    signal = false;
    assert.equal(await (await sw.get("/data/TX/zcta.json")).text(), "tx");
    assert.equal(await (await sw.get("/data/cards/all.TX.en.json")).text(), "tx cards");
    assert.equal(await (await sw.get("/data/local/LA.json")).text(), "{}");
    signal = true;
    // Bringing it up to date doesn't hide the note before the person has seen it.
    await refreshSaved("TX");
    assert.deepEqual((await savedStates()).map((s) => [s.state, s.from]), [["LA", "before"], ["TX", "before"]]);
    await keepFromBefore();
    assert.deepEqual((await savedStates()).map((s) => [s.state, s.from]), [["LA", undefined], ["TX", undefined]]);
    // The next version of the site leaves saved states alone.
    sw = worker("three"); await sw.install();
    assert.equal((await savedStates()).length, 2);
    assert.ok(!(await store.keys()).includes("gt-two"));
  });

  await t("a report drawn from the saved copy knows it and the copy's day, and the newest is asked for again next time", async () => {
    const state = (day: string) => {
      const zips = JSON.stringify({ meta: { built: day }, rows: [{ zcta: "76537", lat: 30.8, lon: -97.6 }] });
      build({ TX: { "/data/TX/zcta.json": zips, "/data/TX/water-systems.json": JSON.stringify({ meta: { built: "2026-01-02" }, rows: [] }), "/data/local/TX.json": "{}" } });
      const none = JSON.stringify({ rows: [] });
      for (const f of ["zcta-water", "wells-grid", "facilities", "zcta-hazards", "water-limits", "pfas", "flood-claims"]) files[`/data/TX/${f}.json`] = none;
      files["/data/TX/pfas.json"] = JSON.stringify({ meta: { built: day }, rows: [] }); // the day most of the files carry is the copy's day
      const all = Object.keys(files).filter((f) => /\/data\/(TX\/|local\/TX\.json|cards)/.test(f)).map((f) => ({ f, h: print(files[f]), b: files[f].length }));
      files["/data/local/TX.files.json"] = JSON.stringify({ state: "TX", version: print(JSON.stringify(all)), bytes: 9, sent: 9, files: all });
    };
    state("2026-11-01");
    sw = worker("one"); await sw.install(); await saveState("TX");
    state("2026-12-01");
    // No signal: the whole report is the saved copy.
    signal = false;
    const gone = await loadState("TX");
    assert.deepEqual([gone.saved, gone.missing, gone.meta.zcta.built], [{ built: "2026-11-01" }, [], "2026-11-01"]);
    // A weak one: the same, and it says so again.
    signal = true; slow = true;
    assert.deepEqual((await loadState("TX")).saved, { built: "2026-11-01" });
    // The signal is back in the same open page: the newest, and nothing to say.
    slow = false;
    const now = await loadState("TX");
    assert.deepEqual([now.saved, now.meta.zcta.built], [null, "2026-12-01"]);
    // That one is kept while the page is open.
    signal = false;
    assert.equal(await loadState("TX"), now);
  });

  await t("a page says it is old once for each new version, and never on an odd answer or with no signal", async () => {
    const old = "gt-version-aaaaaaaaaaaa", now = "gt-version-bbbbbbbbbbbb";
    assert.ok(isOld(old, now, null));
    assert.ok(!isOld(now, now, null) && !isOld(old, now, now), "it doesn't ask twice for one version");
    assert.ok(isOld(old, "gt-version-cccccccccccc", now), "but it does for the next one");
    for (const bad of [null, undefined, "", "gt-version-dev", 7, "<b>"]) assert.ok(!isOld(old, bad, null) && !isOld(typeof bad === "string" ? bad : undefined, now, null));
    build({});
    sw = worker("one"); await sw.install();
    files["/version.json"] = JSON.stringify({ version: now });
    assert.equal(await siteVersion(), now);
    // Never kept, so an old answer can't come back.
    assert.deepEqual(holds("version.json"), []);
    signal = false;
    assert.equal(await siteVersion(), null);
  });
}
main().then(() => console.log(`${n} offline tests passed`), (e) => { console.error(e); process.exit(1); });
