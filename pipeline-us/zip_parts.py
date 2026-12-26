"""How many people each ZIP area has in each state, as the 2020 Census counted them. For zip_state.py.

usage: .venv/bin/python -I pipeline-us/zip_parts.py          (once)

The Census Bureau tabulates ZIP areas cut at the state line (summary level 870, or 871 in each state's own file). They stand in the geographic header of the
Demographic and Housing Characteristics File, a 2.1 GB zip for the country. Only the zip's list of contents and that one file in it are read, by asking
the server for those bytes. Nothing is guessed: each ZIP area's parts have to add up to the ZIP area's own count, or this stops.
Writes data/raw/US/_national/us_census_dhc/zcta-by-state-2020.csv: zcta, state (FIPS), people.
"""
import collections, csv, io, os, re, sys, time, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import requests
import fetch
from states import INFO

BASE = os.environ.get("GT_DHC") or "https://www2.census.gov/programs-surveys/decennial/2020/data/demographic-and-housing-characteristics-file/"
US = 331449281          # the 2020 Census count of the country: it shows which column holds the people
PAGE = "https://www.census.gov/data/tables/2023/dec/2020-census-dhc.html"


class Remote(io.RawIOBase):
    """A file on a web server, read piece by piece."""
    def __init__(self, url, block=4 << 20):
        self.url, self.at, self.block, self.got, self.have = url, 0, block, 0, (0, b"")
        self.s = requests.Session()
        self.s.headers["User-Agent"] = fetch.UA
        r = self.ask(0, 0)
        self.size = int(r.headers["Content-Range"].rsplit("/", 1)[1])

    def ask(self, a, b):
        for k in range(5):
            try:
                with self.s.get(self.url, headers={"Range": f"bytes={a}-{b}"}, timeout=(30, 300), stream=True) as r:
                    if r.status_code == 200:
                        sys.exit(f"zip_parts: the server sends only whole files, so nothing was read: {self.url}")
                    if r.status_code in (403, 404):
                        sys.exit(f"zip_parts: HTTP {r.status_code}: {self.url}")
                    r.raise_for_status()
                    r.content
                    return r
            except requests.RequestException as e:
                print(f"  trying again after: {type(e).__name__}", flush=True)
                time.sleep(5 * 2 ** k)
        sys.exit(f"zip_parts: the server didn't answer: {self.url}")

    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.at

    def seek(self, n, how=0):
        self.at = n + (0, self.at, self.size)[how]
        return self.at

    def read(self, n=-1):
        end = self.size if n is None or n < 0 else min(self.size, self.at + n)
        out = b""
        while self.at < end:
            a, b = self.have
            if not a <= self.at < a + len(b):
                self.have = a, b = self.at, self.ask(self.at, min(self.size, self.at + self.block) - 1).content
                self.got += len(b)
            piece = b[self.at - a:end - a]
            out += piece
            self.at += len(piece)
        return out


def header(url, levels):
    """The rows of these summary levels in the file's geographic header."""
    f = Remote(url)
    z = zipfile.ZipFile(f)
    names = [n for n in z.namelist() if re.search(r"geo[^/]*$", n, re.I)]
    if len(names) != 1:
        sys.exit(f"zip_parts: no single geographic header in {url}: {z.namelist()[:60]}")
    out, seen = collections.defaultdict(list), collections.Counter()
    with z.open(names[0]) as g:
        for line in io.TextIOWrapper(g, encoding="utf-8", errors="replace", newline=""):
            c = line.rstrip("\r\n").split("|")
            seen[c[2]] += 1
            if c[2] in levels and c[4] == "00":
                out[c[2]].append(c)
    print(f"  {names[0]}: {sum(seen.values()):,} rows, {f.got / 1e6:,.0f} MB read of {f.size / 1e6:,.0f}", flush=True)
    return out, seen


def code(c, n):
    m = re.search(r"US(\d+)$", next(x for x in c[5:12] if re.search(r"US\d*$", x)))
    if not m or len(m[1]) != n:
        sys.exit(f"zip_parts: summary level {c[2]} has a number we can't read: {c[8]}")
    return m[1]


def main():
    out = fetch.outdir("us_census_dhc") / "zcta-by-state-2020.csv"
    if out.exists():
        print(f"already here: {out}")
        return
    rows, seen = header(BASE + "National/us2020.dhc.zip", {"010", "860", "870"})
    col = [k for k, v in enumerate(rows["010"][0]) if v == str(US)]
    if len(rows["010"]) != 1 or len(col) != 1:
        sys.exit(f"zip_parts: can't tell which column holds the people: {rows['010'][:2]}")
    col = col[0]
    whole = {code(c, 5): int(c[col]) for c in rows["860"]}
    parts, how = [(code(c, 7), int(c[col])) for c in rows["870"]], "870"
    if not parts:                           # then each state's own file has them
        how = "871"
        print("  the country's file has no summary level 870; it has:", dict(sorted(seen.items())))
        for st, v in INFO.items():
            if v["fips"] not in ("60", "66", "69", "78", "72", "02", "15"):
                got, _ = header(f"{BASE}{v['name'].replace(' ', '_')}/{st.lower()}2020.dhc.zip", {"871"})
                parts += [(code(c, 7), int(c[col])) for c in got["871"]]
                time.sleep(float(os.environ.get("GT_WAIT", 1)))
    # the number is the ZIP area and the state, or the other way round: only one way adds up
    ways = [[(q[:5], q[5:], n) for q, n in parts], [(q[2:], q[:2], n) for q, n in parts]]
    parts = min(ways, key=lambda w: len({q for q, *_ in w} - whole.keys()))
    fips = {v["fips"] for v in INFO.values()}
    bad = sorted({s for _, s, _ in parts} - fips)
    tot = collections.Counter()
    for q, s, n in parts:
        tot[q] += n
    off = [(q, n, whole.get(q)) for q, n in tot.items() if whole.get(q) != n]
    if not parts or bad or off or not whole:
        sys.exit(f"zip_parts: {len(parts)} parts, states we don't know {bad[:5]}, {len(off)} ZIP areas whose parts don't add up: {off[:5]}. Nothing was written.")
    lack = whole.keys() - tot.keys()
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["zcta", "state", "people"])
        w.writerows(sorted(parts))
    fetch.record_file("us_census_dhc", PAGE, BASE + "National/us2020.dhc.zip", out, "public domain (U.S. Census Bureau)", f"summary level {how}, from the geographic header only")
    print(f"zip_parts: {len(tot):,} ZIP areas ({len(lack)} without parts), {sum(len(v) > 1 for v in parts_by(parts).values()):,} of them in two states or more, {sum(tot.values()):,} people. Every ZIP area's parts add up to its count.")


def parts_by(parts):
    d = collections.defaultdict(set)
    for q, s, _ in parts:
        d[q].add(s)
    return d


if __name__ == "__main__":
    main()
