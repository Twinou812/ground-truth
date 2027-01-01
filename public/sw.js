// Keeps the site's own pages on this device, so Ground Truth opens with a weak signal or none.
// A state's data is never kept here: src/lib/saved.ts saves a state only when a person asks, in a cache of its own
// ("gt-state-XX-..."), and this file only reads it when the network fails.
// scripts/stamp-sw.mjs fills in BUILD and the file list after each build.
const BUILD = "dev";
const PRECACHE = [];
const CACHE = "gt-" + BUILD;
const STATE = "gt-state-";
/** How long to wait for a weak signal before using a saved copy. */
const PATIENCE = 6000;

/** The state a data file belongs to, or null for the site's own files. */
function stateOf(path) {
  const m = /^\/data\/(?:([A-Z]{2})\/|local\/([A-Z]{2})\.|cards\/all\.([A-Z]{2})\.)/.exec(path);
  return m ? m[1] || m[2] || m[3] : null;
}

self.addEventListener("install", (e) => {
  e.waitUntil(
    caches
      .open(CACHE)
      // One by one, so a single file that fails doesn't leave nothing saved
      // (addAll saves all or none).
      .then((c) => Promise.all(["/", "/about/", "/science/", ...PRECACHE].map((u) => c.add(u).catch(() => {}))))
      .catch(() => {}),
  );
  self.skipWaiting();
});

const json = (body) => new Response(body, { headers: { "Content-Type": "application/json" } });
/** A file from the copy a person saved, marked so the report can say it is one. */
const fromSaved = async (res) => new Response(await res.clone().blob(), { headers: { "Content-Type": "application/json", "X-Saved-Copy": "1" } });
/** A fetch that gives up, so nothing waits forever on a stalled signal. */
function fetchSoon(url, ms) {
  let timer;
  const late = new Promise((_, no) => (timer = setTimeout(() => no(new Error("too slow")), ms)));
  return Promise.race([fetch(url), late]).finally(() => clearTimeout(timer));
}
/** A copy counts only when its list is there: the list is stored last. */
const listOf = async (name, st) => (await (await caches.open(name)).match(`/saved/${st}.json`)) || null;

/** Older versions of the site saved every state by themselves, in the same cache as the pages. Nobody should lose what they
 * may count on, so those states move to caches of their own, marked "before", and the page tells the person and offers to
 * remove them. Each file is deleted from the old cache once it's in the new one, so a nearly full device has room, and a move
 * that is cut short goes on from there the next time. Throws when it can't finish; then the old cache must stay. */
async function moveOldStates(name) {
  const old = await caches.open(name);
  const byState = new Map();
  for (const req of await old.keys()) {
    // Texas's cards had no state in their name then.
    const as = new URL(req.url).pathname.replace(/^\/data\/cards\/all\.(en|es)\.json$/, "/data/cards/all.TX.$1.json");
    const st = stateOf(as);
    if (st) byState.set(st, [...(byState.get(st) || []), [req, as]]);
  }
  for (const [st, files] of byState) {
    const to = `${STATE}${st}-before`;
    let whole = false;
    for (const k of await caches.keys()) if (k.startsWith(`${STATE}${st}-`) && (await listOf(k, st))) whole = true;
    if (whole) continue; // the person saved a newer one
    const cache = await caches.open(to);
    for (const [req, as] of files) {
      const res = await old.match(req);
      if (!res) continue;
      await cache.put(as, json(await res.blob()));
      await old.delete(req);
    }
    if (!(await cache.match(`/data/${st}/zcta.json`))) {
      await caches.delete(to); // never was a whole copy
      continue;
    }
    const list = [];
    for (const req of await cache.keys()) {
      const path = new URL(req.url).pathname;
      if (stateOf(path)) list.push({ f: path, h: "", b: (await (await cache.match(path)).blob()).size });
    }
    const bytes = list.reduce((n, x) => n + x.b, 0);
    await cache.put(`/saved/${st}.json`, json(JSON.stringify({ state: st, version: "before", bytes, sent: bytes, files: list, from: "before" })));
    // The state's own wording is a new, small file. Without it the report still works, in the wording every state shares.
    const local = await fetchSoon(`/data/local/${st}.json`, 5000).catch(() => null);
    if (local && local.ok) await cache.put(`/data/local/${st}.json`, json(await local.blob())).catch(() => {});
  }
}

self.addEventListener("activate", (e) => {
  e.waitUntil(
    (async () => {
      for (const k of await caches.keys()) {
        if (k === CACHE || k.startsWith(STATE)) continue;
        try {
          if (k.startsWith("gt-")) await moveOldStates(k);
          await caches.delete(k);
        } catch {
          // Kept, so the next version of this file can finish the move.
        }
      }
      await self.clients.claim();
    })(),
  );
});

async function put(req, res) {
  if (res && res.ok && res.type === "basic" && !res.redirected) {
    const copy = res.clone();
    // A full device must not break a page that arrived fine.
    await caches
      .open(CACHE)
      .then((c) => c.put(req, copy))
      .catch(() => {});
  }
  return res;
}

/** A state's file: the newest when there is a signal, else the copy the person saved. Never kept from here. */
async function stateFile(req, path, st) {
  let saved;
  for (const k of await caches.keys()) if (k.startsWith(`${STATE}${st}-`) && (await listOf(k, st))) saved = (await (await caches.open(k)).match(path)) || saved;
  if (!saved) return fetch(req);
  // A saved copy is worth more than a long wait on a weak signal.
  let timer;
  const wait = new Promise((ok) => (timer = setTimeout(() => ok(fromSaved(saved)), PATIENCE)));
  try {
    // The whole file has to arrive, not only its first bytes: a weak signal often breaks off in the middle.
    return await Promise.race([fetch(req).then(async (r) => (r.ok ? json(await r.blob()) : fromSaved(saved))), wait]);
  } catch {
    return fromSaved(saved);
  } finally {
    clearTimeout(timer);
  }
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  // The list of a state's files is only used while saving, straight from the network.
  // So are files fetched to bring a saved copy up to date (?v=): answering those from the old copy would keep it old.
  if (/^\/data\/local\/[A-Z]{2}\.files\.json$/.test(url.pathname) || url.searchParams.has("v")) return;
  const st = stateOf(url.pathname);
  if (st) {
    e.respondWith(stateFile(req, url.pathname, st));
    return;
  }
  // Pages are looked up without any ?query, so nothing typed ever becomes a cache key.
  // Nor is the mark Next.js puts on the text it asks for when a link is pressed: with it, a saved copy was never found again.
  const key = req.mode === "navigate" || url.pathname.endsWith(".txt") ? url.origin + url.pathname : req;

  // Built code never changes once published: use the saved copy first.
  if (url.pathname.startsWith("/_next/static/")) {
    e.respondWith(caches.match(key).then((saved) => saved || fetch(req).then((res) => put(key, res))));
    return;
  }

  // Everything else (the site's pages): get the newest copy when online, and fall
  // back to the saved copy when the network fails.
  const fresh = fetch(req).then((res) => put(key, res));
  e.waitUntil(fresh.catch(() => {}));
  e.respondWith(fresh.catch(() => caches.match(key).then((saved) => saved || Response.error())));
});
