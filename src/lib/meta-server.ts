import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import type { Meta } from "./types";

export type SourceLine = { name: string; url?: string; pulled?: string };

/** Reads where each Texas data file came from, at build time, so the About
 * page doesn't make phones download the whole state just to list sources. */
export function dataSources(state = "TX"): { sources: SourceLine[]; built: string | null; sample: boolean } {
  const dir = path.join(process.cwd(), "public", "data", state);
  const seen = new Map<string, SourceLine>();
  let built: string | null = null;
  let sample = false;
  if (!existsSync(dir)) return { sources: [], built, sample };
  for (const f of readdirSync(dir).filter((x) => /\.(geo)?json$/.test(x))) {
    try {
      const meta = (JSON.parse(readFileSync(path.join(dir, f), "utf8")) as { meta?: Meta & { date_built?: string } }).meta;
      if (!meta) continue;
      if (meta.sample) sample = true;
      const b = meta.built ?? meta.date_built ?? null;
      if (b && (!built || b > built)) built = b;
      // Older files name one source as text.
      const list = Array.isArray(meta.sources) ? meta.sources : typeof (meta as { source?: unknown }).source === "string" ? [{ name: (meta as { source: string }).source }] : [];
      for (const s of list) {
        if (s && typeof s.name === "string" && !seen.has(s.name)) {
          seen.set(s.name, {
            name: s.name,
            url: typeof s.url === "string" && /^https:\/\//i.test(s.url) ? s.url : undefined,
            pulled: typeof s.pulled === "string" ? s.pulled : undefined,
          });
        }
      }
    } catch {
      // A file that isn't plain JSON is skipped here; the release check catches it.
    }
  }
  return { sources: [...seen.values()].sort((a, b) => a.name.localeCompare(b.name)), built, sample };
}
