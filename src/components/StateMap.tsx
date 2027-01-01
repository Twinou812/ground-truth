"use client";
// A simple map of one state drawn on the phone from a small outline file. No map
// company is involved, so tapping the map tells no one where you looked.
// It also works from a keyboard: arrow keys move the map under a crosshair,
// + and − zoom, and Enter picks the spot under the crosshair.
import { geoConicConformal, geoContains, geoPath } from "d3-geo";
import type { FeatureCollection, Geometry } from "geojson";
import { useEffect, useMemo, useRef, useState } from "react";
import { loadCounties, loadTowns } from "@/lib/data";
import { stateInfo, type StateCode } from "@/lib/states";
import type { Town } from "@/lib/types";
import { useLang } from "./LangProvider";
import { useKept } from "./useKept";

const W = 600;
const H = 560;
const STEP = 40; // how far one arrow key press moves the map, in map units

type Counties = FeatureCollection<Geometry, { fips: string; name: string }>;

export function StateMap({
  st,
  pin,
  onPick,
  focus,
}: {
  st: StateCode;
  pin: { lat: number; lon: number } | null;
  onPick: (lat: number, lon: number) => void;
  /** A town to show: the map moves there and marks it. */
  focus?: { lat: number; lon: number; name: string } | null;
}) {
  const { t } = useLang();
  const [counties, setCounties] = useState<Counties | null>(null);
  const [view, setView] = useKept(`map-${st}`, { k: 1, x: 0, y: 0 });
  // A new state starts zoomed out.
  const [lastSt, setLastSt] = useState(st);
  if (st !== lastSt) {
    setLastSt(st);
    setView({ k: 1, x: 0, y: 0 });
  }
  const [keyboard, setKeyboard] = useState(false); // focused from the keyboard
  const [hover, setHover] = useState<string | null>(null); // county under the mouse
  const svgRef = useRef<SVGSVGElement>(null);
  const drag = useRef<{ x: number; y: number; vx: number; vy: number; moved: boolean } | null>(null);

  const [towns, setTowns] = useState<Town[]>([]);
  useEffect(() => {
    loadCounties(st).then(setCounties).catch(() => setCounties(null));
    loadTowns(st).then(setTowns).catch(() => setTowns([]));
  }, [st]);

  const projection = useMemo(() => {
    const p = geoConicConformal().parallels(stateInfo(st).parallels).rotate([stateInfo(st).rotate, 0]);
    // Fitted in the drawing's own plane, so Alaska's islands on the far side of the 180th meridian don't widen it.
    if (counties) p.fitExtent([[12, 12], [W - 12, H - 12]], counties);
    return p;
  }, [counties, st]);
  const path = useMemo(() => geoPath(projection), [projection]);
  // Work out each county's outline and label spot once, not on every drag.
  const shapes = useMemo(
    () =>
      counties?.features.map((f) => ({
        fips: f.properties.fips,
        name: f.properties.name,
        d: path(f) ?? "",
        c: path.centroid(f),
      })) ?? [],
    [counties, path],
  );

  const pinXY = pin ? projection([pin.lon, pin.lat]) : null;

  // Town names show once you're zoomed in far enough to tell them apart.
  const townXY = useMemo(
    () =>
      counties
        ? towns.map((tw) => ({ name: tw.name, xy: projection([tw.lon, tw.lat]) })).filter((x): x is { name: string; xy: [number, number] } => !!x.xy)
        : [],
    [towns, projection, counties],
  );
  const showTowns = view.k >= 8;
  const visibleTowns = showTowns
    ? townXY.filter(({ xy }) => {
        const sx = xy[0] * view.k + view.x;
        const sy = xy[1] * view.k + view.y;
        return sx > -20 && sx < W + 20 && sy > -20 && sy < H + 20;
      })
    : [];
  const focusXY = focus && counties ? projection([focus.lon, focus.lat]) : null;

  // Move to a town picked from the list (React's "adjust state when a prop changes" pattern).
  // Coming back to this page, the map is still where the person left it.
  const [seenFocus, setSeenFocus] = useState<typeof focus>(view.k > 1 ? focus : null);
  if (focus !== seenFocus && counties) {
    setSeenFocus(focus);
    const xy = focus ? projection([focus.lon, focus.lat]) : null;
    if (xy) {
      const k = 12;
      setView({ k, x: W / 2 - xy[0] * k, y: H / 2 - xy[1] * k });
    }
  }

  // The map spot under the middle of the box (where the keyboard crosshair is).
  const center = [(W / 2 - view.x) / view.k, (H / 2 - view.y) / view.k] as const;
  const centerCounty = useMemo(() => {
    if (!keyboard || !counties) return null;
    const ll = projection.invert?.([center[0], center[1]]);
    if (!ll) return null;
    return counties.features.find((f) => geoContains(f, ll))?.properties.name ?? null;
  }, [keyboard, counties, projection, center[0], center[1]]); // eslint-disable-line react-hooks/exhaustive-deps

  function toMap(clientX: number, clientY: number) {
    const svg = svgRef.current!;
    const r = svg.getBoundingClientRect();
    const sx = ((clientX - r.left) / r.width) * W;
    const sy = ((clientY - r.top) / r.height) * H;
    return [(sx - view.x) / view.k, (sy - view.y) / view.k] as const;
  }

  function zoom(factor: number) {
    setView((v) => {
      const k = Math.min(16, Math.max(1, v.k * factor));
      const cx = W / 2;
      const cy = H / 2;
      return { k, x: cx - ((cx - v.x) / v.k) * k, y: cy - ((cy - v.y) / v.k) * k };
    });
  }

  function pan(dx: number, dy: number) {
    setView((v) => {
      // Keep the crosshair over the map box.
      const cx = Math.min(W, Math.max(0, (W / 2 - v.x) / v.k + (dx * STEP) / v.k));
      const cy = Math.min(H, Math.max(0, (H / 2 - v.y) / v.k + (dy * STEP) / v.k));
      return { k: v.k, x: W / 2 - cx * v.k, y: H / 2 - cy * v.k };
    });
  }

  function pickAt(mx: number, my: number) {
    const ll = projection.invert?.([mx, my]);
    if (!ll) return;
    onPick(ll[1], ll[0]);
    if (view.k < 4) {
      // Zoom in around the pin so the next pick can be more precise.
      const k = 4;
      setView({ k, x: W / 2 - mx * k, y: H / 2 - my * k });
    }
  }

  function onKeyDown(e: React.KeyboardEvent) {
    const moves: Record<string, [number, number]> = {
      ArrowUp: [0, -1],
      ArrowDown: [0, 1],
      ArrowLeft: [-1, 0],
      ArrowRight: [1, 0],
    };
    if (moves[e.key]) {
      pan(...moves[e.key]);
    } else if (e.key === "+" || e.key === "=") {
      zoom(2);
    } else if (e.key === "-" || e.key === "_") {
      zoom(0.5);
    } else if (e.key === "Enter" || e.key === " ") {
      pickAt(center[0], center[1]);
    } else {
      return;
    }
    e.preventDefault();
    setKeyboard(true);
  }

  function onPointerDown(e: React.PointerEvent) {
    setKeyboard(false);
    drag.current = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, moved: false };
    (e.target as Element).setPointerCapture?.(e.pointerId);
  }
  function onPointerMove(e: React.PointerEvent) {
    const d = drag.current;
    if (!d) return;
    const r = svgRef.current!.getBoundingClientRect();
    const dx = ((e.clientX - d.x) / r.width) * W;
    const dy = ((e.clientY - d.y) / r.height) * H;
    if (Math.abs(dx) + Math.abs(dy) > 6) d.moved = true;
    if (d.moved && view.k > 1) setView((v) => ({ ...v, x: d.vx + dx, y: d.vy + dy }));
  }
  function onPointerUp(e: React.PointerEvent) {
    const d = drag.current;
    drag.current = null;
    if (!d || d.moved) return;
    const [mx, my] = toMap(e.clientX, e.clientY);
    pickAt(mx, my);
  }

  const place = centerCounty ? t("county", { county: centerCounty }) : t("map_outside");

  return (
    <div className="relative rounded-2xl border border-stone-300 bg-[var(--panel-2)] overflow-hidden">
      <p id="map-help" className="px-4 py-3 text-lg text-stone-800 bg-white">
        {t("drop_pin")}
        <span className={keyboard ? "block mt-1" : "sr-only"}> {t("map_keys")}</span>
      </p>
      <div className="relative">
        <svg
          ref={svgRef}
          viewBox={`0 0 ${W} ${H}`}
          className="block w-full h-auto touch-none select-none cursor-crosshair"
          role="application"
          aria-label={t("map_label")}
          aria-describedby="map-help"
          tabIndex={0}
          onKeyDown={onKeyDown}
          onFocus={(e) => {
            let fromKeys = false;
            try {
              fromKeys = e.currentTarget.matches(":focus-visible");
            } catch {}
            if (fromKeys) setKeyboard(true);
          }}
          onBlur={() => setKeyboard(false)}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
        >
          <g transform={`translate(${view.x},${view.y}) scale(${view.k})`}>
            {shapes.map((f) => (
              <path
                key={f.fips}
                d={f.d}
                style={{ fill: hover === f.name ? "var(--map-hover)" : "var(--map-land)", stroke: "var(--map-line)" }}
                strokeWidth={0.6}
                vectorEffect="non-scaling-stroke"
                onPointerEnter={(e) => e.pointerType === "mouse" && setHover(f.name)}
                onPointerLeave={() => setHover((h) => (h === f.name ? null : h))}
              />
            ))}
            {view.k >= 4 &&
              shapes.map((f) => {
                const c = f.c;
                return (
                  <text
                    key={`l${f.fips}`}
                    x={c[0]}
                    y={c[1]}
                    fontSize={12 / view.k}
                    textAnchor="middle"
                    style={{ fill: "var(--map-dot)" }}
                    pointerEvents="none"
                    aria-hidden="true"
                  >
                    {f.name}
                  </text>
                );
              })}
            {visibleTowns.map(({ name, xy }) => (
              <g key={`t${name}${xy[0]}`} transform={`translate(${xy[0]},${xy[1]}) scale(${1 / view.k})`} pointerEvents="none" aria-hidden="true">
                <circle r="3" style={{ fill: "var(--map-dot)" }} />
                <text x="6" y="4" fontSize="13" style={{ fill: "var(--map-text)", stroke: "var(--map-land)" }} strokeWidth="3" paintOrder="stroke">
                  {name}
                </text>
              </g>
            ))}
            {focusXY && (
              <g transform={`translate(${focusXY[0]},${focusXY[1]}) scale(${1 / view.k})`} pointerEvents="none" aria-hidden="true">
                <circle r="16" fill="none" style={{ stroke: "var(--pin-edge)" }} strokeWidth="6" />
                <circle r="16" fill="none" style={{ stroke: "var(--map-focus)" }} strokeWidth="3" />
              </g>
            )}
            {pinXY && (
              <g transform={`translate(${pinXY[0]},${pinXY[1]}) scale(${1 / view.k})`} pointerEvents="none">
                <path d="M0,0 C-7,-12 -11,-17 -11,-24 a11,11 0 1 1 22,0 c0,7 -4,12 -11,24z" style={{ fill: "var(--pin)", stroke: "var(--pin-edge)" }} strokeWidth="2" />
                <circle cx="0" cy="-24" r="4" style={{ fill: "var(--pin-edge)" }} />
              </g>
            )}
          </g>
          {keyboard && (
            <g pointerEvents="none" aria-hidden="true">
              <circle cx={W / 2} cy={H / 2} r="14" fill="none" style={{ stroke: "var(--pin-edge)" }} strokeWidth="6" />
              <circle cx={W / 2} cy={H / 2} r="14" fill="none" style={{ stroke: "var(--pin)" }} strokeWidth="3" />
              <path d={`M${W / 2 - 26},${H / 2}h18M${W / 2 + 8},${H / 2}h18M${W / 2},${H / 2 - 26}v18M${W / 2},${H / 2 + 8}v18`} style={{ stroke: "var(--pin)" }} strokeWidth="3" />
            </g>
          )}
        </svg>
        {/* The county under the mouse, so people can find their way without zooming in. */}
        {hover && !keyboard && (
          <p aria-hidden="true" className="pointer-events-none absolute left-3 top-3 rounded bg-white/95 px-3 py-1 text-lg font-semibold shadow">
            {t("county", { county: hover })}
          </p>
        )}
        <div className="absolute right-3 top-3 flex flex-col gap-2">
          <button
            type="button"
            onClick={() => zoom(2)}
            className="h-12 w-12 rounded-full border-2 border-stone-600 bg-white text-2xl font-bold shadow"
            aria-label={t("map_zoom_in")}
          >
            <span aria-hidden="true">+</span>
          </button>
          <button
            type="button"
            onClick={() => zoom(0.5)}
            className="h-12 w-12 rounded-full border-2 border-stone-600 bg-white text-2xl font-bold shadow"
            aria-label={t("map_zoom_out")}
          >
            <span aria-hidden="true">−</span>
          </button>
        </div>
      </div>
      {/* Tells keyboard and screen reader users which county is under the crosshair. */}
      <p aria-live="polite" className={keyboard ? "px-4 py-2 text-lg font-semibold bg-white" : "sr-only"}>
        {keyboard ? t("map_at", { place }) : ""}
      </p>
    </div>
  );
}
