// Is this page older than the site? A page that is open keeps the code and data it loaded, for days in a phone's tab, and
// looking up another place doesn't load them again. So it asks for version.json when a person comes back to it.

/** No more often than this, however often someone switches tabs. */
export const EVERY = 10 * 60 * 1000;

/** page: the version in the page. site: what version.json says now. tried: the version a person already reloaded for. When the
 * page is still the old one after that, the browser or the host holds on to it, and asking again wouldn't help. */
export function isOld(page: string | undefined, site: unknown, tried: string | null): site is string {
  const real = (v: unknown) => typeof v === "string" && /^gt-version-[0-9a-f]{12}$/.test(v);
  return real(page) && real(site) && page !== site && tried !== site;
}

/** Straight from the network: sw.js leaves addresses with ?v= alone. Null with no signal. */
export async function siteVersion(): Promise<string | null> {
  try {
    const r = await fetch("/version.json?v=now", { cache: "no-store" });
    const v = r.ok ? ((await r.json()) as { version?: unknown }).version : null;
    return typeof v === "string" ? v : null;
  } catch {
    return null;
  }
}
