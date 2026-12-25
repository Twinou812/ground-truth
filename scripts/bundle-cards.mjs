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

// Every other state: the same science, with that state's local parts from content/cards-XX/<id>.json
// (and content/cards-XX/es/<id>.json). Fields in the state's file replace the Texas ones.
// A card that names Texas and has no file for the state yet is marked, so the page can say its local
// steps are for Texas. A card only that state has (New Mexico's uranium and radon cards) is a whole card there.
// These files live outside public/ so a Texas-only build doesn't ship them.
const states = (process.env.NEXT_PUBLIC_STATES ?? "TX,LA,NM").toUpperCase().split(",").map((x) => x.trim());
const texan = (c) => /Texas|TCEQ|TWDB|AgriLife|ERCOT/.test(JSON.stringify(c));
for (const [st, name] of [["LA", "Louisiana"], ["NM", "New Mexico"]]) {
  if (!states.includes(st)) {
    for (const f of [`all.${st}.en.json`, `all.${st}.es.json`]) rmSync(new URL(f, dir), { force: true });
    console.log(`${name} cards left out (${states.length === 1 && states[0] === "TX" ? "Texas-only build" : `build for ${states.join(", ")}`})`);
    continue;
  }
  const from = new URL(`../content/cards-${st}/`, import.meta.url);
  const own = readdirSync(from).filter((f) => f.endsWith(".json")).map((f) => f.replace(/\.json$/, ""));
  const extra = own.filter((id) => !ids.includes(id)).sort();
  let count = 0;
  for (const [lang, base] of [["en", en], ["es", es]]) {
    const file = (id) => new URL(`${lang === "es" ? "es/" : ""}${id}.json`, from);
    const cards = base.map((c) => {
      if (existsSync(file(c.id))) {
        if (lang === "en") count++;
        return { ...c, ...read(file(c.id)), id: c.id };
      }
      return texan(c) ? { ...c, local_for: "TX" } : c;
    });
    for (const id of extra) {
      const c = read(file(id));
      const missing = ["name", "category", "what_it_is", "where_it_comes_from", "health", "most_at_risk", "limits", "what_you_can_do", "who_to_call", "honest_limits"].filter((k) => !c[k]);
      if (missing.length) throw new Error(`content/cards-${st}/${id}.json (${lang}) is not a whole card: no ${missing.join(", ")}`);
      cards.push({ ...c, id });
    }
    writeFileSync(new URL(`all.${st}.${lang}.json`, dir), JSON.stringify({ cards }));
  }
  console.log(`${name} cards: ${count} of ${en.length} have ${name} steps${extra.length ? `, plus ${extra.join(", ")}` : ""}`);
}

// Studies: only the states this build offers.
const studies = JSON.parse(readFileSync(new URL("../content/studies.json", import.meta.url), "utf8"));
studies.rows = (studies.rows ?? []).filter((r) => states.includes(r.state));
writeFileSync(new URL("../public/data/studies.json", import.meta.url), JSON.stringify(studies));
console.log(`studies: ${studies.rows.length} for ${states.join(", ")}`);
