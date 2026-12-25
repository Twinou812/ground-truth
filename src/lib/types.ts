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

export interface Violation {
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
  lead_copper?: {
    lead_90th_ppb: number | null;
    copper_90th_mgl: number | null;
    period_end: string | null;
    lead_above_action: boolean;
    copper_above_action: boolean;
  };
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
  /** community: matched by the place or tribe it serves, not by a map of its pipes. */
  systems: { pwsid: string; share?: number; match?: "overlap" | "zip_listed" | "community"; places?: string[]; places_es?: string[]; chapters?: string[] }[];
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
  /** By weight, ug/L. New Mexico only. */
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

/** Tribal land in a ZIP area, by the names the New Mexico Indian Affairs Department uses. */
export interface ZctaLands {
  zcta: string;
  lands: { name: string; share: number }[];
}

export interface ZctaHazards {
  zcta: string;
  pm25?: { year: number; value: number }[];
  /** Days in the year estimated above 35 ug/m3 (New Mexico only). */
  pm25_days_over_35?: { year: number; days: number }[];
  nri?: {
    heat_wave?: { rating: string; score: number | null };
    wildfire?: { rating: string; score: number | null };
    hurricane?: { rating: string; score: number | null };
    riverine_flooding?: { rating: string; score: number | null };
    coastal_flooding?: { rating: string; score: number | null };
  };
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
  /** university, state agency, federal agency or nonprofit. */
  who_kind: "university" | "state agency" | "federal agency" | "nonprofit";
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

export interface StateBundle {
  /** "TX", "LA" or "NM". */
  state?: string;
  /** Published studies that measured something in this state. */
  studies?: Study[];
  /** Louisiana Department of Health letter grades, by water system. */
  grades?: WaterGrade[];
  /** New Mexico's own layers. Empty for other states. */
  mines?: UraniumMine[];
  fires?: { fires: Fire[]; byZip: { zcta: string; fires: number[] }[] };
  oilGas?: { zcta: string; wells: number }[];
  lands?: ZctaLands[];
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
  sample: boolean;
}

/* Science cards (written ahead of time, every claim sourced). */
export type Certainty = "strong" | "moderate" | "low" | "unknown" | "contested";

export interface ScienceCard {
  id: string;
  name: string;
  /** The state whose local steps the card gives, when it may not be the reader's. */
  local_for?: string;
  category: "water" | "air" | "home" | "well" | "climate" | "industry";
  what_it_is: string;
  where_it_comes_from: string;
  health: { statement: string; certainty: Certainty; who_studied: string; sources: string[] }[];
  most_at_risk: string;
  limits: { label: string; value: string; unit: string; note?: string; source?: string }[];
  what_you_can_do: { step: string; cost: string; source?: string }[];
  who_to_call: { name: string; why: string; url?: string }[];
  honest_limits: string;
  last_checked: string;
  reviewer_notes?: string;
}

/** A city, town or community from the Census Bureau's place list (its middle point). */
export interface Town {
  name: string;
  /** "city", "town", "village" or "community" (Census CDP). */
  kind: string;
  lat: number;
  lon: number;
}
