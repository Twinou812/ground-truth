// Makes public/data/cards/all.en.json and all.es.json: every science card in
// one file per language. The site downloads the whole set, so which cards a
// report shows never tells the server anything about the place looked up.
// Reviewer notes are for us, not the public, so they're left out.
import { readFileSync, readdirSync, writeFileSync, existsSync, rmSync } from "node:fs";
const dir = new URL("../public/data/cards/", import.meta.url);
const ids = readdirSync(dir)
  .filter((f) => f.endsWith(".json") && f !== "index.json" && !f.startsWith("all."))
  .map((f) => f.replace(/\.json$/, ""))
  .sort();
const read = (u) => {
  const c = JSON.parse(readFileSync(u, "utf8"));
  delete c.reviewer_notes;
  return c;
};
const en = ids.map((id) => read(new URL(`${id}.json`, dir)));
const es = ids.map((id, i) => {
  const u = new URL(`es/${id}.json`, dir);
  return existsSync(u) ? read(u) : { ...en[i], english: true };
});
writeFileSync(new URL("all.en.json", dir), JSON.stringify({ cards: en }));
writeFileSync(new URL("all.es.json", dir), JSON.stringify({ cards: es }));
console.log(`cards bundled: ${en.length} English, ${es.filter((c) => !c.english).length} Spanish`);

// Louisiana: the same science, with Louisiana's local parts from content/cards-LA/<id>.json
// (and content/cards-LA/es/<id>.json). Fields in the Louisiana file replace the Texas ones.
// A card that names Texas and has no Louisiana file yet is marked, so the page can
// say its local steps are for Texas.
// Louisiana files live outside public/ so a Texas-only build doesn't ship them.
const laDir = new URL("../content/cards-LA/", import.meta.url);
const states = (process.env.NEXT_PUBLIC_STATES ?? "TX,LA").toUpperCase().split(",").map((x) => x.trim());
const texan = (c) => /Texas|TCEQ|TWDB|AgriLife|ERCOT/.test(JSON.stringify(c));
let laCount = 0;
for (const [lang, base] of states.includes("LA") ? [["en", en], ["es", es]] : []) {
  const cards = base.map((c) => {
    const u = new URL(`${lang === "es" ? "es/" : ""}${c.id}.json`, laDir);
    if (existsSync(u)) {
      const o = read(u);
      if (lang === "en") laCount++;
      return { ...c, ...o, id: c.id };
    }
    return texan(c) ? { ...c, local_for: "TX" } : c;
  });
  writeFileSync(new URL(`all.LA.${lang}.json`, dir), JSON.stringify({ cards }));
}
if (!states.includes("LA")) for (const f of ["all.LA.en.json", "all.LA.es.json"]) rmSync(new URL(f, dir), { force: true });
console.log(states.includes("LA") ? `Louisiana cards: ${laCount} of ${en.length} have Louisiana steps` : "Louisiana cards left out (Texas-only build)");

// Studies: only the states this build offers.
const studies = JSON.parse(readFileSync(new URL("../content/studies.json", import.meta.url), "utf8"));
studies.rows = (studies.rows ?? []).filter((r) => states.includes(r.state));
writeFileSync(new URL("../public/data/studies.json", import.meta.url), JSON.stringify(studies));
console.log(`studies: ${studies.rows.length} for ${states.join(", ")}`);
