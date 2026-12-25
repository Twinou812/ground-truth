"use client";
import { useEffect, useRef, useState } from "react";
import {
  loadAllCards,
  loadCounties,
  loadLandShapes,
  loadOilGasPoints,
  loadState,
  loadWaterBoundaries,
  loadZctaShapes,
} from "@/lib/data";
import { buildReport, countyAt, zipsInCounty, type Report } from "@/lib/lookup";
import { ONE_STATE, STATES, stateForZip, type StateCode } from "@/lib/states";
import type { StateBundle } from "@/lib/types";
import { stateList } from "@/lib/i18n";
import { useDocTitle, useLang } from "./LangProvider";
import { ReportView } from "./ReportView";
import { TexasMap } from "./TexasMap";
import { TownFinder, type TownPick } from "./TownFinder";

/** Accepts "76537", "76537-1234", "76537 1234" or stray spaces, and returns the 5-digit ZIP. */
function cleanZip(text: string): string | null {
  const digits = text.replace(/\D/g, "");
  if (digits.length === 5 || digits.length === 9) return digits.slice(0, 5);
  return null;
}

type Busy = "data" | "location" | "report" | null;

export function Finder() {
  const { t, lang, st, setSt } = useLang();
  const [zip, setZip] = useState("");
  const [townFocus, setTownFocus] = useState<TownPick | null>(null);
  // The county picked in the finder or by a tap on the map, and whether it came from a tap.
  const [county, setCounty] = useState("");
  const [tapped, setTapped] = useState(false);
  const townHeading = useRef<HTMLHeadingElement>(null);
  const [pin, setPin] = useState<{ lat: number; lon: number } | null>(null);
  const [bundle, setBundle] = useState<StateBundle | null>(null);
  const [busy, setBusy] = useState<Busy>("data");
  const [loadError, setLoadError] = useState(false);
  // An error about what was typed (shown under the ZIP box) or about the map / location.
  // Kept as words keys, so the message follows a language switch.
  const [zipError, setZipError] = useState<string | null>(null);
  const [placeError, setPlaceError] = useState<string | null>(null);
  // Each lookup gets a number; a slow one that finishes after a newer one is dropped.
  const seq = useRef(0);
  const [report, setReport] = useState<Report | null>(null);
  const zipRef = useRef<HTMLInputElement>(null);
  const cameBack = useRef(false);

  useDocTitle(report ? "" : t("doc_title_home"));

  // Download the whole state's data up front, so nothing about the place a
  // person looks up is ever sent to the server.
  function fetchData() {
    const want = st;
    loadState(want)
      .then((b) => {
        if (want !== stNow.current) return; // the person switched states meanwhile
        setBundle(b);
        setBusy(null);
      })
      .catch(() => {
        if (want !== stNow.current) return;
        setLoadError(true);
        setBusy(null);
      });
  }
  const stNow = useRef(st);
  // A new state: forget the old state's data and choices, and load the new one.
  const [lastSt, setLastSt] = useState(st);
  if (st !== lastSt) {
    setLastSt(st);
    setBundle(null);
    setBusy("data");
    setLoadError(false);
    setCounty("");
    setTapped(false);
    setPin(null);
    setTownFocus(null);
    setPlaceError(null);
  }
  function loadData() {
    setLoadError(false);
    setBusy("data");
    fetchData();
  }
  useEffect(() => {
    stNow.current = st;
    fetchData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [st]);
  // Every science card in the reader's language is fetched up front, so which
  // cards a report opens says nothing to the server about the place.
  useEffect(() => {
    loadAllCards(lang, st).catch(() => {});
  }, [lang, st]);

  // After "Look up another place", go back to the top and put the cursor in the ZIP box.
  useEffect(() => {
    if (!report && cameBack.current) {
      cameBack.current = false;
      window.scrollTo(0, 0);
      zipRef.current?.focus();
    }
  }, [report]);

  /** When part of the data didn't load last time, try those parts again, so
   * "look up the place again" really does. Keeps what loaded if it fails again. */
  async function freshBundle(b: StateBundle) {
    if (!b.missing.length) return b;
    try {
      const again = await loadState(b.state ?? st);
      setBundle(again);
      return again;
    } catch {
      return b;
    }
  }

  async function showZip(e: React.FormEvent) {
    e.preventDefault();
    setZipError(null);
    setPlaceError(null);
    const z = cleanZip(zip);
    const mine = ++seq.current;
    // A newer lookup replaces any map or location lookup still running.
    setBusy((b) => (b === "data" ? b : null));
    if (!z) {
      setZipError("zip_invalid");
      zipRef.current?.focus();
      return;
    }
    // A Louisiana ZIP shows Louisiana, a Texas ZIP shows Texas, and so on.
    const zSt = stateForZip(z);
    if (zSt && zSt !== st && STATES.includes(zSt)) {
      setBusy("report");
      try {
        const other = await loadState(zSt);
        if (mine !== seq.current) return;
        setSt(zSt);
        if (!other.zctas.some((x) => x.zcta === z)) {
          setZipError(ONE_STATE ? "zip_not_found_tx" : "zip_not_found");
          return;
        }
        const zc = other.zctas.find((x) => x.zcta === z)!;
        setReport(
          buildReport(other, { kind: "zip", zip: z, lat: zc.lat, lon: zc.lon }),
        );
      } catch {
        if (mine === seq.current) setZipError("load_failed");
      } finally {
        if (mine === seq.current) setBusy(null);
      }
      return;
    }
    if (!bundle) {
      setZipError(loadError ? "load_failed" : "loading");
      return;
    }
    const zc = bundle.zctas.find((x) => x.zcta === z);
    if (!zc) {
      setZipError(ONE_STATE ? "zip_not_found_tx" : "zip_not_found");
      zipRef.current?.focus();
      return;
    }
    await reportForZip(z, mine);
  }

  async function reportForZip(z: string, mine = ++seq.current) {
    if (!bundle) return;
    const zc = bundle.zctas.find((x) => x.zcta === z);
    if (!zc) {
      setPlaceError(ONE_STATE ? "zip_not_found_tx" : "zip_not_found");
      return;
    }
    if (bundle.missing.length) setBusy("report");
    const b = await freshBundle(bundle);
    if (mine !== seq.current) return;
    setBusy(null);
    setReport(
      buildReport(b, { kind: "zip", zip: z, lat: zc.lat, lon: zc.lon }),
    );
  }

  async function showPin(lat: number, lon: number, mine = ++seq.current) {
    if (mine !== seq.current) return;
    setPin({ lat, lon });
    setZipError(null);
    setPlaceError(null);
    if (!bundle) {
      setBusy((b) => (b === "data" ? b : null));
      setPlaceError(loadError ? "load_failed" : "loading");
      return;
    }
    setBusy("report");
    try {
      const [counties, boundaries, zctaShapes, landShapes, oilGasPoints, b] = await Promise.all([
        loadCounties(st),
        loadWaterBoundaries(st),
        loadZctaShapes(st),
        loadLandShapes(st),
        loadOilGasPoints(st),
        freshBundle(bundle),
      ]);
      if (mine !== seq.current) return;
      const countyName = countyAt(counties, lat, lon);
      if (!countyName) {
        setPlaceError(ONE_STATE ? "outside_texas_tx" : "outside_texas");
        return;
      }
      setReport(
        buildReport(
          b,
          { kind: "pin", lat, lon },
          { boundaries, countyName, zctaShapes, landShapes, oilGasPoints },
        ),
      );
    } catch {
      if (mine === seq.current) setPlaceError("load_failed");
    } finally {
      if (mine === seq.current) setBusy(null);
    }
  }

  /** A tap on the map picks the county; the person then picks a town or ZIP in it. */
  async function mapPick(lat: number, lon: number) {
    seq.current++;
    setPin({ lat, lon });
    setZipError(null);
    setPlaceError(null);
    setBusy((b) => (b === "data" ? b : null));
    try {
      const name = countyAt(await loadCounties(st), lat, lon);
      if (!name) {
        setPlaceError(ONE_STATE ? "outside_texas_tx" : "outside_texas");
        return;
      }
      setCounty(name);
      setTapped(true);
      setTownFocus(null);
      requestAnimationFrame(() => {
        document.getElementById("gt-towns")?.scrollIntoView({ block: "start" });
        townHeading.current?.focus({ preventScroll: true });
      });
    } catch {
      // Without the county outlines, show the report for the spot as before.
      showPin(lat, lon);
    }
  }

  function findMe() {
    setZipError(null);
    setPlaceError(null);
    if (!("geolocation" in navigator)) {
      setPlaceError("location_denied");
      return;
    }
    const mine = ++seq.current;
    setBusy("location");
    navigator.geolocation.getCurrentPosition(
      (p) => {
        if (mine === seq.current)
          showPin(p.coords.latitude, p.coords.longitude, mine);
      },
      () => {
        if (mine !== seq.current) return;
        setBusy(null);
        setPlaceError("location_denied");
      },
      { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 },
    );
  }

  if (report)
    return (
      <ReportView
        report={report}
        onReset={() => {
          seq.current++;
          setBusy((b) => (b === "data" ? b : null));
          cameBack.current = true;
          setReport(null);
        }}
      />
    );

  const placeBusy =
    busy === "location"
      ? t("location_finding")
      : busy === "report"
        ? t("making_report")
        : "";

  return (
    <div className="space-y-6">
      <div className="space-y-3">
        <h1 className="text-3xl sm:text-5xl font-bold leading-tight">
          {t("tagline")}
        </h1>
        <p className="text-xl text-stone-700">{t("privacy_line")}</p>
      </div>

      {bundle?.sample && (
        <p className="rounded-xl border-2 border-red-700 bg-red-50 px-4 py-3 text-lg font-semibold text-red-900">
          {t("sample_banner")}
        </p>
      )}

      {/* Spoken by screen readers when it changes. */}
      <p
        role="status"
        className={busy === "data" ? "text-lg font-semibold" : "sr-only"}
      >
        {busy === "data" ? t("loading") : ""}
      </p>
      <div role="alert">
        {loadError && (
          <div className="space-y-2">
            <p className="text-lg font-semibold text-red-800">
              {t("load_failed")}
            </p>
            <button
              type="button"
              onClick={loadData}
              className="min-h-12 rounded-xl border-2 border-stone-600 bg-white px-5 py-2 text-lg font-semibold"
            >
              {t("try_again")}
            </button>
          </div>
        )}
      </div>

      <form
        onSubmit={showZip}
        noValidate
        className="rounded-2xl border border-stone-300 bg-white p-5 space-y-3"
      >
        <label htmlFor="zip" className="block text-xl font-semibold">
          {t("zip_label")}
        </label>
        <p id="zip-hint" className="text-lg text-stone-700">
          {t(ONE_STATE ? "zip_hint_tx" : "zip_hint", { states: stateList(lang, STATES) })}
        </p>
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            ref={zipRef}
            id="zip"
            type="text"
            inputMode="numeric"
            autoComplete="postal-code"
            maxLength={10}
            value={zip}
            onChange={(e) => {
              setZip(e.target.value.replace(/[^\d\s-]/g, ""));
              if (zipError) setZipError(null);
            }}
            aria-invalid={zipError ? true : undefined}
            aria-describedby={zipError ? "zip-hint zip-error" : "zip-hint"}
            className="w-full sm:w-52 min-h-14 rounded-xl border-2 border-stone-600 bg-white px-4 py-3 text-2xl tracking-widest"
          />
          <button
            type="submit"
            className="min-h-14 rounded-xl bg-emerald-800 px-6 py-3 text-xl font-semibold text-white"
          >
            {t("go")}
          </button>
        </div>
        <div role="alert">
          {zipError && (
            <p id="zip-error" className="text-lg font-semibold text-red-800">
              {t(zipError, { states: stateList(lang, STATES) })}
            </p>
          )}
        </div>
      </form>

      <p className="text-center text-lg text-stone-700">{t("or")}</p>

      <div className="space-y-3">
        <button
          type="button"
          onClick={findMe}
          disabled={!bundle || busy !== null}
          className="w-full min-h-14 rounded-xl border-2 border-emerald-800 bg-white px-6 py-3 text-xl font-semibold text-emerald-900 disabled:opacity-60"
        >
          {t("use_location")}
        </button>
        <p className="text-lg text-stone-700">{t("location_note")}</p>
        <p
          role="status"
          className={placeBusy ? "text-lg font-semibold" : "sr-only"}
        >
          {placeBusy}
        </p>
        <div role="alert">
          {placeError && (
            <p className="text-lg font-semibold text-red-800">
              {t(placeError, { states: stateList(lang, STATES) })}
            </p>
          )}
        </div>
        {!ONE_STATE && (
          <fieldset className="rounded-2xl border-2 border-stone-300 bg-white p-5">
            <legend className="px-1 text-xl font-bold">
              {t("state_label")}
            </legend>
            <div className="flex flex-wrap gap-3">
              {STATES.map((code: StateCode) => (
                <label
                  key={code}
                  className={`flex min-h-14 flex-1 cursor-pointer items-center justify-center gap-3 rounded-xl border-2 px-5 py-3 text-xl font-semibold ${
                    st === code
                      ? "border-emerald-800 bg-emerald-50 text-emerald-900"
                      : "border-stone-500"
                  }`}
                >
                  <input
                    type="radio"
                    name="gt-state"
                    value={code}
                    checked={st === code}
                    onChange={() => setSt(code)}
                    className="h-6 w-6 accent-emerald-800"
                  />
                  {t(`state_${code}`)}
                </label>
              ))}
            </div>
          </fieldset>
        )}
        <TownFinder
          key={st}
          ref={townHeading}
          county={county}
          onCounty={(c) => {
            setCounty(c);
            setTapped(false);
          }}
          zipsFor={(c) => (bundle ? zipsInCounty(bundle, c) : [])}
          tapped={tapped}
          onZip={(z) => reportForZip(z)}
          onSpot={() => pin && showPin(pin.lat, pin.lon)}
          onFocus={(tw) => {
            setTownFocus(tw);
            document
              .getElementById("gt-map")
              ?.scrollIntoView({ block: "nearest" });
          }}
          onReport={(tw) => showPin(tw.lat, tw.lon)}
          disabled={!bundle || busy !== null}
        />
        <div id="gt-map">
          <TexasMap pin={pin} onPick={mapPick} focus={townFocus} />
        </div>
      </div>
    </div>
  );
}
