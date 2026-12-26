"""Ties tribal water systems that EPA's service map leaves out to the communities EPA's record names, for every state, before a person looks at any.

lands.py calls it after the state's own table (places/<state>.csv), which always wins. The rules, strictest first; nothing is guessed:
1. The tribe's land: the Census areas whose every distinguishing word is in EPA's name for the tribe.
2. A name in EPA's CITY_SERVED (or, when none of those is found, in the system's own name) that is exactly a Census subdivision of that land, such as
   a Navajo chapter or a Tohono O'odham district: the system goes to that subdivision's ZIP areas, by the rule the table's chapters use.
3. A name that is exactly a Census town whose middle lies on that land: the ZIP area there.
4. When EPA names no place at all and the tribe's reservation covers at most 3 ZIP areas: those.
Left for a person: a record that says "north of X", names that match places far apart (Red Lake is two places on Navajo land), and all the rest.
tribal-auto.csv lists every system tied this way, with the words it was tied by.
"""
import re, unicodedata

STOP = set("THE OF AND FOR A TRIBE TRIBES TRIBAL NATION NATIONS INDIAN INDIANS RESERVATION RESERVATIONS OFF TRUST LAND LANDS BAND BANDS PUEBLO COMMUNITY RANCHERIA COLONY VILLAGE NATIVE STATE "
           "OTSA SDTSA TDSA ANVSA CONFEDERATED STATISTICAL AREA JOINT USE".split())
NEAR = re.compile(r"\b(NORTH|SOUTH|EAST|WEST|NORTHEAST|NORTHWEST|SOUTHEAST|SOUTHWEST|OUTSIDE|MILES?) (OF|FROM)\b")
OWN = re.compile(r"\b(NTUA|SCUA|BIA|BIE|DPW|WATER|SYSTEMS?|UTILITY|UTILITIES|AUTHORITY|BOARDING|ELEMENTARY|MIDDLE|HIGH|DAY|COMMUNITY|CONTRACT|PUBLIC|PREPARATORY|DEMONSTRATION|DORMITORY|SCHOOLS?|CWS|PWS)\b")
FAR = 15000                 # metres between two named places before the names are taken for namesakes


def flat(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper()
    s = re.sub(r"\bSAINT\b", "ST", re.sub(r"['.]", "", s))
    return " ".join(re.sub(r"[^A-Z0-9]", " ", s).split())


def tight(s):
    """A name without spaces or a final S, so that Le Chee is LeChee and Cornfield is Cornfields."""
    return re.sub(r"(?<=[A-Z]{4})S$", "", flat(s).replace(" ", ""))


def words(s):
    return set(flat(s).split()) - STOP


def tribe_lands(tribe, lands):
    """The lands (name -> anything) that are the tribe's: all of a land's own words are in the tribe's name, and no other such land says more."""
    t = words(tribe)
    hit = {n: words(n) for n in lands if words(n) and words(n) <= t}
    return [n for n, w in hit.items() if not any(w < v for v in hit.values())]


def split_places(text, states=()):
    """('Gap/Cedar Ridge/Bittersprings,Arizona') -> [Gap, Cedar Ridge, Bittersprings]; None when the record says it is north, south ... of a place."""
    s = re.sub(r"\([^)]*\)?", " ", text or "")
    if NEAR.search(flat(s)):
        return None
    drop = {tight(x) for x in states}
    return [p.strip() for p in re.split(r"[,;/&]|\band\b", s) if len(tight(p)) > 2 and tight(p) not in drop]


def own_places(name):
    """The same from a system's own name: 'Leupp-Birdsprings-Tolani Lake NTUA', 'Chilchinbeto Community Day School BIA'."""
    s = re.sub(r"\([^)]*\)?", " ", name or "")
    if NEAR.search(flat(s)):
        return []
    ps = [OWN.sub(" ", flat(p)) for p in re.split(r"[,;/&]|\band\b|-", s)]
    return [" ".join(p.split()) for p in ps if len(tight(p)) > 2]


def names_of(sub):
    """A subdivision's name and its parts: Tsaile-Wheatfields, Nenahnezad/San Juan."""
    return {tight(sub)} | {tight(p) for p in re.split(r"[/-]", sub) if len(tight(p)) > 3}


def pick(city, name, subs, towns, states=(), apart=None):
    """What a system is tied to. subs: [(id, name)] and towns: [name], both only those on the tribe's land. apart(list of ("sub", id) or ("town", name)) says whether
    they lie too far from one another to be one system's. Returns (list, None) or ([], why)."""
    ps = split_places(city, states)
    if ps is None:
        return [], "EPA's record says only which side of a place it is on"
    known = {k for _, n in subs for k in names_of(n)} | {tight(n) for n in towns}
    for src in (ps, own_places(name)):
        hit = []
        for p in src:
            t = tight(p)
            if t not in known:                              # 'Crownpoint Boarding School' is at Crownpoint
                t = tight(OWN.sub(" ", flat(p)))
            s = [("sub", i) for i, n in subs if t in names_of(n)]
            s = s if len(s) == 1 else [("sub", i) for i, n in subs if t == tight(n)]
            if len(s) != 1:
                s = [("town", n) for n in towns if t in (tight(n), tight(re.sub(r" Village$", "", n)))]
            if len(s) == 1 and s[0] not in hit:
                hit.append(s[0])
        if hit:
            return (hit, None) if len(hit) == 1 or not apart or not apart(hit) else ([], "the names in EPA's record match places far apart")
    return [], "no name in EPA's record is a Census subdivision or town on the tribe's land" if ps else "EPA's record names no place"
