// Data contract between the pipeline (pipeline/ on the home server) and this site.
// Every data file has a top-level `meta` block saying where it came from and when.

export interface Meta {
  sources?: { name: string; url?: string; pulled?: string }[];
  built?: string;
  /** Older pipeline name for `built`. */
  date_built?: string;
  notes?: string;
  /** True only for the made-up sample files used while building the site. */
  sample?: boolean;
}

export interface Zcta {
  zcta: string;
  lat: number;
  lon: number;
  county_fips: string;
  county_name: string;
}

/** The level EPA's file has behind a violation of a measured limit, or why there is none (pipeline/levels.py). src/lib/levels.ts puts it in words. */
export interface Level {
  /** In the unit of content/violation-limits.json, or lu. Two numbers: the lowest and highest of several. */
  lv?: number | [number, number];
  /** Why there is none. n: no number. u: no unit. w: a unit that doesn't fit. h: too high to be right. l: not over the limit. c: California's nitrate before 2016. m: several reasons. */
  no?: "n" | "u" | "w" | "h" | "l" | "c" | "m";
  /** Of several violations, how many have no usable level. */
  miss?: number;
  lu?: string;
  /** A limit the state set itself. null: EPA's file doesn't give it. */
  lm?: number | null;
  /** From before today's federal limit took effect: all of it, or some. */
  era?: "old" | "mix";
  /** For a violation that isn't of a measured limit: which steps of the rule, by EPA's code. The words are st_* in i18n.ts. */
  s?: string[];
}

export interface Violation extends Level {
  contaminant: string;
  rule?: string;
  begin: string; // YYYY-MM-DD
  end: string | "open";
  /** False while EPA's status is Unaddressed or Addressed. True only means the record is closed, not that the water got better (see violations.ts). */
  returned_to_compliance: boolean;
  /** EPA's calculated return-to-compliance date. For a limit checked by quarter it's just the quarter's last day, so don't read it as fixed. */
  fixed?: string | null;
  /** EPA's status words: Resolved, Addressed, Unaddressed, Archived. */
  status?: string | null;
  /** One of EPA's two public files has it resolved and the other open, so the report shows it as open and says so (violations.ts, asOpen). */
  disputed?: true;
}

/** One violation in both of EPA's files. status: the same number, first day and last day, but another status. real: one file has it resolved and the other open.
 * says: the big download's word; letter: Envirofacts' code (K: known, its period has an end date; O: open, no end date). Both K and O mean not returned to compliance. */
export interface FilesDiffer { kind: "status" | "real"; contaminant: string; begin: string; end: string | null; says: string; letter: string; read: string; pulled: string }

/** One substance or rule, and every violation of it that began before the five years a report lists. */
export interface OlderViolation extends Level {
  contaminant: string;
  /** Over a measured limit, not a treatment or paperwork rule. */
  limit?: boolean;
  /** How many of EPA's violations it stands for. */
  n: number;
  /** YYYY-MM-DD. Null when EPA's file has no start date that can be right. */
  from: string | null;
  /** Open ones: the newest start. Past ones: the last day of the last one. */
  to: string | null;
  /** Past ones: how many separate stretches. */
  runs?: number;
}

export interface WaterSystem {
  pwsid: string;
  name: string;
  population: number;
  source: "ground" | "surface" | "purchased" | string;
  boundary_type?: "provided" | "modeled" | string;
  /** Counties the system serves, by name, when the records give them. */
  counties?: string[] | null;
  counties_served?: string[] | null;
  violations_5y: Violation[];
  /** Health violations that began before the five years above (pipeline/older.py). */
  older?: { open?: OlderViolation[]; past?: OlderViolation[] };
  /** Health violations that the state's own yearly reports list and EPA's file doesn't have (pipeline-vt/vt_state_reports.py, pipeline-ia/ia_state_reports.py). They are kept apart from EPA's,
   * so each one names its source. The reports don't say if one was fixed. through: the last day the newest report covers, only where EPA's file lacks the newer ones too.
   * other_kind: EPA's file has it, but as a missed test (pipeline-nv/nv_state_reports.py). notice: for each one the report says the state sent a notice of violation (Iowa). */
  state_reports?: { through?: string; other_kind?: true; notice?: true; reports: { year: number; url: string; dated?: string }[]; violations: ({ contaminant: string; begin: string; end: string | null } & Level)[] };
  /** How many of all of these come from EPA's Envirofacts database, because its main download leaves them out (pipeline/rule500.py). */
  envirofacts?: number;
  /** Violations that EPA's two public files say something different about (pipeline/rule500.py). The report states each one. */
  differs?: FilesDiffer[];
  lead_copper?: {
    lead_90th_ppb: number | null;
    copper_90th_mgl: number | null;
    /** The test period. EPA's file never gives the day of the tests. */
    period_start?: string | null;
    period_end: string | null;
    lead_above_action: boolean;
    copper_above_action: boolean;
    /** The period ended after EPA made its file, so more tests may still change the number. */
    open?: boolean;
    /** Far above the system's other results: the highest of those. */
    doubt?: number;
    /** A result on the other side of 15 ppb (pipeline/lead.py). */
    other?: { ppb: number; period_start: string | null; period_end: string | null; when: "before" | "unsure" | "same"; sent?: string; open?: boolean; doubt?: number };
    /** The newest isn't over 15, but the advice about lead stays because of `other`. */
    keep?: boolean;
  };
  /** Over a federal limit for one of these in EPA's newest records (pipeline/limits.py). */
  over?: OverLimit[];
  has_fluoride_issue?: boolean;
  has_arsenic_issue?: boolean;
  has_nitrate_issue?: boolean;
  /** The water system's own phone (organization only, never a person's name). */
  phone?: string | null;
  /** Record over time, from EPA ECHO. */
  history?: {
    /** Quarters with any violation in the last 12 quarters (3 years). */
    quarters_with_violations_3y?: number | null;
    /** EPA's "enforcement priority" (serious violator) flag. */
    serious_violator?: boolean;
    /** Formal enforcement actions (orders, penalties) in the last 5 years. */
    formal_actions_5y?: number | null;
  } | null;
  /** Only on a system from across a state line (neighbors.json): the state it is in. */
  state?: string;
}

export interface OverLimit {
  what: "nitrate" | "arsenic" | "uranium" | "radium" | "alpha";
  /** The highest number in EPA's file for those months: mg/L, ppb, ppb, pCi/L, pCi/L. */
  v?: number;
  begin: string;
  /** Null while EPA's file has it open. */
  end: string | null;
  /** Only in the quarter before the newest one, which can still be coming in: EPA's file has nothing newer on it. */
  late?: true;
}

/** A water system that told TCEQ it is limiting water use or had an outage. */
export interface WaterLimit {
  pwsid: string;
  /** TCEQ's stage or priority words, e.g. "Stage 2", "Outage", "<45-day supply". */
  stage?: string | null;
  priority?: string | null;
  /** When the system told TCEQ (YYYY-MM-DD). */
  reported: string;
}

/** PFAS ("forever chemicals") test results from EPA's UCMR 5, for systems that were tested. */
export interface PfasResult {
  pwsid: string;
  samples: number;
  /** Highest single results, in parts per trillion (ppt). Null when never found. */
  pfoa_max_ppt?: number | null;
  pfos_max_ppt?: number | null;
  /** Any of the 29 PFAS found at or above the reporting level. */
  any_found: boolean;
  last_sample?: string | null;
}

/** Flood insurance claims (FEMA NFIP, redacted) by ZIP code area. */
export interface FloodClaims {
  zcta: string;
  claims: number;
  first_year?: number | null;
  last_year?: number | null;
  /** Years with at least one claim. */
  years_with_claims?: number | null;
}

export interface ZctaWater {
  zcta: string;
  /** community: matched by the place or tribe it serves, not by a map of its pipes. zip_listed with places: tied there by hand (pipeline-us/by_hand.py). people: for a town's own system, the share of the ZIP area's people who live in the town.
   * inside: the share of the ZIP area's people who live inside the system's mapped area (2020 Census blocks). rank: the same, but a person inside more than one mapped area counts only for the smallest one; the list goes by it.
   * open: on the first system, where the records don't settle who serves the most homes. */
  systems: { pwsid: string; share?: number; match?: "overlap" | "zip_listed" | "community"; places?: string[]; places_es?: string[]; chapters?: string[]; people?: number; inside?: number; rank?: number; open?: boolean }[];
}

export interface WellStat {
  wells: number;
  samples: number;
  median: number | null;
  share_over: Record<string, number>; // yardstick label -> share 0..1
  newest_year: number | null;
}

export interface WellCell {
  id: string;
  lat: number;
  lon: number;
  aquifers: string[];
  arsenic?: WellStat;
  fluoride?: WellStat;
  nitrate?: WellStat;
  sulfate?: WellStat;
  /** By weight, ug/L. */
  uranium?: WellStat;
  /** USGS model: probability a private well here is above 10 ug/L arsenic. */
  arsenic_model_p?: number | null;
}

export interface TriFacility {
  id: string;
  name: string;
  lat: number;
  lon: number;
  city?: string;
  industry?: string;
  year: number;
  total_onsite_lbs: number;
  top_chemicals: { name: string; lbs: number; carcinogen?: boolean }[];
}

export interface Superfund {
  id: string;
  name: string;
  lat: number;
  lon: number;
  city?: string;
  url?: string;
}

export interface DataCenter {
  osm_id: string;
  name?: string;
  operator?: string;
  lat: number;
  lon: number;
}

/** An old uranium mine that produced ore, or a mill (New Mexico's list). */
export interface UraniumMine {
  id: string;
  name?: string | null;
  kind: "mine" | "mill";
  /** The nation whose land it is on, when the state's list says so. */
  land?: string | null;
  last_year?: number | null;
  lat: number;
  lon: number;
}

/** A wildfire of 300 acres or more since 2021 (New Mexico). rings: simplified outer outlines, [lon, lat]. */
export interface Fire {
  id: number;
  name: string;
  year: number;
  acres: number;
  rings: [number, number][][];
}

/** Tribal land in a ZIP area, by each nation's own name where we have it. */
export interface ZctaLands {
  zcta: string;
  lands: { name: string; share: number; kind?: LandKind }[];
}

/** What a Census outline of tribal land is. A statistical area is for counting people, not a reservation boundary. */
export type LandKind = "land" | "trust land" | "statistical area" | "native village area" | "home land";

/** `people`: the share of the ZIP code's people under each of FEMA's five ratings, from Very Low to Very High. Only there when some live
 * under a higher one than `rating`. */
export interface PartRating {
  rating: string;
  score: number | null;
  people?: number[];
}

export interface ZctaHazards {
  zcta: string;
  pm25?: { year: number; value: number }[];
  /** Days in the year estimated above 35 ug/m3 . */
  pm25_days_over_35?: { year: number; days: number }[];
  nri?: {
    heat_wave?: { rating: string; score: number | null };
    wildfire?: PartRating;
    hurricane?: { rating: string; score: number | null };
    riverine_flooding?: PartRating;
    coastal_flooding?: PartRating;
  };
  /** Fewer than 50 people: the ratings are those of most of the land. */
  nri_by_land?: boolean;
  housing?: {
    built_before_1950: number | null;
    built_before_1980: number | null;
    /** Housing units counted. Shares from very few homes are noise. */
    units?: number | null;
  } | null;
}

/** A published study that measured something at named places. Shown only near
 * the places it sampled, never as a score for a whole county or state. */
export interface Study {
  id: string;
  state: string;
  /** Who measured, e.g. "Johns Hopkins University". */
  who: string;
  /** Who that is, in a word or two. */
  who_kind: "university" | "state agency" | "federal agency" | "nonprofit" | "tribal nation" | "company" | "local government";
  /** Where samples were taken, with how far from each the study can speak for. */
  places: { name: string; lat: number; lon: number; radius_miles: number }[];
  /** ZIP codes a little farther away where it is also shown, with distance_note
   * saying how far from the measuring spot the town is. */
  also_zips?: string[];
  /** when: the dates measured, in plain words, e.g. "February 2023". */
  /** who: optional full "measured by" text in this language, with the kind
   * written after the right name. Use it when there is a partner, so the
   * kind label isn't stuck onto the partner's name. */
  en: { title: string; when: string; found: string; cant_tell: string; distance_note?: string; who?: string };
  es: { title: string; when: string; found: string; cant_tell: string; distance_note?: string; who?: string };
  url: string;
  checked: string;
}

/** The yearly A–F grade the Louisiana Department of Health gives each community water system. */
export interface WaterGrade {
  pwsid: string;
  year: number;
  grade: string;
  score?: number | null;
}

/** Wording one state has for itself, by the same names as the lines in i18n.ts. */
export type StateWords = { en: Record<string, string>; es: Record<string, string> };

/** Something the state's report should say in one section: in some counties or ZIP codes, or everywhere when neither is given. */
/** Things in well water that the report can tell a person to ask the lab for by name (ask_... in i18n.ts). */
export type WellAsk = "arsenic" | "uranium" | "fluoride";

export interface Words2 { en: string; es: string }

/** Fish nobody should eat, from one water. what: "any fish", "carp"; from: "the Beaver River", and in Spanish with its "de": "del río Beaver". zips: only there, where the note covers more. short: for a long list of kinds, what the line at the top says when it would run on. */
export interface FishNone { what: Words2; from: Words2; zips?: string[]; short?: Words2 }

/** The state's own list of fish advice. read: the day we read all of it for waters where nobody should eat a fish; without it, we haven't.
 * miles: its waters are matched by distance, not by the ZIP code areas they touch. */
export interface FishList { url: string; read?: string; miles?: number }

export interface StateNote {
  section: "water" | "well" | "nearby" | "home" | "safe" | "climate" | "air" | "moving" | "fish";
  /** County names, as in the data. */
  counties?: string[];
  /** Everywhere but these counties. */
  not_counties?: string[];
  zips?: string[];
  /** Water system numbers: the line stands inside the record of each of these, wherever it is listed, and nowhere else. */
  systems?: string[];
  /** Whom the line is for, as a heading over it: advice on what to drink. It stands above the list of water systems. */
  heading?: { en: string; es: string };
  /** The water systems a note with a heading names. Each is marked "Worth a closer look" wherever it's listed, and the note stands above any list that has one of them. */
  about?: string[];
  /** A note inside a system's record that says what to drink: that system is marked too, and the note comes first in its record. */
  /** A line on fish from a water here that some people (like children) are told to eat none of, though not everyone. The section's own line then says so, and doesn't start with "no match". */
  some_none?: true;
  advice?: true;
  /** A note inside a system's record that stands at the top of it, like a state test newer than the violations. It changes only where the note stands. */
  first?: true;
  /** A note inside a system's record that gives newer tests, by the state, whose average is under the limit: the box on limits leaves these out (limits.ts). */
  newer_under?: OverLimit["what"][];
  /** Where the advice comes from, to finish "The advice above comes from ...", where EPA's file has no violations. */
  basis?: { en: string; es: string };
  /** Do-not-eat fish advice in this note, for the short line at the top of the report (fish.ts). Never advice to eat less. as_of: the day we last saw it at the note's url. */
  /** as_of: the day we last saw the advice. Only a month, like "2003-07", when the advice itself is that old and nothing newer was found. */
  fish?: { as_of: string; none: FishNone[] };
  /** From the state next door, for one of its systems that reaches over the line: it shows only where that system is listed. */
  next_door?: string;
  en: string;
  es: string;
  /** A page to read more, with its own words when they help. */
  url?: string;
  link?: { en: string; es: string };
  /** Something to do about it, for the three things at the top of the report. A lower priority goes first (see actions.ts). */
  action?: { en: string; es: string; priority: number; /** Only where one of these water systems is listed. */ systems?: string[] };
}

/** What a state has of its own, from content/states/XX (made by scripts/states.mjs). */
/** How sure a data center's tie to Anthropic is. Only "confirmed" may be shown without the words "not confirmed". */
export type MakerKind = "confirmed" | "reported" | "guess" | "talks";
/** Who published a claim, when, and where to read it. */
export type MakerSource = { who: string; date: string; url: string; /** The page has no date of its own: this is the day we read it. */ read?: boolean };
/** A data center from content/anthropic-data-centers.json or content/data-centers.json that stands in the open part of reports near it. */
export interface NamedDataCenter {
  kind: MakerKind;
  status: "running" | "building" | "planned" | "paused" | "unknown";
  place: { en: string; es: string };
  by: { en: string; es: string };
  now: { en: string; es: string };
  sources: { who: { en: string; es: string }; date: string; url: string; read?: boolean }[];
  /** OpenStreetMap already shows a data center at that place. null: we can't tell if what it shows is this one. */
  mapped: boolean | null;
  /** Counties ("TX Navarro") and towns (state, name, and the town's middle) it's matched by. */
  near: { counties: string[]; towns: [string, string, number, number][] };
}

/** What a newer test looked for. lead: what 9 in 10 homes had or less. pfas6: the six PFAS a state adds together. */
export type TestedFor = "lead" | "uranium" | "radium" | "alpha" | "arsenic" | "nitrate" | "tthm" | "haa5" | "barium" | "lindane" | "pfas" | "pfas6" | "pfoa" | "pfos" | "pfhxs" | "pfna";
/** One result: a number (0 means none found) or a range, or words where a number would say too much. */
export interface NewerTest {
  what: TestedFor;
  /** A day, a month or a year, or the first and last of a stretch. */
  when: string | [string, string];
  v?: number | [number, number];
  en?: string;
  es?: string;
  /** An average: our own math (gt), the yearly one the source gives (year), or one the source gives without saying how (said). */
  avg?: "gt" | "year" | "said";
  /** How many tests the average is of. */
  n?: number;
  /** The average is of the last so many quarters with tests, through "when", or on the day we read the records (read). */
  q?: number;
  read?: true;
  /** The average runs through "when"; the source doesn't say from when. */
  through?: true;
  /** The source gives about this number. */
  about?: true;
  at?: Words2;
  more?: Words2;
}
export interface NewerTests {
  url: string;
  /** Where the numbers come from, when it isn't the state's own records. */
  by?: Words2;
  /** The state's own PFAS limits, in one sentence. */
  pfas_limit?: Words2;
  rows: NewerTest[];
}

export interface StateLocal {
  /** Data centers of other companies, close enough that some report in the state names them. */
  other_dc?: { checked: string; sites: NamedDataCenter[] };
  /** Data centers tied to Anthropic in this state, or close to its line, and the day we looked. */
  named_dc?: { checked: string; sites: NamedDataCenter[] };
  state: string;
  words: StateWords;
  /** boil, radon, pfas: the state's own pages. */
  links: Record<string, string>;
  notes: StateNote[];
  /** The state's own list of fish advice. */
  fish_list?: FishList;
  /** Said at the top of every report of a state whose violations EPA's file mostly lacks. */
  records_gap?: { asked: string; heading: { en: string; es: string }; en: string; es: string; links: { url: string; en: string; es: string }[] };
  /** Who to call about one water system, where EPA's file has no number for it. */
  contacts?: { system: string; call: { tel: string; en: string; es: string }[]; url: string; link: { en: string; es: string } }[];
  /** Test results in our own notes that are newer than EPA's file, by water system (content/states/XX/tests.json). */
  tests?: Record<string, NewerTests>;
  /** What a well test should also look for, by county, where the state's usual test leaves it out (act_well_also). */
  well_ask?: { counties: string[]; for: WellAsk[] }[];
  /** False where systems matched by town don't change the line above the list (Texas and Louisiana). */
  community_intro: boolean;
  /** How near a county's system must be to be listed for a place that no system is matched to, where the usual number of miles is too far. */
  county_miles?: number;
  /** Systems that serve one place only, like a base or a park's headquarters: never listed for another place in the county. */
  own_place_only?: string[];
  /** Files only some states have: fires, oilgas, oilgas_points, lands, land_shapes, grades, sites, facts, neighbors. */
  layers: string[];
  /** Science cards with this state's own steps. */
  cards: string[];
  /** Cards no fixed part of the report opens; each goes at the end of its category's section. */
  extra_cards: { id: string; category: ScienceCard["category"] }[];
  studies: Study[];
  /** Factories, cleanup sites and old uranium mines inside a ZIP code area but far from its middle, by their ids. */
  in_zip?: Record<string, string[]>;
  /** Sites on land that is in no ZIP code area, by each area that is near them. */
  near_zip?: Record<string, string[]>;
  /** ZIP codes with no area of their own, or with one far from their town (box.ts). to: the one area the town is in; zips: its areas, when there are a few. far: it has an area, but not where the town is, and the town has several: that area's report isn't opened. */
  box_zips?: Record<string, { town: string; to?: string; zips?: string[]; far?: boolean }>;
}

/** Places on a state's own map that aren't in any national list, like Oklahoma's mine waste piles (local-sites.json). */
export interface LocalSiteGroup {
  key: string;
  section: StateNote["section"];
  /** Listed when this close to the place. */
  miles: number;
  /** A science card that explains them. */
  card?: string;
  /** title can use {mi}; item can use {name}, {miles} and {fish}. title_zip is for a ZIP code, where the ones inside its area are listed too. */
  en: { title: string; title_zip?: string; item: string; note: string; source: string };
  es: { title: string; title_zip?: string; item: string; note: string; source: string };
  url?: string;
  /** The day the state's list was read, for a group whose places have fish nobody should eat (fish.ts). */
  fish_as_of?: string;
  /** r: how far the place reaches from its middle point, in miles. */
  /** zips: the ZIP code areas it reaches into. */
  sites: { name?: string | null; lat: number; lon: number; r?: number; zips?: string[]; /** Fish nobody should eat from it. */ fish?: Words2 }[];
}

/** part_one and part_many say which part of the ZIP code area the number is for. */
interface LocalFactWords { zero?: string; one: string; many: string; part_one?: string; part_many?: string; note?: string; source: string }

/** A number the state's own records give for each ZIP code area (local-facts.json). */
export interface LocalFact {
  key: string;
  section: StateNote["section"];
  /** Lines for no, one and more, with {n}. A ZIP code with no row says nothing. */
  en: LocalFactWords;
  es: LocalFactWords;
  url?: string;
  zips: Record<string, number>;
  /** ZIP codes whose number is only for a part of the area, like the part outside a county nobody has records for. */
  part?: string[];
}

export interface StateBundle {
  /** "TX", "LA" and so on. */
  state?: string;
  local?: StateLocal;
  sites?: LocalSiteGroup[];
  facts?: LocalFact[];
  /** Published studies that measured something in this state. */
  studies?: Study[];
  /** Louisiana Department of Health letter grades, by water system. */
  grades?: WaterGrade[];
  /** Only some states have these. Undefined where the state has no such file, so nothing says "none". */
  mines?: UraniumMine[];
  fires?: { fires: Fire[]; byZip: { zcta: string; fires: number[] }[] };
  oilGas?: { zcta: string; wells: number }[];
  /** Counties the state's well list leaves out, so nothing there reads as "no wells". */
  oilGasUnknown?: string[];
  /** ZIP code areas with land in such a county, whatever county they are named for: { "74003": "Osage" }. */
  oilGasPart?: Record<string, string>;
  lands?: ZctaLands[];
  /** Systems of a neighbor state that serve part of a ZIP code area here, and which ones each area has. */
  neighbors?: { water: WaterSystem[]; zctaWater: ZctaWater[] };
  zctas: Zcta[];
  water: WaterSystem[];
  zctaWater: ZctaWater[];
  wells: WellCell[];
  tri: TriFacility[];
  superfund: Superfund[];
  dataCenters: DataCenter[];
  hazards: ZctaHazards[];
  limits: WaterLimit[];
  pfas: PfasResult[];
  flood: FloodClaims[];
  meta: Record<string, Meta>;
  /** Layers that didn't load: "water", "wells", "facilities", "hazards", "limits", "pfas", "flood". */
  missing: string[];
  /** Set when any of it came from the copy saved on this device, with the day most of that copy's data was put together. */
  saved?: { built: string | null } | null;
  sample: boolean;
}

/* Science cards (written ahead of time, every claim sourced). */
export type Certainty = "strong" | "moderate" | "low" | "unknown" | "contested";

export interface ScienceCard {
  id: string;
  name: string;
  /** The state whose local steps the card gives, when it may not be the reader's. */
  local_for?: string;
  /** On the card's own page, before a state is picked: the states that have their own steps and phone numbers for it. */
  pick?: string[];
  category: "water" | "air" | "home" | "well" | "climate" | "industry";
  what_it_is: string;
  where_it_comes_from: string;
  health: { statement: string; certainty: Certainty; who_studied: string; sources: string[] }[];
  most_at_risk: string;
  limits: { label: string; value: string; unit: string; note?: string; source?: string }[];
  /** always: about danger right now, so it shows in every state, first. */
  what_you_can_do: { step: string; cost: string; source?: string; always?: boolean }[];
  who_to_call: { name: string; why: string; url?: string }[];
  honest_limits: string;
  /** Data center card only: the sites tied to Anthropic, whose AI writes the cards (content/anthropic-data-centers.json). */
  maker?: { state: string; checked: string; filing: string; sites: { kind: MakerKind; place: string; text: string; sources: MakerSource[] }[] };
  /** Data center card only: every other company's sites and plans we name in the state (content/data-centers.json). */
  sites?: { checked: string; sites: { kind: MakerKind; place: string; text: string; sources: MakerSource[] }[] };
  last_checked: string;
  reviewer_notes?: string;
}

/** A city, town or community from the Census Bureau's place list (its middle point). */
export interface Town {
  name: string;
  /** "city", "town", "village", "community" (Census CDP), "borough", "township" or "urban area". */
  kind: string;
  lat: number;
  lon: number;
}
