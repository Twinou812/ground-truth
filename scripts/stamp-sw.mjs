// After a build: give the offline copy a new name (so old copies are cleared)
// and list every built file, so the site works offline after the first visit.
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join, relative } from "node:path";
import { createHash } from "node:crypto";

const out = "out";
const files = [];
function walk(d) {
  for (const f of readdirSync(d)) {
    const p = join(d, f);
    if (statSync(p).isDirectory()) walk(p);
    else files.push("/" + relative(out, p).split("\\").join("/"));
  }
}
walk(out);
const keep = files.filter(
  (f) =>
    (f.startsWith("/_next/static/") && /\.(js|css)$/.test(f)) ||
    // Every state's data is kept, so which state someone looks at isn't sent anywhere either.
    (f.startsWith("/data/") && /\.(json|geojson)$/.test(f) && !f.startsWith("/data/cards/")) ||
    /^\/data\/cards\/all\.([A-Z]{2}\.)?(en|es)\.json$/.test(f) ||
    f === "/icon.svg" ||
    f === "/manifest.webmanifest",
);
const hash = createHash("sha256");
for (const f of keep.sort()) hash.update(f).update(readFileSync(join(out, f)));
const build = hash.digest("hex").slice(0, 12);
const sw = readFileSync(join(out, "sw.js"), "utf8")
  .replace('const BUILD = "dev";', `const BUILD = ${JSON.stringify(build)};`)
  .replace("const PRECACHE = [];", `const PRECACHE = ${JSON.stringify([...new Set(keep)])};`);
writeFileSync(join(out, "sw.js"), sw);
console.log(`service worker stamped ${build} with ${keep.length} files`);
