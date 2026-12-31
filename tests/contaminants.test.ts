// Run: npx jiti tests/contaminants.test.ts  (npm test does).
// What a violation is about has a Spanish name in a Spanish report. Prints any name in a state's files that has none yet.
import { existsSync, readFileSync, readdirSync } from "node:fs";
import assert from "node:assert/strict";
import { contaminantName, hasSpanish, violationFor, violationStart } from "../src/lib/contaminants";
import { needsLook, pickActions } from "../src/lib/actions";
import { translate } from "../src/lib/i18n";
import { noPhone, stateInfo, STATES, tooSmall, tribalOverseer } from "../src/lib/states";
import { isPipeList, olderOpen, urgency } from "../src/lib/violations";
import type { WaterSystem } from "../src/lib/types";
import { allCards, allCardsEs } from "../src/lib/cards-server";
import { niceName } from "../src/lib/names";
import { plainWords } from "../src/lib/violations";
import { violationLines } from "../src/lib/violations";
import { asName, cardIn, hasTermCard, pickNames, SHARED, termOf, termPieces, termRuns } from "../src/lib/terms";

assert.equal(contaminantName("Haloacetic acids (disinfection byproduct)", "es", true), "Ácidos haloacéticos (subproducto de la desinfección)");
assert.equal(contaminantName("Arsenic", "es"), "arsénico");
assert.equal(contaminantName("1,1-Dichloroethylene", "es", true), "1,1-dicloroetileno");
// English stays as the file has it, and a name nobody has put in Spanish yet stays in English, not blank.
assert.equal(contaminantName("Groundwater rule (treatment/source problems)", "en", true), "Groundwater rule (treatment/source problems)");
assert.equal(contaminantName("Something new", "es", true), "Something new");
assert.equal(hasSpanish("Something new"), false);
assert.equal(contaminantName("constructor", "es"), "constructor");
console.log("ok names in both languages");
// A state's limit for taste or color comes after everything set for health, and its name says what it is for.
{
  const by = (c: string) => urgency({ contaminant: c });
  assert.ok(by("Iron (New York limit, set for color and stains)") > by("PFOA (a forever chemical)") && by("Iron (New York limit, set for color and stains)") < by("Pipe list"));
  for (const c of ["Chloride (New York limit, set for taste)", "Iron (New York limit, set for color and stains)", "Manganese (New York limit)", "Odor (New York limit, set for smell)", "Treatment rule (EPA's record doesn't say which)", "1,4-Dioxane", "PFOA (a forever chemical)", "PFOS (a forever chemical)"]) assert.ok(hasSpanish(c), c);
}

// A broken rule reads as one, not as something wrong with the water.
const GWR = "Groundwater rule (treatment/source problems)";
assert.equal(violationFor(GWR, "es"), "de la norma de aguas subterráneas (problemas de tratamiento o de la fuente)");
assert.equal(violationFor("Arsenic", "es"), "por arsénico");
assert.equal(violationFor(GWR, "en"), GWR);
assert.equal(violationStart(GWR, "es", true), "Infracción de la norma de aguas subterráneas (problemas de tratamiento o de la fuente)");
assert.equal(violationStart(GWR, "es", false), "Norma de aguas subterráneas (problemas de tratamiento o de la fuente)");
assert.equal(violationStart("Arsenic", "es", true), "Arsénico");
assert.equal(violationStart(GWR, "en", true), GWR);
for (const rule of ["Lead and copper (rule requirements)", "Surface water treatment (Long Term 2 rule)", "Surface water treatment (interim enhanced rule)", "Surface water treatment", "Disinfection byproducts rule (treatment)", "Operator license rule (about staffing, not a water test)"])
  assert.match(violationFor(rule, "es"), /^de la norma /, rule);
console.log("ok a broken rule is said to be one in Spanish");

// Violations from before the five years a report lists (pipeline/older.py): one that is still open gives the mark and an action, and
// never says over the limit; a closed one gives neither.
{
  const open = [{ contaminant: "Groundwater rule (treatment/source problems)", limit: false, n: 12, from: "2011-02-14", to: "2017-05-02" }, { contaminant: "Coliform bacteria (total coliform rule)", limit: false, n: 1, from: "2018-09-01", to: "2018-09-01" }];
  const past = [{ contaminant: "Fluoride", limit: true, n: 2, from: "2017-01-01", to: "2017-06-30", runs: 1 }];
  const sys = (more: Partial<WaterSystem>) => ({ pwsid: "TX1", name: "TOWN", population: 900, source: "ground", violations_5y: [], ...more }) as WaterSystem;
  const rep = (s: WaterSystem) => ({ place: { kind: "zip" }, state: "TX", waterScope: "zip", water: [{ system: s }], waterOthers: [], unplaced: [], nowhere: [], notices: {}, limits: {}, pfas: {}, grades: {}, well: null, tri: [], superfund: [], mines: [], notes: [], newestQuarter: "2026-06-30", missing: [] }) as unknown as Parameters<typeof pickActions>[0];
  assert.deepEqual(olderOpen(sys({ older: { open, past } })).map((v) => v.contaminant.slice(0, 5)), ["Colif", "Groun"]);
  assert.equal(needsLook(sys({ older: { open } }), null), true);
  assert.equal(needsLook(sys({ older: { past } }), null), false);
  const act = pickActions(rep(sys({ older: { open, past } }))).find((a) => /water/.test(a.key))!;
  assert.deepEqual([act.key, act.params?.date, act.priority], ["act_water_older", "2018-09-01", 4]);
  assert.equal(pickActions(rep(sys({ older: { past } }))).some((a) => /water/.test(a.key)), false);
  // What is open or running in the five years comes first, and one line about a system's violations is enough.
  const now = [{ contaminant: "Arsenic", begin: "2025-01-01", end: "open" as const, returned_to_compliance: false }];
  assert.deepEqual(pickActions(rep(sys({ violations_5y: now, older: { open } }))).filter((a) => /water/.test(a.key)).map((a) => a.key), ["act_water_violation"]);
  for (const lang of ["en", "es"] as const) {
    const said = ["older_open_head", "older_open_one", "older_open_many", "older_open_note", "older_open_flag", "act_water_older", "act_water_older_if"].map((k) => translate(lang, k)).join(" ");
    assert.ok(!/over the limit|por encima del l\u00edmite/.test(said) && !/act_water|older_/.test(said), lang);
  }
  console.log("ok an older violation still open is asked about, and a closed one only stands in the record");
}

for (const st of STATES) {
  const read = (f: string) => (existsSync(`public/data/${st}/${f}`) ? JSON.parse(readFileSync(`public/data/${st}/${f}`, "utf8")) : {});
  const water = [...(read("water-systems.json").rows ?? []), ...(read("neighbors.json").systems ?? [])] as WaterSystem[];
  if (!water.length) continue;
  const count = new Map<string, number>();
  for (const w of water) for (const v of w.violations_5y ?? []) if (!isPipeList(v.contaminant)) count.set(v.contaminant, (count.get(v.contaminant) ?? 0) + 1);
  for (const w of water) for (const v of [...(w.older?.open ?? []), ...(w.older?.past ?? [])]) if (!isPipeList(v.contaminant)) count.set(v.contaminant, (count.get(v.contaminant) ?? 0) + v.n);
  const missing = [...count].filter(([c]) => !hasSpanish(c)).sort((a, b) => b[1] - a[1]);
  if (missing.length) console.log(`LOOK ${st}: still in English in Spanish reports: ${missing.map(([c, x]) => `${c} (${x})`).join(", ")}`);
  else console.log(`ok ${st}: all ${count.size} names have a Spanish one`);
  const own = (read("water-systems.json").rows ?? []) as WaterSystem[];
  const open = own.filter((w) => w.older?.open?.length), past = own.filter((w) => w.older?.past?.length);
  console.log(`   ${st}: ${open.length} systems have an older violation still open, ${open.filter((w) => !w.violations_5y.length).length} of them with nothing in the five years; ${past.length} have older ones that aren't open, ${past.filter((w) => !w.violations_5y.length && w.older!.past!.some((v) => v.limit)).length} of them with nothing in the five years and once over a limit`);
}

// A report never leaves a water system with nobody to call: its own number, the state's office, or who oversees it on tribal land.
assert.ok(tooSmall(500) && !tooSmall(501));
for (const lang of ["en", "es"] as const) for (const k of [noPhone(0), noPhone(500), noPhone(501), "water_office", "water_office_free"]) assert.notEqual(translate(lang, k), k);
for (const st of STATES) {
  const office = stateInfo(st).waterOffice;
  const file = `public/data/${st}/water-systems.json`;
  if (!existsSync(file)) continue;
  const none = (JSON.parse(readFileSync(file, "utf8")).rows as WaterSystem[]).filter((s) => s.population > 0 && (!s.phone || tooSmall(s.population)));
  const big = none.filter((s) => !tooSmall(s.population));
  const tribal = none.filter((s) => tribalOverseer(s.pwsid)).length;
  console.log(`${office ? "ok" : "LOOK"} ${st}: ${none.length} water systems with no phone number shown (${big.length} serve more than 500 people); ${office ? `${none.length - tribal} name the state's office` : "no state office to name"}, ${tribal} are on tribal land`);
}

// Gas companies make gas smell like rotten eggs, so the card on that smell in water starts with the gas leak, in every state and language.
for (const st of STATES) for (const [lang, leak] of [["en", /gas leak/], ["es", /fuga de gas/]] as const) {
  const file = `public/data/cards/all.${st}.${lang}.json`;
  if (!existsSync(file)) continue;
  const steps = (JSON.parse(readFileSync(file, "utf8")).cards as { id: string; what_you_can_do: { step: string }[] }[]).find((c) => c.id === "sulfate-and-sulfur-smell")!.what_you_can_do.map((s) => s.step);
  assert.ok(leak.test(steps[0]) && /\b911\b/.test(steps[0]), `${st} ${lang}: ${steps[0]}`);
  assert.equal(steps.filter((s) => leak.test(s)).length, 1, `${st} ${lang}`);
}
console.log("ok the card on rotten egg smell starts with the gas leak in every state, in both languages");

// Names people know: a company by the name on its bill, and letters that stand for a kind of system in capitals.
for (const [raw, said] of [
  ["WVAWC-KANAWHA VALLEY DIST", "West Virginia American Water (Kanawha Valley District)"], ["WVAW -  WESTON", "West Virginia American Water (Weston)"],
  ["WVAWC NEW RIVER REGIONAL WTR TRTMT PLT", "West Virginia American Water (New River)"], ["IDABEL PWA", "Idabel PWA"], ["MID-ARKANSAS UTILITIES P.W.A", "Mid-Arkansas Utilities P.W.A"],
  ["TEXAS A&M UNIVERSITY MAIN CAMPUS", "Texas A&M University Main Campus"], ["WATER & SEWER DISTRICT", "Water & Sewer District"], ["CITY OF GEORGETOWN", "City of Georgetown"],
  ["SCLIWC", "Southern Cayuga Lake Intermunicipal Water Commission (Bolton Point)"], ["SHELDRAKE Y", "Sheldrake Y"], ["STEVENSVILLE+RFL", "Stevensville Water District (Route 55, Ferndale, Loomis)"], ["MVWA - MOHAWK VALLEY WATER AUTHORITY", "MVWA - Mohawk Valley Water Authority"],
  // An owner by its name, where EPA has only its letters, and names that EPA has back to front or cut short (content/water-names.json).
  ["TUD - UPPER BASIN WATER SYSTEM", "Tuolumne Utilities District - Upper Basin Water System"], ["TUD-APPLE VALLEY ESTATES", "Tuolumne Utilities District - Apple Valley Estates"],
  ["FCSA 30 - EL PORVENIR", "Fresno County Service Area 30 - El Porvenir"], ["EL DORADO ID - MAIN", "El Dorado Irrigation District - Main"], ["MCWA", "Monroe County Water Authority"],
  ["GLENDALE-CITY, WATER DEPT.", "City of Glendale Water Dept."], ["LA WATER CO-OP", "LA Water Co-op"], ["THE DALLES, CITY OF", "City of The Dalles"], ["TRI-CITY JW&SA", "Tri-City JW&SA"],
  ["FOLSOM, CITY OF - MAIN", "City of Folsom - Main"], ["LAKE HAVASU CITY OF", "Lake Havasu City"], ["CITY OF MODESTO - DEL RIO", "City of Modesto - Del Rio"], ["TRUTH OR CONSEQUENCES", "Truth or Consequences"], ["BLYTHE - CITY OF", "City of Blythe"], ["SEA RANCH WATER COMPANY,THE (PUC)", "The Sea Ranch Water Company"],
  // Mississippi's owners, and names that need their capitals.
  ["FCWA - OLDENBURG", "Franklin County Water Association - Oldenburg"], ["HCUA-WEST", "Harrison County Utility Authority - West"], ["HANCUA-PEARLINGTON", "Hancock County Utility Authority - Pearlington"], ["PRCUA-PICAYUNE WATER SYSTEM", "Pearl River County Utility Authority - Picayune Water System"],
  ["PRVWSD-MAIN HARBOR", "Pearl River Valley Water Supply District - Main Harbor"], ["CMU - LAKE CAROLINE", "Canton Municipal Utilities - Lake Caroline"], ["ECHCPUD-DESOTO TRAILS SUBDIVISION", "ECHCPUD - DeSoto Trails Subdivision"], ["ACL WATER ASSOCIATION #2", "ACL Water Association #2"],
  ["DIBERVILLE W/S", "D'Iberville W/S"], ["TOWN OF DLO", "Town of D'Lo"], ["TOWN OF DEKALB", "Town of DeKalb"], ["SANDERS WATER ASSOCIATION,INC", "Sanders Water Association, Inc"], ["NORTH DESOTO WATER SYSTEM", "North DeSoto Water System"],
  // South Dakota's owners, and names cut off in EPA's file.
  ["WR/LJ - NORTH STANLEY COUNTY", "West River/Lyman Jones - North Stanley County"], ["WEB WATER DEVELOPMENT ASSOCIATION", "WEB Water Development Association"], ["BY WATER DISTRICT", "B-Y Water District"],
  ["DAKOTA DUNES CID", "Dakota Dunes Community Improvement District"], ["FALL RIVER WUD-SOUTH", "Fall River Water Users District - South"], ["BUTTE-MEADE SWD-VALE WELL", "Butte-Meade Sanitary Water District - Vale Well"],
  ["MILK`S CAMP WATER SYSTEM", "Milk's Camp Water System"], ["COLONIAL PINE HILLS SANITARY DISTRIC", "Colonial Pine Hills Sanitary District"], ["THRALL MTN. PROPERTY OWNERS ASSOCIAT", "Thrall Mountain Property Owners Association"],
  ["PLEASANT VALLEY HOMEOWNERS ASSOCIATI", "Pleasant Valley Homeowners Association"], ["NORTH BROOKINGS WATER AND SANITARY D", "North Brookings Water and Sanitary District"], ["LEWIS AND CLARK REGIONAL WATER SYSTE", "Lewis and Clark Regional Water System"],
  ["SOUTH IDEAL WATER SYSTEM", "Winner Housing Water System (South Ideal)"], ["T C & G RURAL WATER SYSTEM", "T C & G Rural Water System"], ["DE SMET", "De Smet"], ["MCLAUGHLIN", "McLaughlin"],
  // Alabama's boards, authorities and districts, and names that need their capitals.
  ["SELMONT-WEST SELMONT, UTILITIES BOARD OF", "Selmont-West Selmont Utilities Board"], ["CALERA, THE WWB OF TE CITY OF", "Calera Water Works Board"], ["ORANGE BEACH WATER SEWER AND F.P.A.", "Orange Beach Water Sewer and Fire Protection Authority"], ["MCINTOSH WATER & FIRE PRO AUTHORITY", "McIntosh Water and Fire Protection Authority"],
  ["CHATOM, THE UTILITIES BOARD OF THE TOWN", "Chatom Utilities Board"], ["GULF SHORES, THE UB OF THE CITY OF", "Gulf Shores Utilities Board"], ["SUMMERDALE, WW BOARD OF THE TOWN OF", "Summerdale Water Works Board"], ["EAST CENTRAL BALDWIN COUNTY WATER & FPA", "East Central Baldwin County Water and Fire Protection Authority"],
  ["THE WW & SB OF THE CITY OF UNIONTOWN", "Uniontown Water Works and Sewer Board"], ["GREENSBORO, UTILITIES BD OF THE CITY OF", "Greensboro Utilities Board"], ["GORDO WTR GAS & SEWER BOARD", "Gordo Water, Gas and Sewer Board"], ["HALE COUNTY WATER AUTHORITY, THE", "The Hale County Water Authority"],
  ["FORT RUCKER -AMERICAN WATER ENTERPRISES", "Fort Rucker (American Water)"], ["COPELAND FERRY/PUMPKIN CENTER WA", "Copeland Ferry/Pumpkin Center Water Authority"], ["ALICEVILLE, WATER & SB OF THE CITY OF", "Aliceville Water and Sewer Board"], ["NEWTON, THE WW AND SB OF THE TOWN OF", "Newton Water Works and Sewer Board"],
  ["DALEVILLE, THE WWSB OF THE CITY OF", "Daleville Water Works and Sewer Board"], ["WETUMPKA, THE WW & SB OF THE CITY OF", "Wetumpka Water Works and Sewer Board"], ["GOODWATER WTR WORKS & SEWER BD, CITY OF", "Goodwater Water Works and Sewer Board"], ["SOUTH MARENGO CO WATER & FIRE PRO AUTH", "South Marengo County Water and Fire Protection Authority"],
  ["MONROEVILLE, WATER WORKS BD. OF CITY OF", "Monroeville Water Works Board"], ["RED BAY, THE WATER WORKS & GAS BD", "Red Bay Water Works and Gas Board"], ["BRILLIANT, THE UB OF THE TOWN", "Brilliant Utilities Board"], ["ANDALUSIA, UTILITIES BOARD OF", "Andalusia Utilities Board"],
  ["BOLDO WATER & FIRE PROT. AUTHORITY", "Boldo Water and Fire Protection Authority"], ["GEORGIANA, THE WW BOAD OF THE TOWN OF", "Georgiana Water Works Board"], ["TURNERVILLE WATER & FIRE PRO DISTRICT", "Turnerville Water and Fire Protection District"], ["SARALAND, BD OF W&S COMMISSIONERS", "Saraland Board of Water and Sewer Commissioners"],
  ["GILBERTOWN, UTILITIES BOARD OF TOWN OF", "Gilbertown Utilities Board"], ["ST STEPHENS WATER SYSTEM", "St. Stephens Water System"], ["MCCALL WATER SYSTEM INC", "McCall Water System Inc"], ["UNION SPRINGS UTIL BOARD", "Union Springs Utilities Board"],
  ["WEST JEFFERSON WATER WORKS, TOWN OF", "Town of West Jefferson Water Works"], ["FSI GREEN PARK SOUTH PROPERTY LLC", "Green Park South (FSI)"], ["FSI EVERGREEN ESTATES PROPERTY, LLC", "Evergreen Estates (FSI)"], ["ALBERTVILLE, MUNICIPAL UB OF THE CITY OF", "Albertville Municipal Utilities Board"],
  ["ARAB (WATER WORKS BOARD OF THE CITY OF)", "Arab Water Works Board"], ["CHANDLER MTN/GREASY COVE WATER AUTHORITY", "Chandler Mountain/Greasy Cove Water Authority"], ["RAGLAND, THE WWB OF THE TOWN OF", "Ragland Water Works Board"], ["PINEDALE SHORES WSFPA", "Pinedale Shores Water, Sewer and Fire Protection Authority"],
  ["ODENVILLE, THE UTILLITIES BD OF THE TOWN", "Odenville Utilities Board"], ["RAINBOW CITY, WWB OF THE TOWN OF", "Rainbow City Water Works Board"], ["REECE CITY (TOWN OF)", "Town of Reece City"], ["FORDS VALLEY & HWY 278 WATER", "Fords Valley and Highway 278 Water"],
  ["WEAVER WATER SYSTEM, CITY 0F", "Weaver Water System"], ["DEKALB-JACKSON WATER SUPPLY DISTRICT", "DeKalb-Jackson Water Supply District"], ["NORTHEAST ALABAMA WATER SEWER AND FPD", "Northeast Alabama Water, Sewer and Fire Protection District"], ["STEVENSON, UTIL. BOARD OF THE TOWN OF", "Stevenson Utilities Board"],
  ["FORT PAYNE, THE WW BD OF THE CITY OF", "Fort Payne Water Works Board"], ["NE MORGAN CO WATER AND SEWER AUTHORITY", "Northeast Morgan County Water and Sewer Authority"], ["US ARMY GARRISON-REDSTONE ARSENAL", "Redstone Arsenal (US Army)"], ["DOUBLE SPRINGS, TOWN OF W&S BOARD", "Double Springs Water and Sewer Board"],
  ["CHISHOLM HEIGHTS WATER & F P AUTHORITY", "Chisholm Heights Water and Fire Protection Authority"], ["WEST LAUDERDALE CO WATER & FPA", "West Lauderdale County Water and Fire Protection Authority"], ["HAWK PRIDE MT WATER SYSTEM", "Hawk Pride Mountain Water System"], ["MADISON, THE W & WW BOARD OF THE CITY OF", "Madison Utilities (City of Madison)"],
  ["WEST MORGAN-EAST LAWRENCE W&S AUTHORITY", "West Morgan-East Lawrence Water and Sewer Authority"], ["SWAN CREEK COMMUNITY, ROYCE SWAN, LLC", "Swan Creek Community"], ["SHEFFIELD UTITLIES, CITY OF SHEFFIELD DB", "Sheffield Utilities"], ["LEIGHTON, WSB OF THE TOWN OF", "Leighton Water and Sewer Board"],
  ["LAGRANGE MOUNTAIN WATER AUTHORITY", "LaGrange Mountain Water Authority"], ["MT ANDREW WATER AUTHORITY", "Mt. Andrew Water Authority"], ["OPELIKA, WW BD. OF THE CITY OF", "Opelika Water Works Board"], ["LAFAYETTE WATER WORKS", "LaFayette Water Works"],
  ["ANNISTON ALABAMA, THE WWSB OF THE CITY O", "Anniston Water Works and Sewer Board"], ["BIRMINGHAM, THE WW BOARD OF THE CITY OF", "Central Alabama Water (was Birmingham Water Works)"], ["ATHENS, THE WATERWORKS BD OF THE CITY OF", "Athens Water Works Board"], ["LIMESTONE COUNTY WATER & SEWER AUTH.", "Limestone County Water and Sewer Authority"],
  ["TUSKEGEE, UTILITIES BOARD OF THE CITY OF", "Tuskegee Utilities Board"], ["MOBILE, BD. OF W&S COMM. OF THE CITY OF", "Mobile Area Water and Sewer System (MAWSS)"], ["DECATUR, MUNICIPAL UTILITIES BOARD OF", "Decatur Municipal Utilities Board"], ["ROANOKE, THE UTIL. BD. OF THE CITY OF", "Roanoke Utilities Board"],
  ["FLORENCE, WATER DEPARTMENT, CITY OF", "Florence Water Department"], ["EAST ALABAMA WATER & FIRE PRO DISTRICT", "East Alabama Water and Fire Protection District"], ["LEMOYNE WATER SYSTEM, INC.", "LeMoyne Water System, Inc."], ["AUTAUGA CO WATER AUTHORITY", "Autauga County Water Authority"],
  ["YORK WATER SYSTEM/CITY OF YORK", "York Water System"], ["FAIRHOPE, CITY OF", "City of Fairhope"], ["FAIRVIEW WATER SYSTEM, CONECUH", "Fairview Water System, Conecuh"], ["ALLGOOD WATER WORKS, TOWN OF", "Town of Allgood Water Works"],
  ["FAYETTE CO. WATER COORD. & F. P. A.", "Fayette County Water Coordinating and Fire Prevention Authority"], ["FAYETTE CO., WATER COORD. & F. P. A.", "Fayette County Water Coordinating and Fire Prevention Authority"], ["NE MORGAN CO., WATER & SEWER AUTHORITY", "Northeast Morgan County Water & Sewer Authority"], ["CENTRAL ALABAMA WATER", "Central Alabama Water (was Birmingham Water Works)"], ["SECTION & DUTTON, WATER WORKS BD. OF", "Section & Dutton Water Works Board"], ["MONTGOMERY, THE WW&SSB OF THE CITY OF", "Montgomery Water Works and Sanitary Sewer Board"], ["V.A.W. WATER SYSTEM, INC", "V.A.W. Water System, Inc"],
  // Wyoming: the parks and the base by their names, and boards and districts spelled out.
  ["YNP-OLD FAITHFUL", "Yellowstone National Park - Old Faithful"], ["USAF  F.E. WARREN AFB", "F.E. Warren Air Force Base"], ["SIERRA MADRE JPB", "Sierra Madre Joint Powers Board"],
  // Pennsylvania: names are written out in its own data (pipeline-pa/pa_names.py).
  ["PENNSYLVANIA AMERICAN WATER - PITTSBURGH", "Pennsylvania American Water - Pittsburgh"], ["AQUA PENNSYLVANIA - MAIN SYSTEM", "Aqua Pennsylvania - Main System"], ["LEHIGH COUNTY AUTHORITY - ALLENTOWN DIVISION", "Lehigh County Authority - Allentown Division"],
  // North Carolina: names are written out in its own data (pipeline-nc/nc_names.py).
  ["CAPE FEAR PUBLIC UTILITY AUTHORITY - WILMINGTON", "Cape Fear Public Utility Authority - Wilmington"], ["MARINE CORPS BASE CAMP LEJEUNE - HADNOT POINT", "Marine Corps Base Camp Lejeune - Hadnot Point"], ["TOWN OF NASHVILLE", "Town of Nashville"],
  // Connecticut: names are written out in its own data (pipeline-ct/ct_names.py).
  ["CONNECTICUT WATER COMPANY - SHORELINE REGION - CHESTER VILLAGE WEST", "Connecticut Water Company - Shoreline Region - Chester Village West"], ["SEELY-BROWN VILLAGE", "Seely-Brown Village"],
  // Idaho: names are written out in its own data (pipeline-id/id_names.py).
  ["GARDEN CITY WATER AND SEWER SYSTEM", "Garden City Water and Sewer System"], ["M AND M MOUNTAIN VIEW SUBDIVISION EM2", "M and M Mountain View Subdivision EM2"],
  // New Jersey: names are written out in its own data (pipeline-nj/nj_names.py).
  ["ROXBURY TOWNSHIP WATER DEPARTMENT - SKYVIEW", "Roxbury Township Water Department - Skyview"], ["JERSEY CITY MUA", "Jersey City MUA"],
  // Montana: names are written out in its own data (pipeline-mt/mt_names.py).
  ["HAYS/WHITE COW CANYON WATER SYSTEM", "Hays/White Cow Canyon Water System"], ["B & M ZOO", "B & M Zoo"], ["FOREST PARK WATER - RSID 24", "Forest Park Water - RSID 24"],
  // Ohio: names are written out in its own data (pipeline-oh/oh_names.py).
  ["CITY OF ST. CLAIRSVILLE", "City of St. Clairsville"], ["Athens County - The Plains S.D. 1", "Athens County - The Plains S.D. 1"], ["INN AT THE PINES ALF & MC", "Inn at the Pines ALF & MC"], ["LE-AX REGIONAL WATER DISTRICT", "Le-Ax Regional Water District"],
  // Massachusetts: names are written out in its own data (pipeline-ma/ma_names.py).
  ["CHELSEA WATER DEPARTMENT (MWRA)", "Chelsea Water Department (MWRA)"], ["CITY OF NEW BEDFORD DPI", "City of New Bedford DPI"], ["RAYNHAM CENTER WATER DISTRICT", "Raynham Center Water District"],
  // South Carolina: names are written out in its own data (pipeline-sc/sc_names.py).
  ["CITY OF GAFFNEY", "City of Gaffney"], ["SJWD MIDDLE TYGER WATER TREATMENT PLANT", "SJWD Middle Tyger Water Treatment Plant"], ["SUMMERVILLE CPW", "Summerville CPW"], ["BLUE GRANITE WATER COMPANY - MURRAY PARK ESTATES", "Blue Granite Water Company - Murray Park Estates"],
  // Colorado: names are written out in its own data (pipeline-co/co_names.py). Nobody has confirmed what LOA, WCA, WIA and JCMHP stand for.
  ["BEAR CREEK LOA", "Bear Creek LOA"], ["SHAWNEE WCA", "Shawnee WCA"], ["MILL CREEK WIA", "Mill Creek WIA"], ["CSU MAIN AND WEST HOUSING CAMPUS", "CSU Main and West Housing Campus"], ["DURANGO JCMHP LLC", "Durango JCMHP LLC"], ["WIDEFIELD WATER AND SANITATION DISTRICT", "Widefield Water and Sanitation District"], ["A AND B WA INC", "A and B WA Inc"],
  // Rhode Island: names are written out in its own data (pipeline-ri/ri_names.py). Nobody has confirmed what CNE and JEMP stand for.
  ["CNE - HOPKINS HILL ROAD ENTRY POINT", "CNE - Hopkins Hill Road Entry Point"], ["JEMP 1 LLC", "JEMP 1 LLC"], ["CITY OF NEWPORT", "City of Newport"], ["WARWICK - POTOWOMUT", "Warwick - Potowomut"], ["NARRAGANSETT WATER DEPARTMENT - NORTH END", "Narragansett Water Department - North End"],
  // Tennessee: names are written out in its own data (pipeline-tn/tn_names.py).
  ["KNOXVILLE UTILITIES BOARD - KUB", "Knoxville Utilities Board - KUB"], ["JEA-MERCER PLANT", "JEA-Mercer Plant"], ["NSA - MIDSOUTH", "NSA - Midsouth"], ["H.B.& T.S. UTILITY DISTRICT", "H.B.& T.S. Utility District"], ["METRO LYNCHBURG/MOORE COUNTY UTILITY DISTRICT NO. 1", "Metro Lynchburg/Moore County Utility District No. 1"],
  // Wisconsin: names are written out in its own data (pipeline-wi/wi_names.py).
  ["MADISON WATER UTILITY", "Madison Water Utility"], ["CEX' HA CI", "Cex' Ha Ci"], ["COULEE CREEK ESTATES BV", "Coulee Creek Estates BV"], ["TOWN OF SHELBY SANITARY DISTRICT 2 ARBOR HL", "Town of Shelby Sanitary District 2 Arbor HL"],
  // Illinois: names are written out in its own data (pipeline-il/il_names.py).
  ["ILUR WOODS EDGE MOBILE HOME PARK LLC", "ILUR Woods Edge Mobile Home Park LLC"], ["CENTRAL LAKE COUNTY JAWA", "Central Lake County JAWA"], ["WESTERN IL CORRECTIONAL CENTER", "Western IL Correctional Center"], ["ILLINOIS AMERICAN - PEORIA", "Illinois American - Peoria"],
  // Letters nobody could prove stay letters, and the same letters aren't spelled out where they are another owner's.
  ["KINGSBURY GID", "Kingsbury GID"], ["STILLWATER VILLAGE (SCWA)", "Stillwater Village (Saratoga County Water Authority)"], ["SCWA - LAGUNA/VINEYARD", "Sacramento County Water Agency - Laguna/Vineyard"], ["RINCON DEL DIABLO MWD (ID-1)", "Rincon del Diablo MWD (ID-1)"],
  // Capitals where a person would put them.
  ["MCALLEN PUBLIC UTILITY", "McAllen Public Utility"], ["PINE GROVE WATER DIST (KLAMATH)", "Pine Grove Water Dist (Klamath)"], ["THE MEADOWS (OF OTSEGO COUNTY)", "The Meadows (of Otsego County)"], ["62ND COURT MUTUAL WATER CO", "62nd Court Mutual Water Co"],
  ["GOLDEN STATE WATER COMPANY - LOS OSOS", "Golden State Water Company - Los Osos"], ["RANCHO DEL PARADISO-CAL WATER SVC (PUC)", "Rancho del Paradiso-Cal Water Service"], ["COLONIA DE LA PAZ WSC", "Colonia de la Paz WSC"],
  ["MT SHASTA, CITY OF", "City of Mt. Shasta"], ["ST. HELENA, CITY OF", "City of St. Helena"], ["SHERWOOD-MT PISGAH WSC", "Sherwood-Mt. Pisgah WSC"], ["LEVEE RD WATER ASSOCIATION INC", "Levee Rd Water Association Inc"], ["VEOLIA WATER NEW YORK, INC. RD-1", "Veolia Water New York, Inc. RD-1"],
  ["U.S.M.A. - LUSK SYSTEM", "U.S.M.A. - Lusk System"], ["TABLE ROCK MOBILE ESTATES (NORTH&SOUTH)", "Table Rock Mobile Estates (North & South)"], ["MADERA CO MD10A-MADERA RANCHOS", "Madera Co MD10A-Madera Ranchos"], ["GREAT BASIN WATER CO  SPRING CREEK", "Great Basin Water Co Spring Creek"],
  ["FULTON COUNTY WATER AUTHORI", "Fulton County Water Authority"], ["HOLMWOOD ANGELINA & NECHES RIVER AUTHORI", niceName("HOLMWOOD ANGELINA & NECHES RIVER AUTHORITY")],
]) assert.equal(niceName(raw), said);
// EPA's rule names and "Carbon, total" get plain words, under the record and in the things to do.
assert.deepEqual(["Surface water treatment (Long Term 2 rule)", "Surface water treatment", "Carbon, total", "Arsenic", "Groundwater rule (treatment/source problems)"].map(plainWords), ["swt", "swt", "toc", null, "gwr"]);
assert.equal(contaminantName("Carbon, total", "en", true), "Total organic carbon");
for (const lang of ["en", "es"] as const) for (const k of ["swt_note", "swt_note_lt2", "swt_note_ask", "toc_note", "act_plain_swt", "act_plain_toc", "gwr_note", "act_plain_gwr", "sum_oilgas", "sum_oilgas_part", "sum_fact_old_mine_areas", "sum_fact_cleanup",
  "sum_unrated", "sum_unrated_part", "climate_unrated", "climate_part_only", ...["heat", "fire", "flood"].flatMap((x) => [`nri_${x}`, `nri_in_${x}`]), "card_pick", "card_pick_label", "card_pick_none", "card_other_examples"]) assert.notEqual(translate(lang, k), k);
console.log("ok names people know, and plain words for the rules few people do");

// A card's own page belongs to no state until the reader picks one, so no state's labs or phone numbers stand on it before that.
for (const [cards, lang] of [[allCards(), "en"], [allCardsEs(), "es"]] as const) for (const c of cards) {
  if (c.local_for && !c.pick) continue; // about one state only, and the page says which
  const lines = JSON.stringify([c.what_you_can_do.filter((s) => !s.always), c.who_to_call]);
  assert.ok(!/Texas|TCEQ|TWDB|AgriLife|DSHS|TDHCA/.test(lines) && !/\b(?!800|833|844|855|866|877|888)[2-9]\d\d-\d{3}-\d{4}/.test(lines), `${lang} ${c.id}`);
  if (c.local_for && c.local_for !== "TX") assert.ok(c.pick?.includes(c.local_for) && !c.who_to_call.length, c.id);
}
const smell = allCards().find((c) => c.id === "sulfate-and-sulfur-smell")!;
assert.ok(smell.what_you_can_do[0].always && smell.pick?.length === STATES.length);
console.log("ok a card's page shows no state's own steps or numbers before one is picked");

// Names from pipeline/rule500.py: each has a Spanish one, and the rule with no name of its own reads as a rule that was broken, not as a limit.
for (const c of ["PFOA (a forever chemical)", "PFOS (a forever chemical)", "1,4-Dioxane", "MTBE (a gasoline additive)", "Chloride", "Iron", "Manganese", "Zinc", "Odor", "Color", "Dichloroethylene, total", "o-Xylene", "Turbidity"]) assert.ok(hasSpanish(c), c);
assert.equal(violationFor("Treatment rule (EPA's record doesn't say which)", "es"), "de la norma de tratamiento (el registro de la EPA no dice cuál)");
assert.equal(violationLines([{ contaminant: "Treatment rule (EPA's record doesn't say which)", begin: "2025-04-01", end: "2025-04-30", returned_to_compliance: true, status: "Archived" }], "2026-06-30")[0].limit, false);
console.log("ok names for limits that a state set itself");

// The names of elements and chemicals: the short form a water report prints, and the science card that goes with it.
{
  // "[Arsenic|As|arsenic]" is a name with its short form and its card.
  const marked = (line: string, lang: "en" | "es" = "en") => termPieces(line, lang).map((x) => (typeof x === "string" ? x : `[${x.text}|${x.abbr ?? ""}|${x.card ?? ""}${x.tail ? `|${x.tail}` : ""}]`)).join("");
  for (const [lang, line, want] of [
    ["en", "It doesn't remove lead, arsenic or nitrate.", "It doesn't remove [lead|Pb|lead], [arsenic|As|arsenic] or [nitrate|NO3|nitrate]."],
    ["es", "No quita el plomo, el arsénico, el flúor ni el nitrato.", "No quita el [plomo|Pb|lead], el [arsénico|As|arsenic], el [flúor|F|fluoride] ni el [nitrato|NO3|nitrate]."],
    ["en", "Total trihalomethanes (disinfection byproduct)", "[Total trihalomethanes|TTHM|disinfection-byproducts|disinfection byproduct]"],
    ["en", "too many trihalomethanes (TTHMs) in it", "too many [trihalomethanes (TTHMs)||disinfection-byproducts] in it"],
    ["en", "It may have lead paint.", "It may have [lead|Pb|lead-paint-old-homes] paint."],
    ["es", "pueden tener pintura con plomo", "pueden tener pintura con [plomo|Pb|lead-paint-old-homes]"],
    ["en", "Old mining in the Silver Valley.", "Old mining in the Silver Valley."],
    ["en", "That can lead to more. Silver Creek and Leadville are places.", "That can lead to more. Silver Creek and Leadville are places."],
    ["en", "Eat no fish except silver carp from there.", "Eat no fish except silver carp from there."],
    ["es", "La radio lo dijo.", "La radio lo dijo."],
    ["es", "Consiga un radio meteorológico. En un radio de 5 millas buscaron radio, un metal.", "Consiga un radio meteorológico. En un radio de 5 millas buscaron [radio|Ra|radium], un metal."],
    ["en", `Call ${asName("Iron Mountain Water")} about iron.`, "Call Iron Mountain Water about [iron|Fe|other-chemicals]."],
    ["en", "No level of PFAS", "No level of [PFAS||pfas]"],
    // California's and Nevada's own cards.
    ["en", "chromium-6, chromium and 1,2,3-TCP", "[chromium-6|Cr6|chromium-6], [chromium|Cr|other-chemicals] and [1,2,3-TCP||tcp-123]"],
    ["es", "el cromo 6, el 1,2,3-tricloropropano y el perclorato", "el [cromo 6|Cr6|chromium-6], el [1,2,3-tricloropropano|TCP|tcp-123] y el [perclorato|ClO4|perchlorate]"],
    ["en", "Mercury in fish", "[Mercury|Hg|mercury-in-fish] in fish"],
    ["en", "Iron (New York limit, set for color and stains)", "[Iron|Fe|other-chemicals|New York limit, set for color and stains]"],
    // Lead is also a town in South Dakota.
    ["en", "The gold mine at Lead put lead in the creek. Lead was high in Whitewood, Lead and Deadwood.", "The gold mine at Lead put [lead|Pb|lead] in the creek. [Lead|Pb|lead] was high in Whitewood, Lead and Deadwood."],
    ["en", "Lead, Lawrence County", "Lead, Lawrence County"],
    ["en", "ask about the violation for Lead and copper (rule requirements)", "ask about the violation for [Lead|Pb|lead] and [copper|Cu|copper|rule requirements]"],
  ] as ["en" | "es", string, string][]) assert.equal(marked(line, lang), want);
  // Every name of ours is there word for word when its pieces are put back together.
  for (const c of ["Combined radium (-226 & -228) (radioactive)", "Total trihalomethanes (disinfection byproduct)", "Lead and copper (rule requirements)", "Nitrate + nitrite", "Fine particles in the air (PM2.5), yearly average", "Partículas finas (PM2.5)"]) for (const lang of ["en", "es"] as const) {
    const line = contaminantName(c, lang);
    assert.equal(termPieces(line, lang).map((x) => (typeof x === "string" ? x : x.text + (x.tail ? ` (${x.tail})` : ""))).join(""), line);
  }
  // A link only where the state has the card. The shared ones are in every state's file, in both languages.
  assert.equal(hasTermCard("disinfection-byproducts", ["radon"]), false);
  assert.equal(hasTermCard("disinfection-byproducts", undefined), false);
  assert.equal(hasTermCard("disinfection-byproducts", ["disinfection-byproducts"]), true);
  for (const id of SHARED) assert.ok(hasTermCard(id, undefined) && allCards().some((c) => c.id === id) && allCardsEs().some((c) => c.id === id && c.what_it_is !== allCards().find((x) => x.id === id)!.what_it_is), id);
}
console.log("ok element names get their short form, and a link only where the state has the card");

// Every list item and paragraph has the short forms itself, however often the name stood above it, and joined names never have just one.
{
  let n = 0;
  const line = (...texts: string[]) => {
    const at = ++n;
    return (lang: "en" | "es") => texts.flatMap((text, k) => {
      const pieces = termPieces(text, lang), runs = termRuns(pieces);
      return pieces.flatMap((x, i) => (typeof x === "string" ? [] : [{ key: x.key, line: at, run: runs[i] === undefined ? undefined : `${at}-${k}-${runs[i]}` }]));
    });
  };
  const said = (lang: "en" | "es", ...lines: ReturnType<typeof line>[]) => { const all = lines.flatMap((l) => l(lang)); return pickNames(all).map((x) => `${x.line - all[0].line}:${x.key}`).join(" "); };
  // Jackson, 39209: the open violation, the same rule in the list under it and again in the older ones, and the advice.
  for (const lang of ["en", "es"] as const) {
    const rule = (open: boolean) => line(violationStart("Lead and copper (rule requirements)", lang, open));
    assert.equal(said(lang, rule(true), rule(false), rule(false)), "0:lead 0:copper 1:lead 1:copper 2:lead 2:copper", `${lang}: a second and a third mention further down the same record`);
    const [a, b] = lang === "en" ? ["Total trihalomethanes", "How current is the lead advice? Few homes were over the limit for lead."] : ["Trihalometanos totales", "¿Qué tan actual es el consejo sobre el plomo? Pocas casas pasaban el límite de plomo."];
    assert.equal(said(lang, line(a), line(a), line(b), line(b)), "0:tthm 1:tthm 2:lead 3:lead", `${lang}: once in each line, and not only lead`);
  }
  assert.equal(said("en", line("Lead in the latest tests", "that is over the limit for lead")), "0:lead", "one paragraph of two parts");
  assert.equal(said("en", line("arsenic"), line("For arsenic, lead and other metals")), "0:arsenic 1:arsenic 1:lead");
  assert.equal(said("en", line("Lead and lead compounds")), "0:lead");
}
console.log("ok every line of a record has its own short forms, and joined names get theirs together, in both languages");

// Every name EPA's records give in any offered state: it opens a card in that state, and has its short form where there is one. A new name in the data fails here
// until src/lib/terms.ts knows it, or it is on this list of rules and tests that aren't about one substance.
{
  const NO_SUBSTANCE = /^(Groundwater rule|Pipe list|Surface water|Operator|Long Term|Interim Enhanced|Filter Backwash|Public notice|Consumer|Treatment rule|Turbidity|Color|Odor|pH|Total dissolved|Heterotrophic)/i;
  // Names whose short form is the name, and tests that have none.
  const NO_SHORT = new Set(["alpha", "germs", "pfas", "dbp", "asbestos", "benzene", "chloramine", "chlorite", "atrazine", "bap", "bromate", "ccl4", "chlorobenzene", "24d", "pdcb", "dca", "dce12", "dcm", "dcp", "endothall", "endrin", "epichlorohydrin", "ethylbenzene", "beta", "heptachlor", "lindane", "methoxychlor", "pcp", "simazine", "styrene", "toluene", "toxaphene", "silvex", "tca", "xylene", "acrylamide", "chloromethane", "bromomethane", "chloroethane", "dioxane", "tmb", "hexanal", "thf", "aldicarb", "mtbe"]);
  let n = 0;
  for (const st of STATES) {
    const own = [...existsSync(`content/cards-${st}`) ? readdirSync(`content/cards-${st}`) : []].map((f) => f.replace(".json", ""));
    const rows = JSON.parse(readFileSync(`public/data/${st}/water-systems.json`, "utf8")).rows as { violations_5y?: { contaminant: string }[]; older?: { open?: { contaminant: string }[]; past?: { contaminant: string }[] } }[];
    for (const c of new Set(rows.flatMap((r) => [...(r.violations_5y ?? []), ...(r.older?.open ?? []), ...(r.older?.past ?? [])].map((v) => v.contaminant)))) {
      if (NO_SUBSTANCE.test(c)) continue;
      for (const lang of ["en", "es"] as const) {
        const found = termOf(violationStart(c, lang, false), lang);
        assert.ok(found.length, `${st} ${lang}: nothing marks "${violationStart(c, lang, false)}"`);
        for (const x of found) {
          const card = x.card && cardIn(x.card, st);
          assert.ok((card && hasTermCard(card, own)) || (x.other && hasTermCard(x.other, own)), `${st} ${lang}: "${x.text}" has no card`);
          assert.ok(x.abbr || x.text.endsWith("(PCB)") || NO_SHORT.has(x.key), `${st} ${lang}: "${x.text}" has no short form`);
        }
      }
      n++;
    }
  }
  assert.ok(n > 50, `${n} names`);
}
console.log("ok every name in every state's violations has its card and its short form, in both languages");
