"use client";
// Find your place by county, then town or ZIP code, for people who don't know
// their ZIP or can't find their spot on a map with no roads. A tap on the map
// lands here too: it picks the county, and the person then picks a town or ZIP
// in it. The whole town list is downloaded once, so choosing tells no one which.
import type { FeatureCollection, Geometry } from "geojson";
import { forwardRef, useEffect, useMemo, useState } from "react";
import { loadCounties, loadTowns } from "@/lib/data";
import { featureContains } from "@/lib/inside";
import type { StateCode } from "@/lib/states";
import type { Town } from "@/lib/types";
import { useLang } from "./LangProvider";
import { useKept } from "./useKept";

type Counties = FeatureCollection<Geometry, { fips: string; name: string }>;
export type TownPick = Town & { county: string };

const select = "w-full min-h-14 rounded-xl border-2 border-stone-600 bg-white px-4 py-3 text-xl";

export const TownFinder = forwardRef<
  HTMLHeadingElement,
  {
    st: StateCode;
    /** The county chosen here or by a tap on the map. */
    county: string;
    onCounty: (county: string) => void;
    /** ZIP codes in a county. */
    zipsFor: (county: string) => string[];
    /** Set when the county came from a tap on the map. */
    tapped: boolean;
    /** Show this town on the map. */
    onFocus: (town: TownPick) => void;
    /** Show the report for the middle of this town. */
    onReport: (town: TownPick) => void;
    /** Show the report for this ZIP code. */
    onZip: (zip: string) => void;
    /** Show the report for the exact spot that was tapped. */
    onSpot: () => void;
    disabled?: boolean;
  }
>(function TownFinder({ st, county, onCounty, zipsFor, tapped, onFocus, onReport, onZip, onSpot, disabled }, headingRef) {
  const { t, lang } = useLang();
  const [counties, setCounties] = useState<Counties | null>(null);
  const [towns, setTowns] = useState<Town[]>([]);
  const [failed, setFailed] = useState(false);
  const [townKey, setTownKey] = useKept(`town-${st}`, "");
  const [zipPick, setZipPick] = useKept(`zip-${st}`, "");
  // A new county (picked here or on the map) clears the town and ZIP below it.
  const [lastCounty, setLastCounty] = useState(county);
  if (county !== lastCounty) {
    setLastCounty(county);
    setTownKey("");
    setZipPick("");
  }

  useEffect(() => {
    loadCounties(st)
      .then((c) => {
        setCounties(c);
        setFailed(false);
      })
      .catch(() => setFailed(true));
    // Without the town list, the ZIP codes still work.
    loadTowns(st)
      .then(setTowns)
      .catch(() => setTowns([]));
  }, [st]);

  // Which county each town's middle point sits in, worked out once on the phone.
  const byCounty = useMemo(() => {
    const m = new Map<string, TownPick[]>();
    if (!counties || !towns) return m;
    for (const tw of towns) {
      const f = counties.features.find((c) => featureContains(c, tw.lon, tw.lat));
      if (!f) continue;
      const name = f.properties.name;
      if (!m.has(name)) m.set(name, []);
      m.get(name)!.push({ ...tw, county: name });
    }
    const coll = new Intl.Collator(lang === "es" ? "es" : "en");
    for (const list of m.values()) list.sort((a, b) => coll.compare(a.name, b.name));
    return m;
  }, [counties, towns, lang]);

  const countyNames = useMemo(
    () => (counties ? counties.features.map((f) => f.properties.name).sort(new Intl.Collator(lang === "es" ? "es" : "en").compare) : []),
    [counties, lang],
  );

  if (failed || !counties) return null; // the ZIP box and map still work

  const list = county ? (byCounty.get(county) ?? []) : [];
  const zips = county ? zipsFor(county) : [];
  const countyLabel = county ? t("county", { county }) : "";
  const town = list.find((x) => `${x.name}|${x.lat}|${x.lon}` === townKey) ?? null;
  // Only the kinds that aren't plainly a city, town or village get a word after the name.
  const kind = (k: string) => (["community", "borough", "township", "urban area"].includes(k) ? t(`town_kind_${k.replace(/ /g, "_")}`) : "");

  return (
    <div id="gt-towns" className="scroll-mt-4 space-y-3 rounded-2xl border-2 border-stone-300 bg-white p-5">
      <h2 ref={headingRef} tabIndex={-1} className="text-xl font-bold">
        {tapped && county ? t("tap_title", { county: countyLabel }) : t("town_title")}
      </h2>
      <p className="text-lg text-stone-700">{tapped && county ? t("tap_intro", { county: countyLabel }) : t("town_intro")}</p>
      <div>
        <label htmlFor="gt-county" className="block text-lg font-semibold">
          {t("town_county")}
        </label>
        <select
          id="gt-county"
          className={select}
          value={county}
          onChange={(e) => onCounty(e.target.value)}
        >
          <option value="">{t("town_pick_county")}</option>
          {countyNames.map((c) => (
            <option key={c} value={c}>
              {t("county", { county: c })}
            </option>
          ))}
        </select>
      </div>
      {county && (
        <div>
          <label htmlFor="gt-town" className="block text-lg font-semibold">
            {t("town_town", { county: countyLabel })}
          </label>
          {list.length === 0 ? (
            <p className="text-lg">{t("town_none")}</p>
          ) : (
            <select
              id="gt-town"
              className={select}
              value={townKey}
              onChange={(e) => {
                setTownKey(e.target.value);
                const pick = list.find((x) => `${x.name}|${x.lat}|${x.lon}` === e.target.value);
                if (pick) onFocus(pick);
              }}
            >
              <option value="">{t(list.length === 1 ? "town_pick_town_1" : "town_pick_town", { n: list.length })}</option>
              {list.map((x) => (
                <option key={`${x.name}|${x.lat}|${x.lon}`} value={`${x.name}|${x.lat}|${x.lon}`}>
                  {x.name}
                  {kind(x.kind)}
                </option>
              ))}
            </select>
          )}
        </div>
      )}
      {town && (
        <div className="space-y-2">
          <p role="status" className="text-lg">
            {t("town_on_map", { town: town.name })}
          </p>
          <button
            type="button"
            disabled={disabled}
            onClick={() => onReport(town)}
            className="w-full min-h-14 rounded-xl bg-emerald-800 px-6 py-3 text-xl font-semibold text-white disabled:opacity-60"
          >
            {t("town_report", { town: town.name })}
          </button>
        </div>
      )}
      {county && zips.length > 0 && (
        <div className="space-y-2">
          <label htmlFor="gt-county-zip" className="block text-lg font-semibold">
            {t("town_zips", { county: countyLabel })}
          </label>
          <select id="gt-county-zip" className={select} value={zipPick} onChange={(e) => setZipPick(e.target.value)}>
            <option value="">{t(zips.length === 1 ? "town_pick_zip_1" : "town_pick_zip", { n: zips.length })}</option>
            {zips.map((z) => (
              <option key={z} value={z}>
                {z}
              </option>
            ))}
          </select>
          {zipPick && (
            <button
              type="button"
              disabled={disabled}
              onClick={() => onZip(zipPick)}
              className="w-full min-h-14 rounded-xl bg-emerald-800 px-6 py-3 text-xl font-semibold text-white disabled:opacity-60"
            >
              {t("town_zip_report", { zip: zipPick })}
            </button>
          )}
        </div>
      )}
      {tapped && county && (
        <div className="space-y-2 border-t-2 border-stone-200 pt-3">
          <p className="text-lg text-stone-700">{t("tap_spot_note")}</p>
          <button
            type="button"
            disabled={disabled}
            onClick={onSpot}
            className="w-full min-h-14 rounded-xl border-2 border-emerald-800 bg-white px-6 py-3 text-xl font-semibold text-emerald-900 disabled:opacity-60"
          >
            {t("tap_spot")}
          </button>
        </div>
      )}
    </div>
  );
});
