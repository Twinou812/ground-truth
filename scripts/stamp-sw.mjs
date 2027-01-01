// After a build: give the saved pages a new name (so old copies are cleared) and list the site's own files, so it opens
// with a weak signal after the first visit. States' data isn't in that list. Each state gets a list of its own instead
// (data/local/XX.files.json), which the page uses only when a person chooses to save that state.
// Last, every page gets this build's version, and version.json has it too, so a page that has been open since before an
// update can say so (src/lib/version.ts).
import { existsSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join, relative } from "node:path";
import { createHash } from "node:crypto";
import { gzipSync } from "node:zlib";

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
const print = (b) => createHash("sha256").update(b).digest("hex").slice(0, 12);

const versions = [];
const { offered } = JSON.parse(readFileSync("src/lib/states.gen.json", "utf8"));
for (const st of offered) {
  const mine = files
    .filter((f) => (f.startsWith(`/data/${st}/`) && /\.(json|geojson)$/.test(f)) || f === `/data/local/${st}.json` || new RegExp(`^/data/cards/all\\.${st}\\.(en|es)\\.json$`).test(f))
    // The site reads the plain water map only when the smaller one isn't there.
    .filter((f) => !(f.endsWith(".geojson") && existsSync(join(out, f.replace(/\.geojson$/, ".json")))))
    .sort();
  let sent = 0;
  const rows = mine.map((f) => {
    const b = readFileSync(join(out, f));
    sent += gzipSync(b, { level: 6 }).length;
    return { f, h: print(b), b: b.length };
  });
  const version = print(rows.map((r) => r.f + r.h).join("\n"));
  versions.push(st + version);
  const bytes = rows.reduce((n, r) => n + r.b, 0);
  writeFileSync(join(out, "data", "local", `${st}.files.json`), JSON.stringify({ state: st, version, bytes, sent, files: rows }));
  console.log(`${st}: ${rows.length} files, ${(sent / 1e6).toFixed(1)} MB to save, ${(bytes / 1e6).toFixed(1)} MB on the device`);
}

const keep = files.filter((f) => (f.startsWith("/_next/static/") && /\.(js|css)$/.test(f)) || f === "/data/us-states.json" || /^\/(about|science)\/([^/]+|[^/]+\/index)\.txt$/.test(f) || f === "/icon.svg" || f === "/manifest.webmanifest");
// The text files are what a link to About, the science list or a science card loads. Without them a press with no signal
// loads the whole site again, or shows the browser's error page for a card that was never opened,
// and the report that Back leads to is gone.
const hash = createHash("sha256");
for (const f of keep.sort()) hash.update(f).update(readFileSync(join(out, f)));
hash.update(readFileSync(join(out, "sw.js")));
const build = hash.digest("hex").slice(0, 12);
const sw = readFileSync(join(out, "sw.js"), "utf8")
  .replace('const BUILD = "dev";', `const BUILD = ${JSON.stringify(build)};`)
  .replace("const PRECACHE = [];", `const PRECACHE = ${JSON.stringify([...new Set(keep)])};`);
writeFileSync(join(out, "sw.js"), sw);
console.log(`service worker stamped ${build} with ${keep.length} files`);

// The pages' own version: code, states' data and the pages' text. The mark is in the page and in the data Next.js sends with it.
const MARK = "gt-version-dev";
const pages = files.filter((f) => /\.(html|txt)$/.test(f)).map((f) => [f, readFileSync(join(out, f), "utf8")]).filter(([, x]) => x.includes(MARK));
if (!pages.some(([f]) => f === "/index.html")) throw new Error(`${MARK} isn't in index.html`);
const site = print([build, ...versions, ...pages.map(([f, x]) => f + print(x))].join("\n"));
for (const [f, x] of pages) writeFileSync(join(out, f), x.replaceAll(MARK, `gt-version-${site}`));
writeFileSync(join(out, "version.json"), JSON.stringify({ version: `gt-version-${site}` }));
console.log(`version ${site} in ${pages.length} pages`);
