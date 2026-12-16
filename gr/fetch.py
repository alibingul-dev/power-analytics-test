"""Yunanistan outlook verisini kaynaktan çeker ve gr/data.json'a yazar (elle veri girişi yok).
Kaynaklar: Ember aylık toptan fiyat (Greece), FRED PNGASEUUSDM (AB gazı $/MMBtu), FRED EXUSEU ($/€).
GitHub Actions'ta çalışır (gr-refresh.yml); yerelde: python3 gr/fetch.py"""
import csv, io, json, os, urllib.request, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
EMBER = "https://storage.googleapis.com/emb-prod-bkt-publicdata/public-downloads/price/outputs/european_wholesale_electricity_price_data_monthly.csv"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "power-analytics-test/gr-fetch"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8-sig")


def ember():
    rows = [r for r in csv.DictReader(io.StringIO(get(EMBER))) if r.get("ISO3 Code") == "GRC"]
    out = {r["Date"][:7]: float(r["Price (EUR/MWhe)"]) for r in rows if r["Price (EUR/MWhe)"]}
    if not out: raise SystemExit("Ember: no Greece rows")
    return out


def fred(series):
    out = {}
    for r in csv.DictReader(io.StringIO(get(FRED + series))):
        k = [c for c in r if c != "observation_date" and c != "DATE"][0]
        d = r.get("observation_date") or r.get("DATE")
        if r[k] not in ("", "."): out[d[:7]] = float(r[k])
    if not out: raise SystemExit("FRED: empty " + series)
    return out


if __name__ == "__main__":
    price, gas, fx = ember(), fred("PNGASEUUSDM"), fred("EXUSEU")
    this_month = dt.date.today().strftime("%Y-%m")
    mtd = None
    if this_month in price:                       # Ember içinde biten olmayan ay = ay-içi, motora girmez
        mtd = [this_month, price.pop(this_month)]
    price = {k: v for k, v in price.items() if k >= "2015-01"}
    gas = {k: v for k, v in gas.items() if k >= "2015-01"}
    fx = {k: v for k, v in fx.items() if k >= "2015-01"}
    json.dump({"fetched": dt.datetime.utcnow().isoformat(timespec="minutes") + "Z", "price": price, "gas": gas, "fx": fx, "mtd": mtd},
              open(os.path.join(HERE, "data.json"), "w"), indent=0)
    print("price", min(price), "→", max(price), "| gas →", max(gas), "| fx →", max(fx), "| mtd", mtd)
