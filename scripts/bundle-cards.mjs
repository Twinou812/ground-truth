// Makes public/data/cards/all.XX.en.json and all.XX.es.json for every state this build offers: every science card in one
// file per language. The site downloads the whole set, so which cards a report shows never tells the server anything
// about the place looked up. Reviewer notes are for us, not the public, so they're left out.
//
// The shared cards (public/data/cards) were written for Texas first. A state's own parts come from content/cards-XX/<id>.json
// (and content/cards-XX/es/<id>.json): fields in the state's file replace the shared ones. A card that names a Texas agency
// and has no file for the state is marked, so the page can say its steps are for Texas. A card the shared set doesn't have
// (New Mexico's uranium and radon cards) is a whole card in the state's folder.
//
// A shared step marked "always" is about danger right now, like the gas leak step on the rotten egg card. A state's own list of
// steps doesn't take its place: it stays on top, unless the state's own first step already says to call 911.
import { readFileSync, readdirSync, writeFileSync, existsSync, rmSync } from "node:fs";
const dir = new URL("../public/data/cards/", import.meta.url);
const { offered, names } = JSON.parse(readFileSync(new URL("../src/lib/states.gen.json", import.meta.url), "utf8"));
for (const f of readdirSync(dir).filter((f) => f.startsWith("all."))) rmSync(new URL(f, dir));
const ids = readdirSync(dir)
  .filter((f) => f.endsWith(".json") && f !== "index.json")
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
const texan = (c) => /Texas|TCEQ|TWDB|AgriLife|ERCOT/.test(JSON.stringify(c));
const urgent = (shared, c) => {
  const always = shared.what_you_can_do.filter((s) => s.always);
  if (!always.length || c.what_you_can_do.some((s) => s.always) || /\b911\b/.test(c.what_you_can_do[0]?.step ?? "")) return c;
  return { ...c, what_you_can_do: [...always, ...c.what_you_can_do] };
};
// Claude writes the cards, and Anthropic makes Claude. So every state's data center card says which sites there are tied to Anthropic, or that we looked and found none.
const maker = JSON.parse(readFileSync(new URL("../content/anthropic-data-centers.json", import.meta.url), "utf8"));
const tied = (st, lang) => ({
  state: st,
  checked: maker.checked,
  filing: maker.filing,
  sites: (maker.states[st] ?? []).map((s) => ({ kind: s.kind, place: s.place[lang], text: s.text[lang], sources: s.sources.map((x) => ({ ...x, who: x.who[lang] })) })),
});
// Every other company's sites and plans in the state, by the same rules (content/DATA-CENTER-RULES.md).
const others = JSON.parse(readFileSync(new URL("../content/data-centers.json", import.meta.url), "utf8"));
const listed = (st, lang) => others.states[st] && {
  checked: others.checked,
  sites: others.states[st].map((s) => ({ kind: s.kind, place: s.place[lang], text: `${s.by[lang]}. ${s.now[lang]}`, sources: s.sources.map((x) => ({ ...x, who: x.who[lang] })) })),
};
const WHOLE = ["name", "category", "what_it_is", "where_it_comes_from", "health", "most_at_risk", "limits", "what_you_can_do", "who_to_call", "honest_limits", "last_checked"];
for (const st of offered) {
  const from = new URL(`../content/cards-${st}/`, import.meta.url);
  const own = existsSync(from) ? readdirSync(from).filter((f) => f.endsWith(".json")).map((f) => f.replace(/\.json$/, "")) : [];
  const extra = own.filter((id) => !ids.includes(id)).sort();
  for (const [lang, base] of [["en", en], ["es", es]]) {
    const file = (id) => new URL(`${lang === "es" ? "es/" : ""}${id}.json`, from);
    const cards = base.map((c) => (existsSync(file(c.id)) ? urgent(c, { ...c, ...read(file(c.id)), id: c.id }) : texan(c) && st !== "TX" ? { ...c, local_for: "TX" } : c));
    const dc = cards.findIndex((c) => c.id === "data-centers");
    cards[dc] = { ...cards[dc], maker: tied(st, lang), ...(listed(st, lang) ? { sites: listed(st, lang) } : {}) };
    for (const id of extra) {
      const c = read(file(id));
      const missing = WHOLE.filter((k) => !c[k]);
      if (missing.length) throw new Error(`content/cards-${st}/${id}.json (${lang}) is not a whole card: no ${missing.join(", ")}`);
      cards.push({ ...c, id });
    }
    writeFileSync(new URL(`all.${st}.${lang}.json`, dir), JSON.stringify({ cards }));
  }
  const n = ids.filter((id) => own.includes(id)).length;
  console.log(`${names[st].en} cards: ${st === "TX" ? "the shared ones" : `${n} of ${en.length} have its own steps`}${extra.length ? `, plus ${extra.join(", ")}` : ""}`);
}
