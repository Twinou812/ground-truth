// @ts-nocheck: a small script, run by hand.
// The state's own notes on a water system (local-facts.json) say its name in the text. pipeline-us writes them, and has no list of owners' names,
// so a note said "Fcsa 30 - el Porvenir" under the heading "Fresno County Service Area 30 - El Porvenir". This puts in the name the report shows.
// usage: npx jiti scripts/note-names.ts CA OR ... [--write]     run it after a state's local-facts.json is built. A second run changes nothing.
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { niceName } from "../src/lib/names";

const args = process.argv.slice(2), write = args.includes("--write");
const KEY = /^(?:boil|failing|over|pfas|fault)_([A-Z]{2}\d{7}|\d{9})$/;
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** EPA's name as the pipeline may have written it: any case, "St." for ST, and "X, CITY OF" or "X, THE" turned round. */
function forms(raw) {
  const n = raw.trim().replace(/\s+/g, " ").replace(/[–—]/g, "-");
  const the = /^(.+?),? \(?THE\)?$/i.exec(n), of = /^(.+?),? \(?((?:CITY|TOWN|VILLAGE|TOWNSHIP|BOROUGH) OF)\)?$/i.exec(n);
  return [the && `THE ${the[1]}`, of && `${of[2]} ${of[1]}`, n].filter(Boolean)
    .map((x) => new RegExp(`(?<![\\w])${esc(x).replace(/ /g, "\\s+").replace(/\bST(?=\\s)/g, "ST\\.?")}(?![\\w])`, "gi"));
}
/** "Mccloud" → "McCloud" in every text of a file, but not in an address of a web page. */
function mc(o, seen) {
  if (typeof o === "string") return /^https?:/.test(o) ? o : o.replace(/\bMc[a-z]{3,}/g, (x) => { const y = `Mc${x[2].toUpperCase()}${x.slice(3)}`; seen.add(`${x} → ${y}`); return y; });
  if (Array.isArray(o)) return o.map((x) => mc(x, seen));
  return o && typeof o === "object" ? Object.fromEntries(Object.entries(o).map(([k, v]) => [k, mc(v, seen)])) : o;
}
const states = args.filter((a) => a !== "--write");
/** Puts the texts that changed into the file as it stands, and touches nothing else in it: Python writes some numbers and the order of ZIP codes another way. */
function put(file, text, was, now) {
  const pairs = new Map();
  const walk = (a, b) => {
    if (typeof a === "string") { if (a !== b) pairs.set(JSON.stringify(a), JSON.stringify(b)); }
    else if (a && typeof a === "object") for (const k of Object.keys(a)) walk(a[k], b[k]);
  };
  walk(was, now);
  let out = text;
  for (const [a, b] of pairs) out = out.split(a).join(b);
  if (JSON.stringify(JSON.parse(out)) !== JSON.stringify(now)) { console.error(`STOP ${file}: a text couldn't be put in its place. This file wasn't written.`); process.exit(1); }
  if (write && out !== text) writeFileSync(file, out);
}
for (const st of states) {
  const file = `public/data/${st}/local-facts.json`;
  const seen = new Set();
  if (existsSync(file)) {
    const text = readFileSync(file, "utf8");
    let j = JSON.parse(text);
    const names = new Map(JSON.parse(readFileSync(`public/data/${st}/water-systems.json`, "utf8")).rows.map((r) => [r.pwsid, r.name]));
    let about = 0, changed = 0;
    const look = [];
    for (const f of j.facts) {
      const id = KEY.exec(f.key)?.[1];
      if (!id) continue;
      about++;
      const raw = names.get(id);
      if (!raw) { look.push(`${f.key}: not in water-systems.json: ${f.en.one}`); continue; }
      const now = mc(niceName(raw), new Set()), was = f.en.one;
      let found = false;
      for (const l of ["en", "es"]) for (const [k, v] of Object.entries(f[l])) {
        if (typeof v !== "string") continue;
        const re = forms(raw).find((x) => { const hit = x.test(v); x.lastIndex = 0; return hit; });
        if (re) f[l][k] = v.replace(re, () => now);
        found ||= Boolean(re) || v.includes(now);
      }
      if (!found) look.push(`${f.key}: the note doesn't have the name "${now}": ${f.en.one}`);
      else if (f.en.one !== was) { changed++; console.log(`${st} ${f.key}\n  was: ${was}\n  now: ${f.en.one}`); }
    }
    console.log(`${st}: ${about} notes on one water system, ${changed} with another name now${look.length ? `, ${look.length} to look at:\n  ${look.join("\n  ")}` : ""}`);
    j = mc(j, seen);
    put(file, text, JSON.parse(text), j);
  }
  const sites = `public/data/${st}/local-sites.json`;
  if (existsSync(sites)) {
    const text = readFileSync(sites, "utf8"), was = JSON.parse(text);
    put(sites, text, was, mc(was, seen));
  }
  if (seen.size) console.log(`${st}, other names in the notes and lists: ${[...seen].sort().join(", ")}`);
}
if (!write) console.log("Nothing written (no --write).");
