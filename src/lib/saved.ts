// Saving a state to use with no signal. It happens only when a person asks: looking a state up never keeps its data.
//
// Each saved state is its own browser cache, "gt-state-XX-<version>", with every file that state's reports need and a list
// of them stored last, so a half-finished save never counts. public/sw.js answers from it when there is no signal, and
// scripts/stamp-sw.mjs makes the list (data/local/XX.files.json) with each file's size and fingerprint.

/** f: address, h: fingerprint, b: size once saved. */
type FileRow = { f: string; h: string; b: number };
export type SavedList = {
  state: string;
  version: string;
  /** Bytes kept on the device, and about how many are downloaded (files travel compressed). */
  bytes: number;
  sent: number;
  files: FileRow[];
  /** "before": this copy was kept by an older version of the site, which saved every state by itself. The page says so once. */
  from?: "before";
};
/** One saved state, for the page. */
export type Saved = Pick<SavedList, "state" | "version" | "bytes" | "from">;

const PREFIX = "gt-state-";
/** Where a saved copy keeps its own list. No such page exists on the site. */
export const listKey = (state: string) => `/saved/${state}.json`;
const listFile = (state: string) => `/data/local/${state}.files.json`;

/** False in a browser that can't keep files, or on a page that isn't https (a test copy). */
export const canSave = () => typeof window !== "undefined" && "caches" in window && "serviceWorker" in navigator;

const cachesOf = async (state: string) => (await caches.keys()).filter((k) => k.startsWith(`${PREFIX}${state}-`));

const asJson = (body: BodyInit) => new Response(body, { headers: { "Content-Type": "application/json" } });
/** The same fingerprint stamp-sw.mjs makes. */
async function print(body: ArrayBuffer) {
  const h = new Uint8Array(await crypto.subtle.digest("SHA-256", body));
  return [...h].map((x) => x.toString(16).padStart(2, "0")).join("").slice(0, 12);
}

async function readList(cache: string, state: string): Promise<SavedList | null> {
  const r = await (await caches.open(cache)).match(listKey(state));
  return r ? ((await r.json()) as SavedList) : null;
}

const STARTED = "/saved/started";
/** Takes away what a save left when its page was closed. A save that began in the last hour may still be running in another
 * tab, and sw.js finishes moving a "before" copy itself. */
async function dropUnfinished(name: string) {
  if (name.endsWith("-before")) return;
  const r = await (await caches.open(name)).match(STARTED);
  if (!r || Date.now() - Number(await r.text()) > 36e5) await caches.delete(name);
}

/** The whole copies on this device. */
export async function savedStates(): Promise<Saved[]> {
  if (!canSave()) return [];
  const out = new Map<string, Saved>();
  for (const k of await caches.keys()) {
    const state = new RegExp(`^${PREFIX}([A-Z]{2})-`).exec(k)?.[1];
    const l = state ? await readList(k, state).catch(() => null) : null;
    if (state && !l) await dropUnfinished(k).catch(() => {});
    if (l) out.set(l.state, { state: l.state, version: l.version, bytes: l.bytes, from: l.from });
  }
  return [...out.values()].sort((a, b) => a.state.localeCompare(b.state));
}

/** What saving this state would take. Null when the list can't be had, so nothing is offered. */
export async function saveSize(state: string): Promise<SavedList | null> {
  try {
    const r = await fetch(listFile(state), { cache: "no-cache" });
    return r.ok ? ((await r.json()) as SavedList) : null;
  } catch {
    return null;
  }
}

const running = new Map<string, Promise<void>>();
// How far each save is, 0 to 1. Kept here, so a report opened while its state is being saved shows it too.
const shares = new Map<string, number>();
const watchers = new Set<() => void>();
export const watchSaving = (f: () => void) => {
  watchers.add(f);
  return () => void watchers.delete(f);
};
export const savingShare = (state: string) => shares.get(state) ?? null;
function setShare(state: string, share: number | null) {
  if (share === null) shares.delete(state);
  else shares.set(state, share);
  watchers.forEach((f) => f());
}

/** Save a state, or bring a saved one up to date: files that haven't changed are copied over, not downloaded again.
 * Throws when it can't finish, and then the copy that was there before is still there. */
export function saveState(state: string, onProgress?: (share: number) => void): Promise<void> {
  const now = running.get(state);
  if (now) return now;
  const p = save(state, (x) => (setShare(state, x), onProgress?.(x))).finally(() => (running.delete(state), setShare(state, null)));
  running.set(state, p);
  setShare(state, 0);
  return p;
}

async function save(state: string, onProgress?: (share: number) => void) {
  const list = await saveSize(state);
  if (!list) throw new Error(`no list of files for ${state}`);
  const name = `${PREFIX}${state}-${list.version}`;
  const before = (await cachesOf(state)).filter((k) => k !== name);
  if (await readList(name, state).catch(() => null)) {
    for (const k of before) await caches.delete(k);
    return;
  }
  const have = new Map<string, { cache: Cache; h: string }>();
  let from: SavedList["from"];
  for (const k of before) {
    const l = await readList(k, state).catch(() => null);
    from ??= l?.from;
    for (const f of l?.files ?? []) if (f.h) have.set(f.f, { cache: await caches.open(k), h: f.h });
  }
  await caches.delete(name); // what an unfinished save left
  const cache = await caches.open(name);
  await cache.put(STARTED, new Response(String(Date.now())));
  let done = 0;
  try {
    const todo = list.files.slice();
    const worker = async () => {
      for (let x = todo.shift(); x; x = todo.shift()) {
        const old = have.get(x.f);
        const kept = old?.h === x.h ? await old.cache.match(x.f) : undefined;
        const res = kept ?? (await fetch(before.length ? `${x.f}?v=${x.h}` : x.f, { cache: "no-cache" }));
        if (!res.ok) throw new Error(`${x.f} (${res.status})`);
        const body = await res.arrayBuffer();
        // The site can change while we save, and with a weak signal sw.js may hand back the older saved file. Either would
        // leave a copy that is half one version, half another.
        if ((await print(body)) !== x.h) throw new Error(`${x.f} isn't the one on the list`);
        await cache.put(x.f, asJson(body));
        done += x.b;
        onProgress?.(list.bytes ? done / list.bytes : 1);
      }
    };
    await Promise.all([worker(), worker(), worker()]);
    await cache.put(listKey(state), asJson(JSON.stringify({ ...list, from })));
  } catch (e) {
    await caches.delete(name);
    throw e;
  }
  for (const k of before) await caches.delete(k);
}

/** After a saved state was looked up with a signal: fetch only what changed. Quiet, because the old copy still works. */
export async function refreshSaved(state: string) {
  if (!canSave() || !(await cachesOf(state)).length) return;
  if (!(await savedStates()).some((s) => s.state === state)) return;
  await saveState(state).catch(() => {});
}

export async function removeState(state: string) {
  for (const k of await cachesOf(state)) await caches.delete(k);
}

/** The person has seen the note about states an older version saved, and keeps them. */
export async function keepFromBefore() {
  for (const k of await caches.keys()) {
    const state = new RegExp(`^${PREFIX}([A-Z]{2})-`).exec(k)?.[1];
    const l = state ? await readList(k, state).catch(() => null) : null;
    if (state && l?.from) await (await caches.open(k)).put(listKey(state), asJson(JSON.stringify({ ...l, from: undefined })));
  }
}
