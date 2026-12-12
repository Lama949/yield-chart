"""Fetch daily 10-year yields from official sources into data.json (standard library only)."""
import csv, io, json, datetime as dt, urllib.request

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
    return {day(r[0]): num(r[1]) for r in csv.reader(io.StringIO(text)) if len(r) > 1 and day(r[0])}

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
    if failed:
        raise SystemExit("Failed: " + ", ".join(failed))

if __name__ == "__main__":
    main()
