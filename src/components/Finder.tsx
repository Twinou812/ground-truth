"use client";
import Link from "next/link";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { OPENING } from "@/lib/opening";
import {
  loadAllCards,
  loadCounties,
  loadLandShapes,
  loadOilGasPoints,
  loadState,
  loadUsStates,
  loadWaterBoundaries,
  loadZctaShapes,
} from "@/lib/data";
import { typedZip } from "@/lib/box";
import { featureContains } from "@/lib/inside";
import { buildReport, countyAt, zipsInCounty, type Report } from "@/lib/lookup";
import { refreshSaved, savedStates } from "@/lib/saved";
import { forgetPicks, here, settle, toFirstPage, toReport, watchSteps, type Step } from "@/lib/steps";
import { ONE_STATE, STATES, stateForZip, stateFromFips, stateName, type StateCode } from "@/lib/states";
import type { StateBundle } from "@/lib/types";
import { joinList, stateList } from "@/lib/i18n";
import { useDocTitle, useLang } from "./LangProvider";
import { ReportView } from "./ReportView";
import { SavedStates, SaveHint } from "./SaveState";
import { StateMap } from "./StateMap";
import { TownFinder, type TownPick } from "./TownFinder";
import { useKept } from "./useKept";

/** Accepts "76537", "76537-1234", "76537 1234" or stray spaces, and returns the 5-digit ZIP. */
function cleanZip(text: string): string | null {
  const digits = text.replace(/\D/g, "");
  if (digits.length === 5 || digits.length === 9) return digits.slice(0, 5);
  return null;
}

type Busy = "data" | "location" | "report" | null;
/** A message, kept as a words key and state codes, so it follows a language switch. */
type Msg = { key: string; state?: StateCode; saved?: StateCode[]; fill?: Record<string, string>; zips?: string[] };

/** Why a state's data didn't come: no signal (then say what is saved here), or something else. */
async function whyNot(e: unknown, state: StateCode): Promise<Msg> {
  if (!(e instanceof TypeError)) return { key: "load_failed" };
  const saved = (await savedStates().catch(() => [])).map((s) => s.state).filter((s) => s !== state);
  return { key: "no_signal", state, saved };
}

export function Finder() {
  const { t, lang, st, setSt } = useLang();
  const [zip, setZip] = useKept("zip", "");
  const [townFocus, setTownFocus] = useKept<TownPick | null>("focus", null);
  // The county picked in the finder or by a tap on the map, and whether it came from a tap.
  const [county, setCounty] = useKept("county", "");
  const [tapped, setTapped] = useKept("tapped", false);
  const townHeading = useRef<HTMLHeadingElement>(null);
  const [pin, setPin] = useKept<{ lat: number; lon: number } | null>("pin", null);
  const [bundle, setBundle] = useState<StateBundle | null>(null);
  const [busy, setBusy] = useState<Busy>(st ? "data" : null);
  const [loadError, setLoadError] = useState<Msg | null>(null);
  // An error about what was typed (shown under the ZIP box) or about the map / location.
  const [zipError, setZipError] = useState<Msg | null>(null);
  const [placeError, setPlaceError] = useState<Msg | null>(null);
  // Each lookup gets a number; a slow one that finishes after a newer one is dropped.
  const seq = useRef(0);
  // The step to show: after Back or Forward, or on coming back here from another page. `top`: a new start, not a way back.
  const [step, setStep] = useState<{ to: Step; top?: boolean } | null>(() => {
    const to = here();
    return to && { to };
  });
  const [report, setReport] = useState<Report | null>(() => here()?.report ?? null);
  const zipRef = useRef<HTMLInputElement>(null);
  const startOver = useRef(false);

  useDocTitle(report ? "" : t("doc_title_home"));

  const say = (m: Msg) =>
    [
      t(m.key, { states: stateList(lang, STATES), ...m.fill, ...(m.state ? { state: stateName(m.state, lang), place: stateName(m.state, lang) } : {}) }),
      m.saved?.length ? t("no_signal_has", { states: joinList(lang, m.saved.map((s) => stateName(s, lang))) }) : "",
    ].join(" ");

  // Once a state is picked, all of its data is downloaded, so nothing about the
  // place a person looks up in it is ever sent to the server.
  const stNow = useRef(st);
  function fetchData(want: StateCode) {
    loadState(want)
      .then((b) => {
        if (want !== stNow.current) return; // the person switched states meanwhile
        setBundle(b);
        setBusy((x) => (x === "data" ? null : x));
        // Someone who saved this state gets the newest copy whenever they look at it with a signal.
        refreshSaved(want).catch(() => {});
      })
      .catch(async (e) => {
        const m = await whyNot(e, want);
        if (want !== stNow.current) return;
        setLoadError(m);
        setBusy((x) => (x === "data" ? null : x));
      });
  }
  // The list moves with the arrow keys on some computers, so wait a moment before downloading what it passes over.
  const [picked, setPicked] = useState<StateCode | null>(null);
  const pickTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  /** Show this state. A new one forgets the old one's data and choices, then the effect below loads it. `ready` is its data
   * when a lookup already has it, so an earlier "didn't load" doesn't stay on the page. */
  function show(state: StateCode, ready?: StateBundle) {
    // A ZIP code or a location looked up right after a pick on the list wins over that pick.
    if (pickTimer.current) clearTimeout(pickTimer.current);
    setPicked(null);
    if (state !== st) {
      forgetPicks(`town-${state}`, `zip-${state}`, `map-${state}`);
      setSt(state);
      setBundle(null);
      setBusy((x) => (x === "report" || x === "location" ? x : "data"));
      setCounty("");
      setTapped(false);
      setPin(null);
      setTownFocus(null);
      setPlaceError(null);
      setLoadError(null);
    }
    if (ready) {
      setBundle(ready);
      setLoadError(null);
    }
  }
  function pickSoon(state: StateCode) {
    setPicked(state);
    if (pickTimer.current) clearTimeout(pickTimer.current);
    pickTimer.current = setTimeout(() => show(state), 500);
  }
  function loadData() {
    if (!st) return;
    setLoadError(null);
    setBusy("data");
    fetchData(st);
  }
  useEffect(() => {
    stNow.current = st;
    if (st) fetchData(st);
  }, [st]);
  // Every science card in the reader's language is fetched up front, so which
  // cards a report opens says nothing to the server about the place.
  useEffect(() => {
    if (st) loadAllCards(lang, st).catch(() => {});
  }, [lang, st]);

  /** Each report is a step of its own, so Back leads from it to this page (src/lib/steps.ts). */
  function open(r: Report) {
    toReport(r);
    setStep(null);
    setReport(r);
  }
  function arrive(to: Step) {
    // A lookup still running must not open its report over what the person went back to.
    seq.current++;
    setBusy((b) => (b === "data" ? b : null));
    // The report's words and cards are its state's.
    if (to.report) show(to.report.state);
    setReport(to.report);
    setStep({ to, top: startOver.current && !to.report });
    startOver.current = false;
  }
  /** "Look up another place", and the site's name in the header. */
  function goHome() {
    startOver.current = true;
    if (toFirstPage()) return;
    startOver.current = false;
    window.scrollTo(0, 0);
  }
  const act = useRef({ arrive, goHome });
  useEffect(() => {
    act.current = { arrive, goHome };
  });
  // A layout effect, because leaving has to note what is open while it is still on the page.
  useLayoutEffect(() => {
    const at = here();
    const watch = watchSteps((s) => act.current.arrive(s), () => act.current.goHome());
    if (at?.report) act.current.arrive(at);
    const lookups = seq;
    return () => {
      watch.stop();
      lookups.current++;
    };
  }, []);
  // Back to the same spot, with the same cards open. After "Look up another place": the top, with the cursor in the ZIP box.
  useEffect(() => {
    if (!step) return;
    if (step.top) zipRef.current?.focus({ preventScroll: true });
    else if (!step.to.report) document.getElementById("main")?.focus({ preventScroll: true });
    return settle(step.to, step.top);
  }, [step]);

  /** The newest data for a state. When part of it didn't load last time this tries those parts again, so "look up the
   * place again" really does, and keeps what loaded if it fails again. */
  async function dataFor(state: StateCode): Promise<StateBundle> {
    try {
      return await loadState(state);
    } catch (e) {
      if (bundle && bundle.state === state) return bundle;
      throw e;
    }
  }

  async function showZip(e: React.FormEvent) {
    e.preventDefault();
    setZipError(null);
    setPlaceError(null);
    const z = cleanZip(zip);
    seq.current++;
    // A newer lookup replaces any map or location lookup still running.
    setBusy((b) => (b === "data" ? b : null));
    if (!z) {
      setZipError({ key: "zip_invalid" });
      zipRef.current?.focus();
      return;
    }
    // The ZIP says which state to show, whichever one is on the page now.
    const zSt = stateForZip(z) ?? st;
    if (!zSt || !STATES.includes(zSt)) {
      setZipError(zSt ? { key: "zip_not_covered", state: zSt } : { key: "zip_not_found" });
      zipRef.current?.focus();
      return;
    }
    await reportForZip(z, zSt, setZipError);
  }

  /** own: the ZIP code was picked from its county's list, so its own area is meant, wherever its post office boxes are. */
  async function reportForZip(z: string, state: StateCode, fail: (m: Msg) => void, own = false) {
    const mine = ++seq.current;
    setBusy("report");
    try {
      const b = await dataFor(state);
      if (mine !== seq.current) return;
      show(state, b);
      const hit = typedZip(b, z, own);
      if (!hit) fail({ key: "zip_no_area" });
      else if ("place" in hit) open(buildReport(b, hit.place));
      else fail({ key: `box_${hit.far ? "far_" : ""}${hit.zips.length ? "pick" : "none"}`, state, fill: { zip: z, town: hit.town }, zips: hit.zips });
    } catch (e) {
      const m = await whyNot(e, state);
      if (mine === seq.current) fail(m);
    } finally {
      if (mine === seq.current) setBusy(null);
    }
  }

  async function showPin(lat: number, lon: number, state: StateCode, mine = ++seq.current) {
    if (mine !== seq.current) return;
    setZipError(null);
    setPlaceError(null);
    setBusy("report");
    try {
      let b = await dataFor(state);
      const [counties, boundaries, zctaShapes, landShapes, oilGasPoints] = await Promise.all([
        loadCounties(state),
        loadWaterBoundaries(state),
        loadZctaShapes(state),
        loadLandShapes(b),
        loadOilGasPoints(b),
      ]);
      if (mine !== seq.current) return;
      show(state, b);
      setPin({ lat, lon });
      // An outline or a list of wells that didn't come is said to be missing, never read as "none here".
      const has = (layer: string) => !!b.local?.layers.includes(layer);
      const gone = [...(has("land_shapes") && !landShapes ? ["lands"] : []), ...(has("oilgas_points") && !oilGasPoints ? ["oilgas"] : [])];
      if (gone.length) b = { ...b, missing: [...new Set([...b.missing, ...gone])] };
      const countyName = countyAt(counties, lat, lon);
      if (!countyName) {
        setPlaceError({ key: "outside_state", state });
        return;
      }
      open(
        buildReport(
          b,
          { kind: "pin", lat, lon },
          { boundaries, countyName, zctaShapes, landShapes, oilGasPoints },
        ),
      );
    } catch (e) {
      const m = await whyNot(e, state);
      if (mine === seq.current) setPlaceError(m);
    } finally {
      if (mine === seq.current) setBusy(null);
    }
  }

  /** A tap on the map picks the county; the person then picks a town or ZIP in it. */
  async function mapPick(lat: number, lon: number) {
    if (!st) return;
    const mine = ++seq.current;
    setPin({ lat, lon });
    setZipError(null);
    setPlaceError(null);
    setBusy((b) => (b === "data" ? b : null));
    try {
      const name = countyAt(await loadCounties(st), lat, lon);
      if (!name) {
        setPlaceError({ key: "outside_state", state: st });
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
      showPin(lat, lon, st, mine);
    }
  }

  /** Where the phone is: first which state, worked out here from an outline of the whole country, then the report. */
  async function showHere(lat: number, lon: number, mine: number) {
    const all = await loadUsStates().catch(() => null);
    if (mine !== seq.current) return;
    const hit = all?.features.find((f) => featureContains(f, lon, lat));
    const state = hit ? stateFromFips(String(hit.id)) : null;
    if (state && !STATES.includes(state)) {
      setBusy(null);
      setPlaceError({ key: "not_covered", state });
      return;
    }
    const use = state ?? st;
    if (!use) {
      setBusy(null);
      setPlaceError({ key: all ? "spot_no_state" : "load_failed" });
      return;
    }
    await showPin(lat, lon, use, mine);
  }

  function findMe() {
    setZipError(null);
    setPlaceError(null);
    if (!("geolocation" in navigator)) {
      setPlaceError({ key: "location_denied" });
      return;
    }
    const mine = ++seq.current;
    setBusy("location");
    navigator.geolocation.getCurrentPosition(
      (p) => {
        if (mine === seq.current)
          showHere(p.coords.latitude, p.coords.longitude, mine);
      },
      () => {
        if (mine !== seq.current) return;
        setBusy(null);
        setPlaceError({ key: "location_denied" });
      },
      { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 },
    );
  }

  if (report)
    return (
      <ReportView
        report={report}
        onReset={goHome}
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
        <SaveHint />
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
              {say(loadError)}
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

      <SavedStates before />

      <form
        onSubmit={showZip}
        noValidate
        className="rounded-2xl border border-stone-300 bg-white p-5 space-y-3"
      >
        <label htmlFor="zip" className="block text-xl font-semibold">
          {t("zip_label")}
        </label>
        <p id="zip-hint" className="text-lg text-stone-700">
          {t("zip_hint", { states: stateList(lang, STATES) })}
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
              {say(zipError)}
            </p>
          )}
        </div>
        {!!zipError?.zips?.length && (
          <div id="gt-town-zips" role="group" aria-labelledby="zip-error" className="flex flex-wrap gap-3">
            {zipError.zips.map((z) => (
              <button
                key={z}
                type="button"
                disabled={busy === "report"}
                onClick={() => {
                  setZipError(null);
                  reportForZip(z, zipError.state!, setZipError);
                }}
                className="min-h-12 rounded-xl border-2 border-emerald-800 bg-white px-5 py-2 text-xl font-semibold text-emerald-900 disabled:opacity-60"
              >
                {z}
              </button>
            ))}
          </div>
        )}
      </form>

      {/* When the opening screen shows only once, a short line stays here for every visit after it. */}
      {OPENING === "first" && (
        <p id="gt-limits" className="text-lg text-stone-700">
          {t("front_limits_short")}{" "}
          <Link href="/about/#limits" className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4">
            {t("front_limits_link")}
          </Link>
        </p>
      )}

      <p className="text-center text-lg text-stone-700">{t("or")}</p>

      <div className="space-y-3">
        <button
          type="button"
          onClick={findMe}
          disabled={busy === "location" || busy === "report"}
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
              {say(placeError)}
            </p>
          )}
        </div>
        {!ONE_STATE && (
          <fieldset className="rounded-2xl border-2 border-stone-300 bg-white p-5">
            <legend className="px-1 text-xl font-bold">
              {t("state_label")}
            </legend>
            {STATES.length <= 5 ? (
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
                      onChange={() => show(code)}
                      className="h-6 w-6 accent-emerald-800"
                    />
                    {stateName(code, lang)}
                  </label>
                ))}
              </div>
            ) : (
              <select
                id="gt-state"
                aria-label={t("state_label")}
                value={picked ?? st ?? ""}
                onChange={(e) => e.target.value && pickSoon(e.target.value)}
                className="w-full min-h-14 rounded-xl border-2 border-stone-600 bg-white px-4 py-3 text-xl"
              >
                {!st && <option value="">{t("state_pick")}</option>}
                {[...STATES]
                  .map((code) => ({ code, name: stateName(code, lang) }))
                  .sort((a, b) => a.name.replace(/^(the|el|las) /, "").localeCompare(b.name.replace(/^(the|el|las) /, ""), lang))
                  .map(({ code, name }) => (
                    <option key={code} value={code}>
                      {name.charAt(0).toUpperCase() + name.slice(1)}
                    </option>
                  ))}
              </select>
            )}
            {!st && <p className="mt-3 text-lg text-stone-700">{t("state_first")}</p>}
          </fieldset>
        )}
        {st && (
          <>
            <TownFinder
              key={st}
              st={st}
              ref={townHeading}
              county={county}
              onCounty={(c) => {
                setCounty(c);
                setTapped(false);
              }}
              zipsFor={(c) => (bundle ? zipsInCounty(bundle, c) : [])}
              tapped={tapped}
              onZip={(z) => reportForZip(z, st, setPlaceError, true)}
              onSpot={() => pin && showPin(pin.lat, pin.lon, st)}
              onFocus={(tw) => {
                setTownFocus(tw);
                document
                  .getElementById("gt-map")
                  ?.scrollIntoView({ block: "nearest" });
              }}
              onReport={(tw) => showPin(tw.lat, tw.lon, st)}
              disabled={!bundle || busy !== null}
            />
            <div id="gt-map">
              <StateMap key={st} st={st} pin={pin} onPick={mapPick} focus={townFocus} />
            </div>
          </>
        )}
      </div>
      <SavedStates />
    </div>
  );
}
