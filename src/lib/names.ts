// Water system names come from EPA in capitals ("CITY OF GEORGETOWN"), which is
// slow to read and some screen readers spell out. Show them in ordinary case,
// but keep the short district letters people see on their bill (WSC, MUD, SUD).
import RENAMED from "../../content/water-names.json";

const KEEP = new Set([
  "WSC", "SUD", "MUD", "WCID", "FWSD", "PUD", "UD", "WSD", "MWD", "RV", "LLC", "LP", "LLP", "II", "III", "IV",
  "USA", "US", "TX", "ISD", "HOA", "POA", "WS", "WSA", "SSUD", "RUD", "MHP", "MHC", "RVP", "WTP",
  "MDWCA", "MDWC", "MDWUA", "MDW", "MSWA", "MSW", "SWA", "WUA", "NTUA", "BIA", "NAPI", "AFB", "NMSU", "RWA", "DWID", "WID", "EPCOR",
  // Letters that stand for a kind of system or an owner. They stay as EPA has them: no source we read says how each is spelled out.
  "PWA", "PWWA", "WWA", "DWUA", "MDWA", "MDCA", "MDWWCA", "MDWCASW", "FLMDWC", "EMWT", "LCU", "PUA", "UA", "WSID", "RDA", "CHPSD", "FCMTC", "BBAHC", "CAAIR", "CRBRHA", "CRNA",
  "LPWDN", "GOWC", "NSBU", "SJWTX", "CLWSC", "LPSCO", "UTRWD", "CRWA", "GBRA", "LCRA", "RRA", "SJRA", "TRA", "AWC", "NGWSP", "RWSWMG", "RWSWMD", "RWSGSWM", "RWSGSWMD",
  "ADC", "ADOC", "ADOT", "ASPC", "CCA", "USDJ", "USAF", "USCG", "USMC", "USFS", "JBSA", "JBER", "IBWC", "FAA", "HUD", "NRA", "OSU", "UT", "CISD", "CNA", "MIA", "SDA", "OSR", "EMC", "EOL", "LGRVR", "ASP", "IH",
  "MVWA", "GID", "NDOC", "PUC", "BIE", "KOA", "CSWA", "GH2O", "HOC", "DRID", "RO", "CSA", "BPU", "GU", "QBY", "YMCA", "ASACTA", "NYS", "OCFS", "UGARC", "UMH", "ID",
  "UC", "UCSC", "NASA", "CA", "NY", "WA", "MWA", "LBRID", "NAS", "NAB", "USN", "SA", "VI", "ABC", "ADJC", "TOCC", "EJ", "OW", "WPE", "GGNRA", "IID", "AAA", "JPA", "ECCO", "ISOT", "NYU", "AFP",
  "VA", "AZ", "AK", "AR", "NE", "SE", "H2O", "MUA", "JBMDL", "RSID", "HVHA", "VWA", "AP", "ALF", "SCI", "NAWA", "IL", "ANG", "ADM", "ICF", "UAW", "FCI", "JAWA", "ILUR", "ILPO", "ILOG", "ILDU", "ILCV", "MWRA", "MASAC", "DPI", "SJWD", "LCF", "CPW", "DPW", "BV", "GV", "HL", "2YK", "REI", "KUB", "JEA", "NSA", "CNE", "JEMP", "CSU", "LOA", "WCA", "WIA", "JCMHP",
]);
const SMALL = new Set(["OF", "THE", "AND", "AT", "IN", "ON", "FOR", "TO", "OR", "DE", "DEL", "LA", "LAS", "LOS", "EL", "Y"]);
// Spanish words that start many place names ("La Joya", "Del Rio", "El Paso", "Los Fresnos").
// Right after an English small word ("City OF La Joya") they begin the place name, so they keep their capital.
const ENGLISH_SMALL = new Set(["OF", "THE", "AND", "AT", "IN", "ON", "FOR"]);
const SPANISH_START = new Set(["DE", "DEL", "LA", "LAS", "LOS", "EL"]);

/** EPA files some names back to front: "WILDERNESS THE", "ROY (VILLAGE OF)", "HURLEY, TOWN OF". Put them the way people say them. */
function rightWayRound(raw: string) {
  // "MOA" only shortens the words after it.
  if (raw === "MOA MUNICIPALITY OF ANCHORAGE") return "MUNICIPALITY OF ANCHORAGE";
  // EPA's file cuts two names off one letter short: Fulton County's in Arkansas, and the Angelina & Neches River Authority's in Texas.
  if (/ AUTHORI$/.test(raw)) return `${raw}TY`;
  const the = /^(.+?)(?:, ?| )\(?THE\)?$/.exec(raw);
  if (the) return `THE ${the[1]}`;
  const of = /^(.+?)(?: -|,)? \(?((?:CITY|TOWN|VILLAGE|TOWNSHIP|BOROUGH|MUNICIPALITY|COMMUNITY) OF)\)?(| - .+)$/.exec(raw);
  return of ? `${of[2]} ${of[1]}${of[3]}` : raw;
}

/** West Virginia American Water runs 15 systems that EPA's file starts with "WVAWC" or "WVAW". The company's own list of water quality
 * reports has them by these places, and its name is what the bill says (amwater.com/wvaw, read December 27, 2026). */
const WVAW = /^WVAWC?\b[\s-]*/;
const WVAW_PLACE: Record<string, string> = { "NEW RIVER REGIONAL WTR TRTMT PLT": "NEW RIVER" };

/** Letters that EPA's file has in place of an owner's name, and names it has cut short or back to front: content/water-names.json.
 * Each was read at its owner's or an agency's page on December 28, 2026. Letters that no page explains stay letters. */
const RULES = (RENAMED.rules as { from: string; to?: string; says?: string }[]).map((r) => ({ ...r, from: new RegExp(r.from) }));

/** Short words with no vowel that aren't letters anybody knows a system by. Written out here, */
const WHOLE: Record<string, string> = {
  WTR: "Water", CTR: "Center", BRD: "Board", SVC: "Service", SVCS: "Services", TRNG: "Training", MFGD: "Manufactured", WKS: "Works", PK: "Park", LK: "Lake", HTS: "Heights", MTN: "Mountain", VLY: "Valley", VLG: "Village",
};
/** and here only in ordinary case. "RD-1" is no road, so a number right after a dash leaves it alone. */
const ROADS = new Set(["RD", "LN", "DR", "CT", "RT", "BLVD", "BLDG", "MFG", "LTD"]);
/** St. James, Mt. Shasta, Ft. Knox, Pt. Reyes. At the end of a name nobody can say what they are short for, so there they stay as they are. */
const PLACES = new Set(["ST", "MT", "FT", "PT"]);
const LETTERS = /[A-Z]/;

export function niceName(name: string): string {
  if (!name || /[a-z]/.test(name)) return name; // already mixed case
  if (WVAW.test(name)) {
    const place = name.replace(WVAW, "").trim();
    return `West Virginia American Water (${niceName((WVAW_PLACE[place] ?? place).replace(/\bDIST$/, "DISTRICT"))})`;
  }
  // "(PUC)" at the end says that California's utilities commission sets the prices. It is no part of the name.
  let clean = name.trim().replace(/\s+/g, " ").replace(/ \(PUC\)$/, "");
  for (const r of RULES) {
    if (!r.from.test(clean)) continue;
    if (r.says) return r.says;
    clean = clean.replace(r.from, r.to!);
  }
  // "CO.SERVICE", "REHAB.CENTER" and "FACILITY(PREV." are two words each.
  const raw = rightWayRound(clean).replace(/([A-Z]{2})\.(?=[A-Z]{3})/g, "$1. ").replace(/([A-Z]{2})\((?=[A-Z]{3})/g, "$1 (");
  let prev = "";
  const parts = raw.split(/(\s+|-|\/|\+|:)/);
  return parts.map((w, i) => {
    if (/^\s+$|^[-/+:]$/.test(w) || w === "") return w;
    const bare = w.replace(/[^A-Z0-9]/g, "");
    const before = prev, after = parts[i + 1] ?? "", sep = parts[i - 1] ?? "";
    prev = bare;
    const start = i > 0 && /^[-/+:]$/.test(sep.trim() || (parts[i - 2] ?? "") || (parts[i - 3] ?? "")); // right after a dash or a slash
    if (/[a-z]/.test(w)) return w; // written out in content/water-names.json
    if (KEEP.has(bare) || (/#\d/.test(w) && KEEP.has(bare.replace(/\d+$/, "")))) return w; // "(PUD)", "ID#1"
    if (/^\W*(?:[A-Z]\.){2,}[A-Z]?\W*$/.test(w)) return w; // "U.S.M.A.", "I.D."
    // "RW&SG", "A&M" and "JW&SA" are letters, "NORTH&SOUTH" two words.
    if (/[A-Z]&[A-Z]/.test(w)) {
      const sides = w.split("&");
      return sides.every((x) => { const l = x.replace(/[^A-Z]/g, ""); return l.length <= 2 || !/[AEIOUY]/.test(l); }) ? w : sides.map(title).join(" & ");
    }
    if (Object.prototype.hasOwnProperty.call(WHOLE, bare)) return w.replace(new RegExp(`${bare}\\.?`), WHOLE[bare]);
    if (ROADS.has(bare) && !(bare === "CT" && before === "OF") && !(after === "-" && /^\d/.test(parts[i + 2] ?? ""))) return title(w);
    if (PLACES.has(bare) && (w.includes(`${bare}.`) || parts.slice(i + 1).some((x) => LETTERS.test(x)))) return title(w).replace(/([a-z])\.?(?=\W*$)/, "$1.");
    if (/^\W*\d/.test(w)) return w.replace(/\d(?:ST|ND|RD|TH|ER)\b/, (x) => x.toLowerCase()); // "62ND", "#10A"
    if (/^\W*(?!NO)[A-Z]{1,3}\d+[A-Z]?\W*$/.test(w)) return w; // "MD10A"
    if (i > 0 && (bare === "DBA" || bare === "FKA" || bare === "AKA")) return w.toLowerCase();
    if (i > 0 && SMALL.has(bare) && !startsPlace(bare, before, start || w.startsWith("(")) && !(bare === "Y" && (i === parts.length - 1 || before.length === 1)) && !["DBA", "FKA", "AKA"].includes(before)) return w.toLowerCase();
    if (!/[AEIOUY]/.test(bare) && bare.length <= 4) return w; // letters with no vowels are an abbreviation
    return title(w);
  }).join("");
}

/** "La Joya", "El Porvenir" and "Los Osos" keep their capital, but not in "Colonia de la Paz". "Del" has one only where a name starts: "- Del Rio", "WSC Del Mar". */
function startsPlace(bare: string, before: string, start: boolean) {
  if (!SPANISH_START.has(bare)) return false;
  if (start || ENGLISH_SMALL.has(before)) return true;
  if (bare === "DE" || bare === "DEL") return bare === "DEL" && (KEEP.has(before) || !/[AEIOUY]/.test(before));
  return !["DE", "Y", "EN", "A"].includes(before);
}

/** "(KLAMATH)" → "(Klamath)", "O'DONNELL" → "O'Donnell", "MCGILL" → "McGill". */
function title(w: string) {
  return w.toLowerCase().replace(/[a-z]/, (x) => x.toUpperCase()).replace(/^(\W*\w')(\w)/, (_, a, b) => a + b.toUpperCase()).replace(/^(\W*Mc)([a-z]{3})/, (_, a, b) => a + b[0].toUpperCase() + b.slice(1));
}
