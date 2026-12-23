// Keeps a copy of the site and the Texas data on this phone, so Ground Truth
// works with a weak signal or none. Only this site's own files are cached.
// scripts/stamp-sw.mjs fills in BUILD and the file list after each build.
const BUILD = "dev";
const PRECACHE = [];
const CACHE = "gt-" + BUILD;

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

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))),
  );
  self.clients.claim();
});

async function put(req, res) {
  if (res && res.ok && res.type === "basic" && !res.redirected) {
    const cache = await caches.open(CACHE);
    await cache.put(req, res.clone());
  }
  return res;
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  // Pages are looked up without any ?query, so nothing typed ever becomes a cache key.
  const key = req.mode === "navigate" ? url.origin + url.pathname : req;

  // Built code never changes once published: use the saved copy first.
  if (url.pathname.startsWith("/_next/static/")) {
    e.respondWith(caches.match(key).then((saved) => saved || fetch(req).then((res) => put(key, res))));
    return;
  }

  // Everything else (pages and data): get the newest copy when online, and fall
  // back to the saved copy when the network fails.
  const fresh = fetch(req).then((res) => put(key, res));
  e.waitUntil(fresh.catch(() => {}));
  e.respondWith(fresh.catch(() => caches.match(key).then((saved) => saved || Response.error())));
});
