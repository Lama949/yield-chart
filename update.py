"""Fetch daily 10-year yields from official sources into data.json (standard library only)."""
import csv, io, json, re, datetime as dt, urllib.request

START = (dt.date.today() - dt.timedelta(days=800)).isoformat()

T = 10  # maturity in years being fetched

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (yield-chart updater)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8-sig", errors="replace")

def num(s):
    try:
        v = float(s.strip().replace(",", "."))
        return v if -5 < v < 30 else None
    except ValueError:
        return None

def us():
    out = {}
    for y in range(int(START[:4]), dt.date.today().year + 1):
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
               f"daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve"
               f"&field_tdr_date_value={y}&page&_format=csv")
        for r in csv.DictReader(io.StringIO(get(url))):
            d = dt.datetime.strptime(r["Date"], "%m/%d/%Y").date().isoformat()
            out[d] = num(r.get(f"{T} Yr") or "")
    return out

def de():
    text = get("https://api.statistiken.bundesbank.de/rest/data/BBSSY/"
               f"D.REN.EUR.{'A630.000000WT1010' if T == 10 else 'A610.000000WT0202'}.A?format=csv&lang=en")
    out = {}
    for line in text.splitlines():
        p = line.split(";" if ";" in line else ",")
        if len(p) > 1 and len(p[0]) == 10 and p[0][4] == "-":
            out[p[0]] = num(p[1])
    return out

def ca():
    j = json.loads(get("https://www.bankofcanada.ca/valet/observations/"
                       f"BD.CDN.{T}YR.DQ.YLD/json?start_date={START}"))
    return {o["d"]: num(o.get(f"BD.CDN.{T}YR.DQ.YLD", {}).get("v", "")) for o in j["observations"]}

def jp():
    base = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
    out = {}
    for path in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        col = None
        for r in csv.reader(io.StringIO(get(base + path))):
            if r and r[0] == "Date":
                col = r.index(f"{T}Y")
            elif col and len(r) > col and r[0].count("/") == 2:
                y, m, d = map(int, r[0].split("/"))
                out[dt.date(y, m, d).isoformat()] = num(r[col])
    return out

def day(s):
    for f in ("%d %b %Y", "%d-%b-%Y", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(s.strip(), f).date().isoformat()
        except ValueError:
            pass

def uk():
    text = get("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes"
               "&Datefrom=01/Jan/2024&Dateto=now&SeriesCodes=IUDMNPY&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
    out = {day(r[0]): num(r[1]) for r in csv.reader(io.StringIO(text)) if len(r) > 1 and day(r[0])}
    if not out:  # show what the Bank of England sent instead of data
        raise ValueError("no values found, reply starts: " + " ".join(text[:200].split()))
    return out

def au():
    out, col = {}, None
    for r in csv.reader(io.StringIO(get("https://www.rba.gov.au/statistics/tables/csv/f2-data.csv"))):
        if r and r[0] == "Series ID":
            col = r.index(f"FCMYGBAG{T}D")
        elif col and len(r) > col and day(r[0]):
            out[day(r[0])] = num(r[col])
    return out

def ch():
    text = get(f"https://data.snb.ch/api/cube/rendeiduebd/data/csv/en?dimSel=D0(CHF),D1({T}J)&fromDate=" + START)
    out = {}
    for r in csv.reader(io.StringIO(text), delimiter=";"):
        if len(r) >= 4 and r[1:3] == ["CHF", f"{T}J"]:
            out[r[0]] = num(r[3])
    return out

def ecb(country):
    """Monthly average, dated the 15th of the month."""
    text = get("https://data-api.ecb.europa.eu/service/data/IRS/"
               f"M.{country}.L.L40.CI.0000.EUR.N.Z?format=csvdata&startPeriod={START[:7]}")
    return {r["TIME_PERIOD"] + "-15": num(r["OBS_VALUE"]) for r in csv.DictReader(io.StringIO(text))}

# ---- Sector corporate bond spreads -> sectors.json ----
# Bond yields come from the daily holdings files of two iShares corporate bond ETFs
# (LQD = investment grade, HYG = high yield). Spread = bond yield minus the US Treasury
# yield interpolated at the same remaining maturity, in basis points.
# Each pair is (broad fund, smaller fallback): investment grade USIG / LQD, high yield USHY / HYG.
# The broad funds include many smaller bond issues.
ISHARES = "https://www.ishares.com/us/products/{}/x/latest-holdings.csv"
HOLDINGS = [(239460, 239566), (291299, 239565)]

# Issuer name patterns, matched at the start of the bond's name. Company lists are a manual
# snapshot: check them against each fund's current holdings and edit here.
SECTORS = {
 "Technology (XLK)": "NVIDIA|APPLE INC|MICROSOFT|BROADCOM|MICRON|ADVANCED MICRO|ORACLE",
 "Homebuilders (XHB)": "D ?R HORTON|LENNAR|PULTE|NVR|TOLL BRO|TAYLOR MORRISON|MERITAGE",
 "Cons. discretionary (XLY)": "AMAZON|TESLA|HOME DEPOT|MCDONALD|TJX|LOWE|BOOKING",
 "Financials (XLF)": "BERKSHIRE|JPMORGAN|VISA|MASTERCARD|BANK OF AMERICA|GOLDMAN|WELLS FARGO",
 "Industrials (IYJ)": "VISA|MASTERCARD|GE AEROSPACE|CATERPILLAR|RTX|GE VERNOVA|UNION PACIFIC",
 "Materials (XLB)": "LINDE|NEWMONT|FREEPORT|SHERWIN|ECOLAB|CRH|AIR PRODUCTS",
 "Energy (XLE)": "EXXON|CHEVRON|CONOCOPHILLIPS|WILLIAMS CO|SCHLUMBERGER|EOG|KINDER MORGAN",
 "Staples (XLP)": r"WALMART|COSTCO|PROCTER|COCA.COLA CO\b|PHILIP MORRIS|PEPSICO|ALTRIA",
 "Utilities (XLU)": r"NEXTERA|SOUTHERN CO\b|DUKE ENERGY|CONSTELLATION ENERGY|AMERICAN ELECTRIC|SEMPRA|DOMINION ENERGY",
 "Health care (XLV)": "ELI LILLY|JOHNSON & JOHNSON|ABBVIE|UNITEDHEALTH|MERCK & CO|THERMO FISHER|ABBOTT LAB",
 "Housing (HGX)": "D ?R HORTON|LENNAR|PULTE|NVR|TOLL BRO|MASCO|BUILDERS FIRSTSOURCE",
 "Transportation (IYT)": "UNION PACIFIC|UBER|FEDEX|UNITED PARCEL|CSX|NORFOLK SOUTHERN|OLD DOMINION",
 "Home construction (ITB)": "D ?R HORTON|LENNAR|PULTE|NVR|TOLL BRO|LOWE|SHERWIN",
 "Retail (XRT)": "AMAZON|WALMART|COSTCO|TJX|O.?REILLY|CARVANA|TARGET CORP",
}
# Only bonds with this many years left to maturity are used, so sectors are comparable.
MIN_YEARS, MAX_YEARS = 3, 12
TENORS = [(1, "1 Yr"), (2, "2 Yr"), (3, "3 Yr"), (5, "5 Yr"), (7, "7 Yr"),
          (10, "10 Yr"), (20, "20 Yr"), (30, "30 Yr")]

def holdings(url):
    """Return (as-of date, bonds) from one iShares holdings CSV."""
    rows = list(csv.reader(io.StringIO(get(url))))
    asof = next(day(r[1].replace(",", "")) or
                dt.datetime.strptime(r[1], "%b %d, %Y").date().isoformat()
                for r in rows if len(r) > 1 and r[0].startswith("Fund Holdings as of"))
    h = next(i for i, r in enumerate(rows) if "YTM (%)" in r and "Name" in r)
    bonds = []
    for r in rows[h + 1:]:
        if len(r) != len(rows[h]):
            break  # end of the holdings table
        b = dict(zip(rows[h], r))
        try:
            y = float(b["YTM (%)"].replace(",", ""))
            par = float(b["Par Value"].replace(",", ""))
            mat = dt.datetime.strptime(b["Maturity"], "%b %d, %Y").date()
        except (ValueError, KeyError):
            continue
        years = (mat - dt.date.fromisoformat(asof)).days / 365.25
        if b.get("Asset Class") == "Fixed Income" and 0 < y < 25 and par > 0 and MIN_YEARS <= years <= MAX_YEARS:
            bonds.append((b["Name"].upper(), y, years, par))
    if not bonds:
        raise ValueError("no bonds read from " + url)
    return asof, bonds

def first_working(ids):
    try:
        return holdings(ISHARES.format(ids[0]))
    except Exception as e:
        print("fund", ids[0], "failed, using", ids[1], "-", e)
        return holdings(ISHARES.format(ids[1]))

def curve(asof):
    """US Treasury par curve on the last day at or before asof."""
    y = asof[:4]
    url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
           f"daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve"
           f"&field_tdr_date_value={y}&page&_format=csv")
    by_day = {dt.datetime.strptime(r["Date"], "%m/%d/%Y").date().isoformat(): r
              for r in csv.DictReader(io.StringIO(get(url)))}
    r = by_day[max(d for d in by_day if d <= asof)]
    return [(t, float(r[c])) for t, c in TENORS if r.get(c)]

def interp(points, x):
    if x <= points[0][0]:
        return points[0][1]
    for (a, ya), (b, yb) in zip(points, points[1:]):
        if x <= b:
            return ya + (yb - ya) * (x - a) / (b - a)
    return points[-1][1]

def sector_spreads():
    files = [first_working(ids) for ids in HOLDINGS]
    asof = files[0][0]
    ust = curve(asof)
    bonds = [b for _, bs in files for b in bs]
    result = {}
    for sector, names in SECTORS.items():
        companies, missing, count, detail = [], [], 0, []
        for name in names.split("|"):
            own = [b for b in bonds if re.match(f"(?:{name})", b[0])]
            if not own:
                missing.append(name.replace("\\b", "").replace(".?", "'"))
                continue
            total = sum(b[3] for b in own)
            avg = lambda f: sum(f(b) * b[3] for b in own) / total  # weighted by face value
            companies.append((avg(lambda b: b[1]), avg(lambda b: (b[1] - interp(ust, b[2])) * 100),
                              avg(lambda b: b[2])))
            count += len(own)
            c = companies[-1]
            detail.append({"name": min((b[0] for b in own), key=len), "yield": round(c[0], 2),
                           "spread": round(c[1]), "maturity": round(c[2], 1), "bonds": len(own)})
        if companies:  # every company counts equally
            y, s, m = (sum(c[i] for c in companies) / len(companies) for i in range(3))
            result[sector] = {"yield": round(y, 2), "spread": round(s), "maturity": round(m, 1),
                              "companies": len(companies), "list": detail, "bonds": count, "missing": missing}
    try:
        with open("sectors.json") as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {"dates": {}}
    data["dates"][asof] = result
    with open("sectors.json", "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print("sector spreads", asof, len(result), "sectors")

def main():
    try:
        with open("data.json") as f:
            data = json.load(f)
        if data.get("tenor") != 10:  # discard the old 30-year data
            raise FileNotFoundError
    except FileNotFoundError:
        data = {"tenor": 10, "series": {}, "checked": {}}
    global T
    ten = {"us": us, "de": de, "ca": ca, "jp": jp, "uk": uk, "au": au, "ch": ch,
           "fr": lambda: ecb("FR"), "it": lambda: ecb("IT"), "es": lambda: ecb("ES")}
    two = {k: ten[k] for k in ("us", "de", "ca", "jp", "au", "ch")}
    data.setdefault("series2", {})
    failed = []
    for T, name, sources in ((10, "series", ten), (2, "series2", two)):
        for key, fn in sources.items():
            try:
                points = {d: v for d, v in fn().items() if d >= START and v is not None}
                if not points:
                    raise ValueError("no values found")
                data[name][key] = dict(sorted(points.items()))
                print(f"{T}y", key, len(points), "values, latest", max(points))
            except Exception as e:  # keep the old data for this country
                failed.append(f"{key} {T}y")
                print(f"{T}y", key, "FAILED:", e)
    with open("data.json", "w") as f:
        json.dump(data, f, separators=(",", ":"))
    try:
        sector_spreads()
    except Exception as e:  # keep the old sector data
        failed.append("sector spreads")
        print("sector spreads FAILED:", e)
    if failed:
        raise SystemExit("Failed: " + ", ".join(failed))

if __name__ == "__main__":
    main()
