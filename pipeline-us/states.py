"""Every state and territory this build covers, and the few settings that differ between them.

crs: an equal-area map projection for the state, used for all area math and the 10 km well grid. The lower 48 share EPSG:5070,
as in the Texas, Louisiana and New Mexico builds. Alaska, Hawaii and the islands lie outside it.
"""
CONUS = "EPSG:5070"
ALASKA = "EPSG:3338"
HAWAII = "+proj=aea +lat_0=13 +lon_0=-157 +lat_1=8 +lat_2=18 +x_0=0 +y_0=0 +datum=NAD83 +units=m +no_defs"
CARIB = "+proj=laea +lat_0=18.2 +lon_0=-66 +x_0=0 +y_0=0 +datum=NAD83 +units=m +no_defs"
MARIANAS = "+proj=laea +lat_0=16 +lon_0=145.5 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs"
SAMOA = "+proj=laea +lat_0=-14 +lon_0=-170 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs"
CRS_NAME = {CONUS: "EPSG:5070 (NAD83 Conus Albers)", ALASKA: "EPSG:3338 (NAD83 Alaska Albers)", HAWAII: "a Hawaii equal-area projection",
            CARIB: "a Puerto Rico and Virgin Islands equal-area projection", MARIANAS: "a Mariana Islands equal-area projection", SAMOA: "a Samoa equal-area projection"}

E, C, M, P = "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles"
# code: (FIPS, name, time zone most of the state uses)
_T = """AL 01 Alabama C|AK 02 Alaska America/Anchorage|AZ 04 Arizona America/Phoenix|AR 05 Arkansas C|CA 06 California P|CO 08 Colorado M|CT 09 Connecticut E|DE 10 Delaware E
DC 11 District of Columbia E|FL 12 Florida E|GA 13 Georgia E|HI 15 Hawaii Pacific/Honolulu|ID 16 Idaho America/Boise|IL 17 Illinois C|IN 18 Indiana E|IA 19 Iowa C|KS 20 Kansas C
KY 21 Kentucky E|LA 22 Louisiana C|ME 23 Maine E|MD 24 Maryland E|MA 25 Massachusetts E|MI 26 Michigan E|MN 27 Minnesota C|MS 28 Mississippi C|MO 29 Missouri C|MT 30 Montana M
NE 31 Nebraska C|NV 32 Nevada P|NH 33 New Hampshire E|NJ 34 New Jersey E|NM 35 New Mexico M|NY 36 New York E|NC 37 North Carolina E|ND 38 North Dakota C|OH 39 Ohio E|OK 40 Oklahoma C
OR 41 Oregon P|PA 42 Pennsylvania E|RI 44 Rhode Island E|SC 45 South Carolina E|SD 46 South Dakota C|TN 47 Tennessee C|TX 48 Texas C|UT 49 Utah M|VT 50 Vermont E|VA 51 Virginia E
WA 53 Washington P|WV 54 West Virginia E|WI 55 Wisconsin C|WY 56 Wyoming M|AS 60 American Samoa Pacific/Pago_Pago|GU 66 Guam Pacific/Guam|MP 69 Northern Mariana Islands Pacific/Guam
PR 72 Puerto Rico America/Puerto_Rico|VI 78 U.S. Virgin Islands America/St_Thomas"""
INFO = {}
for _r in _T.replace("\n", "|").split("|"):
    _c, _f, *_n, _z = _r.split(" ")
    INFO[_c] = dict(code=_c, fips=_f, name=" ".join(_n), tz={"E": E, "C": C, "M": M, "P": P}.get(_z, _z),
                    crs={"AK": ALASKA, "HI": HAWAII, "PR": CARIB, "VI": CARIB, "GU": MARIANAS, "MP": MARIANAS, "AS": SAMOA}.get(_c, CONUS))
BY_FIPS = {v["fips"]: k for k, v in INFO.items()}
TERRITORIES = ["PR", "VI", "GU", "MP", "AS"]
LOWER48 = [s for s, v in INFO.items() if v["crs"] == CONUS]          # with DC
LIVE = ["TX", "LA", "NM"]                                             # on the site already: built again only to compare, never over their own files

# Oklahoma, Alaska and Arizona first (their local work is waiting on data), then state-ranking.csv's order, DC, territories last.
ORDER = ("OK AK AZ AR WV MS CA OR NV NY KY SD AL WY PA NC IN CT ID NJ MT OH IL MA SC MI WI TN KS RI CO MO GA ME FL VT MD WA UT NH HI NE DE MN ND VA IA DC").split() + TERRITORIES
assert sorted(ORDER + LIVE) == sorted(INFO) and len(INFO) == 56

# States where most people live in towns or townships the Census doesn't count as "places".
TOWNSHIPS = {"CT", "ME", "MA", "NH", "RI", "VT", "NY", "NJ", "PA", "MI", "WI", "MN"}

# EPA's regions: a system on tribal land has its EPA region (or NN, Navajo Nation) where a state's letters would be.
REGION = {"01": "CT ME MA NH RI VT", "02": "NJ NY PR VI", "03": "DE DC MD PA VA WV", "04": "AL FL GA KY MS NC SC TN", "05": "IL IN MI MN OH WI",
          "06": "AR LA NM OK TX", "07": "IA KS MO NE", "08": "CO MT ND SD UT WY", "09": "AZ CA HI NV AS GU MP", "10": "AK ID OR WA", "NN": "AZ NM UT"}
REGION = {k: v.split() for k, v in REGION.items()}
# Region 9 also numbers Navajo systems in New Mexico and Utah (0935, 0949).
REGION["09"] += ["NM", "UT"]
