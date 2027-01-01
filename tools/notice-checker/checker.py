#!/usr/bin/env python3
"""Checks the official pages behind the live app's water notices and fish lists, and writes a report. Plain rules, no AI.

  python3 -I tools/notice-checker/checker.py FOLDER [--site https://...]      # FOLDER is outside the repo: every run is kept there

It only reads and reports. It never changes the app, and it can't: it has no path to the app's files. What the app says is read from the live site.
- A page that can't be reached, or that we can't read for certain, is reported as that. It never counts as "no notice".
- A page that turns the script away is written in FOLDER/refused.json and isn't asked again, until a person takes it out.
- Every run has its own folder: the pages as they came, what was read from them, and the report. To undo a run, delete its folder. The next run then compares with the one before.
Exit code: 0 nothing to look at, 1 something to look at, 2 the checker itself failed.
"""
import argparse, datetime as dt, difflib, hashlib, html, json, re, sys, time, traceback, urllib.error, urllib.parse, urllib.request, urllib.robotparser
from pathlib import Path

HERE = Path(__file__).resolve().parent
UA = "notice-checker/1.0 (reads a few public notice pages)"
SITE = "https://ground-truth.onthehousesoftware.com"
CHALLENGE = re.compile(r"captcha|_Incapsula_|enable JS and disable any ad blocker|Just a moment\.\.\.|Access Denied|Request Rejected|unusual traffic", re.I)
NOTICE = re.compile(r"boil(?:ing)?[ -](?:water )?(?:order|notice|advis|alert)|(?:do[- ]not|not to)[- ](?:drink|use)|asked people to boil|boil it hard|over the legal limit for E\. coli|rules on germs", re.I)
NUMBER = {w: i for i, w in enumerate("no one two three four five six seven eight nine ten eleven twelve".split())}
LOOK, DOUBT, UNREACHED = "look", "doubt", "unreached"


class Refused(Exception): pass          # the site said no: never asked again by itself
class Unreached(Exception): pass        # no answer, or an error of theirs
class Unreadable(Exception): pass       # an answer we can't be sure we understand


# ---------- fetching
class Web:
    def __init__(self, never, refused):
        self.never, self.refused, self.robots, self.last = never, refused, {}, {}

    def barred(self, url):
        p = urllib.parse.urlsplit(url)
        for rule, why in self.never.items():
            host, _, path = rule.partition("/")
            if (p.hostname == host or (p.hostname or "").endswith("." + host)) and p.path.startswith("/" + path):
                return why
        return None

    def ask(self, url, tries=2):
        for i in range(tries):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40) as r:
                    return r.read(60_000_000), r.headers, r.geturl()
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 406, 429, 451):
                    raise Refused(f"the site answered {e.code}")
                if e.code < 500 or i + 1 == tries:
                    raise Unreached(f"the site answered {e.code}")
            except (OSError, ValueError, urllib.error.URLError) as e:
                if i + 1 == tries:
                    raise Unreached(f"no answer ({type(e).__name__}: {str(e)[:80]})")
            time.sleep(5)

    def rules(self, url):
        p = urllib.parse.urlsplit(url)
        root = f"{p.scheme}://{p.netloc}"
        if root not in self.robots:
            r = urllib.robotparser.RobotFileParser()
            try:
                r.parse(self.ask(root + "/robots.txt")[0].decode("utf-8", "replace").splitlines())
            except Unreached as e:
                if "answered 404" not in str(e) and "answered 410" not in str(e):
                    raise Unreached(f"its rules for robots didn't open: {e}")
                r.parse([])
            self.robots[root] = r
        return self.robots[root]

    def get(self, url):
        if why := self.barred(url):
            raise Refused(why)
        if why := self.refused.get(url):
            raise Refused(f"{why['why']} on {why['day']}, and it wasn't asked again")
        rules = self.rules(url)
        if not rules.can_fetch(UA, url):
            raise Refused("its rules for robots bar this page")
        host = urllib.parse.urlsplit(url).netloc
        wait = max(2, int(rules.crawl_delay(UA) or 0)) - (time.time() - self.last.get(host, 0))
        time.sleep(max(0, min(wait, 30)))
        body, headers, final = self.ask(url)
        self.last[host] = time.time()
        if why := self.barred(final):
            raise Refused(f"it sends the reader to a site where {why}")
        if len(body) < 60_000 and CHALLENGE.search(body[:60_000].decode("utf-8", "replace")):
            raise Refused("it answered with a check for robots")
        return body, headers


# ---------- reading the lists. Each reader gives rows {id, name, kind, date, part, place}, open ones only, or raises Unreadable
def words(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def lines(text):
    """A page as plain lines, without its scripts."""
    text = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>|<!--.*?-->", " ", text)
    return [x for x in (words(y) for y in re.split(r"(?i)<(?:br|/p|/li|/h\d|/div|/tr|/td|/th|/a)\b[^>]*>", text)) if x]


def table(text):
    return [[words(c) for c in re.findall(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?is)<tr\b[^>]*>(.*?)</tr>", text)]


def date(s, *shapes):
    for f in shapes:
        try:
            return dt.datetime.strptime(s, f).date().isoformat()
        except ValueError:
            pass
    raise Unreadable(f"a date we can't read: {s!r}")


KINDS = [(r"do not use|no contact", "do not use"), (r"do not (drink|consume)", "do not drink"), (r"boil", "boil")]


def kind(s):
    for w, k in KINDS:
        if re.search(w, s, re.I):
            return k
    raise Unreadable(f"a kind of notice nobody has read the meaning of: {s!r}")


def row(name, k, day, id=None, part="", place=""):
    if not name:
        raise Unreadable("a row with no name")
    return {"id": id, "name": name, "kind": k, "date": day, "part": part, "place": place}


def need(text, *marks):
    for m in marks:
        if m not in text:
            raise Unreadable(f"the page doesn't say {m!r} any more, so it may have changed its shape")


def wa(t):
    need(t, "Action Recommended", "Date Issued")
    out = []
    for c in table(t):
        if len(c) == 7 and c[0] != "County":
            out.append(row(c[1], kind(c[3]), date(c[2], "%m/%d/%Y"), place=c[0]))
        elif len(c) not in (0, 1, 7):
            raise Unreadable(f"a row with {len(c)} columns: {c[:3]}")
    return out


def oregon(t):
    need(t, "Advisories currently in effect only")
    out = []
    for c in table(t):
        if len(c) == 13 and re.fullmatch(r"\d{5}", c[2]):
            if c[10] != "Open":
                raise Unreadable(f"a row that isn't open: {c[3]}")
            out.append(row(c[3], kind(c[7]), date(c[9], "%b %d, %Y"), "OR41" + c[2], "part" if c[11] == "Partial" else "", c[1]))
    if len({r["id"] for r in out}) != len(set(re.findall(r"inventory\.php\?pwsno=(\d+)", t))):
        raise Unreadable("the page has systems in it that weren't read")
    return out


def missouri(t):
    return [row(x["system_name"], "boil", x["issue_date"][:10], x["pws_id"], place=x.get("county", "")) for x in json.loads(t)]


def massachusetts(t):
    need(t, "Record Last Update Date", "Date Order Issued")
    out = []
    for c in table(t):
        if len(c) == 10 and c[7] != "Status":
            if c[7] not in ("ACTIVE", "TERMINATED"):
                raise Unreadable(f"a status nobody has read the meaning of: {c[7]!r}")
            if c[7] == "ACTIVE":
                out.append(row(c[1], kind(c[2]), date(c[5], "%m/%d/%Y"), place=c[0]))
    return out


def rhode_island(t):
    m = re.search(r"setResponse\((.*)\);?\s*$", t, re.S)
    j = json.loads(m[1]) if m else {}
    if j.get("status") != "ok" or [c["label"] for c in j["table"]["cols"]] != ["Water System ID", "Water System Name", "Water System Address", "Town", "Type of Notice", "Date Issued", "Date Lifted"]:
        raise Unreadable("the table's columns changed")
    out = []
    for r in j["table"]["rows"]:
        v = [(c or {}).get("v") for c in r["c"]] + [None] * 7
        if v[1] and v[6] is None:
            y, mo, d = map(int, re.match(r"Date\((\d+),(\d+),(\d+)", v[5]).groups())
            out.append(row(v[1].strip(), kind(v[4]), dt.date(y, mo + 1, d).isoformat(), v[0], place=v[3] or ""))
    return out


def mississippi(t):
    need(t, "Active Notices", "Released Notices")
    x = lines(t)
    a, b = x.index("Active Notices"), x.index("Released Notices")
    said = int(next(y for y in x[a + 1:b] if y.isdigit()))
    got = re.findall(r"(.+?) View notice details Issued ?: (\w+ \d+, \d{4}) County ?: (.+?)\n", "".join(y + (" " if not re.search(r"County ?:", y) else "\n") for y in x[a + 2:b]))
    if len(got) != said:
        raise Unreadable(f"the page says {said} active notices and {len(got)} were read")
    return [row(n, "other" if re.search("lead", n, re.I) else "boil", date(d, "%B %d, %Y"), place=c) for n, d, c in got]


def arkansas(t):
    need(t, "Date Issued", "Date Lifted", "Area Impacted")
    return [row(c[2], "boil", date(c[0].split(" ")[0], "%m/%d/%Y"), part=c[3], place=c[5]) for c in table(t) if len(c) == 6 and c[0] != "Date Issued" and not c[1]]


def new_mexico(t):
    need(t, "Advisory Issue Date")
    return [row(c[0], "boil", date(c[2], "%m/%d/%Y", "%m/%d/%y"), part=c[3] or "no status given", place=c[1]) for c in table(t) if len(c) == 4 and c[0] != "Water System" and not re.match("lifted", c[3], re.I)]


def west_virginia(t):
    return [row(x["systemName"], "boil", x["dateIssued"][:10], x["pwsid"], (x["details"] or "").strip(), x["county"] or "") for x in json.loads(t) if not x["dateLifted"]]


READERS = {f.__name__: f for f in (wa, oregon, missouri, massachusetts, rhode_island, mississippi, arkansas, new_mexico, west_virginia)}


# ---------- what the live app says
def app_items(state, local, facts, listed):
    """Every line in the live app that says a water notice is open, or may be: {key, ids, url, text}. A line that links one of the lists always counts."""
    out = []
    for i, n in enumerate(local.get("notes", [])):
        act = n.get("action") or {}
        text = " ".join([(n.get("heading") or {}).get("en", ""), act.get("en", ""), n.get("en", "")]).strip()
        if n.get("section") == "water" and (n.get("url") in listed or NOTICE.search(text)) and not re.search(r"in the box above", text):
            out.append({"key": f"{state} note {i}", "ids": act.get("systems") or [], "url": n.get("url") or "", "text": text, "short": (n.get("heading") or {}).get("en") or text[:110]})
    for f in facts.get("facts", []):
        if re.match(r"(boil|over)_", f["key"]) and NOTICE.search(f["en"]["one"] + f["en"].get("note", "")):
            out.append({"key": f["key"], "ids": [f["key"].split("_", 1)[1]], "url": f["url"], "text": f["en"]["one"], "short": f["en"]["one"]})
    return out


def long_day(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d:%B} {d.day}, {d.year}"


def days_in(text, before):
    return {dt.datetime.strptime(x, "%B %d, %Y").date().isoformat() for x in re.findall(before + r" ([A-Z][a-z]+ \d{1,2}, \d{4})", text)}


def bare(s):
    return " " + " ".join(re.sub(r"[^a-z0-9]+", " ", s.lower().replace("&", " and ").replace("'", "").replace("’", "")).split()) + " "


def compare(src, rows, items, names, settled):
    """Every row against every line of the app, and back. Gives (findings, same, unnamed)."""
    found, same, unnamed, used = [], 0, [], {}
    for r in rows:
        if why := settled.get(f"{r['name']}|{r['date']}"):
            same += 1
            continue
        called = names.get(r["name"], r["name"])
        hits = [i for i in items if (r["id"] and r["id"] in i["ids"])] or [i for i in items if bare(called) in bare(i["text"])]
        what = f"{r['name']} ({', '.join(x for x in (r['place'].title(), r['kind'], 'since ' + long_day(r['date']), 'part of the system' if r['part'] == 'part' else '') if x)})"
        if not hits:
            unnamed.append((r, what))
            continue
        for i in hits:
            used.setdefault(i["key"], set()).add(r["date"])
        if not any(long_day(r["date"]) in i["text"] for i in hits):
            found.append((LOOK, f"**Different date.** The state's list has {what}. The app's line has another date, so this may be a new notice."))
        elif r["kind"] != "other" and not any(re.search({"boil": r"\bboil", "do not drink": r"not (to )?drink|n't drink", "do not use": r"not (to )?use"}[r["kind"]], i["text"], re.I) for i in hits):
            found.append((LOOK, f"**Different kind.** The state's list has {what}. The app's line doesn't say that."))
        else:
            same += 1
    for i in items:
        if i["key"] not in used:
            found.append((LOOK, f"**In the app, not on the state's list.** {i['short']} The list doesn't show it now. That alone doesn't prove that it ended."))
        elif lost := days_in(i["text"], "since") - used[i["key"]]:
            found.append((LOOK, f"**Part of a line is out of date.** {i['short']} No open row has the date {', '.join(long_day(x) for x in sorted(lost))}."))
    return found, same, unnamed


# ---------- one run
def previous(folder, now):
    runs = sorted(p for p in folder.glob("run-*") if (p / "read.json").exists() and p.name < now)
    return (json.loads((runs[-1] / "read.json").read_text()), runs[-1].name) if runs else ({}, None)


def key(r):
    return "|".join(str(r[k]) for k in ("id", "name", "kind", "date", "part"))


def check_list(src, web, run, before, items, names):
    body, _ = web.get(src.get("fetch", src["page"]))
    (run / "pages" / f"{src['state']}-list").write_bytes(body)
    try:
        rows = READERS[src["reader"]](body.decode("utf-8", "replace"))
    except Unreadable:
        raise
    except Exception as e:
        raise Unreadable(f"{type(e).__name__}: {str(e)[:120]}")
    if not rows:
        raise Unreadable("no open notice was found on it. That can be true, but a page that broke looks the same. Look by hand")
    was = before.get("lists", {}).get(src["state"])
    if was and len(rows) < len(was) / 2:
        raise Unreadable(f"only {len(rows)} open notices, and there were {len(was)} last time. Look by hand")
    found, note = [], ""
    mine = [i for i in items if i["url"] == src["page"]]
    said = None
    if src["app_names"] == "count":
        for i in mine:
            if m := re.search(r"it showed (\w+) open", i["text"]):
                said = NUMBER.get(m[1])
                if said != len(rows):
                    found.append((LOOK, f"**Different count.** The app says {m[1]} were open. The state's list has {len(rows)} now."))
        if said is None:
            found.append((DOUBT, "The app's line with the number of open notices wasn't found."))
        same, unnamed = 0, [(r, f"{r['name']} ({r['place'].title()}, {r['kind']}, since {long_day(r['date'])})") for r in rows]
    else:
        general = [i for i in mine if not i["ids"] and not re.search(r"since|from [A-Z][a-z]+ \d", i["text"])]
        f, same, unnamed = compare(src, rows, [i for i in mine if i not in general], names.get(src["state"], {}), names.get("settled", {}).get(src["state"], {}))
        found += f
    if src["app_names"] in ("all", "homes") and not mine:
        found.append((DOUBT, "No line of the app was found for this list, and there should be some. The app's links may have changed."))
    if src["app_names"] == "all":
        found += [(LOOK, f"**Open on the state's list, not in the app.** {w}") for _, w in unnamed]
    elif was is not None:
        old = {key(r) for r in was}
        new = [w for r, w in unnamed if key(r) not in old]
        gone = [r for r in was if key(r) not in {key(x) for x in rows}]
        if new or gone:
            note = f"Since the last run: {len(new)} new" + (": " + "; ".join(new[:12]) + (f"; and {len(new) - 12} more" if len(new) > 12 else "") if new else "") + f". {len(gone)} no longer listed."
    return rows, found, same, unnamed, note


def fingerprint(body, headers):
    pdf = body[:5] == b"%PDF-"
    text = [] if pdf else [x for x in lines(body.decode("utf-8", "replace")) if not re.fullmatch(r"[\d:/ ,.APMapm]+", x)]
    links = [] if pdf else sorted({u for u in re.findall(r"""(?i)href=["']([^"']+\.(?:pdf|xlsx?|csv|docx?)(?:\?[^"']*)?)["']""", body.decode("utf-8", "replace"))})
    print_ = hashlib.sha256(body if pdf else json.dumps([text, links]).encode()).hexdigest()
    try:
        changed = dt.datetime.strptime(headers.get("Last-Modified", ""), "%a, %d %b %Y %H:%M:%S GMT").date().isoformat() if pdf else None
    except ValueError:
        changed = None
    return {"print": print_, "pdf": pdf, "lines": text, "links": links, "changed": changed}


def check_page(url, web, before):
    now = fingerprint(*web.get(url))
    was, found = before.get("pages", {}).get(url), []
    if not now["pdf"] and len(" ".join(now["lines"])) < 200:
        raise Unreadable("the page has almost no words in it. It may need a browser")
    if was and was["print"] != now["print"]:
        if now["pdf"] or was["pdf"]:
            found.append("The file changed since the last run.")
        else:
            d = [x for x in difflib.ndiff(was["lines"] + was["links"], now["lines"] + now["links"]) if x[:2] in ("+ ", "- ")]
            found.append("The page changed since the last run: " + "; ".join(f"{'added' if x[0] == '+' else 'gone'}: {x[2:][:140]}" for x in d[:6]) + (f"; and {len(d) - 6} more lines" if len(d) > 6 else ""))
    return now, found, was is None


def run(folder, site):
    started = dt.datetime.now().astimezone()
    conf, names = json.loads((HERE / "sources.json").read_text()), json.loads((HERE / "names.json").read_text())
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"run-{started:%Y-%m-%d-%H%M%S}"
    before, before_name = previous(folder, out.name)
    (out / "pages").mkdir(parents=True)
    refused_file = folder / "refused.json"
    refused = json.loads(refused_file.read_text()) if refused_file.exists() else {}
    web = Web(conf["never_script"], refused)
    res = {"look": [], "doubt": [], "unreached": [], "hand": [], "fine": [], "first": [], "not_in_app": []}
    read = {"lists": {}, "pages": {}}

    def trouble(name, url, e):
        if isinstance(e, Refused):
            res["hand"].append((name, url, str(e)))
            if not web.barred(url) and url not in refused and "rules for robots" not in str(e):
                refused[url] = {"why": str(e), "day": started.date().isoformat()}
        elif isinstance(e, Unreached):
            res["unreached"].append((name, url, str(e)))
        else:
            res["doubt"].append((name, url, str(e)))

    # 1. the live app
    ask = lambda path: json.loads(Web({}, {}).ask(f"{site}{path}")[0])
    app, missing = {}, []
    for st in STATES:
        try:
            local = ask(f"/data/local/{st}.json")
        except Unreached as e:
            if "answered 404" not in str(e):
                raise
            missing.append(st)
            continue
        try:
            facts = ask(f"/data/{st}/local-facts.json")
        except Unreached as e:
            if "answered 404" not in str(e):
                raise
            facts = {}
        app[st] = (local, facts)
    if len(app) < conf["live_states"]:
        raise RuntimeError(f"only {len(app)} states were found in the live app, and there should be at least {conf['live_states']}")
    items = {st: app_items(st, *v, {s["page"] for s in conf["lists"]}) for st, v in app.items()}
    # 2. the lists
    for s in conf["lists"]:
        if s["state"] not in app:
            continue
        try:
            rows, found, same, unnamed, note = check_list(s, web, out, before, items[s["state"]], names)
        except (Refused, Unreached, Unreadable) as e:
            trouble(s["name"], s["page"], e)
            if s["state"] in before.get("lists", {}):
                read["lists"][s["state"]] = before["lists"][s["state"]]      # what was last read for certain
            continue
        read["lists"][s["state"]] = rows
        for sort, text in found:
            res[sort].append((s["name"], s["page"], text))
        if note:
            res["look"].append((s["name"], s["page"], note))
        if s["app_names"] != "all":
            res["not_in_app"].append((s, unnamed))
        res["fine"].append(f"[{s['name']}]({s['page']}): {len(rows)} open" + (f", {same} of them the same in the app" if s["app_names"] in ("all", "homes") else ""))
    # 3. pages that are only watched, then the fish lists
    watched = [(w["name"], w["page"], None) for w in conf["watch"] if w["state"] in app]
    fish = [(f"The fish list for {conf['state_names'].get(st, st)}", local["fish_list"]["url"], local["fish_list"].get("read")) for st, (local, _) in app.items() if (local.get("fish_list") or {}).get("url")]
    for name, url, read_on in watched + fish:
        try:
            now, found, first = check_page(url, web, before)
        except (Refused, Unreached, Unreadable) as e:
            trouble(name, url, e)
            if url in before.get("pages", {}):
                read["pages"][url] = before["pages"][url]
            continue
        read["pages"][url] = now
        for x in found:
            res["look"].append((name, url, x))
        if first and read_on and now["changed"] and now["changed"] > read_on:
            res["look"].append((name, url, f"The file is dated {long_day(now['changed'])}. The app's list was read on {long_day(read_on)}."))
        (res["first"] if first else res["fine"]).append(f"[{name}]({url})" + ("" if first else ": no change"))
    # 4. lines that no one checks
    covered = {s["page"] for s in conf["lists"] + conf["watch"] + conf["hand"]}
    for st, its in items.items():
        for i in its:
            if i["url"] not in covered and not i["url"].startswith(tuple(conf["not_notices"]["pages"])):
                res["doubt"].append((f"A line in the app that nothing here checks ({st})", i["url"], i["short"]))
    hand = []
    for h in conf["hand"]:
        its = [i for i in items.get(h["state"], []) if i["url"] == h["page"]]
        days = [d for i in its for d in (days_in(i["text"], r"(?:[Rr]ead (?:it |the list |this )?on|[Rr]ead|saw on|changed on|open on)") | {dt.datetime.strptime(x, "%B %d, %Y").date().isoformat() for x in re.findall(r"^On ([A-Z][a-z]+ \d+, \d{4}), the state", i["text"])})]
        hand.append((h, len(its), max(days) if days else None))
        if h["state"] in app and not its and not h.get("no_lines"):
            res["doubt"].append((h["name"], h["page"], "No line of the app was found for it, and there should be some. It may have been taken out, or its link changed."))
    (out / "read.json").write_text(json.dumps(read, ensure_ascii=False))
    refused_file.write_text(json.dumps(refused, indent=1))
    text = report(started, before_name, res, hand, missing)
    (out / "report.md").write_text(text)
    with (folder / "log.txt").open("a") as f:
        f.write(f"{started:%Y-%m-%d %H:%M:%S %Z}  {out.name}  look {len(res['look'])}, doubt {len(res['doubt'])}, not reached {len(res['unreached'])}, by hand {len(hand) + len(res['hand'])}, compared with {before_name or 'nothing'}\n")
    print(text)
    print(f"\nSaved in {out}")
    return 1 if res["look"] or res["doubt"] or res["unreached"] else 0


STATES = "AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY".split()


def ago(today, day):
    n = (today - dt.date.fromisoformat(day)).days
    return "today" if n == 0 else "1 day ago" if n == 1 else f"{n} days ago"


def report(started, before, res, hand, missing):
    out = [f"# Notice check, {started:%B} {started.day}, {started.year}, {started:%-I:%M %p %Z}", ""]
    n = len(res["look"])
    out += [f"**{n} thing{'s' if n != 1 else ''} to look at, {len(res['doubt'])} in doubt, {len(res['unreached'])} not reached.** " + ("Nothing in the app was changed. This only reports." if before else "This is the first run, so there is no earlier one to compare with. Nothing in the app was changed."), ""]
    def block(title, rows, empty=None):
        if not rows and empty is None:
            return
        out.extend([f"## {title}", ""])
        last = None
        for name, url, text in rows:
            if (name, url) != last:
                out.append(f"- [{name}]({url})")
                last = (name, url)
            out.append(f"  - {text}")
        out.extend(["" if rows else empty, ""] if not rows else [""])
    block("Look at these", res["look"], "Nothing.")
    block("In doubt", res["doubt"])
    block("Not reached. This doesn't mean that there is no notice", res["unreached"])
    out += ["## Open by hand", "", "No script may read these. The day is when a person last read the list for the app.", ""]
    for h, count, day in sorted(hand, key=lambda x: (x[2] or "9", -x[1])):
        out.append(f"- [{h['name']}]({h['page']}): {count} line{'s' if count != 1 else ''} in the app" + (f", read {long_day(day)}, {ago(started.date(), day)}" if day else "") + f". {h['why'][0].upper() + h['why'][1:]}.")
    out += [f"- [{a}]({b}): {c}." for a, b, c in res["hand"]] + [""]
    out += ["## Checked, nothing to look at", ""] + [f"- {x}" for x in res["fine"]] + [""]
    if res["first"]:
        out += ["## Read for the first time. The next run can tell if they change", ""] + [f"- {x}" for x in res["first"]] + [""]
    for s, unnamed in res["not_in_app"]:
        if unnamed:
            out += [f"## Open in {s['name'].split(chr(39))[0]}, and not named in the app: {len(unnamed)}", "", f"The app links [the list]({s['page']})" + (" and names only places where people live." if s["app_names"] == "homes" else " and doesn't name what is on it."), ""]
            unnamed = sorted(unnamed, key=lambda x: x[0]["date"], reverse=True)
            out += [f"- {w}" for _, w in unnamed[:25]] + ([f"- and {len(unnamed) - 25} older ones, in read.json"] if len(unnamed) > 25 else []) + [""]
    if missing:
        out += [f"Not live, so not checked: {', '.join(missing)}.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("folder", type=Path)
    a.add_argument("--site", default=SITE)
    a = a.parse_args()
    if any((p / ".git").exists() for p in (a.folder.resolve(), *a.folder.resolve().parents) if p != Path.home() and (p / "src").exists()):
        sys.exit("the folder is inside the app's repo. Give one outside it")
    try:
        sys.exit(run(a.folder.resolve(), a.site))
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        print("THE CHECKER FAILED. Nothing was checked for certain. This is not an all clear.")
        sys.exit(2)
