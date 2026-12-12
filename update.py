"""Fetch daily 30-year yields from official sources into data.json (standard library only)."""
import csv, io, json, datetime as dt, urllib.request

START = (dt.date.today() - dt.timedelta(days=800)).isoformat()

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
            out[d] = num(r.get("30 Yr") or "")
    return out

def de():
    text = get("https://api.statistiken.bundesbank.de/rest/data/BBSSY/"
               "D.REN.EUR.A640.000000WT3030.A?format=csv&lang=en")
    out = {}
    for line in text.splitlines():
        p = line.split(";" if ";" in line else ",")
        if len(p) > 1 and len(p[0]) == 10 and p[0][4] == "-":
            out[p[0]] = num(p[1])
    return out

def ca():
    j = json.loads(get("https://www.bankofcanada.ca/valet/observations/"
                       f"BD.CDN.LONG.DQ.YLD/json?start_date={START}"))
    return {o["d"]: num(o.get("BD.CDN.LONG.DQ.YLD", {}).get("v", "")) for o in j["observations"]}

def jp():
    base = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
    out = {}
    for path in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        col = None
        for r in csv.reader(io.StringIO(get(base + path))):
            if r and r[0] == "Date":
                col = r.index("30Y")
            elif col and len(r) > col and r[0].count("/") == 2:
                y, m, d = map(int, r[0].split("/"))
                out[dt.date(y, m, d).isoformat()] = num(r[col])
    return out

def main():
    try:
        with open("data.json") as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {"series": {}, "checked": {}}
    failed = []
    for key, fn in {"us": us, "de": de, "ca": ca, "jp": jp}.items():
        try:
            points = {d: v for d, v in fn().items() if d >= START and v is not None}
            if not points:
                raise ValueError("no values found")
            data["series"][key] = dict(sorted(points.items()))
            data["checked"][key] = dt.date.today().isoformat()
            print(key, len(points), "values, latest", max(points))
        except Exception as e:  # keep the old data for this country
            failed.append(key)
            print(key, "FAILED:", e)
    with open("data.json", "w") as f:
        json.dump(data, f, separators=(",", ":"))
    if failed:
        raise SystemExit("Failed: " + ", ".join(failed))

if __name__ == "__main__":
    main()
