// Water system names come from EPA in capitals ("CITY OF GEORGETOWN"), which is
// slow to read and some screen readers spell out. Show them in ordinary case,
// but keep the short district letters people see on their bill (WSC, MUD, SUD).
const KEEP = new Set([
  "WSC", "SUD", "MUD", "WCID", "FWSD", "PUD", "UD", "WSD", "MWD", "RV", "LLC", "LP", "LLP", "II", "III", "IV",
  "USA", "US", "TX", "ISD", "HOA", "POA", "WS", "WSA", "SSUD", "RUD", "MHP", "MHC", "RVP", "WTP",
  "MDWCA", "MDWC", "MDWUA", "MDW", "MSWA", "MSW", "SWA", "WUA", "NTUA", "BIA", "NAPI", "AFB", "NMSU", "RWA", "DWID", "WID", "EPCOR",
]);
const SMALL = new Set(["OF", "THE", "AND", "AT", "IN", "ON", "FOR", "DE", "DEL", "LA", "LAS", "LOS", "EL", "Y"]);
// Spanish words that start many place names ("La Joya", "Del Rio", "El Paso", "Los Fresnos").
// Right after an English small word ("City OF La Joya") they begin the place name, so they keep their capital.
const ENGLISH_SMALL = new Set(["OF", "THE", "AND", "AT", "IN", "ON", "FOR"]);
const SPANISH_START = new Set(["DE", "DEL", "LA", "LAS", "LOS", "EL"]);

/** EPA files some names back to front: "WILDERNESS THE", "ROY (VILLAGE OF)", "HURLEY, TOWN OF". Put them the way people say them. */
function rightWayRound(raw: string) {
  // "MOA" only shortens the words after it.
  if (raw === "MOA MUNICIPALITY OF ANCHORAGE") return "MUNICIPALITY OF ANCHORAGE";
  const the = /^(.+?),? \(?THE\)?$/.exec(raw);
  if (the) return `THE ${the[1]}`;
  const of = /^(.+?),? \(?((?:CITY|TOWN|VILLAGE|TOWNSHIP|BOROUGH) OF)\)?$/.exec(raw);
  return of ? `${of[2]} ${of[1]}` : raw;
}

export function niceName(name: string): string {
  if (!name || /[a-z]/.test(name)) return name; // already mixed case
  const raw = rightWayRound(name.trim());
  let prev = "";
  return raw
    .split(/(\s+|-|\/)/)
    .map((w, i, arr) => {
      if (/^\s+$|^-$|^\/$/.test(w) || w === "") return w;
      const bare = w.replace(/[^A-Z0-9]/g, "");
      const before = prev;
      prev = bare;
      if (KEEP.has(bare)) return w;
      // "ST JAMES" → "St. James" (Saint), unless ST is the last word.
      if (bare === "ST" && w === "ST" && arr.slice(i + 1).some((x) => /[A-Z]/.test(x))) return "St.";
      if (/^\d/.test(w)) return w;
      const startsPlace = SPANISH_START.has(bare) && ENGLISH_SMALL.has(before);
      if (i > 0 && SMALL.has(bare) && !startsPlace) return w.toLowerCase();
      if (!/[AEIOUY]/.test(bare) && bare.length <= 4) return w; // letters with no vowels are an abbreviation
      // O'DONNELL → O'Donnell
      return (w.charAt(0) + w.slice(1).toLowerCase()).replace(/^(\w')(\w)/, (_, a, b) => a + b.toUpperCase());
    })
    .join("");
}
